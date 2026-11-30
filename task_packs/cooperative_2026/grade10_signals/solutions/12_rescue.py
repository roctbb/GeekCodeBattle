def make_candidates(blocks, codes):
    """Готовая функция: ВСЕ цифры на расстоянии не больше одного, не только ближайшие."""
    return [[str(digit) for digit, code in enumerate(codes)
             if sum(a != b for a, b in zip(block, code)) <= 1] for block in blocks]


def valid_message(number):
    """Готовая проверка: веса тела 1,3,1,3,...; последняя цифра с весом 1."""
    return (sum(int(ch)*(1 if i % 2 == 0 else 3) for i, ch in enumerate(number[:-1]))
            + int(number[-1])) % 10 == 0


def rescue(candidates):
    if any(not items for items in candidates):
        return 'INVALID'
    fixed = [items[0] for items in candidates]
    ambiguous = [i for i, items in enumerate(candidates) if len(items) > 1]
    answers = set()
    def visit(step):
        if step == len(ambiguous):
            number = ''.join(fixed)
            if valid_message(number):
                answers.add(number)
            return
        position = ambiguous[step]
        for digit in candidates[position]:
            fixed[position] = digit
            visit(step+1)
    visit(0)
    if not answers:
        return 'INVALID'
    return next(iter(answers)) if len(answers) == 1 else 'AMBIGUOUS'

n, length = map(int, input().split())
codes = [input().strip() for _ in range(10)]
blocks = [input().strip() for _ in range(n)]
print(rescue(make_candidates(blocks, codes)))
