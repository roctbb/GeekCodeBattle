def remove_spikes(bits):
    result = list(bits)
    for i in range(2, len(bits)-2):
        if bits[i-2] == bits[i-1] == bits[i+1] == bits[i+2] != bits[i]:
            result[i] = bits[i-1]
    return ''.join(result)

n = int(input())
bits = input().strip()
print(remove_spikes(bits))
