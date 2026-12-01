"""Exercise real HTTPS/Socket.IO/Executor/beat using isolated QA identities.

Run inside the deployed backend (JWT_SECRET is read from its environment).
Creates its own tasks and battle and deletes them on exit. Never calls a fake
checker or changes Guard/router policy. Requires an explicit --base-url.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import sys
import threading
import time
import uuid

import jwt
import requests
import socketio

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base-url', required=True)
    args = parser.parse_args()
    base = args.base_url.rstrip('/')
    prefix = 'coop-smoke-' + uuid.uuid4().hex[:12]
    teacher, battle, tasks, ws, package_id = None, None, [], None, None
    stages, revisions = set(), []
    notices = {}
    notice_lock = threading.Lock()

    def solution_event(event):
        if event.get('battle_id') == battle and event.get('solution'):
            with notice_lock:
                notices[event['solution']['id']] = event['solution']

    def wait_notices(count):
        deadline = time.monotonic()+5
        while time.monotonic() < deadline:
            with notice_lock:
                if len(notices) == count: return
            time.sleep(.1)
        raise AssertionError(f'Expected {count} unique solution notifications, got {len(notices)}')

    def call(client, method, path, body=None, expected=200):
        response = client.request(method, base+'/api/v1'+path, json=body, timeout=40)
        assert response.status_code == expected, (method, path, response.status_code, response.text[:300])
        return response.json()

    def login(name, role):
        client = requests.Session()
        token = jwt.encode(dict(id=prefix+'-'+name, name='QA '+name, role=role, iat=int(time.time())), os.environ['JWT_SECRET'], algorithm='HS256')
        response = client.post(base+'/api/v1/auth/login/geekclass', headers={'Authorization': 'Bearer '+token}, timeout=15)
        assert response.status_code == 200, response.status_code
        return client, response.json()

    def wait_result(client, task_id):
        deadline = time.monotonic()+180
        while time.monotonic() < deadline:
            state = call(client, 'GET', f'/battles/{battle}/cooperative')
            task = next(t for t in state['tasks'] if t['id'] == task_id)
            attempt = task.get('submission')
            if attempt:
                progress = attempt.get('execution_progress') or {}
                if progress.get('phase'):
                    stages.add(progress['phase'])
                if attempt['verdict'] != 'queued':
                    return state, attempt
            time.sleep(.5)
        raise AssertionError('Executor verdict did not arrive within 180 seconds')

    try:
        teacher, _ = login('Teacher', 'teacher')
        students = [login('Student'+str(i), 'student') for i in range(6)]
        for language in ('python', 'cpp'):
            tasks.append(call(teacher, 'POST', '/tasks', dict(title=prefix+' '+language, statement_md='Выведите сумму двух целых чисел.',
                difficulty='easy', languages=[language], starter_code={language:'# TODO' if language=='python' else '// TODO'}, check_type='tests', config={'tests': [
                    {'input': '2 3', 'expected': '5'},
                    {'input': '459932471 594380323', 'expected': '1054312794', 'hidden': True}]}), 201)['id'])
        battle = call(teacher, 'POST', '/battles', dict(title=prefix, mode='cooperative', duration_seconds=1800), 201)['id']
        for tid in tasks:
            call(teacher, 'POST', f'/battles/{battle}/tasks/{tid}')
        invite = 'QA-'+uuid.uuid4().hex[:12]
        call(teacher, 'PUT', f'/battles/{battle}/invite', {'code': invite})
        call(teacher, 'POST', f'/battles/{battle}/open-lobby')
        for client, _ in students:
            call(client, 'POST', '/battles/join', {'code': invite})
        call(teacher, 'POST', f'/battles/{battle}/start')
        tuning = call(teacher, 'POST', f'/battles/{battle}/cooperative/waves/timing',
                      {'preparation_seconds': 600, 'pause_seconds': 600})
        assert tuning['world']['preparation_seconds'] == tuning['world']['wave_pause_seconds'] == 600
        world = tuning['world']
        assert world['cols'] >= 34 and world['rows'] >= 22 and min(map(len, world['paths'])) >= 39
        assert len(world['barriers']) == 6 and world['tower_combat']['from_wave'] == 6
        assert all(task['starter_code'] for task in tuning['tasks'])
        difficulty = call(teacher, 'POST', f'/battles/{battle}/cooperative/waves/difficulty', {'percent': 75})
        assert difficulty['world']['difficulty_percent'] == 75
        settings = call(teacher, 'POST', f'/battles/{battle}/cooperative/waves/settings', {'speed_percent': 50, 'wave_limit': 8})
        assert settings['world']['enemy_speed_percent'] == 50 and settings['world']['wave_limit'] == 8
        ws = socketio.Client(http_session=students[0][0])
        ws.on('execution_progress', lambda event: stages.add((event.get('progress') or event).get('phase', 'event')))
        ws.on('cooperative_state', lambda event: revisions.append(event['world']['revision']))
        ws.on('cooperative_updated', solution_event)
        ws.connect(base, transports=['websocket'])
        assert ws.call('subscribe', {'battle_id': battle})['status'] == 'subscribed'
        call(students[0][0], 'POST', f'/battles/{battle}/cooperative/tasks/{tasks[0]}/submit',
             {'language': 'cpp', 'source_code': 'int main(){}'}, 400)
        sources = {'python': 'a,b=map(int,input().split());print(a+b)',
                   'cpp': '#include <iostream>\nint main(){long long a,b;std::cin>>a>>b;std::cout<<a+b;}' }
        def send(index):
            client = students[index][0]
            language = 'cpp' if index % 2 else 'python'
            task_id = tasks[index % 2]
            call(client, 'POST', f'/battles/{battle}/cooperative/tasks/{task_id}/submit',
                 {'language': language, 'source_code': sources[language]}, 202)
            state, attempt = wait_result(client, task_id)
            assert attempt['verdict'] == 'accepted', attempt
            assert attempt['tests_passed'] == attempt['tests_total'] == 2
            assert attempt['tests'][1] == {'number': 2, 'hidden': True, 'passed': True}
            assert '459932471' not in json.dumps(state)
            return state['reward']
        with ThreadPoolExecutor(max_workers=6) as pool:
            rewards = list(pool.map(send, range(6)))
        shared = call(teacher, 'GET', f'/battles/{battle}/cooperative')
        assert all(len(task['solved_by']) == 3 for task in shared['tasks'])
        wait_notices(6)
        assert '459932471' not in json.dumps(notices)
        assert all(set(item) == {'id','user_id','name','task_id','title','level'} for item in notices.values())
        world = shared['world']
        blocked = {tuple(p) for path in world['paths'] for p in path} | {tuple(p) for p in world['base_cells']}
        race_x, race_y = next((x, y) for y in range(world['rows']) for x in range(world['cols'])
                             if (x, y) not in blocked and any((x-px)**2+(y-py)**2 <= 4.4**2
                                                             for path in world['paths'] for px, py in path))
        def place(index):
            response = students[index][0].post(base+f'/api/v1/battles/{battle}/cooperative/towers',
                json={'reward_id': rewards[index]['id'], 'type': 'sniper', 'x': race_x, 'y': race_y}, timeout=30)
            return response.status_code
        with ThreadPoolExecutor(max_workers=6) as pool:
            placements = list(pool.map(place, range(6)))
        assert sorted(placements) == [200, 409, 409, 409, 409, 409], placements
        for client, _ in students:
            state = call(client, 'GET', f'/battles/{battle}/cooperative')
            if not state['reward']:
                continue
            world = state['world']
            blocked = {tuple(p) for path in world['paths'] for p in path} | {tuple(p) for p in world['base_cells']}
            used = {(t['x'], t['y']) for t in world['towers']}
            x, y = next((x, y) for y in range(world['rows']) for x in range(world['cols'])
                        if (x, y) not in blocked | used and any((x-px)**2+(y-py)**2 <= 4.4**2 for path in world['paths'] for px, py in path))
            call(client, 'POST', f'/battles/{battle}/cooperative/towers',
                 {'reward_id': state['reward']['id'], 'type': 'sniper', 'x': x, 'y': y})
        state = call(teacher, 'GET', f'/battles/{battle}/cooperative')
        assert all(t['hp'] == t['max_hp'] == 150 for t in state['world']['towers'])
        if state['world']['phase'] in {'preparing', 'countdown', 'intermission'}:
            response = teacher.post(base+f'/api/v1/battles/{battle}/cooperative/waves/start', timeout=30)
            if response.status_code == 409:
                assert call(teacher, 'GET', f'/battles/{battle}/cooperative')['world']['phase'] == 'wave'
            else:
                assert response.status_code == 200, response.status_code
        movement = call(teacher, 'POST', f'/battles/{battle}/cooperative/waves/settings', {'speed_percent': 25})
        assert all(abs(e['speed'] - e['base_speed']*.25) < 1e-8 for e in movement['world']['enemies'])
        before = len(revisions)
        time.sleep(3)  # No state reads: only worker/beat can advance the battlefield.
        assert len(set(revisions[before:])) >= 2, revisions[-10:]
        call(teacher, 'POST', f'/battles/{battle}/stop')
        paused = call(students[0][0], 'GET', f'/battles/{battle}/cooperative')['world']['time']
        time.sleep(1)
        assert call(students[0][0], 'GET', f'/battles/{battle}/cooperative')['world']['time'] == paused
        call(teacher, 'POST', f'/battles/{battle}/cooperative/extend', {'seconds': 300})
        call(teacher, 'POST', f'/battles/{battle}/start')
        client = students[0][0]
        call(client, 'POST', f'/battles/{battle}/cooperative/tasks/{tasks[1]}/submit',
             {'language': 'cpp', 'source_code': 'int main(){}'}, 202)
        _, failed = wait_result(client, tasks[1])
        assert failed['verdict'] != 'accepted'
        assert failed['tests'][0]['passed'] is False
        assert failed['tests'][1]['verdict'] == 'skipped' and failed['tests'][1]['passed'] is None
        # Only this disposable QA battle is ended; the real checker still handles the late submission.
        from app import create_app
        from app.extensions import db
        from app.models import Battle
        from app.services import cooperative_service
        with create_app().app_context():
            own = db.session.get(Battle, uuid.UUID(battle))
            assert own.title == prefix
            game = cooperative_service.game_for(battle, lock=True)
            game.world = {**game.world, 'phase': 'lost', 'base_hp': 0}
            cooperative_service.finish_if_needed(own, game)
            db.session.commit()
            cooperative_service.publish(battle, game.world)
        call(client, 'POST', f'/battles/{battle}/cooperative/tasks/{tasks[1]}/submit',
             {'language': 'cpp', 'source_code': sources['cpp']}, 202)
        _, late = wait_result(client, tasks[1])
        assert late['verdict'] == 'accepted' and late['accepted_after_cooperative_finish']
        revived = call(teacher, 'POST', f'/battles/{battle}/cooperative/base/restore')
        assert revived['status'] == 'stopped' and revived['world']['base_hp'] == 100
        history = call(client, 'GET', f'/battles/{battle}/cooperative/tasks/{tasks[1]}/submissions')
        assert history[0]['accepted_after_cooperative_finish']
        call(teacher, 'POST', f'/battles/{battle}/start')
        # Continue a victory with a genuinely new issued task and real checker run.
        with create_app().app_context():
            own = db.session.get(Battle, uuid.UUID(battle))
            assert own.title == prefix
            game = cooperative_service.game_for(battle, lock=True)
            game.world = {**game.world, 'phase': 'won', 'enemies': [], 'projectiles': [], 'effects': []}
            cooperative_service.finish_if_needed(own, game)
            db.session.commit()
            cooperative_service.publish(battle, game.world)
        before_package = call(teacher, 'GET', f'/battles/{battle}/cooperative')
        imported = call(teacher, 'POST', '/task-packages/import', {
            'name': prefix+' continuation', 'tasks': [{'title': prefix+' new task', 'statement_md': 'Сложите два числа.',
                'difficulty': 'medium', 'languages': ['python'], 'starter_code': {'python': '# TODO next'},
                'check_type': 'tests', 'config': {'tests': [{'input': '2 3', 'expected': '5'},
                    {'input': '14 9', 'expected': '23', 'hidden': True}]}}]}, 201)
        package_id = imported['package']['id']
        new_task = imported['created_ids'][0]
        tasks.extend(imported['created_ids'])
        continued = call(teacher, 'POST', f'/battles/{battle}/cooperative/extend', {'seconds': 300, 'package_id': package_id})
        assert continued['status'] == 'stopped' and continued['added_tasks'] == 1 and len(continued['tasks']) == 3
        assert continued['world']['ends_at'] - continued['world']['time'] == 300
        for key in ('paths', 'towers', 'barriers', 'base_hp'):
            assert continued['world'][key] == before_package['world'][key]
        call(teacher, 'POST', f'/battles/{battle}/cooperative/extend', {'seconds': 300, 'package_id': package_id}, 409)
        assert call(teacher, 'GET', f'/battles/{battle}/cooperative')['world']['duration'] == continued['world']['duration']
        call(teacher, 'POST', f'/battles/{battle}/start')
        call(client, 'POST', f'/battles/{battle}/cooperative/tasks/{new_task}/submit', {'language': 'python', 'source_code': sources['python']}, 202)
        _, next_result = wait_result(client, new_task)
        assert next_result['verdict'] == 'accepted'
        wait_notices(7)
        call(teacher, 'POST', f'/battles/{battle}/finish')
        assert call(client, 'GET', f'/me/results/{battle}')['students'][0]['solved'] == 2
        print(json.dumps(dict(result='PASS', battle_id=battle, participants=6, placements=placements,
              executor_stages=sorted(stages), socket_revisions=len(set(revisions)), solution_notifications=len(notices), tests='real Python/C++ executor, privacy, fixed language, atomic placement, beat, pause, extend, report, timers, solvers, post-defeat submission, revival, larger map, speed and wave limit, victory continuation with a package, solution notifications'), ensure_ascii=False))
    finally:
        if ws and ws.connected:
            ws.disconnect()
        if teacher and battle:
            call(teacher, 'POST', f'/battles/{battle}/finish')
            call(teacher, 'DELETE', f'/battles/{battle}')
        if teacher:
            if package_id:
                call(teacher, 'DELETE', f'/task-packages/{package_id}')
            for tid in tasks:
                call(teacher, 'DELETE', f'/tasks/{tid}')


if __name__ == '__main__':
    main()
