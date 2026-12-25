"""Peak memory of one process per version: memory.py base|orig|port [characters]"""
import resource, sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
which, n = sys.argv[1], int((sys.argv[2:] or [2_000_000])[0])
text = 'Un élève français, Привет, 北京大学 '
text = (text * (n // len(text) + 1))[:n]
if which == 'orig': from unidecode import unidecode; unidecode(text)
if which == 'port': from unidecode_blood import unidecode; unidecode(text)
print(which, n, round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / (1 << 20 if sys.platform == 'darwin' else 1024), 1), 'MB')
