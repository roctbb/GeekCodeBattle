def calibrate(bits):
    # TODO: Выделите серии, оцените масштаб по шести крайним сериям и восстановите сигнал.
    raise NotImplementedError("Заполните функцию")

bits = input().strip()
width, restored = calibrate(bits)
print(width)
print(restored)
