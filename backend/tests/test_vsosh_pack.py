"""Content correctness against independent small-case oracles + real import flow."""
import importlib.util
import json
import math
import random
import sys
from functools import lru_cache
from itertools import combinations
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
PACK = ROOT / 'task_packs' / 'vsosh_9_11'
sys.path.insert(0, str(PACK))
from solutions import SOLVERS

spec = importlib.util.spec_from_file_location('vsosh_import', ROOT / 'backend/scripts/create_vsosh_battle.py')
importer = importlib.util.module_from_spec(spec)
spec.loader.exec_module(importer)


def test_committed_tests_and_package_consistency():
    packs = importer.load_packs(PACK)
    tasks = [task for pack in packs.values() for task in pack['tasks']]
    assert [len(packs[level]['tasks']) for level in importer.LEVELS] == [9, 22, 19]
    assert tasks == json.loads((PACK / 'all.json').read_text())['tasks']
    assert len(tasks) == 50
    assert all(path.stat().st_size < 4*1024*1024 for path in PACK.glob('*.json'))
    for task in tasks:
        solver = SOLVERS[task['config']['pack_task_id'].split('/')[-1]]
        for case in task['config']['tests']:
            assert solver(case['input']) == case['expected'], (task['title'], case['input'][:100])


def test_arithmetic_against_small_enumerations():
    for n in range(2, 100):
        possible = [t for t in range(n + 1)
                    if any(a + b == n - 1 for a in range(2*t, 3*t+1) for b in range(t, 2*t+1))]
        assert int(SOLVERS['frog'](str(n))) == (min(possible) if possible else -1)
    for n in range(1, 15):
        for m in range(1, 15):
            distances = [min(i,j,n-1-i,m-1-j) for i in range(n) for j in range(m)]
            assert int(SOLVERS['central'](f'{n} {m}')) == distances.count(max(distances))
    minimum = {}
    for value in range(1, 30000):
        p = math.prod(map(int, str(value)))
        minimum.setdefault(p, value)
    for p, value in minimum.items():
        if p:
            assert SOLVERS['prestigious'](str(p)) == str(value)
    for x in range(1, 61):
        count = sum(math.isqrt(x*x+b*b)**2 == x*x+b*b for b in range(1, x*x+1))
        assert int(SOLVERS['cathetus'](f'1\n{x}')) == count


@lru_cache(None)
def partition_chocolate(m, n, k):
    """Try every legal next break and allocation of remaining pieces."""
    if k == 1:
        return m*n
    if k > m*n:
        return -1
    best = -1
    for width,height in [(m,n),(n,m)]:
        for cut in range(1,width):
            for left_count in range(1,k):
                a = partition_chocolate(cut,height,left_count)
                b = partition_chocolate(width-cut,height,k-left_count)
                if min(a,b) >= 1:
                    best = max(best,a,b)
    return best


def test_chocolate_against_all_small_partitions():
    for m in range(1,5):
        for n in range(1,5):
            for k in range(1,m*n+1):
                assert int(SOLVERS['chocolate'](f'{m} {n} {k}')) == partition_chocolate(m,n,k)


def test_string_algorithms_against_exhaustive_choices():
    rng = random.Random(38)
    for _ in range(200):
        word = ''.join(rng.choice('abcd') for _ in range(rng.randint(2,12)))
        choices = [word]
        for i,j in combinations(range(len(word)),2):
            s = list(word)
            s[i],s[j] = s[j],s[i]
            choices.append(''.join(s))
        assert SOLVERS['phone'](word) == min(choices)
        values = [rng.randint(1,99) for _ in range(rng.randint(2,12))]
        previous = 0
        for value in values:
            digits = str(value)
            extra = 0
            while (value+1)*10**extra-1 < previous:
                extra += 1
            previous = max(previous,value*10**extra)
            assert str(previous).startswith(digits)
        data = '\n'.join(map(str,[len(values)]+values))
        assert SOLVERS['order'](data) == str(previous)


def test_swamp_and_lamps_against_brute_force():
    rng = random.Random(51)
    for _ in range(120):
        n = rng.randint(1,9)
        values = [rng.randint(-5,7) for _ in range(n)]
        energy = rng.randint(1,10)
        best = -1
        for mask in range(2**n):
            current,position = energy,0
            for i,value in enumerate(values,1):
                if mask & (1 << (i-1)):
                    current -= i-position
                    if current < 0:
                        break
                    current += value
                    if current < 0:
                        break
                    position = i
            else:
                current -= n+1-position
                if current >= 0:
                    best = max(best,current)
        assert int(SOLVERS['swamp']('\n'.join(map(str,[energy,n]+values)))) == best
        demands = [rng.randint(0,20) for _ in range(n)]
        ranges = []
        for _ in range(rng.randint(1,9)):
            left = rng.randint(1,n)
            ranges.append((left,rng.randint(left,n)))
        k = rng.randint(1,n)
        answer = next((x for x in range(21) if sum(
            x * sum(left <= i <= right for left,right in ranges) >= demand
            for i,demand in enumerate(demands,1)) >= k), -1)
        data = f'{n} {k}\n' + ' '.join(map(str,demands)) + f'\n{len(ranges)}\n'
        data += '\n'.join(f'{left} {right}' for left,right in ranges)
        assert int(SOLVERS['lamps'](data)) == answer


