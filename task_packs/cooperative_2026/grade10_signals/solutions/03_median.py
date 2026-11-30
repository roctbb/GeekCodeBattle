def median_six(values):
    ordered = sorted(values)
    return (ordered[2] + ordered[3]) / 2

values = list(map(int, input().split()))
print(f"{median_six(values):.1f}")
