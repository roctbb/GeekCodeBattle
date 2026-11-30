def restore_units(calibration, lengths):
    # TODO: Верните ширину единицы и список восстановленных длительностей.
    raise NotImplementedError("Заполните функцию")

n = int(input())
calibration = list(map(int, input().split()))
lengths = list(map(int, input().split()))
width, units = restore_units(calibration, lengths)
print(width)
print(*units)