def test_triangles_against_geometric_enumeration():
    # Scale coordinates by two to include cell centers exactly.
    def connected(a,b):
        x,y = a
        u,v = b
        return (x==u and x%2==0) or (y==v and y%2==0) or abs(x-u)==abs(y-v)
    for n in range(1,4):
        for m in range(1,4):
            points = [(x,y) for x in range(2*n+1) for y in range(2*m+1) if x%2==y%2]
            count = 0
            for a,b,c in combinations(points,3):
                if (b[0]-a[0])*(c[1]-a[1]) == (b[1]-a[1])*(c[0]-a[0]):
                    continue
                xs,ys = zip(a,b,c)
                if (max(xs)+1)//2-min(xs)//2 > 2 or (max(ys)+1)//2-min(ys)//2 > 2:
                    continue
                count += connected(a,b) and connected(b,c) and connected(a,c)
            assert int(SOLVERS['triangles'](f'{n} {m}')) == count


def test_import_creates_draft_once_and_protects_hidden_tests(app, client):
    from app.extensions import db
    from app.models import User, Task, TaskPackage, BattleTask, BattleTaskPackage, Battle
    from app.services.reports_service import public_task
    from app.services.matchmaker_service import _choose_task_for_group
    from uuid import uuid4
    with app.app_context():
        teacher = User(external_id='vsosh-teacher', name='Teacher', role='teacher')
        db.session.add(teacher)
        db.session.commit()
        teacher_id = teacher.id
        packs = importer.load_packs(PACK)
        battle, created = importer.create_battle(packs, teacher.id)
        assert created and battle.status == 'draft' and battle.invite_code
        assert Task.query.count() == 50 and TaskPackage.query.count() == 3
        assert BattleTask.query.filter_by(battle_id=battle.id).count() == 50
        assert BattleTaskPackage.query.filter_by(battle_id=battle.id).count() == 3
        uid = uuid4()
        for rating,level in [(1000,'easy'),(1200,'medium'),(1600,'hard')]:
            assert _choose_task_for_group(battle.id,[uid],{uid:rating}).difficulty == level
        for task in Task.query.all():
            public = public_task(task)
            assert len(public['public_tests']) == sum(not t.get('hidden') for t in task.config_json['tests'])
            assert 'config' not in public
            assert 'source' not in public
        db.session.get(Battle, battle.id).title = 'Teacher edit'
        db.session.commit()
        battle_id = battle.id
        same, created = importer.create_battle(packs, teacher.id)
        assert not created and same.id == battle.id and same.title == 'Teacher edit'
        assert Battle.query.count() == 1 and Task.query.count() == 50
    with client.session_transaction() as session:
        session['user_id'] = str(teacher_id)
    response = client.get(f'/api/v1/battles/{battle_id}/tasks')
    assert response.status_code == 200
    assert len(response.json) == 50


def test_import_rolls_back_on_failure(app):
    from app.extensions import db
    from app.models import User, Task, TaskPackage, Battle
    with app.app_context():
        student = User(external_id='vsosh-student', name='Student', role='student')
        teacher = User(external_id='vsosh-teacher', name='Teacher', role='teacher')
        db.session.add_all([student,teacher])
        db.session.commit()
        packs = importer.load_packs(PACK)
        with pytest.raises(ValueError):
            importer.create_battle(packs,student.id)
        # Break the last row, after several pending inserts.
        packs['hard']['tasks'][-1].pop('statement_md')
        with pytest.raises(KeyError):
            importer.create_battle(packs,teacher.id)
        assert Battle.query.count() == Task.query.count() == TaskPackage.query.count() == 0


def test_import_supports_pre_invite_schema_without_migrating(app):
    from app.extensions import db
    from app.models import User, Task, Battle
    from sqlalchemy import Table, Column, MetaData, inspect, select
    with app.app_context():
        teacher = User(external_id='legacy-teacher', name='Teacher', role='teacher')
        db.session.add(teacher)
        db.session.commit()
        # This fixture has an isolated temporary SQLite database.
        Battle.__table__.drop(db.engine)
        metadata = MetaData()
        table = Table('battles', metadata, *(Column(c.name,c.type,primary_key=c.primary_key)
                      for c in Battle.__table__.columns if c.name not in {'invite_code','stopped_at'}))
        table.create(db.engine)
        battle,created = importer.create_battle(importer.load_packs(PACK),teacher.id)
        assert created and battle.status == 'draft' and Task.query.count() == 50
        assert not hasattr(battle,'invite_code')
        assert 'invite_code' not in {c['name'] for c in inspect(db.engine).get_columns('battles')}
        assert db.session.execute(select(table.c.title)).scalar_one() == battle.title
        same,created = importer.create_battle(importer.load_packs(PACK),teacher.id)
        assert not created and same.id == battle.id
