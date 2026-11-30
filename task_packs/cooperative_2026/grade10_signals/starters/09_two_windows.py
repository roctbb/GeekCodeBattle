def two_repairs(bits, k):
    # TODO: Верните начала двух окон и число исправленных помех; не перебирайте все пары окон.
    raise NotImplementedError("Заполните функцию")

n, k = map(int, input().split())
bits = input().strip()
print(*two_repairs(bits, k))
