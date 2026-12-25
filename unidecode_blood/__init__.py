"""Transliterate Unicode text into plain 7-bit ASCII.

An independent port of Unidecode 1.4.0 with its conversion written in Blood:

>>> from unidecode_blood import unidecode
>>> unidecode("\\u5317\\u4EB0")
'Bei Jing '

Port of Unidecode: copyright 2001 Sean M. Burke (tables), 2025 Tomaz Solc (code and later
tables). GPL-2.0-or-later, see LICENSE.
"""
import ctypes
import os
import sys
import warnings
from typing import Dict, Optional, Sequence

_LIB = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                    'libunidec.' + ('dylib' if sys.platform == 'darwin' else 'so'))
try:
    # PyDLL: a call handles at most _CHUNK characters, too little to be worth releasing the GIL.
    _lib = ctypes.PyDLL(_LIB)
except OSError as _e:
    raise ImportError('unidecode_blood needs its compiled library; run build.sh first (%s)' % _e) from None

_size, _ptr, _u64 = ctypes.c_size_t, ctypes.c_void_p, ctypes.c_uint64
_ignore = _lib.unidec_ignore
_ignore.restype = _u64         # no argtypes: _unidecode passes C values, which is quicker
_convert = _lib.unidec_convert
_convert.argtypes = (ctypes.c_char_p, _size, _ptr, _size, ctypes.c_uint32, _u64, ctypes.c_char_p, _size)
_convert.restype = _u64
_load = _lib.unidec_section
_load.argtypes, _load.restype = (ctypes.c_uint32, _ptr, _size), _u64
_trap = _lib.blood_last_trap_code
_trap.argtypes, _trap.restype = (), ctypes.c_uint32

_CHUNK = 4096                  # characters per call
_CAP = 1 << 16                 # output buffer; 4096 replacements of 13 characters fit
_MAX_REPL = 1024               # a longer replace_str is inserted here rather than in Blood
_CAP_C = _size(_CAP)
_SIZES = tuple(map(_size, range(257)))
_Buffer = ctypes.c_char * _CAP
_pool: list = []               # free (buffer, address) pairs; pop and append are atomic
_IGNORE, _STOP, _REPLACE, _PRESERVE = range(4)


def _new_buffer():
    buf = _Buffer()
    return buf, _ptr(ctypes.addressof(buf))


class _Overrides(dict):
    """Tables that the caller has put in place of the built-in ones; reads fall back to those."""

    def __missing__(self, section):
        return _table(section)


Cache: Dict[int, Optional[Sequence[Optional[str]]]] = _Overrides()
_tables: dict = {}


def _section(section):
    """The replacement table of one section (code point // 256) as a tuple, None if there is none."""
    pair = _new_buffer()
    n = _load(section, pair[1], _CAP)
    if not n:
        return None
    raw, i, table = pair[0][:n], 0, []
    while i < n:
        size = raw[i]
        i += 1
        if size == 255:
            table.append(None)
        else:
            table.append(raw[i:i + size].decode('ascii'))
            i += size
    return tuple(table)


def _table(section):
    try:
        return _tables[section]
    except KeyError:
        table = _tables[section] = _section(section)
        return table


class UnidecodeError(ValueError):
    def __init__(self, message: str, index: Optional[int] = None) -> None:
        """Raised for Unidecode-related errors.

        The index attribute contains the index of the character that caused
        the error.
        """
        super().__init__(message)
        self.index = index


def unidecode_expect_ascii(string: str, errors: str = 'ignore', replace_str: str = '?') -> str:
    """Transliterate a string into ASCII; a string that is ASCII already is returned as it is.

    errors says what to do with a character that has no replacement: 'ignore' (the default)
    leaves it out, 'strict' raises UnidecodeError, 'replace' puts replace_str in its place and
    'preserve' keeps it, in which case the result may not be ASCII.
    """
    if type(string) is str:
        if string.isascii():
            return string
    else:
        try:
            string.encode('ASCII')
        except UnicodeEncodeError:
            pass
        else:
            return string
    return _unidecode(string, errors, replace_str)


def unidecode_expect_nonascii(string: str, errors: str = 'ignore', replace_str: str = '?') -> str:
    """The same as unidecode_expect_ascii, without first looking whether all of it is ASCII."""
    return _unidecode(string, errors, replace_str)


unidecode = unidecode_expect_ascii


def _warn_surrogate(char):
    warnings.warn('Surrogate character %r will be ignored. '
                  'You might be using a narrow Python build.' % (char,), RuntimeWarning, 3)


