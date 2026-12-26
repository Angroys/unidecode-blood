# Unidecode-blood: a Unidecode alternative in Blood for converting Unicode to ASCII

unidecode-blood is an independent port of the Python library [Unidecode](https://github.com/avian2/unidecode) 1.4.0 that turns Unicode text into ASCII with the conversion written in [Blood](https://github.com/anomalyco/blood). Python loads it with ctypes, so Python users on Apple silicon Macs can convert Unicode text without installing the original package or changing `import unidecode` statements. Only macOS on arm64 has been tested, and the prebuilt wheel requires macOS 15 or later.

    >>> from unidecode_blood import unidecode
    >>> unidecode('kožušček')
    'kozuscek'

Part of [Mac on Blood](https://github.com/Angroys/mac-on-blood), a collection of open source tools and Python libraries rebuilt in Blood.

## Install

Needs a Mac with Apple silicon, macOS 15 or later. No compiler, no Blood and no setup. Download the `.whl` file from the
[latest release](../../releases/latest), then:

```sh
pip install unidecode_blood-1.4.0-py3-none-macosx_15_0_arm64.whl
```

Your code stays the same: `import unidecode` now uses this version, whether or not the original is installed.

- `BLOOD_OFF=unidecode` in the environment uses the original for one run, if it is installed.
- `pip uninstall unidecode-blood` brings the original back.

The original's own tests, run on the installed package with `import unidecode` unchanged: 65 of 65 pass.
In one mixed task with equal results it took 0.0055 ms, the original 0.158 ms, with a peak memory of 23 MB against 22 MB
(fastest runs, Python 3.13, M4 Mac). More cases, also slower ones, are under the measurements below.

## Build

You need Blood 0.0.23 and Clang 16 or newer.

    ./build.sh                 # BLOOD=/path/to/blood if it isn't on PATH
    pip install .              # optional; this folder also works on PYTHONPATH

Only macOS on arm64 has been tested. `pip` labels the wheel as pure Python although it contains a
library for one platform, so don't share a wheel between platforms.

## What works

Everything public: `unidecode`, `unidecode_expect_ascii`, `unidecode_expect_nonascii`, all `errors`
modes, `replace_str`, `UnidecodeError`, surrogate warnings, `Cache` for putting in your own tables,
the `util` module, the 190 `xNNN` table modules and the command (`unidecode-blood`, or
`python -m unidecode_blood`).

## What differs

- `Cache` holds only the tables you put in it. The original also stores each built-in table there on
  first use. Reading `Cache[0x4e]` gives the built-in table, but `len`, `in`, `get` and iteration
  don't see it. While `Cache` has entries, conversion runs character by character in Python.
- Assigning to `data` in an `xNNN` module has no effect. Use `Cache`.
- Python 3.15 is the only version tested.

## Tests

    python tests/original_suite.py SDIST    # the original's own tests, from its source release
    python tests/compare.py                 # against the installed original

The original's suite passes: 65 of 65 tests, and the examples in its README. All 1,163,559
comparisons match, including every Unicode code point.

## Measurements

`bench.py` on a shared Apple silicon Mac, Python 3.15.2, median of 9 runs. Columns: original, this
package, ratio. Times of a microsecond or less varied by up to three times between runs.

    1 character (é)                                0.000416 ms     0.000393 ms    1.06x
    8 characters (kožušček)                        0.001013 ms     0.000453 ms    2.23x
    80 characters of French                        0.006085 ms     0.000596 ms   10.20x
    1,000 characters, mixed scripts                0.145624 ms     0.005661 ms   25.73x
    1,000 characters of Chinese                    0.162597 ms     0.004986 ms   32.61x
    200,000 characters of French                  21.157709 ms     0.632403 ms   33.46x
    200,000 characters, mixed scripts             25.966625 ms     0.965915 ms   26.88x
    80 characters, all ASCII                       0.000057 ms     0.000045 ms    1.26x
    200,000 characters, all ASCII                  0.005239 ms     0.000050 ms  105.16x
    80 characters, all ASCII, expect_nonascii      0.004408 ms     0.000393 ms   11.21x

Text that is all ASCII is returned as it is by both versions, so those rows don't measure Blood.

Peak memory of a process converting 2,000,000 mixed characters is 32 MB, against 44 MB for the
original. For a tiny input it is 21 MB against 20 MB, because of ctypes and the shared library.

## Questions

### Can unidecode-blood replace the Python Unidecode library?

It passes all 65 of Unidecode 1.4.0's own tests and implements the public API with unchanged import unidecode code, though it is an independent port not affiliated with Unidecode. Only macOS on arm64 has been tested, assigning to data in xNNN modules has no effect, and built-in tables do not appear in Cache len, in, get, or iteration. While Cache holds custom entries, conversion runs character by character in Python.

### How fast is unidecode-blood compared to Python Unidecode?

In measurements by this project on a shared Apple silicon Mac with Python 3.15.2 (median of 9 runs), converting 1,000 characters of mixed scripts took 0.005661 ms versus 0.145624 ms for Unidecode, and 200,000 characters of French took 0.632403 ms versus 21.157709 ms. On 1 character (é), it took 0.000393 ms versus 0.000416 ms, and peak memory on a tiny input was 21 MB against 20 MB because of ctypes and the shared library.

### How do you install unidecode-blood or switch back to Unidecode?

On a Mac with Apple silicon and macOS 15 or later, download the wheel from the latest release and install it with pip without needing Blood or a compiler. Set BLOOD_OFF=unidecode in the environment to use the original Unidecode for one run when both are installed, or run pip uninstall unidecode-blood to restore the original.

## Licence

GPL-2.0-or-later, like the original; see LICENSE. The tables are copyright 2001 Sean M. Burke, the
original Python code and later tables copyright 2025 Tomaž Šolc. This is a modified version, made
in December 2026: the code was rewritten in Blood and Python, and `tools/gen.py` converted the tables.
