"""Independent reference implementations for the adapted battle tasks.

Kept outside imported configs: students must never receive reference solutions.
"""
from itertools import product


def frog(data):
    d = int(data) - 1
    t = (d + 4) // 5
    return str(t if 3 * t <= d else -1)


def central(data):
    n, m = map(int, data.split())
    d = (min(n, m) - 1) // 2
    return str((n - 2 * d) * (m - 2 * d))


def swings(data):
    a, b, c, d = map(int, data.split())
    return str(max(0, min(abs(a + b - c), abs(a + c - b), abs(b + c - a)) - d))


def prestigious(data):
    n = int(data)
    if n == 1:
        return '1'
    digits = []
    for digit in range(9, 1, -1):
        while n % digit == 0:
            digits.append(str(digit))
            n //= digit
    return ''.join(sorted(digits)) if n == 1 else '-1'


def swamp(data):
    energy, n, *values = map(int, data.split())
    for i, value in enumerate(values, 1):
        if value > 0:
            if energy < i:
                return '-1'
            energy += value
    return str(energy - n - 1 if energy >= n + 1 else -1)


def chocolate(data):
    m, n, k = map(int, data.split())
    m, n = min(m, n), max(m, n)
    cap = m * n - k + 1
    return str(max(a * min(n, cap // a) for a in range(1, m + 1)))


def phone(data):
    s = list(data.strip())
    best, position = s[-1], len(s) - 1
    swap = None
    for i in range(len(s) - 2, -1, -1):
        if s[i] > best:
            swap = i, position
        elif s[i] < best:
            best, position = s[i], i
    if swap:
        i, j = swap
        s[i], s[j] = s[j], s[i]
    return ''.join(s)


def triangles(data):
    n, m = map(int, data.split())
    return str(8 * n * m + 2 * (n - 1) * m + 2 * n * (m - 1) + 4 * (n - 1) * (m - 1))


def lock(data):
    tokens = iter(data.split())
    b, n, t = (int(next(tokens)) for _ in range(3))
    constraints = []
    for _ in range(t):
        mask, total = next(tokens), int(next(tokens))
        constraints.append(([i for i, bit in enumerate(mask) if bit == '1'], total))
    return str(sum(all(sum(code[i] for i in positions) == total
                       for positions, total in constraints)
                   for code in product(range(b), repeat=n)))


def order(data):
    # Previous answer = prefix + implicit trailing zeros. Never copy its long
    # zero suffix while processing the next (at most ten digit) input number.
    tokens = data.split()
    prefix, length = tokens[1], len(tokens[1])
    for current in tokens[2:]:
        size = len(current)
        if size > length:
            prefix, length = current, size
            continue
        head = prefix[:size].ljust(size, '0')
        if current < head:
            prefix, length = current, length + 1
        elif current > head:
            prefix = current
        # Equal prefix: the previous value already begins with current, so it
        # is also the smallest admissible new value (nondecreasing, not strict).
    return prefix + '0' * (length - len(prefix))


def lamps(data):
    nums = list(map(int, data.split()))
    n, k = nums[:2]
    values = nums[2:2+n]
    q = nums[2+n]
    diff = [0] * (n + 1)
    for j in range(q):
        left, right = nums[3+n+2*j:5+n+2*j]
        diff[left - 1] += 1
        diff[right] -= 1
    coverage, needed = 0, []
    for i, value in enumerate(values):
        coverage += diff[i]
        if value == 0:
            needed.append(0)
        elif coverage:
            needed.append((value + coverage - 1) // coverage)
    needed.sort()
    return str(needed[k-1] if len(needed) >= k else -1)


def cathetus(data):
    result = []
    for x in map(int, data.split()[1:]):
        # (c-b)(c+b)=x*x. For even x divide both factors by two;
        # for odd x both factors are odd. Exclude the equal pair (area zero).
        value = x if x % 2 else x // 2
        divisor_count, p = 1, 2
        while p * p <= value:
            exponent = 0
            while value % p == 0:
                value //= p
                exponent += 1
            divisor_count *= 2 * exponent + 1
            p += 1 if p == 2 else 2
        if value > 1:
            divisor_count *= 3
        result.append(str((divisor_count - 1) // 2))
    return '\n'.join(result)


SOLVERS = {name: globals()[name] for name in (
    'frog', 'central', 'swings', 'prestigious', 'swamp', 'chocolate',
    'phone', 'triangles', 'lock', 'order', 'lamps', 'cathetus',
)}

from extra_solutions import SOLVERS as EXTRA_SOLVERS
SOLVERS.update(EXTRA_SOLVERS)
