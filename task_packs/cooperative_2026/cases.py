"""Exactly eight cases per task: six public and two hidden. Independent Python oracles."""
import bisect
import csv
import itertools
import re
import statistics
from collections import Counter

from grade10 import RESCUE_CODES, rescue_input


def line(values):
    return ' '.join(map(str, values)) + '\n'


def sequence(values, extra=''):
    return f'{len(values)}{extra}\n' + line(values)


def bit_input(bits, k=None):
    return f'{len(bits)}' + (f' {k}' if k is not None else '') + '\n' + bits + '\n'


def units_input(calibration, values):
    return f'{len(values)}\n' + line(calibration) + line(values)


def commands_input(codes, received, radius):
    return f'{len(codes)} {len(received)} {radius}\n' + ''.join(f'C{i} {c}\n' for i, c in enumerate(codes)) + received + '\n'


def frames_input(frames):
    return f'{len(frames)} {len(frames[0])}\n' + '\n'.join(frames) + '\n'


def signal_input(runs, left=0, right=0):
    return '0'*left + ''.join(('1' if i % 2 == 0 else '0')*v for i, v in enumerate(runs)) + '0'*right + '\n'


def energy_input(values, queries):
    return f'{len(values)}\n' + line(values) + f'{len(queries)}\n' + ''.join(f'{l} {r}\n' for l, r in queries)


def checksum(body):
    total = sum(map(int, body[::2])) + 3*sum(map(int, body[1::2]))
    return str((-total) % 10)


