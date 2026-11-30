def restore_digit(number):
    missing = number.index('?')
    last = len(number)-1
    total = 0
    for i, ch in enumerate(number):
        weight = 1 if i == last or i % 2 == 0 else 3
        if ch != '?':
            total += int(ch)*weight
    weight = 1 if missing == last or missing % 2 == 0 else 3
    digit = next(d for d in range(10) if (total+weight*d) % 10 == 0)
    return number[:missing]+str(digit)+number[missing+1:]

number = input().strip()
print(restore_digit(number))
