def reference_frame(frames, length):
    ones = [0]*length
    for frame in frames:
        for i, ch in enumerate(frame):
            ones[i] += ch == '1'
    best_score = len(frames)*length+1
    best_index = 0
    for index, frame in enumerate(frames):
        score = sum(ones[i] if ch == '0' else len(frames)-ones[i] for i, ch in enumerate(frame))
        if score < best_score:
            best_score, best_index = score, index+1
    return best_index, best_score

n, length = map(int, input().split())
frames = [input().strip() for _ in range(n)]
print(*reference_frame(frames, length))
