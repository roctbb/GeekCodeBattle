def recognize(received, commands, max_errors):
    best = len(received)+1
    name = 'UNKNOWN'
    count = 0
    for candidate, code in commands:
        distance = sum(a != b for a, b in zip(received, code))
        if distance < best:
            best, name, count = distance, candidate, 1
        elif distance == best:
            count += 1
    return name if count == 1 and best <= max_errors else 'UNKNOWN'

m, length, e = map(int, input().split())
commands = [tuple(input().split()) for _ in range(m)]
received = input().strip()
print(recognize(received, commands, e))
