"""Independent enumeration/simulation checks for the additional collection."""
import copy
import itertools
import math
import random
from collections import deque
from functools import lru_cache
from pathlib import Path
import sys

import pytest

sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'task_packs/vsosh_9_11'))
from solutions import SOLVERS
from test_vsosh_pack import importer, PACK


def solve(key,*values):
    return SOLVERS[key]('\n'.join(map(str,values)))


def test_numeric_formulas_and_sequences_against_simulation():
    for a in range(1,20):
        for b in range(1,20):
            choices = [(x,y) for x in range(20) for y in range(20) if 2*x+y==a and x+2*y==b]
            assert solve('pastries',a,b) == (' '.join(map(str,choices[0])) if choices else '-1')
            energy,day = 0,0
            while True:
                day += 1
                energy += a-(b+day-1)
                if energy < 0:break
            assert int(solve('running',a,b)) == day
    for n in range(2,20):
        for m in range(1,50):
            count = sum(a+(n-1)*d<=m for a in range(1,m+1) for d in range(1,m+1))
            assert int(solve('music',n,m)) == count
    for n in range(1,1000):
        value,count = n,0
        while value:
            value -= len(str(value));count += 1
        assert int(solve('subtraction',n)) == count
    for n in range(2,100):
        good = []
        for value in range(2,n+1):
            reduced = value
            for p in (2,3,5):
                while reduced%p == 0:reduced//=p
            if reduced == 1:good.append(value)
        assert int(solve('interesting',n)) == max(good)
    for x in range(1,15):
        for y in range(x,20):
            reachable = [True]+[False]*500
            for value in range(1,501):
                reachable[value] = any(value>=coin and reachable[value-coin] for coin in range(x,y+1))
            expected = -1 if x==y and x>1 else max([0]+[i for i in range(501) if not reachable[i]])+1
            assert int(solve('reform',x,y)) == expected


def test_game_rotation_and_table_against_explicit_boards():
    rng = random.Random(13)
    for n in range(2,50):
        for x in range(1,n+1):
            board = list(range(1,n+1))
            for move in map(int,solve('erase_game',n,x).split()):
                board = [v for i,v in enumerate(board,1) if i%2 != move%2]
            assert board == [x]
    for n in range(1,30):
        permutation = list(range(1,n+1));rng.shuffle(permutation)
        board = [[int(j==permutation[i]-1) for j in range(n)] for i in range(n)]
        rotated = list(zip(*board[::-1]))
        assert list(map(int,solve('rooks',n,*permutation).split())) == [row.index(1)+1 for row in rotated]
    coordinates = {1:(1,1)}
    value = 1
    for side in range(2,30):
        positions = ([(r,side) for r in range(1,side+1)]+[(side,c) for c in range(side-1,0,-1)])
        if side%2:positions = [(c,r) for r,c in positions]
        for r,c in positions:
            value+=1;coordinates[value]=(r,c)
    for n,position in coordinates.items():
        assert tuple(map(int,solve('number_table',n).split())) == position


def test_agar_against_every_possible_absorption_order():
    @lru_cache(None)
    def winners(state):
        if len(state)==1:return {state[0][1]}
        answer = set()
        for i,(size,owner) in enumerate(state):
            for j,(other,_) in enumerate(state):
                if size>other:
                    next_state = [entry for index,entry in enumerate(state) if index not in {i,j}]
                    next_state.append((size+other,owner))
                    answer |= winners(tuple(sorted(next_state)))
        return answer
    rng = random.Random(14)
    for _ in range(70):
        a = sorted(rng.randint(1,7) for _ in range(rng.randint(1,5)))
        possible = winners(tuple((v,i) for i,v in enumerate(a)))
        assert list(map(int,solve('agar',len(a),*a).split())) == [int(i in possible) for i in range(len(a))]


