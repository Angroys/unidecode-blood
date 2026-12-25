"""Times unidecode_blood against the original in one process, alternating the two. Median of 9 runs."""
import statistics, sys, time, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import unidecode as orig, unidecode_blood as port

french = 'Un élève français a mangé des crêpes à la fête de Noël, où tout était très bon. '
mixed = 'Привет, мир! 北京大学 日本語テキスト Ελληνικά “quoted” – 50 € naïve café 한국어 '
cases = [
    ('1 character (é)', 'unidecode', 'é'),
    ('8 characters (kožušček)', 'unidecode', 'kožušček'),
    ('80 characters of French', 'unidecode', french),
    ('1,000 characters, mixed scripts', 'unidecode', (mixed * 20)[:1000]),
    ('1,000 characters of Chinese', 'unidecode', ''.join(map(chr, range(0x4e00, 0x4e00 + 1000)))),
    ('200,000 characters of French', 'unidecode', (french * 3000)[:200000]),
    ('200,000 characters, mixed scripts', 'unidecode', (mixed * 4000)[:200000]),
    ('80 characters, all ASCII', 'unidecode', 'x' * 80),
    ('200,000 characters, all ASCII', 'unidecode', 'x' * 200000),
    ('80 characters, all ASCII, expect_nonascii', 'unidecode_expect_nonascii', 'x' * 80),
]
def run(f, s, n):
    t = time.perf_counter()
    for _ in range(n): f(s)
    return (time.perf_counter() - t) / n * 1000
for name, fn, s in cases:
    a, b = getattr(orig, fn), getattr(port, fn)
    assert a(s) == b(s)
    n = [max(1, int(20 / max(min(run(f, s, 3) for _ in range(3)), 1e-5))) for f in (a, b)]
    x, y = [], []
    for _ in range(9):
        x.append(run(a, s, n[0])); y.append(run(b, s, n[1]))
    x, y = map(statistics.median, (x, y))
    print(f'{name:42} {x:12.6f} ms {y:12.6f} ms {x / y:7.2f}x')
