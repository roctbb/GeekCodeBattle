"""Independent Python answers and reproducible checks for original problems."""
import itertools
import math
import random
import re
import string
from fractions import Fraction
from functools import lru_cache


def numbers(data):
    return list(map(int, data.split()))


def array_input(values):
    return f'{len(values)}\n' + ' '.join(map(str, values)) + '\n'


def matrix_input(rows):
    return f'{len(rows)} {len(rows[0])}\n' + '\n'.join(' '.join(map(str, row)) for row in rows) + '\n'


def read_matrix(data):
    n, m, *values = numbers(data)
    return [values[i*m:(i+1)*m] for i in range(n)]


def format_matrix(rows):
    return '\n'.join(' '.join(map(str, row)) for row in rows)


def trunc_div(a, b):
    return (abs(a) // b) * (-1 if a < 0 else 1)


@lru_cache(None)
def screen_dimensions(n):
    # Enumerate divisors via the prime factorization, rather than keeping
    # the last successful width in the C++ reference's ascending scan.
    remainder, factor = n, 2
    divisors = [1]
    while factor * factor <= remainder:
        powers = [1]
        while remainder % factor == 0:
            remainder //= factor
            powers.append(powers[-1] * factor)
        divisors = [d*p for d in divisors for p in powers]
        factor = 3 if factor == 2 else factor + 2
    if remainder > 1:
        divisors += [d*remainder for d in divisors]
    rows = max(d for d in divisors if d <= math.isqrt(n))
    cols = n // rows
    return f'{rows} {cols} {2*(rows+cols)}'


def oracle(key, data):
    lines = data.split('\n')
    if key == 'delivery':
        n, k = numbers(data)
        boxes = -(-n // k)
        return f'{boxes} {boxes*k-n}'
    if key == 'battery':
        s, d = numbers(data)
        end = min(100, max(0, s+d))
        return f'{end} {end-s}'
    if key == 'pickup':
        a, b, t = numbers(data)
        return 'OPEN' if (t-a) % 1440 < (b-a) % 1440 else 'CLOSED'
    if key == 'deposits':
        n, a, d = numbers(data)
        return str(n*a + d*n*(n-1)//2)
    if key == 'running_light':
        n, m = numbers(data)
        return '\n'.join('.'*(r % m) + '#' + '.'*(m-1-r % m) for r in range(n))
    if key == 'digit_changes':
        text = str(int(data))
        return str(sum(a != b for a, b in zip(text, text[1:])))
    if key == 'segments':
        a, b, c, d = numbers(data)
        left, right = max(min(a, b), min(c, d)), min(max(a, b), max(c, d))
        return 'EMPTY' if left > right else f'{left} {right}'
    if key == 'label':
        width = int(lines[0])
        return lines[1][:width].ljust(width, '.')
    if key == 'receipt':
        n, discount, *values = numbers(data)
        assert len(values) == 2*n
        total = sum(q*p for q, p in zip(values[::2], values[1::2]))
        paid = total*(100-discount)//100
        return f'{paid//100}.{paid%100:02}'
    if key == 'streak':
        _, *a = numbers(data)
        boundaries = [0] + [i for i in range(1, len(a)) if a[i] <= a[i-1]] + [len(a)]
        spans = [(end-start, start+1) for start, end in zip(boundaries, boundaries[1:])]
        length, start = max(spans, key=lambda pair: (pair[0], -pair[1]))
        return f'{length} {start}'
    if key == 'shelves':
        _, *a = numbers(data)
        result = a.copy()
        for i, count in enumerate(a[:-1]):
            if count:
                result[i] -= 1
                result[i+1] += 1
        return ' '.join(map(str, result))
    if key == 'nearest_mean':
        n, *a = numbers(data)
        mean = Fraction(sum(a), n)
        return str(min(range(n), key=lambda i: abs(a[i]-mean))+1)
    if key == 'transposed_tune':
        n, *values = numbers(data)
        shifts = {b-a for a, b in zip(values[:n], values[n:])}
        return f'SHIFT {shifts.pop()}' if len(shifts) == 1 else 'BROKEN'
    if key == 'route':
        steps = {'N': (0, 1), 'S': (0, -1), 'E': (1, 0), 'W': (-1, 0), '.': (0, 0)}
        positions = [(0, 0)]
        for c in lines[0]:
            dx, dy = steps[c]
            x, y = positions[-1]
            positions.append((x+dx, y+dy))
        first = next((i for i, p in enumerate(positions[1:], 1) if p == (0, 0)), 0)
        return f'{positions[-1][0]} {positions[-1][1]} {first}'
    if key == 'zipper':
        return ''.join(a+b for a, b in itertools.zip_longest(lines[0], lines[1], fillvalue=''))
    if key == 'echo':
        return ''.join(c for c, _ in itertools.groupby(lines[0]))
    if key == 'digit_press':
        value, steps = int(data), 0
        while value >= 10:
            value = math.prod(map(int, str(value)))
            steps += 1
        return f'{value} {steps}'
    if key == 'best_row':
        rows = read_matrix(data)
        best = max(range(len(rows)), key=lambda i: sum(rows[i]))
        order = list(range(len(rows)))
        order[0], order[best] = order[best], order[0]
        return format_matrix([rows[i] for i in order])
    if key == 'studio':
        n, d, *a = numbers(data)
        result = [0]*n
        for i, j in itertools.combinations(range(n), 2):
            if abs(a[i]-a[j]) <= d:
                result[i] += 1
                result[j] += 1
        return ' '.join(map(str, result))
    if key == 'screen':
        return '\n'.join(screen_dimensions(n) for n in numbers(data)[1:])
    if key == 'blur':
        rows = read_matrix(data)
        n, m = len(rows), len(rows[0])
        totals, counts = [[0]*m for _ in range(n)], [[0]*m for _ in range(n)]
        # Scatter each source cell's contribution into every destination
        # which uses it, independently from the C++ gather implementation.
        for r in range(n):
            for c in range(m):
                for x, y in ((r, c), (r-1, c), (r+1, c), (r, c-1), (r, c+1)):
                    if 0 <= x < n and 0 <= y < m:
                        totals[x][y] += rows[r][c]
                        counts[x][y] += 1
        return format_matrix([[trunc_div(totals[r][c], counts[r][c]) for c in range(m)] for r in range(n)])
    if key == 'whole_words':
        text, pattern, replacement = lines[:3]
        return re.sub('[A-Za-z]+', lambda match: replacement if match[0] == pattern else match[0], text)
    if key == 'transmission':
        blocks, current = [], []
        for row, line in enumerate(data.splitlines(), 1):
            words = line.split()
            if words:
                current.append((row, len(words)))
            elif current:
                blocks.append(current)
                current = []
        if current:
            blocks.append(current)
        if not blocks:
            return '0 0 0 0'
        best = max(blocks, key=lambda block: sum(count for _, count in block))
        return f'{len(blocks)} {best[0][0]} {best[-1][0]} {sum(count for _, count in best)}'
    if key == 'column_note':
        encoded, width = lines[0], int(lines[1])
        full, extra = divmod(len(encoded), width)
        columns, start = [], 0
        for c in range(width):
            count = full + (c < extra)
            columns.append(encoded[start:start+count])
            start += count
        return ''.join(''.join(row) for row in itertools.zip_longest(*columns, fillvalue=''))
    raise ValueError(key)


def encode_columns(text, width):
    rows = [text[i:i+width] for i in range(0, len(text), width)]
    return ''.join(''.join(col) for col in itertools.zip_longest(*rows, fillvalue=''))


def hidden_inputs(key):
    rng = random.Random('grade8-original-v2/'+key)
    if key == 'delivery':
        pairs = [(0, 1), (0, 10**6), (1, 10**6), (10**9, 1), (10**9, 999999), (10**9, 10**6)]
        pairs += [(n, k) for k in (1, 2, 3, 17) for n in (k-1, k, k+1, 2*k)]
        pairs += [(rng.randrange(10**9+1), rng.randint(1, 10**6)) for _ in range(25)]
        return [f'{n} {k}\n' for n, k in pairs]
    if key == 'battery':
        return [f'{s} {d}\n' for s in (0, 1, 50, 99, 100) for d in (-1000, -100, -1, 0, 1, 100, 1000)]
    if key == 'pickup':
        triples = [(a, b, t) for a, b in ((0, 1), (0, 1439), (60, 180), (1320, 120), (1439, 0))
                   for t in {0, 1, 1439, a, b, (a-1) % 1440, (b-1) % 1440}]
        for _ in range(30):
            a, b = rng.sample(range(1440), 2)
            triples.append((a, b, rng.randrange(1440)))
        return [' '.join(map(str, row))+'\n' for row in triples]
    if key == 'deposits':
        values = [(1, 0, 0), (1, 10**9, 1000), (100000, 10**9, 1000), (100000, 0, 0), (2, 0, 1)]
        values += [(rng.randint(1, 100000), rng.randint(0, 10**9), rng.randint(0, 1000)) for _ in range(25)]
        return [' '.join(map(str, row))+'\n' for row in values]
    if key == 'running_light':
        shapes = [(1, 1), (1, 100), (100, 1), (100, 3), (100, 100), (99, 100)]
        shapes += [(rng.randint(1, 30), rng.randint(1, 30)) for _ in range(20)]
        return [f'{n} {m}\n' for n, m in shapes]
    if key in {'digit_changes', 'digit_press'}:
        values = [0, 1, 9, 10, 11, 101, 1000, 1000000000, 999999999, 123456789,
                  111111111, 101010101, 77, 679, 68889]
        values += [rng.randrange(10**9+1) for _ in range(35)]
        return [f'{n}\n' for n in values]
    if key == 'segments':
        rows = [(0, 0, 0, 0), (0, 2, 2, 4), (2, 0, 4, 2), (5, 5, 0, 9),
                (-10**9, 10**9, 10**9, -10**9), (0, 10, 2, 8), (0, 1, 2, 3)]
        rows += [tuple(rng.randint(-10, 10) for _ in range(4)) for _ in range(40)]
        return [' '.join(map(str, row))+'\n' for row in rows]
    alphabet = string.ascii_letters + string.digits + '  !?._-'
    texts = ['', ' ', 'a', '  ab  cd  ', 'x'*200, '0123!?', 'a'*199+'b']
    texts += [''.join(rng.choice(alphabet) for _ in range(rng.randint(0, 200))) for _ in range(25)]
    if key == 'label':
        return [f'{w}\n{s}\n' for s in texts for w in (1, 7, 200)]
    if key == 'receipt':
        rows = [(0, [(1, 0)]), (100, [(100000, 10**6)]), (0, [(1, 1)]), (1, [(1, 101)]),
                (0, [(100000, 10**6)]*1000), (33, [(3, 1), (2, 2)])]
        rows += [(rng.randint(0, 100), [(rng.randint(1, 100000), rng.randint(0, 10**6)) for _ in range(rng.randint(1, 30))]) for _ in range(25)]
        return [f'{len(items)} {d}\n'+'\n'.join(f'{q} {p}' for q, p in items)+'\n' for d, items in rows]
    if key in {'streak', 'shelves', 'nearest_mean'}:
        arrays = [[0], [1], [1, 1], [1, 2, 3], [3, 2, 1], [1, 2, 0, 1], [1, 0, 0, 0], [2, 0, 2, 0]]
        low = -10**9 if key == 'nearest_mean' else 0
        arrays += [[rng.randint(low, 10**9) for _ in range(rng.randint(1, 60))] for _ in range(30)]
        if key == 'streak':
            arrays += [list(range(100000)), [9]*100000, [5, 1, 2, 3, 0, 1, 2, 3]]
        elif key == 'shelves':
            arrays += [[1]+[0]*99999, [10**9, 10**9, 10**9], [0]*100000]
        else:
            arrays += [[-2, -2, -1], [-10**9, 10**9], [1]*100000,
                       [10**9]*3999+[-10**9], [1, 4, 6, 9]]
        return [array_input(a) for a in arrays]
    if key == 'transposed_tune':
        pairs = [([0], [10**6]), ([1, 2], [1, 2]), ([4, 7, 4], [1, 4, 1]),
                 ([1, 2, 3], [1, 2, 4]), ([0]*100000, [1]*100000)]
        for _ in range(30):
            a = [rng.randint(100, 999900) for _ in range(rng.randint(1, 60))]
            shift = rng.randint(-100, 100)
            b = [x+shift for x in a]
            pairs.append((a, b))
            if len(b) > 1:
                other = b.copy(); other[-1] += 1
                pairs.append((a, other))
        return [array_input(a)+' '.join(map(str, b))+'\n' for a, b in pairs]
    if key == 'route':
        rows = ['', '.', 'N', 'NS', 'NSNS', 'NESW', '....', 'E'*200, 'N'*100+'S'*100]
        rows += [''.join(rng.choice('NSEW.') for _ in range(rng.randint(0, 200))) for _ in range(40)]
        return [s+'\n' for s in rows]
    if key == 'zipper':
        pairs = [('', ''), ('abc', ''), ('', 'abc'), ('a', 'xyz'), (' a ', ' b '), ('a'*200, 'b'*200)]
        pairs += list(zip(texts, texts[::-1]))
        return [a+'\n'+b+'\n' for a, b in pairs]
    if key == 'echo':
        return [s+'\n' for s in texts+['a'*100+'b'*100, 'ab'*100, '   a   ', 'aaAAaa', '..!!..']]
    if key in {'best_row', 'blur'}:
        matrices = [[[0]], [[-1000]], [[1, 0, 0]], [[1], [0], [0]],
                    [[-5, -5], [-1, -2]], [[1, 2], [3, 0], [1, 2]], [[-2, -1]],
                    [[0, 3], [6, 9]], [[1000]*100 for _ in range(100)]]
        bound = 1000 if key == 'best_row' else 10**6
        if key == 'blur': matrices += [[[(-1 if (r+c) % 2 else 1)*bound for c in range(100)] for r in range(100)]]
        for _ in range(30):
            n, m = rng.randint(1, 12), rng.randint(1, 12)
            matrices.append([[rng.randint(-bound, bound) for _ in range(m)] for _ in range(n)])
        return [matrix_input(a) for a in matrices]
    if key == 'studio':
        rows = [(0, [0]), (0, [5, 5, 5]), (2*10**9, [-10**9, 10**9]),
                (2*10**9-1, [-10**9, 10**9]), (1, [0, 1, 2]), (0, [7]*1000)]
        rows += [(rng.randint(0, 20), [rng.randint(-30, 30) for _ in range(rng.randint(1, 50))]) for _ in range(30)]
        return [f'{len(a)} {d}\n'+' '.join(map(str, a))+'\n' for d, a in rows]
    if key == 'screen':
        rows = [[1], [2, 3, 4, 6, 8, 9, 25, 49], [10**12, 999999999989, 9999999967],
                [10**12]*20, [999999**2, 999983*999979]]
        rows += [[rng.randint(1, 10**8) for _ in range(rng.randint(1, 20))] for _ in range(20)]
        return [array_input(row) for row in rows]
    if key == 'whole_words':
        rows = [('', 'a', 'x'), ('a', 'a', 'b'), ('a a a', 'a', 'aa'), (' a  aa a ', 'a', 'Z'),
                ('Cat cat CAT', 'cat', 'dog'), ('abc abcde xabc', 'abc', 'q'), ('a '*100, 'a', 'z'*20)]
        for _ in range(30):
            words = [rng.choice(['a', 'aa', 'cat', 'Cat', 'scatter', 'dog']) for _ in range(rng.randint(1, 20))]
            text = ''.join(rng.choice([' ', '  ', '   '])+w for w in words)+rng.choice(['', ' ', '  '])
            rows.append((text, rng.choice(words), rng.choice(['a', 'cat', 'NEW'])))
        return ['\n'.join(row)+'\n' for row in rows]
    if key == 'transmission':
        rows = ['', '\n', ' \t\n\t ', 'a', 'a\n', 'a\n\nb', '\na\n\nb\n',
                'a b\nc\n\nx y z\n', 'a\n\nb c', 'one\n\n  \nlast\tword',
                ('a '*100+'\n')*1000, ('word\n\n')*5000]
        for _ in range(30):
            lines = [''.join(rng.choice('abc XYZ  \t') for _ in range(rng.randint(0, 80))) for _ in range(rng.randint(1, 30))]
            rows.append('\n'.join(lines)+rng.choice(['', '\n']))
        return rows
    if key == 'column_note':
        return [encode_columns(text, width)+'\n'+str(width)+'\n' for text in texts for width in (1, 2, 3, 7, 20)]
    raise ValueError(key)
