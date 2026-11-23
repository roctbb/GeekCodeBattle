"""Reference solutions for the expanded 2020–2025 collection (teacher only)."""
from collections import Counter
from math import isqrt


def pastries(data):
    a,b = map(int,data.split())
    if (a+b)%3 or min(a,b)*2 < max(a,b):
        return '-1'
    return f'{(2*a-b)//3} {(2*b-a)//3}'


def rooks(data):
    n,*a = map(int,data.split())
    result = [0]*n
    for i,col in enumerate(a):
        result[col-1] = n-i
    return '\n'.join(map(str,result))


def number_table(data):
    value = int(data)
    side = isqrt(value-1)+1
    offset = value-(side-1)**2
    row,col = (offset,side) if offset <= side else (side,2*side-offset)
    if side%2:
        row,col = col,row
    return f'{row} {col}'


def agar(data):
    n,*a = map(int,data.split())
    if n == 1:
        return '1'
    total,boundary = 0,-1
    for i in range(n-1):
        total += a[i]
        if total <= a[i+1]:
            boundary = i
    return '\n'.join(str(int(i>boundary and value>a[0])) for i,value in enumerate(a))


def traitor(data):
    pattern,block,repetitions = data.split()
    total = len(block)*int(repetitions)
    result = 0
    for start in range(len(block)):
        if all(pattern[j] == block[(start+j)%len(block)] for j in range(len(pattern))):
            last = total-len(pattern)
            if start <= last:
                result += (last-start)//len(block)+1
    return str(result)


def interesting(data):
    n = int(data)
    best,a = 1,1
    while a <= n:
        b = a
        while b <= n:
            c = b
            while c*5 <= n:
                c *= 5
            best = max(best,c)
            b *= 3
        a *= 2
    return str(best)


def mario(data):
    x,y,n = map(int,data.split())
    q,r = divmod(n,x+y)
    return str(2*q + (0 if r==0 else 1 if r<=y else 2))


def portals(data):
    start,end,n,*positions = map(int,data.split())
    return str(min(abs(start-end),min(abs(start-x) for x in positions)+1+min(abs(end-x) for x in positions)))