def oracle10(key, data):
    tokens = data.split()
    if key in {'01_window', '09_two_windows'}:
        n, k = map(int, tokens[:2]); bits = tokens[2]
        assert 1 <= k <= n <= 200000 and len(bits) == n and set(bits) <= {'0', '1'}
        prefix = list(itertools.accumulate(map(int, bits), initial=0))
        windows = [prefix[i+k]-prefix[i] for i in range(n-k+1)]
        if key == '01_window':
            value = max(windows)
            return f'{windows.index(value)+1} {value}\n'
        assert 2*k <= n
        if n <= 100:
            pairs = [(windows[i]+windows[j], i+1, j+1) for i in range(len(windows)) for j in range(i+k, len(windows))]
            score, first, second = min(pairs, key=lambda p: (-p[0], p[1], p[2]))
        else:
            # Suffix maxima select the right window; reference selects the left window.
            best_right = [len(windows)-1]*len(windows)
            for i in range(len(windows)-2, -1, -1):
                j = best_right[i+1]
                best_right[i] = i if windows[i] >= windows[j] else j
            score, first, second = min(((windows[i]+windows[best_right[i+k]], i+1, best_right[i+k]+1)
                                       for i in range(len(windows)-k)), key=lambda p: (-p[0], p[1], p[2]))
        return f'{first} {second} {score}\n'
    if key == '02_hamming':
        n = int(tokens[0]); first, second = tokens[1:]
        assert 1 <= n <= 200000 and len(first) == len(second) == n and set(first+second) <= {'0', '1'}
        return f'{(int(first, 2)^int(second, 2)).bit_count()}\n'
    if key == '03_median':
        values = list(map(int, tokens))
        assert len(values) == 6 and all(1 <= v <= 1000000 for v in values)
        return f'{statistics.median(values):.1f}\n'
    if key == '04_checksum':
        body = tokens[0]
        assert len(tokens) == 1 and body.isascii() and body.isdigit() and 1 <= len(body) <= 100000
        return body+checksum(body)+'\n'
    if key == '05_spikes':
        n = int(tokens[0]); bits = tokens[1]
        assert len(bits) == n and 1 <= n <= 200000 and set(bits) <= {'0', '1'}
        result = list(bits)
        for match in re.finditer(r'(?=(00100|11011))', bits):
            i = match.start()+2
            result[i] = '0' if bits[i] == '1' else '1'
        return ''.join(result)+'\n'
    if key == '06_commands':
        m, length, radius = map(int, tokens[:3])
        assert len(tokens) == 4+2*m and 1 <= m <= 500 and 1 <= length <= 2000 and 0 <= radius <= length and m*length <= 200000
        codes = tokens[4:-1:2]; names = tokens[3:-1:2]; received = tokens[-1]
        assert len(set(names)) == len(set(codes)) == m
        assert all(len(s) == length and set(s) <= {'0', '1'} for s in codes+[received])
        distances = [(int(code, 2)^int(received, 2)).bit_count() for code in codes]
        best = min(distances)
        return (names[distances.index(best)] if best <= radius and distances.count(best) == 1 else 'UNKNOWN')+'\n'
    if key == '07_units':
        n = int(tokens[0]); calibration = list(map(int, tokens[1:7])); lengths = list(map(int, tokens[7:]))
        assert 1 <= n <= 100000 and len(lengths) == n and len(calibration) == 6 and min(calibration) > 0
        width, count = Counter(calibration).most_common(1)[0]
        assert count >= 4 and 5 <= width <= 100
        units = [min(range(1, 10), key=lambda q: abs(v-q*width)) for v in lengths]
        assert all(abs(v-q*width) <= 2 for v, q in zip(lengths, units))
        return f'{width}\n'+line(units)
    if key == '08_erasure':
        number = tokens[0]
        assert len(tokens) == 1 and 2 <= len(number) <= 100001 and number.count('?') == 1 and set(number) <= set('0123456789?')
        i = number.index('?')
        body = number[:-1].replace('?', '0')
        total = (-int(checksum(body)) + (int(number[-1]) if number[-1] != '?' else 0)) % 10
        weight = 1 if i == len(number)-1 or i % 2 == 0 else 3
        digit = (-total * pow(weight, -1, 10)) % 10
        return number[:i]+str(digit)+number[i+1:]+'\n'
    if key == '10_reference_frame':
        n, length = map(int, tokens[:2]); frames = tokens[2:]
        assert len(frames) == n and 1 <= n <= 100000 and 1 <= length <= 2000 and n*length <= 200000
        assert all(len(s) == length and set(s) <= {'0', '1'} for s in frames)
        encoded = [int(s, 2) for s in frames]
        counts = Counter(encoded)
        scores = {value: sum((value^other).bit_count()*count for other, count in counts.items()) for value in counts}
        index = min(range(n), key=lambda i: (scores[encoded[i]], i))
        return f'{index+1} {scores[encoded[index]]}\n'
    if key == '11_calibration':
        bits = tokens[0]
        assert len(tokens) == 1 and len(bits) <= 200000 and set(bits) <= {'0', '1'}
        groups = [(ch, len(list(group))) for ch, group in itertools.groupby(bits.strip('0'))]
        assert len(groups) >= 7 and groups[0][0] == groups[-1][0] == '1'
        guards = [v for _, v in groups[:3]+groups[-3:]]
        width, count = Counter(guards).most_common(1)[0]
        assert count >= 4 and 5 <= width <= 100
        result = []
        for ch, value in groups:
            q = min(range(1, 10), key=lambda q: abs(value-q*width))
            assert abs(value-q*width) <= 2
            result.append(ch*q)
        assert all(abs(v-width) <= 2 for v in guards)
        return f'{width}\n'+''.join(result)+'\n'
    if key == '12_rescue':
        n, length = map(int, tokens[:2]); codes = tokens[2:12]; blocks = tokens[12:]
        assert 2 <= n <= 2000 and 4 <= length <= 64 and len(blocks) == n and len(set(codes)) == 10
        assert all(len(s) == length and set(s) <= {'0', '1'} for s in codes+blocks)
        candidates = [[str(d) for d, c in enumerate(codes) if (int(b, 2)^int(c, 2)).bit_count() <= 1] for b in blocks]
        assert max(map(len, candidates)) <= 3 and sum(len(c) > 1 for c in candidates) <= 2
        answers = set()
        for combination in itertools.product(*candidates):
            number = ''.join(combination)
            if checksum(number[:-1]) == number[-1]:
                answers.add(number)
        if not answers:
            return 'INVALID\n'
        return (min(answers) if len(answers) == 1 else 'AMBIGUOUS')+'\n'
    raise KeyError(key)


