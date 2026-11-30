def best_window(bits, k):
    # TODO: Верните пару (начало окна, число помех); при равенстве выберите самое левое окно.
    raise NotImplementedError("Заполните функцию")

n, k = map(int, input().split())
bits = input().strip()
print(*best_window(bits, k))