def _get_repl_str(char: str) -> Optional[str]:
    codepoint = ord(char)
    if codepoint < 0x80:
        return str(char)
    if codepoint > 0xeffff:
        return None
    if 0xd800 <= codepoint <= 0xdfff:
        _warn_surrogate(char)
    table = Cache[codepoint >> 8]
    position = codepoint & 255
    return table[position] if table and len(table) > position else None


def _unidecode(string: str, errors: str, replace_str: str) -> str:
    if Cache or (type(string) is not str
                 and not (isinstance(string, str) and type(string).__iter__ is str.__iter__)):
        return _by_item(string, errors, replace_str)
    if errors == 'ignore' and len(string) <= _CHUNK:
        try:
            data = str.encode(string)
        except UnicodeEncodeError:
            pass               # surrogates
        else:
            try:
                pair = _pool.pop()
            except IndexError:
                pair = _new_buffer()
            n = len(data)
            n = _ignore(data, _SIZES[n] if n <= 256 else _size(n), pair[1], _CAP_C)
            if 0 < n <= _CAP:
                text = pair[0][:n].decode('ascii')
                _pool.append(pair)
                return text
            _pool.append(pair)
            if n or _trap():
                raise RuntimeError('unidecode_blood: internal error %#x, trap %d' % (n, _trap()))
            return ''
    return _by_chunk(string, errors, replace_str)


def _missing(errors, char, index):
    if errors == 'strict':
        return UnidecodeError('no replacement found for character %r in position %d' % (char, index), index)
    return UnidecodeError('invalid value for errors parameter %r' % (errors,))


def _by_chunk(string, errors, replace_str):
    """Any mode, any length and surrogates. Memory use beyond the result is one chunk."""
    fill = b''
    if errors == 'ignore':
        mode = _IGNORE
    elif errors == 'strict':
        mode = _STOP
    elif errors == 'replace':
        mode = _STOP
        if isinstance(replace_str, str):
            fill = str.encode(replace_str, 'utf-8', 'surrogatepass')
            if len(fill) <= _MAX_REPL:
                mode = _REPLACE
            else:
                fill = b''
    elif errors == 'preserve':
        mode = _PRESERVE
    else:
        mode = _STOP

    parts = []
    bad_fill = None            # where a replace_str that is no string would have gone
    pair = _pool.pop() if _pool else _new_buffer()
    try:
        for base in range(0, len(string), _CHUNK):
            chunk = str.__getitem__(string, slice(base, base + _CHUNK))
            surrogates = False
            try:
                data = chunk.encode()
            except UnicodeEncodeError:
                data = chunk.encode('utf-8', 'surrogatepass')
                surrogates = True
            stopped = None
            at = 0
            while True:
                r = _convert(data, len(data), pair[1], _CAP, mode, at, fill, len(fill))
                n, why = r & 0xffffff, r >> 56
                if n:
                    parts.append(pair[0][:n].decode('utf-8', 'surrogatepass'))
                elif not r and _trap():
                    raise RuntimeError('unidecode_blood: trap %d' % _trap())
                if not why:
                    break
                at = r >> 24 & 0xffffffff
                if why == 1:
                    if errors != 'replace':
                        stopped = len(data[:at].decode('utf-8', 'surrogatepass'))
                        break
                    if isinstance(replace_str, str):
                        parts.append(replace_str)
                    elif bad_fill is None:
                        bad_fill = base + len(data[:at].decode('utf-8', 'surrogatepass'))
                    lead = data[at]
                    at += 2 if lead < 0xe0 else 3 if lead < 0xf0 else 4
                elif why != 2 or not n:
                    raise RuntimeError('unidecode_blood: internal error %#x' % r)
            if surrogates:
                for char in chunk if stopped is None else chunk[:stopped + 1]:
                    if '\ud800' <= char <= '\udfff':
                        _warn_surrogate(char)
            if stopped is not None:
                raise _missing(errors, chunk[stopped], base + stopped)
    finally:
        _pool.append(pair)
    if bad_fill is not None:
        return ''.join([''] * bad_fill + [replace_str])    # raises the usual TypeError
    return ''.join(parts)


def _by_item(items, errors, replace_str):
    """For what is not a plain string, and for tables that the caller has replaced."""
    parts = []
    for index, char in enumerate(items):
        text = _get_repl_str(char)
        if text is None:
            if errors == 'ignore':
                text = ''
            elif errors == 'replace':
                text = replace_str
            elif errors == 'preserve':
                text = char
            else:
                raise _missing(errors, char, index)
        parts.append(text)
    return ''.join(parts)
