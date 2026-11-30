def calibrate(bits):
    signal = bits.strip('0')
    runs = []
    previous = signal[0]
    count = 0
    for ch in signal:
        if ch != previous:
            runs.append(count)
            count = 0
            previous = ch
        count += 1
    runs.append(count)
    guards = sorted(runs[:3]+runs[-3:])
    width = (guards[2]+guards[3])//2
    result = ''.join(('1' if i % 2 == 0 else '0')*((2*value+width)//(2*width)) for i, value in enumerate(runs))
    return width, result

bits = input().strip()
width, restored = calibrate(bits)
print(width)
print(restored)
