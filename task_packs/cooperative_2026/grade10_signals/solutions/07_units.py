def restore_units(calibration, lengths):
    ordered = sorted(calibration)
    width = (ordered[2]+ordered[3])//2
    units = [(2*value+width)//(2*width) for value in lengths]
    return width, units

n = int(input())
calibration = list(map(int, input().split()))
lengths = list(map(int, input().split()))
width, units = restore_units(calibration, lengths)
print(width)
print(*units)
