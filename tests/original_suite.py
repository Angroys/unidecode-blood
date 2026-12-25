"""Runs the original's own test suite against unidecode_blood.

Usage: original_suite.py SDIST, the unpacked source release of Unidecode 1.4.0. The tests are
copied to a temporary folder with only the package name in them changed.
"""
import doctest, pathlib, re, sys, tempfile, unittest

root = pathlib.Path(__file__).resolve().parent.parent
sdist = pathlib.Path(sys.argv[1]).resolve()
rename = lambda s: re.sub(r'\bunidecode(?=\.util import|\.UnidecodeError| import)', 'unidecode_blood', s)

with tempfile.TemporaryDirectory() as tmp:
    tmp = pathlib.Path(tmp).resolve()
    (tmp / 'unidecode_blood').symlink_to(root / 'unidecode_blood')
    (tmp / 'tests').mkdir()
    for f in (sdist / 'tests').glob('*.py'):
        (tmp / 'tests' / f.name).write_text(rename(f.read_text('utf-8')), 'utf-8')
    (tmp / 'README.rst').write_text(rename((sdist / 'README.rst').read_text('utf-8')), 'utf-8')
    sys.path.insert(0, str(tmp))
    suite = unittest.defaultTestLoader.discover(str(tmp / 'tests'), top_level_dir=str(tmp))
    suite.addTest(doctest.DocFileSuite(str(tmp / 'README.rst'), module_relative=False))
    result = unittest.TextTestRunner(verbosity=1).run(suite)
    assert 'unidecode' not in sys.modules, 'the original was imported'
    sys.exit(not result.wasSuccessful())
