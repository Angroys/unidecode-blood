"""Compares unidecode_blood with the original Unidecode 1.4.0, which must be installed."""
import importlib, inspect, os, pathlib, pickle, pkgutil, random, subprocess, sys, threading, warnings

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
import unidecode as orig
import unidecode_blood as port

done, bad = {}, []


def outcome(f, *a, **k):
    """Result or error, with every warning, in a form that can be compared."""
    action = k.pop('_warn', 'always')
    with warnings.catch_warnings(record=True) as seen:
        warnings.simplefilter(action)
        try:
            r = f(*a, **k)
            r = ('ok', type(r).__name__, r)
        except Exception as e:
            r = ('error', type(e).__name__, str(e).replace('unidecode_blood', 'unidecode'), getattr(e, 'index', 'none'))
    return r, [(w.category.__name__, str(w.message)) for w in seen]


def same(group, a, b, what):
    done[group] = done.get(group, 0) + 1
    if a != b:
        bad.append((group, what, a, b))


def both(group, name, *a, **k):
    x, y = outcome(getattr(orig, name), *a, **k), outcome(getattr(port, name), *a, **k)
    same(group, x, y, ascii((name, a, k))[:200])


NAMES = 'unidecode', 'unidecode_expect_ascii', 'unidecode_expect_nonascii'
MODES = ('ignore',), ('strict',), ('replace',), ('replace', ''), ('replace', '[é\ud800😀]'), ('preserve',), ('bogus',)

# Every code point, alone and between letters.
for cp in range(0x110000):
    c = chr(cp)
    if 0xd800 <= cp < 0xe000:
        both('every code point', 'unidecode', c)
        continue
    x, y = orig._unidecode('a%sb' % c, 'replace', '\0'), port._unidecode('a%sb' % c, 'replace', '\0')
    same('every code point', x, y, hex(cp))

# Tables and module layout.
names = lambda m: sorted(i.name for i in pkgutil.iter_modules(m.__path__))
same('layout', names(orig), names(port), 'submodules')
for n in names(orig):
    if n[0] == 'x':
        same('layout', importlib.import_module('unidecode.' + n).data,
             importlib.import_module('unidecode_blood.' + n).data, n)
for n in NAMES + ('_unidecode', '_get_repl_str', 'UnidecodeError'):
    same('layout', str(inspect.signature(getattr(orig, n))), str(inspect.signature(getattr(port, n))), n)
same('layout', orig.UnidecodeError.__mro__[1:], port.UnidecodeError.__mro__[1:], 'mro')
same('layout', {n for n in vars(orig) if n[0] != 'x' and n[:2] != '__' and n != 'util'} - set(vars(port)), set(), 'names')

# Random text in all modes, around the chunk size too.
rnd = random.Random(1)
RANGES = (0, 0x7f), (0x80, 0x2ff), (0x370, 0x5ff), (0x2000, 0x2bff), (0x4e00, 0x9fff), (0xac00, 0xd7ff), \
    (0xd800, 0xdfff), (0xe000, 0xf8ff), (0xff00, 0xffff), (0x1d400, 0x1d7ff), (0x1f100, 0x1f9ff), (0xeff00, 0x10ffff), (0, 0x10ffff)
def text(n, ranges):
    return ''.join(chr(rnd.randint(*rnd.choice(ranges))) for _ in range(n))
for i in range(6000):
    ranges = rnd.sample(RANGES, rnd.randint(1, 4))
    s = text(rnd.choice((0, 1, 2, 7, 8, 9, 15, 16, 17, 40, 200)), ranges)
    for name in NAMES:
        both('random text', name, s, *rnd.choice(MODES))
for n in (4095, 4096, 4097, 8192, 20000):
    for ranges in (RANGES[:2], RANGES[4:6], RANGES[:6], RANGES[7:9], RANGES):
        s = text(n, ranges)
        for mode in MODES:
            both('long text', 'unidecode', s, *mode)
    for tail in 'é\ue000\udc00':
        for mode in MODES:
            both('long text', 'unidecode_expect_nonascii', 'x' * n + tail, *mode)
for s in (max((chr(c) for c in range(0x80, 0xf0000)), key=lambda c: len(port._table(ord(c) >> 8) and port._get_repl_str(c) or '') if not 0xd800 <= ord(c) < 0xe000 else 0) * 9000,
          '\ue000' * 9000, '\0' * 9000 + 'é', 'é' * 1_000_000, '\U0010ffff' * 5000):
    for mode in MODES:
        both('long text', 'unidecode', s, *mode)
for rep in ('x' * 1008, 'x' * 1024, 'x' * 1025, 'é' * 600, 'x' * 100_000):
    both('long text', 'unidecode', 'aé\ue000\ue001b' * 300, 'replace', rep)

# Odd arguments.
class S(str): pass
class Shout(str):
    def __iter__(self): return iter(str(self).upper())
class Any:
    def __eq__(self, o): return True
class Enc(list):
    def encode(self, *a): return 'é'.encode(*a)
ODD = [None, 1, 1.5, b'', b'abc', b'\xe9', bytearray(b'x'), [], ['a', 'é'], ['ab'], ['é', None], ('é', '\ue000'), {'é': 1},
       S(''), S('abc'), S('é\ue000'), Shout('abc'), Shout('é\ue000'), Enc(['é', 'b']), object, '', '\0', 'é\0é', '\ud83d\ude00', '\udfff', 'é\ud800\ue000']