def jungle(data):
    n,d,*a = map(int,data.split())
    reach = 0
    for i,value in enumerate(a):
        if i > reach:
            break
        reach = max(reach,min(n-1,i+value//d))
    return str(reach+1)


def reform(data):
    x,y = map(int,data.split())
    if x == 1:
        return '1'
    if x == y:
        return '-1'
    return str(((x-2)//(y-x)+1)*x)


def erase_game(data):
    n,x = map(int,data.split())
    moves = []
    while n > 1:
        if x%2:
            moves.append('2')
            n,x = (n+1)//2,(x+1)//2
        else:
            moves.append('1')
            n,x = n//2,x//2
    return '\n'.join(moves)


def rover(data):
    n,k,*a = map(int,data.split())
    return str(max(range(n-k),key=lambda i:a[i]-a[i+k])+1)


def ancient(data):
    n,word = data.split()
    counts = [0]*26
    result = 0
    for char in word:
        index = ord(char)-97
        result += sum(counts[:index])
        counts[index] += 1
    return str(result)


def loaders(data):
    a,b,n,*weights = map(int,data.split())
    small = sum(x<=a for x in weights)
    medium = sum(a<x<=b for x in weights)
    heavy = n-small-medium
    return str(heavy+medium+(max(0,small-medium)+1)//2)


def doors(data):
    n,*a = map(int,data.split())
    total1 = a.count(1)
    left1 = 0
    best = n
    for i in range(n+1):
        wrong = (i-left1)+(total1-left1)
        best = min(best,wrong,n-wrong)
        if i < n:
            left1 += a[i]==1
    return str(best)


def subtraction(data):
    n = int(data)
    result = 0
    while n:
        digits = len(str(n))
        steps = (n-10**(digits-1))//digits+1
        n -= steps*digits
        result += steps
    return str(result)


def gifts(data):
    n,a,b = map(int,data.split())
    result = (a+3*b)//n
    if n%3:
        result = min(result,a//(n%3))
    return str(result)


def running(data):
    a,b = map(int,data.split())
    return str(1 if a<b else 2*(a-b)+2)


def forest(data):
    a,b,c,d,k = map(int,data.split())
    dx,dy = b-d,a-c
    endpoints = [(0,a),(b,a),(b,a-c),(b-d,a-c)]
    candidates = []
    for x,y in endpoints:
        for base,drift in [(x,dx),(y,dy)]:
            if abs(base)>=k:
                candidates.append(0)
            elif drift:
                distance = k-base if drift>0 else k+base
                candidates.append((distance+abs(drift)-1)//abs(drift))
    cycles = min(candidates)
    x,y = cycles*dx,cycles*dy
    steps = cycles*(a+b+c+d)
    for vx,vy,length in [(0,1,a),(1,0,b),(0,-1,c),(-1,0,d)]:
        distance = k-y if vy==1 else k+y if vy==-1 else k-x if vx==1 else k+x
        if distance <= length:
            return str(steps+distance)
        x += vx*length
        y += vy*length
        steps += length
    raise AssertionError('No exit in selected cycle')


def poster(data):
    digits,k = data.split()
    k = int(k)
    stack = []
    for digit in digits:
        while k and stack and stack[-1]<digit:
            stack.pop()
            k -= 1
        stack.append(digit)
    if k:
        del stack[-k:]
    return ''.join(stack)


def cinema(data):
    a,b,t = map(int,data.split())
    return str(min((-t)%a,(-t)%b))


def dinosaurs(data):
    t,r,l,*points = map(int,data.split())
    need = r*l-t
    if need <= 0:
        return '0'
    cycles = (need-1)//sum(points)
    need -= cycles*sum(points)
    for i,p in enumerate(points,1):
        need -= p
        if need <= 0:
            return str(3*cycles+i)


def circle_grasshopper(data):
    n,k = map(int,data.split())
    for jumps in range(1,n+1):
        if ((jumps*k+n-1)//n)*n <= jumps*(k+1):
            return str(jumps)


def reduce_array(data):
    n,k,*a = map(int,data.split())
    answer = 0
    for value in a:
        best,spent = value-1,0
        while value > 1:
            value //= 2
            spent += k
            best = min(best,spent+value-1)
        answer += best
    return str(answer)


def sticks(data):
    a,b,c = sorted(map(int,data.split()))
    return str(a+b-c)


def cube(data):
    n,f = map(int,data.split())
    return str([(n-2)**3,6*(n-2)**2,12*(n-2),8][f])


def watermelons(data):
    n,m,d,*pairs = map(int,data.split())
    return f'{min(pairs[::2])*min(pairs[1::2])} {d}'


def music(data):
    n,m = map(int,data.split())
    q = (m-1)//(n-1)
    return str(q*m-(n-1)*q*(q+1)//2)


def football(data):
    n,*a = map(int,data.split())
    result = ['']*n
    for start in range(n):
        if result[start]:
            continue
        path = []
        current = start
        while 0<=current<n and not result[current]:
            result[current] = '?'
            path.append(current)
            current += a[current]
        outcome = 'L' if current<0 else 'R' if current>=n else result[current]
        if outcome == '?':
            outcome = 'U'
        for vertex in path:
            result[vertex] = outcome
    return ''.join(result)


def candies(data):
    n = int(data)
    return str(2*(n//3)+int(n%3!=0))


def river_battle(data):
    n,k = map(int,data.split())
    return str((n-1)//k+k)


def scarf(data):
    n,m,k,c = map(int,data.split())
    answer = (n//k)*m+(m//k)*(n%k)
    r,s = n%k,m%k
    for total in (c-1,c-1+k):
        answer += max(0,min(r-1,total)-max(0,total-s+1)+1)
    return str(answer)


def queen(data):
    n,m = map(int,data.split())
    x,y = n//2,m//2
    return str(n+m-2+min(x,y)+min(x,m-1-y)+min(n-1-x,y)+min(n-1-x,m-1-y))


def frame(data):
    ones,twos = map(int,data.split())
    half = ones//2+twos
    best = 0
    for perimeter_half in range(half,max(-1,half-4),-1):
        for a in range(max(1,perimeter_half//2-2),perimeter_half//2+3):
            b = perimeter_half-a
            if b>=1 and 2*(a%2+b%2)<=ones:
                best = max(best,a*b)
    return str(best)


def printing(data):
    n,*pages = map(int,data.split())
    mode,answer = 0,0
    for size in pages:
        if size == 1:
            if mode == 2:
                mode = 0
            elif mode == 0:
                mode = 1
                answer += 1
        elif size == 2:
            if mode != 2:
                answer += 1
                mode = 2
        else:
            if mode == 1:
                mode = 2
                answer += 1
            elif mode == 2:
                mode = 0
            else:
                answer += 1
    return str(answer)


def big_square(data):
    a,b,c,d = map(int,data.split())
    return str(max(min(a,b),min(c,d),*(min(w1,w2,h1+h2)
                   for w1,h1 in [(a,b),(b,a)] for w2,h2 in [(c,d),(d,c)])))


def gravity(data):
    n,*a = map(int,data.split())
    frequency,last = [0]*(n+1),[0]*(n+1)
    for i,value in enumerate(a,1):
        frequency[value] += 1
        last[value] = i
    count,top = 0,0
    answer = [0]*n
    for rod in range(n,0,-1):
        count += frequency[rod]
        top = max(top,last[rod])
        answer[rod-1] = top-count
    return '\n'.join(map(str,answer))


def mint(data):
    word = data.strip()
    frequencies = Counter(word)
    remaining = {chr(65+i):frequencies[chr(65+i)] for i in range(18)}
    codes = [str(i) for i in range(1,10)]+[str(10*i) for i in range(1,10)]
    # In a code stream the next symbol always begins with a nonzero digit,
    # so code '10' compares before '1', then '20' before '2', etc.
    codes.sort(key=lambda s:(s[0],-len(s)))
    benefit = sum(sorted(remaining.values(),reverse=True)[:9])
    mapping = {}
    singles = 9
    for char in dict.fromkeys(word):
        weight = remaining.pop(char)
        for code in codes:
            capacity = singles-int(len(code)==1)
            if capacity < 0:
                continue
            gain = weight if len(code)==1 else 0
            attainable = sum(sorted(remaining.values(),reverse=True)[:capacity])
            if gain+attainable == benefit:
                mapping[char] = code
                codes.remove(code)
                singles = capacity
                benefit -= gain
                break
        else:
            raise AssertionError('No optimal mapping')
    return ''.join(mapping[char] for char in word)


SOLVERS = {name:globals()[name] for name in (
    'pastries','rooks','number_table','agar','traitor','interesting',
    'mario','portals','jungle','reform','erase_game','rover','ancient',
    'loaders','doors','subtraction','gifts','running','forest','poster',
    'cinema','dinosaurs','circle_grasshopper','reduce_array','sticks',
    'cube','watermelons','music','football','candies','river_battle','scarf',
    'queen','frame','printing','big_square','gravity','mint',
)}
