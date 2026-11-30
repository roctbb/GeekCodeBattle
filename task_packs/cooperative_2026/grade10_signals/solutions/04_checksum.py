def check_digit(body):
    total = sum(int(ch) * (1 if i % 2 == 0 else 3) for i, ch in enumerate(body))
    return str((-total) % 10)

body = input().strip()
print(body + check_digit(body))