ERR = ['ignore', 'strict', 'replace', 'preserve', 'IGNORE', '', None, 0, b'ignore', [], S('replace'), Any()]
REP = ['?', '', None, 5, b'?', ['x'], S('é'), '\udc00']
for name in NAMES + ('_unidecode',):
    for s in ODD + ['a\ue000b\ue001é', '\ue000']:
        for e in ERR:
            for r in REP:
                both('odd arguments', name, s, e, r)
for name in NAMES:
    both('odd arguments', name)
    both('odd arguments', name, 'é', 'strict', '?', 1)
    both('odd arguments', name, string='é\ue000', replace_str='!', errors='replace')
    both('odd arguments', name, text='é')
for c in ['a', '\x7f', '\x80', 'é', '\ud800', '\ue000', '\U0010ffff', '', 'ab', b'a', 5, None]:
    both('odd arguments', '_get_repl_str', c)
for name in NAMES:             # an iterator can be read only once, so each side gets its own
    same('odd arguments', outcome(getattr(orig, name), iter('éa')), outcome(getattr(port, name), iter('éa')), 'iterator')
for s in ('é\ud800\ue000', '\ue000\ud800', 'x' * 5000 + '\ud800'):
    for mode in MODES:
        both('odd arguments', 'unidecode', s, *mode, _warn='error')
s = 'plain'
same('odd arguments', orig.unidecode(s) is s, port.unidecode(s) is s, 'identity')
s = S('plain')
same('odd arguments', orig.unidecode(s) is s, port.unidecode(s) is s, 'identity of a subclass')

# The error class, and tables put in place by the caller.
for a in (('m',), ('m', 3)):
    x, y = orig.UnidecodeError(*a), port.UnidecodeError(*a)
    same('error class', (str(x), x.args, x.index), (str(y), y.args, y.index), a)
    x, y = pickle.loads(pickle.dumps(x)), pickle.loads(pickle.dumps(y))
    same('error class', (str(x), x.args, x.index), (str(y), y.args, y.index), a)
for section, table in ((0x4e, ('<one>',) * 3), (0xe0, ['pua']), (0x00, None), (0x04, [None] * 256), (0x05, [])):
    old = orig.Cache.get(section, 'absent')
    orig.Cache[section] = port.Cache[section] = table
    for t in ('é一丁七丂\ue000\ue001кԱ', 'abc', 'к' * 5000):
        for mode in MODES:
            both('replaced tables', 'unidecode', t, *mode)
    del port.Cache[section], orig.Cache[section]
    if old != 'absent':
        orig.Cache[section] = old
same('replaced tables', orig.unidecode('é一'), port.unidecode('é一'), 'after removal')

# The command.
env = dict(os.environ, PYTHONPATH=str(pathlib.Path(__file__).resolve().parent.parent), COLUMNS='80')
def command(module, args, data):
    p = subprocess.run([sys.executable, '-m', module, *args], input=data, capture_output=True, env=env)
    # The traceback of an uncaught error names the files, so compare only its last line.
    err = p.stderr.replace(b'unidecode_blood', b'unidecode')
    return p.returncode, p.stdout.replace(b'unidecode_blood', b'unidecode'), err.splitlines()[-1:] if b'Traceback' in err else err
here = os.path.abspath(__file__)
for args, data in (([], 'héllo\n北京'.encode()), ([], b''), ([], b'ok\n\xff\xfe\n'), (['-c', 'Кирилл'], b''), (['-c', ''], b'x\n'),
                   (['-e', 'latin-1'], b'\xe9\n'), (['-e', 'nope'], b'x'), (['-e', 'utf-16'], 'é\nx'.encode('utf-16')), ([here], b''),
                   ([here, '-c', 'x'], b''), (['/nonexistent'], b''), (['--help'], b''), (['--bogus'], b''), (['a', 'b'], b''), (['-c'], b'')):
    same('command', command('unidecode', args, data), command('unidecode_blood', args, data), args)

# The shared library itself, given bytes that the wrapper would never send.
for i in range(20000):
    raw = rnd.randbytes(rnd.randint(0, 40))
    raw = bytes(b | 0x80 for b in raw) if i % 2 else raw
    buf, addr = port._new_buffer() if i == 0 else (buf, addr)
    cap = rnd.choice((0, 1, 15, 16, 17, 64))
    guard = buf[cap:cap + 32]
    r = port._convert(raw, len(raw), addr, cap, rnd.randint(0, 4), rnd.randint(0, 45), b'?!', 2)
    same('malformed bytes', (True, guard), ((r & 0xffffff) <= cap and r >> 56 <= 3, buf[cap:cap + 32]), raw)

# Threads.
words = [text(300, RANGES[:6]) for _ in range(20)]
want = [orig.unidecode(w) for w in words]
wrong = []
def work():
    for _ in range(200):
        for w, x in zip(words, want):
            if port.unidecode(w) != x: wrong.append(w)
threads = [threading.Thread(target=work) for _ in range(8)]
[t.start() for t in threads]; [t.join() for t in threads]
same('threads', [], wrong, '8 threads, 32,000 calls')

for g, n in done.items():
    print(f'{g:20} {n - sum(b[0] == g for b in bad):>9,} of {n:,} the same')
print(f'{"total":20} {sum(done.values()) - len(bad):>9,} of {sum(done.values()):,}')
for b in bad[:15]:
    print(ascii(b)[:700])
sys.exit(bool(bad))
