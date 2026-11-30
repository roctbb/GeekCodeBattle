def make_candidates(blocks, codes):
    """Готовая функция: ВСЕ цифры на расстоянии не больше одного, не только ближайшие."""
    return [[str(digit) for digit, code in enumerate(codes)
             if sum(a != b for a, b in zip(block, code)) <= 1] for block in blocks]


def valid_message(number):
    """Готовая проверка: веса тела 1,3,1,3,...; последняя цифра с весом 1."""
    return (sum(int(ch)*(1 if i % 2 == 0 else 3) for i, ch in enumerate(number[:-1]))
            + int(number[-1])) % 10 == 0


def rescue(candidates):
    # TODO: Переберите варианты только неоднозначных позиций и проверьте сообщения целиком.
    raise NotImplementedError("Заполните функцию")

n, length = map(int, input().split())
codes = [input().strip() for _ in range(10)]
blocks = [input().strip() for _ in range(n)]
print(rescue(make_candidates(blocks, codes)))
