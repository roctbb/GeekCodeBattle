def reference_frame(frames, length):
    # TODO: Оцените все полученные кадры без попарного сравнения; верните номер и сумму расстояний.
    raise NotImplementedError("Заполните функцию")

n, length = map(int, input().split())
frames = [input().strip() for _ in range(n)]
print(*reference_frame(frames, length))
