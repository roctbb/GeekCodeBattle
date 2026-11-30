def recognize(received, commands, max_errors):
    # TODO: Учтите порог и количество кандидатов с наименьшим расстоянием.
    raise NotImplementedError("Заполните функцию")

m, length, e = map(int, input().split())
commands = [tuple(input().split()) for _ in range(m)]
received = input().strip()
print(recognize(received, commands, e))