def test_paths_periodic_strings_and_pair_counts():
    rng = random.Random(15)
    for _ in range(100):
        pattern = ''.join(rng.choices('AB',k=rng.randint(1,15)))
        block = ''.join(rng.choices('AB',k=rng.randint(1,8)))
        n = rng.randint(1,15)
        text = block*n
        expected = sum(text[i:i+len(pattern)]==pattern for i in range(len(text)))
        assert int(solve('traitor',pattern,block,n)) == expected
        word = ''.join(rng.choices('abcdef',k=n))
        assert int(solve('ancient',n,word)) == sum(word[i]<word[j] for i,j in itertools.combinations(range(n),2))
        a = [rng.randint(-n,n) for _ in range(n)]
        outcomes = []
        for start in range(n):
            current,seen = start,set()
            while 0<=current<n and current not in seen:
                seen.add(current);current+=a[current]
            outcomes.append('L' if current<0 else 'R' if current>=n else 'U')
        assert solve('football',n,*a) == ''.join(outcomes)
        d = rng.randint(1,5)
        jumps = [rng.randint(1,15) for _ in range(n+1)]
        reachable = {0}
        for i in range(n+1):
            if i in reachable:
                reachable.update(range(i+1,min(n,i+jumps[i]//d)+1))
        assert int(solve('jungle',n+1,d,*jumps)) == max(reachable)+1
        start,end = rng.randint(-10,10),rng.randint(-10,10)
        portals = [rng.randint(-10,10) for _ in range(n+1)]
        # Complete graph over walking/teleport edges, Floyd-Warshall.
        points = [start,end]+portals
        dist = [[min(abs(x-y),1) if i>=2 and j>=2 else abs(x-y)
                 for j,y in enumerate(points)] for i,x in enumerate(points)]
        for k in range(len(points)):
            for i in range(len(points)):
                for j in range(len(points)):dist[i][j]=min(dist[i][j],dist[i][k]+dist[k][j])
        assert int(solve('portals',start,end,len(portals),*portals)) == dist[0][1]


def test_mario_dinosaurs_and_circle_against_bfs_or_iteration():
    for x in range(1,5):
        for y in range(x+1,8):
            for n in range(1,30):
                states = {(0,False)}
                for steps in range(1,n+1):
                    states = {(position+distance,long) for position,previous in states
                              for long,limit in [(False,x),(True,y)] if not (long and previous)
                              for distance in range(1,limit+1) if position+distance<=n}
                    if any(position==n for position,_ in states):break
                assert int(solve('mario',x,y,n)) == steps
    rng = random.Random(16)
    for _ in range(100):
        points = [rng.randint(0,5) for _ in range(3)]
        if not sum(points):points[0]=1
        balance,r,l = rng.randint(0,20),rng.randint(0,20),rng.randint(0,10)
        original,steps = balance,0
        while balance<r*l:
            balance+=points[steps%3];steps+=1
        assert int(solve('dinosaurs',original,r,l,*points)) == steps
    for n in range(1,25):
        for k in range(1,30):
            queue = deque([((k%n),1),(((k+1)%n),1)])
            seen = set()
            while queue:
                position,steps = queue.popleft()
                if position==0:break
                if position in seen:continue
                seen.add(position)
                queue.extend([((position+k)%n,steps+1),((position+k+1)%n,steps+1)])
            assert int(solve('circle_grasshopper',n,k)) == steps


def test_reduce_array_doors_and_poster_against_all_choices():
    for k in range(1,20):
        dp = [0]*300
        for value in range(2,len(dp)):
            dp[value] = min(dp[value-1]+1,dp[value//2]+k)
        assert int(solve('reduce_array',len(dp)-1,k,*range(1,len(dp)))) == sum(dp)
    rng = random.Random(17)
    for _ in range(150):
        n = rng.randint(1,12)
        doors = [rng.randint(1,2) for _ in range(n)]
        expected = min(sum(a!=b for a,b in zip(doors,[left]*cut+[3-left]*(n-cut)))
                       for cut in range(n+1) for left in (1,2))
        assert int(solve('doors',n,*doors)) == expected
        word = str(rng.randint(1,9))+''.join(rng.choices('0123456789',k=n))
        k = rng.randint(1,n)
        expected = max(''.join(word[i] for i in keep) for keep in itertools.combinations(range(n+1),n+1-k))
        assert solve('poster',word,k) == expected


def test_gifts_and_loaders_against_all_packings():
    @lru_cache(None)
    def pack(n,a,b):
        answer = 0
        for singles in range(n+1):
            if (n-singles)%3==0:
                triples = (n-singles)//3
                if singles<=a and triples<=b:
                    answer = max(answer,1+pack(n,a-singles,b-triples))
        return answer
    for n in range(1,12):
        for a in range(12):
            for b in range(8):assert int(solve('gifts',n,a,b)) == pack(n,a,b)
    rng = random.Random(18)
    for _ in range(70):
        a,b = 2,5
        weights = tuple(sorted(rng.randint(1,a+b) for _ in range(rng.randint(1,8))))
        @lru_cache(None)
        def trips(items):
            if not items:return 0
            best = 1+trips(items[1:])
            for j in range(1,len(items)):
                if min(items[0],items[j])<=a and max(items[0],items[j])<=b:
                    best = min(best,1+trips(items[1:j]+items[j+1:]))
            return best
        assert int(solve('loaders',a,b,len(weights),*weights)) == trips(weights)


def test_forest_against_walking_every_step():
    rng = random.Random(19)
    checked = 0
    for _ in range(300):
        a,b,c,d = [rng.randint(1,8) for _ in range(4)]
        k = rng.randint(1,20)
        if a==c and b==d and max(a,b)<k:continue
        x,y,steps = 0,0,0
        while abs(x)<k and abs(y)<k:
            for vx,vy,length in [(0,1,a),(1,0,b),(0,-1,c),(-1,0,d)]:
                for _ in range(length):
                    x+=vx;y+=vy;steps+=1
                    if abs(x)==k or abs(y)==k:break
                if abs(x)==k or abs(y)==k:break
        assert int(solve('forest',a,b,c,d,k)) == steps
        checked+=1
    assert checked>200


def test_geometry_and_watering_against_small_grids():
    for n in range(2,8):
        counts = [0]*4
        for x,y,z in itertools.product(range(n),repeat=3):
            painted = sum(coordinate in (0,n-1) for coordinate in (x,y,z))
            counts[painted]+=1
        for f in range(4):assert int(solve('cube',n,f)) == counts[f]
    for n in range(1,9):
        for m in range(1,9):
            maximum = max(sum((r==i or c==j or abs(r-i)==abs(c-j)) and (r,c)!=(i,j)
                              for r in range(n) for c in range(m)) for i in range(n) for j in range(m))
            assert int(solve('queen',n,m)) == maximum
            for k in range(1,8):
                for color in range(1,k+1):
                    expected = sum((i+j)%k+1==color for i in range(n) for j in range(m))
                    assert int(solve('scarf',n,m,k,color)) == expected
    rng = random.Random(20)
    for _ in range(100):
        n,m,d = rng.randint(1,10),rng.randint(1,10),rng.randint(1,10)
        pairs = [(rng.randint(1,n),rng.randint(1,m)) for _ in range(d)]
        weights = [sum(i<x and j<y for x,y in pairs) for i in range(n) for j in range(m)]
        expected = f'{weights.count(max(weights))} {max(weights)}'
        assert solve('watermelons',n,m,d,*(v for pair in pairs for v in pair)) == expected
        sides = sorted([rng.randint(1,30) for _ in range(3)])
        if sides[0]+sides[1]>sides[2]:
            steps = 0
            while min(sides)>0 and sides[0]+sides[1]>sides[2]:
                sides = [v-1 for v in sides];steps+=1
            original = [v+steps for v in sides]
            assert int(solve('sticks',*original)) == steps


def test_frame_against_distributing_every_stick():
    def distributions(n):
        return [values for values in itertools.product(range(n+1),repeat=4) if sum(values)<=n]
    for n in range(7):
        for m in range(7):
            best = 0
            for ones in distributions(n):
                for twos in distributions(m):
                    lengths = [a+2*b for a,b in zip(ones,twos)]
                    if lengths[0]==lengths[2] and lengths[1]==lengths[3] and min(lengths)>0:
                        best = max(best,lengths[0]*lengths[1])
            assert int(solve('frame',n,m)) == best


def test_gravity_against_simultaneous_motion():
    rng = random.Random(21)
    for _ in range(150):
        n = rng.randint(1,12)
        values = [rng.randint(0,n) for _ in range(n)]
        expected = []
        for rod in range(1,n+1):
            occupied = {i for i,value in enumerate(values,1) if value>=rod}
            seconds = 0
            while True:
                moving = set()
                for level in sorted(occupied):
                    if level>1 and (level-1 not in occupied or level-1 in moving):moving.add(level)
                if not moving:break
                occupied = (occupied-moving)|{level-1 for level in moving}
                seconds+=1
            expected.append(seconds)
        assert list(map(int,solve('gravity',n,*values).split())) == expected


def test_mint_against_all_length_assignments():
    rng = random.Random(22)
    for _ in range(80):
        alphabet = 'ABCDEFGHIJKL'[:rng.randint(1,12)]
        word = ''.join(rng.choices(alphabet,k=rng.randint(1,60)))
        letters = list(dict.fromkeys(word))
        candidates = []
        for singles in itertools.combinations(letters,min(9,len(letters))):
            single_set = set(singles)
            one,two = 1,10
            mapping = {}
            for letter in letters:
                if letter in single_set:
                    mapping[letter]=str(one);one+=1
                else:
                    mapping[letter]=str(two);two+=10
            candidates.append(''.join(mapping[c] for c in word))
        assert solve('mint',word) == min(candidates,key=lambda s:(len(s),s))


def test_printing_against_all_sheet_arrangements():
    rng = random.Random(23)
    for _ in range(100):
        pages = [rng.randint(1,3) for _ in range(rng.randint(1,8))]
        choices = [[('S',)] if v==1 else [('P',)] if v==2 else [('S','P'),('P','S')] for v in pages]
        expected = 100
        for arrangement in itertools.product(*choices):
            sheets = [kind for part in arrangement for kind in part]
            dp = [0]+[100]*len(sheets)
            for start in range(len(sheets)):
                for end in range(start+1,len(sheets)+1):
                    group = sheets[start:end]
                    if all(kind=='S' for kind in group) or all(kind=='P' for kind in group[:-1]):
                        dp[end]=min(dp[end],dp[start]+1)
            expected=min(expected,dp[-1])
        assert int(solve('printing',len(pages),*pages)) == expected


def test_river_battle_against_optimal_adaptive_shooting():
    for n in range(1,8):
        for k in range(1,n+1):
            placements = tuple(((1<<k)-1)<<start for start in range(n-k+1))
            @lru_cache(None)
            def strategy(ships,shot):
                best = n+1
                for cell in range(n):
                    bit = 1<<cell
                    if shot&bit:continue
                    groups = {0:[],1:[]}
                    for ship in ships:
                        if ship&(shot|bit)==ship:continue  # The shot sinks it.
                        groups[int(bool(ship&bit))].append(ship)
                    worst = max([0]+[strategy(tuple(group),shot|bit) for group in groups.values() if group])
                    best = min(best,1+worst)
                return best
            assert int(solve('river_battle',n,k)) == strategy(placements,0)
    for n in range(1,60):
        packs = next(count for count in range(1,n+1) if all(
            max(2*a+count-a,a+2*(count-a))>=n for a in range(count+1)))
        assert int(solve('candies',n)) == packs


def test_big_square_against_cutting_unit_cell_figures():
    rng = random.Random(24)
    for _ in range(50):
        a,b,c,d = [rng.randint(1,4) for _ in range(4)]
        best = 0
        for w1,h1 in [(a,b),(b,a)]:
            for w2,h2 in [(c,d),(d,c)]:
                for offset in range(1-w2,w1):
                    cells = {(x,y) for x in range(w1) for y in range(h1)}
                    cells |= {(offset+x,h1+y) for x in range(w2) for y in range(h2)}
                    for size in range(best+1,h1+h2+1):
                        for x in range(min(0,offset),max(w1,offset+w2)-size+1):
                            for y in range(h1+h2-size+1):
                                if all((x+i,y+j) in cells for i in range(size) for j in range(size)):
                                    best=max(best,size)
        assert int(solve('big_square',a,b,c,d)) == best


def test_rover_against_accumulating_energy_changes():
    rng = random.Random(25)
    for _ in range(150):
        n=rng.randint(2,40);k=rng.randint(1,n-1)
        heights=[rng.randint(1,100) for _ in range(n)]
        energies=[sum(heights[j]-heights[j+1] for j in range(i,i+k)) for i in range(n-k)]
        assert int(solve('rover',n,k,*heights)) == energies.index(max(energies))+1


def test_expansion_preserves_original_tasks_edits_and_battle_identity(app):
    from app.extensions import db
    from app.models import User, Task, TaskPackage, Battle, BattleTask
    with app.app_context():
        teacher = User(external_id='expansion-teacher',name='Teacher',role='teacher')
        db.session.add(teacher);db.session.commit()
        packs = importer.load_packs(PACK)
        old_keys = {'frog','central','swings','prestigious','swamp','chocolate','phone','triangles','lock','order','lamps','cathetus'}
        original = copy.deepcopy(packs)
        for pack in original.values():
            pack['version']='1.0.0'
            pack['tasks']=[t for t in pack['tasks'] if t['config']['pack_task_id'].split('/')[-1] in old_keys]
        before,created = importer.create_battle(original,teacher.id)
        assert created and Task.query.count()==12
        old_task = Task.query.first()
        old_task.title='Teacher task edit'
        old_id=old_task.id
        db.session.get(Battle,before.id).title='Teacher battle edit'
        db.session.commit()
        expanded,created = importer.create_battle(packs,teacher.id)
        assert not created and expanded.id==before.id and expanded.added_tasks==38
        assert expanded.title=='Teacher battle edit'
        assert db.session.get(Task,old_id).title=='Teacher task edit'
        assert Task.query.count()==50 and TaskPackage.query.count()==3 and Battle.query.count()==1
        assert BattleTask.query.filter_by(battle_id=before.id).count()==50
        repeated,_ = importer.create_battle(packs,teacher.id)
        assert repeated.added_tasks==0 and Task.query.count()==50


def test_expansion_rejects_live_battle_and_rolls_back_partial_update(app):
    from app.extensions import db
    from app.models import User, Task, TaskPackage, Battle, BattleTask
    with app.app_context():
        teacher=User(external_id='expansion-live',name='Teacher',role='teacher')
        db.session.add(teacher);db.session.commit()
        packs=importer.load_packs(PACK)
        small=copy.deepcopy(packs)
        for pack in small.values():pack['tasks']=pack['tasks'][:1]
        battle,_=importer.create_battle(small,teacher.id)
        db.session.get(Battle,battle.id).status='running';db.session.commit()
        with pytest.raises(ValueError,match='черновика'):importer.create_battle(packs,teacher.id)
        assert Task.query.count()==3 and BattleTask.query.count()==3
        db.session.get(Battle,battle.id).status='draft';db.session.commit()
        broken=copy.deepcopy(packs)
        broken['hard']['tasks'][-1].pop('statement_md')
        with pytest.raises(KeyError):importer.create_battle(broken,teacher.id)
        assert Task.query.count()==3 and TaskPackage.query.count()==3 and BattleTask.query.count()==3
