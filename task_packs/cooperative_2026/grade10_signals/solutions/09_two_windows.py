def two_repairs(bits, k):
    prefix = [0]
    for ch in bits:
        prefix.append(prefix[-1]+(ch == '1'))
    windows = [prefix[i+k]-prefix[i] for i in range(len(bits)-k+1)]
    left = 0
    best = -1
    answer = (0, 0)
    for right in range(k, len(windows)):
        candidate = right-k
        if windows[candidate] > windows[left]:
            left = candidate
        total = windows[left]+windows[right]
        pair = (left+1, right+1)
        if total > best or (total == best and pair < answer):
            best, answer = total, pair
    return answer[0], answer[1], best

n, k = map(int, input().split())
bits = input().strip()
print(*two_repairs(bits, k))
