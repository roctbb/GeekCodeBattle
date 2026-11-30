def best_window(bits, k):
    current = bits[:k].count('1')
    best = current
    start = 1
    for right in range(k, len(bits)):
        current += (bits[right] == '1') - (bits[right-k] == '1')
        if current > best:
            best = current
            start = right-k+2
    return start, best

n, k = map(int, input().split())
bits = input().strip()
print(*best_window(bits, k))
