def hamming(first, second):
    return sum(a != b for a, b in zip(first, second))

n = int(input())
first = input().strip()
second = input().strip()
print(hamming(first, second))