def oracle8(key, data):
    if key == '09_quotes':
        text = data.removesuffix('\n')
        assert len(text) <= 200000 and all(32 <= ord(ch) <= 126 for ch in text)
        fields = next(csv.reader([text], delimiter=';', doublequote=True, strict=True)) if text else ['']
        return str(len(fields))+'\n'+''.join(f'{len(field)}:{field}\n' for field in fields)
    values = list(map(int, data.split()))
    if key in {'01_kits', '07_all_types'}:
        n, k = values[:2]; a = values[2:]
        assert 1 <= n <= 100000 and 1 <= k <= 100000 and len(a) == n and all(1 <= v <= k for v in a)
        counts = Counter(a)
        if key == '01_kits':
            return f'{min(counts[t] for t in range(1, k+1))}\n'
        if len(counts) != k:
            return '0\n'
        if n <= 100:
            options = []
            for left in range(n):
                seen = set()
                for right in range(left, n):
                    seen.add(a[right])
                    if len(seen) == k:
                        options.append((right-left+1, left+1, right+1)); break
            _, left, right = min(options)
        else:
            # Independent binary search on length, with a fixed-width window.
            def start_for(width):
                counts = Counter(a[:width])
                if len(counts) == k: return 1
                for right in range(width, n):
                    old = a[right-width]
                    counts[old] -= 1
                    if counts[old] == 0: del counts[old]
                    counts[a[right]] += 1
                    if len(counts) == k: return right-width+2
                return 0
            lo, hi = k, n
            while lo < hi:
                mid = (lo+hi)//2
                if start_for(mid): hi = mid
                else: lo = mid+1
            left = start_for(lo); right = left+lo-1
        return f'{left} {right}\n'
    if key == '02_alarms':
        n, threshold = values[:2]; a = values[2:]
        assert 1 <= n <= 100000 and len(a) == n and all(abs(v) <= 10**9 for v in a+[threshold])
        return f'{len(re.findall("1+", "".join("1" if v > threshold else "0" for v in a)))}\n'
    if key == '03_antenna':
        n, k = values
        assert 1 <= n <= 100000 and 1 <= k <= 100000
        todo = [n]; answer = 0
        while todo:
            size = todo.pop()
            if size <= k: answer += 1
            else: todo.extend((size//2, (size+1)//2))
        return f'{answer}\n'
    if key == '04_energy':
        n = values[0]; a = values[1:n+1]; q = values[n+1]; query_data = values[n+2:]
        queries = list(zip(query_data[::2], query_data[1::2]))
        assert 1 <= n <= 100000 and 1 <= q <= 100000 and len(query_data) == q*2 and all(abs(v) <= 10**9 for v in a)
        assert all(1 <= l <= r <= n for l, r in queries)
        if n <= 100:
            return ''.join(f'{sum(a[l-1:r])} {sum(v < 0 for v in a[l-1:r])}\n' for l, r in queries)
        sums = list(itertools.accumulate(a, initial=0))
        counts = list(itertools.accumulate((v < 0 for v in a), initial=0))
        return ''.join(f'{sums[r]-sums[l-1]} {counts[r]-counts[l-1]}\n' for l, r in queries)
    if key == '05_radio':
        n, distance = values[:2]; a = values[2:]
        assert 1 <= n <= 100000 and len(a) == n and a == sorted(a) and all(0 <= v <= 10**18 for v in a+[distance])
        return f'{max(bisect.bisect_right(a, value+distance)-i for i, value in enumerate(a))}\n'
    if key == '06_bridge':
        n, b = values[:2]; broken = set(values[2:])
        assert 1 <= n <= 80 and b == len(values[2:]) == len(broken) and all(1 <= p <= n for p in broken)
        dp = [0]*(n+1); dp[0] = 1
        for p in range(1, n+1):
            if p not in broken: dp[p] = dp[p-1]+(dp[p-2] if p >= 2 else 0)
        return f'{dp[n]}\n'
    if key == '08_shipments':
        n, limit = values[:2]; a = values[2:]
        assert 1 <= n <= 100000 and len(a) == n and 0 <= limit <= 10**14 and all(0 <= v <= 10**9 for v in a)
        if n <= 100:
            answer = sum(sum(a[i:j]) <= limit for i in range(n) for j in range(i+1, n+1))
        else:
            prefix = list(itertools.accumulate(a, initial=0))
            answer = sum(bisect.bisect_right(prefix, prefix[i]+limit, lo=i+1)-i-1 for i in range(n))
        return f'{answer}\n'
    raise KeyError(key)


def inputs10(key):
    """Four supplemental public inputs (three when a task has three examples), then two hidden."""
    noise = '10'+'0'*12
    if key == '01_window':
        return [bit_input('1', 1), bit_input('00010', 1), bit_input('111111', 2), bit_input('100001', 3)], [bit_input('00111', 3), bit_input('01'*100000, 100000)]
    if key == '02_hamming':
        return ['1\n0\n0\n', '1\n0\n1\n', '6\n001010\n001010\n', '8\n10101010\n01010101\n'], ['9\n000000000\n000000001\n', '200000\n'+'01'*100000+'\n'+'10'*100000+'\n']
    if key == '03_median':
        return ['7 7 7 7 7 7\n', '9 1 7 3 5 5\n', '1 1 1 1000000 1000000 1000000\n'], ['1000000 999999 999998 999997 999996 999995\n', '1 1 2 2 2 2\n']
    if key == '04_checksum':
        return ['1\n', '123\n', '01234\n', '1234567890\n'], ['99999\n', '9'*100000+'\n']
    if key == '05_spikes':
        return [bit_input('1'), bit_input('0101'), bit_input('00100'), bit_input('11011100100110011')], [bit_input('00100100'), bit_input('11011'*40000)]
    if key == '06_commands':
        return [commands_input(['0'], '1', 0), commands_input(['000', '111'], '111', 0),
                commands_input(['0000', '0011', '1111'], '0000', 2), commands_input(['000', '111'], '001', 0)], [
                    commands_input(['0000', '1111', '0011'], '0001', 1),
                    commands_input([f'{i:09b}'+'0'*391 for i in range(500)], '1'*400, 400)]
    if key == '07_units':
        return [units_input([5]*6, [5]), units_input([7, 7, 1, 7, 50, 7], [5, 9, 12, 16, 61, 65]),
                units_input([6]*6, [4, 8, 10, 14, 52, 56]), units_input([100, 1, 100, 100, 999, 100], [98, 102, 898, 902])], [
                    units_input([7, 5, 3, 5, 5, 5], [8, 12, 43, 47]), units_input([5]*6, [43, 47]*50000)]
    if key == '08_erasure':
        return ['?9\n', '1?\n', '0?00\n', '12?4\n'], ['123?0\n', '?'+'0'*100000+'\n']
    if key == '09_two_windows':
        return [bit_input('11', 1), bit_input('00111100', 2), bit_input('111111', 3), bit_input('10000001', 1)], [
                    bit_input('01101011', 2), bit_input('01'*100000, 50000)]
    if key == '10_reference_frame':
        return [frames_input(['1']), frames_input(['00', '11']), frames_input(['000', '011', '101']), frames_input(['000', '000', '111', '111'])], [
                    frames_input(['000', '111', '111', '111']), frames_input([f'{i%32:010b}' for i in range(20000)])]
    if key == '11_calibration':
        return [signal_input([3, 7, 5, 13, 5, 5, 5], 5, 4), signal_input([6]*7),
                signal_input([5, 5, 5, 43, 47, 43, 5, 5, 5], 0, 3), signal_input([100]*7, 2, 0)], [
                    signal_input([7, 5, 5, 17, 5, 5, 3], 8, 9), signal_input([5]*39999, 2, 3)]
    if key == '12_rescue':
        close = list(RESCUE_CODES); close[5] = '1'+'0'*13
        return [rescue_input([RESCUE_CODES[1], RESCUE_CODES[9]]), rescue_input([noise, RESCUE_CODES[0]]),
                rescue_input([RESCUE_CODES[1]]*2), rescue_input(['1'*14, RESCUE_CODES[0]])], [
                    rescue_input([close[0], close[0]], close), rescue_input([RESCUE_CODES[0]]*2000)]
    raise KeyError(key)


def inputs8(key):
    if key == '01_kits':
        return [sequence([1], ' 1'), sequence([1, 1, 1], ' 1'), sequence([2], ' 2'), sequence([1, 2, 3, 4], ' 4')], [
                    sequence([3, 2, 1, 3, 2, 1, 3], ' 3'), sequence([1]*100000, ' 100000')]
    if key == '02_alarms':
        return [sequence([1], ' 0'), sequence([1, 2, 3], ' 0'), sequence([-2, -1, -2, 0], ' -2'), sequence([2, 0, 2, 0, 2], ' 1')], [
                    sequence([5, 6, 5, 6, 5], ' 5'), sequence([1, 0]*50000, ' 0')]
    if key == '03_antenna':
        return ['1 1\n', '1 100000\n', '7 3\n', '12 5\n'], ['9 2\n', '100000 1\n']
    if key == '04_energy':
        return [energy_input([0], [(1, 1)]), energy_input([10**9]*5, [(1, 5), (2, 4)]),
                energy_input([-1, 0, -2], [(1, 1), (2, 2), (3, 3), (1, 3)]), energy_input([3, -3, 4, -4], [(1, 4), (2, 3)])], [
                    energy_input([0, -1, 0, 1, -1], [(1, 5), (2, 2), (3, 5)]),
                    energy_input([-10**9]*100000, [(1, 100000), (50000, 100000), (1, 1), (100000, 100000)]*500)]
    if key == '05_radio':
        return [sequence([0], ' 0'), sequence([1, 3, 5, 7], ' 2'), sequence([0, 10**18], ' 10'), sequence([0, 10**18], ' 1000000000000000000')], [
                    sequence([1, 1, 2, 2, 3, 3], ' 1'), sequence(range(100000), ' 50000')]
    if key == '06_bridge':
        return ['1 0\n', '1 1\n1\n', '5 2\n1 2\n', '6 2\n2 5\n'], ['8 1\n8\n', '80 0\n']
    if key == '07_all_types':
        return [sequence([1], ' 1'), sequence([1, 1, 1], ' 1'), sequence([3, 1, 2], ' 3'), sequence([1, 1, 2, 2, 3, 1], ' 3')], [
                    sequence([1, 2, 1, 2, 3, 2], ' 3'), sequence([1]*99999+[2], ' 2')]
    if key == '08_shipments':
        return [sequence([5], ' 0'), sequence([5], ' 5'), sequence([0, 2, 0, 2, 0], ' 2'), sequence([1, 2, 3], ' 100')], [
                    sequence([0, 5, 0, 0, 5, 0], ' 0'), sequence([0]*100000, ' 0')]
    if key == '09_quotes':
        return ['\n', ';;\n', '"";""""\n', ' left ;" x;y ";right \n'], [
                    '"a;""b""";;";"\n', '"'+'""'*99999+'"\n']
    raise KeyError(key)


def cases_for(spec, grade):
    oracle = oracle10 if grade == 10 else oracle8
    extra, hidden = (inputs10 if grade == 10 else inputs8)(spec['key'])
    inputs = [data for data, _ in spec['examples']]+extra
    assert len(inputs) == 6 and len(hidden) == 2, (grade, spec['key'])
    assert len(set(inputs+hidden)) == 8, ('duplicate input', grade, spec['key'])
    for data, expected in spec['examples']:
        assert oracle(spec['key'], data) == expected, ('example mismatch', grade, spec['key'], expected, oracle(spec['key'], data))
    return [dict(input=data, expected=oracle(spec['key'], data), **({'hidden': True} if i >= 6 else {}))
            for i, data in enumerate(inputs+hidden)]
