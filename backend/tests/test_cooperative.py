from copy import deepcopy
from uuid import UUID, uuid4

import pytest

from test_flow import login_dev


def build_cell(world, kind='rapid', near=(3, 3)):
    from app.services import cooperative_engine as engine
    cells = ((x, y) for y in range(world['rows']) for x in range(world['cols'])
             if engine.buildable(world, x, y) and engine.covers_road(world, kind, 1, x, y))
    return min(cells, key=lambda p: (p[0]-near[0])**2 + (p[1]-near[1])**2)


def setup_game(app, count=2):
    teacher = app.test_client()
    login_dev(teacher, 'coop-teacher', 'Teacher', 'teacher')
    task_ids = []
    for level in ['easy', 'medium', 'hard']:
        response = teacher.post('/api/v1/tasks', json={'title': level, 'statement_md': 'Solve it',
            'difficulty': level, 'check_type': 'tests', 'config': {'tests': [
                {'input': '1', 'expected': '2'}, {'input': 'SECRET_INPUT', 'expected': 'SECRET_EXPECT', 'hidden': True}]}})
        assert response.status_code == 201
        task_ids.append(response.json['id'])
    response = teacher.post('/api/v1/battles', json={'title': 'Colony', 'mode': 'cooperative', 'duration_seconds': 300})
    assert response.status_code == 201
    bid = response.json['id']
    for tid in task_ids:
        assert teacher.post(f'/api/v1/battles/{bid}/tasks/{tid}').status_code == 200
    teacher.put(f'/api/v1/battles/{bid}/invite', json={'code': 'COOP-' + bid[:8]})
    teacher.post(f'/api/v1/battles/{bid}/open-lobby')
    students = []
    for index in range(count):
        client = app.test_client()
        user = login_dev(client, str(7000 + index), f'Player {index}', 'student')
        assert client.post('/api/v1/battles/join', json={'code': 'COOP-' + bid[:8]}).status_code == 200
        students.append((client, user))
    assert teacher.post(f'/api/v1/battles/{bid}/start').status_code == 200
    return teacher, bid, task_ids, students


def accept(app, client, bid, tid):
    response = client.post(f'/api/v1/battles/{bid}/cooperative/tasks/{tid}/submit',
        json={'language': 'python', 'source_code': 'print(2)'})
    assert response.status_code == 202, response.json
    sid = response.json['submission_id']
    payload = {'callback_id': sid, 'job_id': sid, 'status': 'success', 'points': 2, 'max_points': 2}
    result = app.test_client().post('/api/v1/integrations/geekpaste/callback', json=payload)
    assert result.status_code == 200, result.json
    return payload


def test_public_catalog_does_not_copy_private_test_configuration(app, monkeypatch):
    from app.services import cooperative_service
    _, bid, _, students = setup_game(app)
    original = cooperative_service.deepcopy
    def bounded_copy(value):
        assert not (isinstance(value, dict) and 'tests' in value), 'Copied private fixtures'
        return original(value)
    monkeypatch.setattr(cooperative_service, 'deepcopy', bounded_copy)
    response = students[0][0].get(f'/api/v1/battles/{bid}/cooperative')
    assert response.status_code == 200
    assert response.json['tasks']
    assert 'SECRET_INPUT' not in response.get_data(as_text=True)
    assert 'SECRET_EXPECT' not in response.get_data(as_text=True)


def test_reward_once_per_user_task_and_no_duel_scoring(app):
    from app.models import CooperativeReward, ScoreEvent, RatingHistory
    teacher, bid, tasks, students = setup_game(app)
    first, second = students[0][0], students[1][0]
    callback = accept(app, first, bid, tasks[1])
    assert app.test_client().post('/api/v1/integrations/geekpaste/callback', json=callback).status_code == 200
    state = first.get(f'/api/v1/battles/{bid}/cooperative').json
    assert state['reward']['level'] == 2
    assert state['world']['phase'] == 'preparing'
    assert state['world']['ready_players'] == 1
    assert state['world']['started_at'] is None
    assert 'SECRET_INPUT' not in str(state) and 'SECRET_EXPECT' not in str(state)
    report = first.get(f'/api/v1/me/results/{bid}')
    assert report.status_code == 200
    assert 'SECRET_INPUT' not in report.get_data(as_text=True) and 'SECRET_EXPECT' not in report.get_data(as_text=True)
    assert 'config' not in report.json['students'][0]['tasks'][0]
    assert first.post(f'/api/v1/battles/{bid}/cooperative/tasks/{tasks[0]}/submit',
        json={'language': 'python', 'source_code': 'print(2)'}).status_code == 409
    accept(app, second, bid, tasks[1])
    ready = first.get(f'/api/v1/battles/{bid}/cooperative').json
    assert ready['world']['phase'] == 'countdown'
    assert 179 < ready['world']['next_wave_at'] - ready['world']['time'] <= 180
    shared = next(t for t in ready['tasks'] if t['id'] == tasks[1])
    assert {s['name'] for s in shared['solved_by']} == {'Player 0', 'Player 1'}
    with app.app_context():
        assert CooperativeReward.query.count() == 2
        assert ScoreEvent.query.count() == 0
        assert RatingHistory.query.count() == 0


def test_permanent_atomic_placement_and_ownership(app):
    teacher, bid, tasks, students = setup_game(app)
    first, second = students[0][0], students[1][0]
    accept(app, first, bid, tasks[0])
    state = first.get(f'/api/v1/battles/{bid}/cooperative').json
    reward = state['reward']
    x, y = build_cell(state['world'], 'sniper')
    body = {'reward_id': reward['id'], 'type': 'sniper', 'x': x, 'y': y}
    route = f'/api/v1/battles/{bid}/cooperative/towers'
    assert second.post(route, json=body).status_code == 403
    road_x, road_y = state['world']['paths'][0][3]
    assert first.post(route, json={**body, 'x': road_x, 'y': road_y}).status_code == 409
    base_x, base_y = state['world']['base_cells'][0]
    assert first.post(route, json={**body, 'x': base_x, 'y': base_y}).status_code == 409
    assert first.post(route, json={**body, 'x': True}).status_code == 409
    assert first.post(route, json=body).status_code == 200
    assert first.post(route, json=body).status_code == 200
    assert first.post(route, json={**body, 'x': x+1}).status_code == 409
    accept(app, second, bid, tasks[0])
    reward2 = second.get(f'/api/v1/battles/{bid}/cooperative').json['reward']
    assert second.post(route, json={**body, 'reward_id': reward2['id']}).status_code == 409
    state = first.get(f'/api/v1/battles/{bid}/cooperative').json
    assert len(state['world']['towers']) == 1
    assert state['reward'] is None
    assert first.get('/api/v1/me/state').json['room_id'] is None
    assert first.get('/api/v1/me/state').json['battle_id'] == bid
    assert first.post(f"/api/v1/rooms/{state['room_id']}/submit", json={'source_code': 'x', 'language': 'python'}).status_code == 409


def test_unlimited_late_join_fixed_map_and_leave(app):
    teacher, bid, tasks, students = setup_game(app, 1)
    original = students[0][0].get(f'/api/v1/battles/{bid}/cooperative').json['world']
    for index in range(1, 12):
        client = app.test_client()
        login_dev(client, str(8000 + index), f'Late {index}', 'student')
        response = client.post('/api/v1/battles/join', json={'code': 'COOP-' + bid[:8]})
        assert response.status_code == 200
        assert client.get(f'/api/v1/battles/{bid}/cooperative').json['world']['paths'] == original['paths']
    state = students[0][0].get(f'/api/v1/battles/{bid}/cooperative').json
    assert len(state['participants']) == 12
    assert state['world']['players_at_start'] == 1
    assert students[0][0].post(f'/api/v1/battles/{bid}/queue/leave').status_code == 200
    assert students[0][0].get('/api/v1/me/state').json['battle_id'] is None


def test_starting_team_above_six_scales_map_and_wave_budget(app):
    from app.services import cooperative_engine as engine
    small = engine.new_world(6, 1800, 24)
    large = engine.new_world(12, 1800, 24)
    assert large['players_at_start'] == 12
    assert sum(engine.buildable(large, x, y) for x in range(large['cols']) for y in range(large['rows'])) >= 12*24
    engine.start_wave(small)
    engine.start_wave(large)
    assert sum(large['wave_health']) == sum(small['wave_health']) == 160
    # The introductory first solver's wave is fixed; full-team pressure still scales.
    for world in (small, large):
        world.update(wave=5, time=500, adaptive={})
        engine.start_wave(world)
    assert abs(sum(large['wave_health']) - 2*sum(small['wave_health'])) <= 1
    assert large['quota'] == 2*small['quota']


def test_cooperative_queue_removes_left_player_and_marks_return(app, monkeypatch):
    from app.services import presence_runtime
    teacher, bid, _, students = setup_game(app)
    monkeypatch.setattr(presence_runtime, 'is_online', lambda _: True)
    first = students[0][0]
    route = f'/api/v1/battles/{bid}/queue'
    assert {row['status'] for row in teacher.get(route).json['entries']} == {'playing'}
    first.post(route+'/leave')
    assert students[0][1]['id'] not in {row['user_id'] for row in teacher.get(route).json['entries']}
    first.post('/api/v1/battles/join', json={'code': 'COOP-'+bid[:8]})
    assert len(teacher.get(route).json['entries']) == 2
    monkeypatch.setattr(presence_runtime, 'is_online', lambda _: False)
    assert {row['status'] for row in teacher.get(route).json['entries']} == {'offline'}


def test_executor_recovery_rotates_retries_without_starving_new_attempts(app, monkeypatch):
    from datetime import datetime, timezone, timedelta
    import requests
    from app.extensions import db
    from app.models import BattleExecution, Submission
    from app.services import geekexecutor
    _, bid, tasks, students = setup_game(app, 3)
    app.config.update(GEEKEXECUTOR_URL='http://executor.test', GEEKEXECUTOR_SECRET='e'*40)
    monkeypatch.setattr(geekexecutor.requests, 'post', lambda *args, **kwargs: (_ for _ in ()).throw(requests.Timeout()))
    ids = [client.post(f'/api/v1/battles/{bid}/cooperative/tasks/{tasks[0]}/submit',
        json={'language': 'python', 'source_code': 'print(2)'}).json['submission_id'] for client, _ in students]
    with app.app_context():
        now = datetime.now(timezone.utc)
        for index, sid in enumerate(ids):
            db.session.get(Submission, UUID(sid)).created_at = now-timedelta(seconds=63-index)
        db.session.commit()
        tried = []
        def dispatch(sid, *args):
            tried.append(sid)
            if sid != ids[2]:
                raise requests.Timeout()
            db.session.get(BattleExecution, UUID(sid)).dispatched_at = now
            db.session.commit()
            return {'job_id': sid}
        monkeypatch.setattr(geekexecutor, 'dispatch', dispatch)
        for step in (0, 15, 30):
            geekexecutor.recover_deliveries(now=now+timedelta(seconds=step))
        assert tried[:3] == ids
        assert db.session.get(BattleExecution, UUID(ids[2])).dispatch_attempts == 1


def test_executor_uses_frozen_task_title_after_library_rename(app):
    from app.extensions import db
    from app.models import Task, BattleExecution
    from app.services import geekexecutor
    _, bid, tasks, students = setup_game(app)
    with app.app_context():
        db.session.get(Task, UUID(tasks[0])).title = 'Renamed in library'
        db.session.commit()
        app.config.update(GEEKEXECUTOR_URL='http://executor.test', GEEKEXECUTOR_SECRET='e'*40)
        # Snapshot preparation is the boundary before HTTP dispatch.
        from app.models import Match
        from app.services import rooms_service, cooperative_service
        match = Match.query.filter_by(task_id=UUID(tasks[0])).one()
        sub = rooms_service.create_submission(match_id=match.id, student_id=students[0][1]['id'], language='python', source_code='print(2)')
        task = cooperative_service.task_for(match)
        run = geekexecutor.prepare(str(sub.id), False, task.statement_md, task.check_type, task.config_json)
        assert run.snapshot['task']['name'] == 'easy'


def test_guard_covers_new_endpoints_and_socket(app):
    from app.extensions import db, socketio
    from app.models import Battle
    teacher, bid, tasks, students = setup_game(app)
    client, user = students[0]
    with app.app_context():
        battle = db.session.get(Battle, UUID(bid))
        battle.fair_mode, battle.guard_room_id, battle.guard_actor_id = True, str(uuid4()), 99
        db.session.commit()
    from app.services import guard_client
    from unittest.mock import patch
    with patch.object(guard_client, 'call', return_value={'state': 'ready', 'items': [
            {'id': str(uuid4()), 'url': 'https://guard-lan.test/proof', 'token': 'token'}]}):
        for path, body in [('', None), ('/tasks/' + tasks[0] + '/submissions', None),
                           ('/study', {}), ('/towers', {}), ('/tasks/' + tasks[0] + '/submit', {'source_code': 'print(2)', 'language': 'python'})]:
            response = (client.get if body is None else client.post)(f'/api/v1/battles/{bid}/cooperative' + path, **({'json': body} if body is not None else {}))
            assert response.status_code == 428
            assert 'guard_proof' in response.json
        ws = socketio.test_client(app, flask_test_client=client)
        result = ws.emit('subscribe', {'battle_id': bid}, callback=True)
        assert 'guard_proof' in result
        ws.disconnect()
    assert teacher.get(f'/api/v1/battles/{bid}/cooperative').status_code == 200
    assert client.post(f'/api/v1/battles/{bid}/queue/leave').status_code == 200


def test_duration_force_wave_pause_resume_and_snapshot(app, monkeypatch):
    from app.models import Task
    from app.extensions import db
    from app.services import rooms_service
    teacher, bid, tasks, students = setup_game(app)
    client = students[0][0]
    with app.app_context():
        task = db.session.get(Task, UUID(tasks[0]))
        task.config_json = {'tests': [{'input': 'EDITED', 'expected': 'EDITED'}]}
        db.session.commit()
    captured = []
    monkeypatch.setattr(rooms_service, 'submit_for_check', lambda **kwargs: captured.append(kwargs) or {'job_id': kwargs['callback_id']})
    accept(app, client, bid, tasks[0])
    assert captured[0]['check_config']['tests'][0]['input'] == '1'
    route = f'/api/v1/battles/{bid}/cooperative'
    assert client.post(route + '/waves/start').status_code == 403
    assert teacher.post(route + '/waves/start').status_code == 200
    before = client.get(route).json['world']
    assert before['started_at'] is not None and before['wave'] == 1
    assert teacher.post(route + '/extend', json={'seconds': 300}).status_code == 200
    after = client.get(route).json['world']
    assert after['ends_at'] == before['ends_at'] + 300
    assert teacher.post(f'/api/v1/battles/{bid}/stop').status_code == 200
    paused = client.get(route).json
    assert paused['status'] == 'stopped'
    assert teacher.post(f'/api/v1/battles/{bid}/start').status_code == 200
    assert client.get(route).json['world']['paths'] == before['paths']


def test_engine_actual_damage_breaks_and_shared_defeat(app):
    from app.services.cooperative_engine import new_world, start_wave, advance
    world = new_world(6, 300)
    start_wave(world)
    world['quota'] = world['spawned'] = 1
    world['enemies'] = [{'id': 100, 'lane': 0, 'distance': 3., 'x': 3., 'y': 1., 'angle': 0.,
        'hp': 5, 'max_hp': 5, 'speed': 1., 'kind': 'crawler', 'hit_at': -10}]
    world['towers'] = [{'id': 'a', 'owner_id': 'a', 'x': 3, 'y': 2, 'type': 'sniper', 'level': 3, 'damage': 0},
        {'id': 'b', 'owner_id': 'b', 'x': 4, 'y': 2, 'type': 'sniper', 'level': 3, 'damage': 0}]
    advance(world, .1)
    assert sum(t['damage'] for t in world['towers']) == 5
    assert world['phase'] == 'intermission'
    advance(world, 10)
    assert world['wave'] == 1 and not world['enemies']
    advance(world, 101)
    assert world['wave'] == 2
    defeat = new_world(6, 300)
    start_wave(defeat)
    defeat['base_hp'] = 3
    defeat['enemies'] = [{'id': 100, 'lane': 0, 'distance': len(defeat['paths'][0])-1.01, 'x': 10., 'y': 6., 'angle': 0.,
        'hp': 5, 'max_hp': 5, 'speed': 1., 'kind': 'crawler', 'hit_at': -10}]
    advance(defeat, 1)
    assert defeat['phase'] == 'lost' and defeat['base_hp'] == 0
    victory = new_world(6, 300)
    start_wave(victory)
    victory.update({'time': 300, 'spawned': 1, 'quota': 1})
    advance(victory, .1)
    assert victory['phase'] == 'won'
    between = new_world(6, 300)
    start_wave(between)
    between.update({'time': 299.9, 'phase': 'intermission', 'next_wave_at': 320})
    advance(between, .2)
    assert between['phase'] == 'won'


def test_large_catalog_keeps_space_for_every_earned_tower(app):
    from app.services.cooperative_engine import new_world, buildable
    world = new_world(1, 1800, 50)
    assert sum(buildable(world, x, y) for y in range(world['rows']) for x in range(world['cols'])) >= 300
    assert world['cols'] > 22
    assert len(world['paths']) == 3


def test_timed_out_checker_unlocks_the_editor(app):
    from datetime import datetime, timezone, timedelta
    from app.models import Submission
    from app.extensions import db
    teacher, bid, tasks, students = setup_game(app)
    client = students[0][0]
    route = f'/api/v1/battles/{bid}/cooperative'
    response = client.post(route + f'/tasks/{tasks[0]}/submit', json={'language': 'python', 'source_code': 'print(2)'})
    assert response.status_code == 202
    with app.app_context():
        sub = db.session.get(Submission, UUID(response.json['submission_id']))
        sub.created_at = datetime.now(timezone.utc) - timedelta(minutes=11)
        db.session.commit()
    state = client.get(route).json
    task = next(t for t in state['tasks'] if t['id'] == tasks[0])
    assert task['submission']['verdict'] == 'internal_error'
    assert client.post(route + f'/tasks/{tasks[1]}/submit', json={'language': 'python', 'source_code': 'print(2)'}).status_code == 202


def test_automatic_finish_preserves_game_and_releases_guard(app, monkeypatch):
    from datetime import timedelta, timezone
    from app.extensions import db
    from app.models import Battle, BattleGuardBinding, CooperativeGame, Match, ScoreEvent
    from app.services import cooperative_service, guard_client
    teacher, bid, tasks, students = setup_game(app)
    released = []
    monkeypatch.setattr(guard_client, 'call', lambda path, **kwargs: released.extend(kwargs.get('release', [])) or {})
    with app.app_context():
        game = db.session.get(CooperativeGame, UUID(bid))
        world = deepcopy(game.world)
        world.update({'time': 300., 'phase': 'wave', 'started_at': 0., 'ends_at': 300., 'spawned': 1, 'quota': 1})
        game.world = world
        db.session.add(BattleGuardBinding(battle_id=UUID(bid),user_id=UUID(students[0][1]['id']),
            restriction_id=str(uuid4()),device_id=str(uuid4()),router_id=str(uuid4()),released=False))
        db.session.commit()
        from app.services.rooms_service import _as_utc
        cooperative_service.tick(bid, now=_as_utc(game.last_tick_at)+timedelta(seconds=1))
        assert db.session.get(Battle, UUID(bid)).status == 'finished'
        assert db.session.get(CooperativeGame, UUID(bid)).world['phase'] == 'won'
        assert Match.query.filter_by(room_id=game.room_id, finished_at=None).count() == 0
        assert ScoreEvent.query.count() == 0
        assert BattleGuardBinding.query.count() == 0
    assert len(released) == 1
    state = students[0][0].get(f'/api/v1/battles/{bid}/cooperative').json
    assert state['world']['phase'] == 'won' and not state['can_play']
    assert students[0][0].get('/api/v1/me/state').json['battle_id'] == bid


def test_placement_settles_combat_and_outage_freezes_it(app, monkeypatch):
    from datetime import datetime, timezone, timedelta
    from app.extensions import db
    from app.models import Battle, User, CooperativeGame
    from app.services import cooperative_service as service, cooperative_engine as engine
    _, bid, tasks, students = setup_game(app)
    accept(app, students[0][0], bid, tasks[0])
    with app.app_context():
        game = db.session.get(CooperativeGame, UUID(bid))
        origin = datetime.now(timezone.utc)
        game.last_tick_at = origin
        world = deepcopy(game.world)
        engine.start_wave(world)
        initial_time = world['time']
        game.world = world
        db.session.commit()
        class Clock(datetime):
            @classmethod
            def now(cls, tz=None):
                return origin + timedelta(seconds=5)
        monkeypatch.setattr(service, 'datetime', Clock)
        user = db.session.get(User, UUID(students[0][1]['id']))
        reward = service.pending_reward(bid, user.id)
        game = service.place(db.session.get(Battle, UUID(bid)), user, reward.id, 'sniper', *build_cell(world, 'sniper'))
        assert game.world['time'] == initial_time + 5
        assert game.world['towers'][0]['damage'] == 0
        assert game.world['towers'][0]['ready_at'] == initial_time + 5
        before = deepcopy(game.world)
        service.tick(bid, now=origin+timedelta(seconds=100))
        db.session.refresh(game)
        assert game.world['time'] == before['time']
        assert game.world['enemies'] == before['enemies']
        assert game.world['recovery_count'] == 1
        service.tick(bid, now=origin+timedelta(seconds=101))
        assert game.world['time'] == initial_time + 6


def test_executor_delivery_survives_dispatch_failure_and_is_retried(app, monkeypatch):
    from datetime import datetime, timezone, timedelta
    from app.extensions import db
    from app.models import Submission, BattleExecution
    from app.services import geekexecutor
    from unittest.mock import Mock
    import requests
    _, bid, tasks, students = setup_game(app)
    app.config.update(GEEKEXECUTOR_URL='http://executor.test', GEEKEXECUTOR_SECRET='e'*40)
    monkeypatch.setattr(geekexecutor.requests, 'post', Mock(side_effect=requests.ConnectionError()))
    response = students[0][0].post(f'/api/v1/battles/{bid}/cooperative/tasks/{tasks[0]}/submit',
        json={'language': 'python', 'source_code': 'print(2)'})
    assert response.status_code == 202
    sid = response.json['submission_id']
    with app.app_context():
        run = db.session.get(BattleExecution, UUID(sid))
        assert run.dispatched_at is None
        assert run.snapshot['files'][0]['artifact']['text'] == 'print(2)'
        sub = db.session.get(Submission, UUID(sid))
        assert sub.verdict == 'queued'
        sub.created_at = datetime.now(timezone.utc)-timedelta(seconds=30)
        db.session.commit()
        ack = Mock(status_code=202)
        ack.json.return_value = {'accepted': True, 'execution_id': sid}
        transport = Mock(return_value=ack)
        monkeypatch.setattr(geekexecutor.requests, 'post', transport)
        assert geekexecutor.recover_deliveries() == 1
        assert db.session.get(BattleExecution, UUID(sid)).dispatched_at is not None
        assert geekexecutor.recover_deliveries() == 0
        assert transport.call_count == 1
    teacher = app.test_client()
    login_dev(teacher, 'coop-teacher', 'Teacher', 'teacher')
    teacher.post(f'/api/v1/battles/{bid}/finish')
    assert teacher.delete(f'/api/v1/battles/{bid}').status_code == 200
    with app.app_context():
        assert db.session.get(BattleExecution, UUID(sid)) is None


def test_invalid_executor_configuration_never_leaves_a_queued_attempt(app):
    from app.models import Submission
    _, bid, tasks, students = setup_game(app)
    app.config.update(GEEKEXECUTOR_URL='http://executor.test', GEEKEXECUTOR_SECRET='short')
    response = students[0][0].post(f'/api/v1/battles/{bid}/cooperative/tasks/{tasks[0]}/submit',
        json={'language': 'python', 'source_code': 'print(2)'})
    assert response.status_code == 503
    with app.app_context():
        assert Submission.query.count() == 0


def test_late_acceptance_is_explicit_and_never_counts_as_an_earned_tower(app):
    teacher, bid, tasks, students = setup_game(app)
    client = students[0][0]
    response = client.post(f'/api/v1/battles/{bid}/cooperative/tasks/{tasks[0]}/submit',
        json={'language': 'python', 'source_code': 'print(2)'})
    sid = response.json['submission_id']
    teacher.post(f'/api/v1/battles/{bid}/finish')
    assert app.test_client().post('/api/v1/integrations/geekpaste/callback', json={
        'callback_id': sid, 'job_id': sid, 'status': 'success', 'points': 2, 'max_points': 2}).status_code == 200
    state = client.get(f'/api/v1/battles/{bid}/cooperative').json
    report = client.get(f'/api/v1/me/results/{bid}').json
    assert state['participants'][0]['solved'] == report['students'][0]['solved'] == 0
    history = client.get(f'/api/v1/battles/{bid}/cooperative/tasks/{tasks[0]}/submissions').json
    assert history[0]['verdict'] == 'accepted' and history[0]['accepted_after_cooperative_finish']


def test_extend_settles_a_winning_tick_and_reopens_paused(app):
    from datetime import datetime, timezone, timedelta
    from app.extensions import db
    from app.models import Battle, CooperativeGame
    teacher, bid, _, _ = setup_game(app)
    with app.app_context():
        game = db.session.get(CooperativeGame, UUID(bid))
        world = deepcopy(game.world)
        world.update(phase='intermission', time=299., started_at=0., ends_at=300., next_wave_at=320.)
        game.world = world
        game.last_tick_at = datetime.now(timezone.utc)-timedelta(seconds=2)
        db.session.commit()
    result = teacher.post(f'/api/v1/battles/{bid}/cooperative/extend', json={'seconds': 300})
    assert result.status_code == 200
    assert result.json['world']['ends_at'] - result.json['world']['time'] == 300
    with app.app_context():
        assert db.session.get(Battle, UUID(bid)).status == 'stopped'
        assert db.session.get(CooperativeGame, UUID(bid)).world['phase'] == 'intermission'


def test_guard_binding_is_released_when_another_lobby_blocks_admission(app, monkeypatch):
    from flask import g
    from app.extensions import db
    from app.models import Battle, BattleGuardBinding, BattleGuardAttempt, User
    from app.services import invites_service, guard_client
    _, _, _, students = setup_game(app)
    released = []
    monkeypatch.setattr(guard_client, 'call', lambda path, **kwargs: released.extend(kwargs.get('release', [])) or {})
    with app.app_context():
        target = Battle(title='Other fair battle', mode='cooperative', status='lobby_open', invite_code='GUARD-OTHER')
        # A normal teacher owns both the independent lobbies.
        target.created_by = User.query.filter_by(role='teacher').first().id
        db.session.add(target)
        db.session.flush()
        user = db.session.get(User, UUID(students[0][1]['id']))
        restriction = str(uuid4())
        db.session.add(BattleGuardBinding(battle_id=target.id, user_id=user.id, restriction_id=restriction,
            device_id=str(uuid4()), router_id=str(uuid4()), released=False))
        attempt = BattleGuardAttempt(id=uuid4(), battle_id=target.id, user_id=user.id, proof_ids=[restriction], released=False)
        db.session.add(attempt)
        db.session.commit()
        g.guard_admission_attempt = str(attempt.id)
        _, error = invites_service.admit(user, code=target.invite_code)
        assert error[1] == 409
        assert BattleGuardBinding.query.filter_by(battle_id=target.id).count() == 0
        assert released == [restriction]



def test_teacher_can_heal_and_revive_defeat_without_resetting_progress(app):
    from datetime import datetime, timezone
    from app.extensions import db
    from app.models import Battle, BattleGuardBinding, CooperativeGame, Match, MatchParticipant, Room
    from app.services import cooperative_service, guard_client
    from unittest.mock import patch
    teacher, bid, tasks, students = setup_game(app)
    client = students[0][0]
    route = f'/api/v1/battles/{bid}/cooperative'
    accept(app, client, bid, tasks[0])
    state = client.get(route).json
    reward = state['reward']
    x, y = build_cell(state['world'])
    assert client.post(route+'/towers', json={'reward_id': reward['id'], 'type': 'rapid', 'x': x, 'y': y}).status_code == 200
    assert client.post(route+'/base/restore').status_code == 403
    with app.app_context():
        game = db.session.get(CooperativeGame, UUID(bid))
        game.world = {**game.world, 'base_hp': 35}
        db.session.commit()
    healed = teacher.post(route+'/base/restore')
    assert healed.status_code == 200 and healed.json['world']['base_hp'] == 100
    assert healed.json['status'] == 'running'
    lease = str(uuid4())
    with app.app_context():
        battle = db.session.get(Battle, UUID(bid))
        battle.fair_mode, battle.guard_room_id, battle.guard_actor_id = True, str(uuid4()), 99
        game = db.session.get(CooperativeGame, UUID(bid))
        world = deepcopy(game.world)
        world.update(phase='lost', base_hp=0, wave=1, started_at=0., ends_at=300., quota=4, spawned=4)
        world['barriers'][0]['hp'] = 0
        game.world = world
        db.session.add(BattleGuardBinding(battle_id=UUID(bid), user_id=UUID(students[0][1]['id']),
            restriction_id=lease, device_id=str(uuid4()), router_id=str(uuid4()), released=False))
        cooperative_service.finish_if_needed(battle, game)
        db.session.commit()
        assert Match.query.filter_by(room_id=game.room_id, finished_at=None).count() == 0
    released = []
    with patch.object(guard_client, 'call', side_effect=lambda path, **kw: released.extend(kw.get('release', [])) or {}):
        revived = teacher.post(route+'/base/restore')
    assert revived.status_code == 200, revived.json
    state = revived.json
    assert state['status'] == 'stopped' and state['world']['phase'] == 'wave'
    assert state['world']['base_hp'] == 100 and len(state['world']['towers']) == 1
    assert state['world']['wave'] == 1 and state['participants'][0]['solved'] == 1
    assert state['world']['barriers'][0]['hp'] == 0
    assert lease in released
    with app.app_context():
        battle = db.session.get(Battle, UUID(bid))
        assert battle.fair_mode and battle.finished_at is None
        game = db.session.get(CooperativeGame, UUID(bid))
        assert db.session.get(Room, game.room_id).status == 'paused'
        assert Match.query.filter_by(room_id=game.room_id, finished_at=None).count() == 3
        assert all(p.result_type is None and p.place is None for p in MatchParticipant.query.all())
        assert BattleGuardBinding.query.count() == 0
    assert teacher.post(f'/api/v1/battles/{bid}/start').status_code == 200
    # Honest mode requires a fresh device proof after resuming, rather than restoring an old lease.
    with patch.object(guard_client, 'call', return_value={'state': 'ready', 'items': [
            {'id': str(uuid4()), 'url': 'https://guard-lan.test/proof', 'token': 'token'}]}):
        assert client.get(route).status_code == 428


def test_restore_settles_a_fatal_tick_and_does_not_revive_a_teacher_finish(app):
    from datetime import datetime, timedelta, timezone
    from app.extensions import db
    from app.models import CooperativeGame
    teacher, bid, _, students = setup_game(app)
    route = f'/api/v1/battles/{bid}/cooperative'
    with app.app_context():
        game = db.session.get(CooperativeGame, UUID(bid))
        world = deepcopy(game.world)
        from app.services import cooperative_engine as engine
        engine.start_wave(world)
        world.update(base_hp=1, spawned=world['quota'])
        world['enemies'] = [dict(id=100, lane=0, distance=len(world['paths'][0])-1.1,
            x=10., y=6., angle=0., hp=40, max_hp=40, speed=1., kind='crawler', hit_at=-10)]
        game.world = world
        game.last_tick_at = datetime.now(timezone.utc)-timedelta(seconds=1)
        db.session.commit()
    revived = teacher.post(route+'/base/restore')
    assert revived.status_code == 200 and revived.json['status'] == 'stopped'
    assert revived.json['world']['base_hp'] == 100
    teacher.post(f'/api/v1/battles/{bid}/finish')
    assert teacher.post(route+'/base/restore').status_code == 409


def test_teacher_can_adjust_preparation_and_current_or_future_intermission(app):
    from datetime import datetime, timezone
    from app.extensions import db
    from app.models import CooperativeGame
    teacher, bid, tasks, students = setup_game(app)
    route = f'/api/v1/battles/{bid}/cooperative/waves/timing'
    assert students[0][0].post(route, json={'pause_seconds': 120}).status_code == 403
    for data in ({}, {'pause_seconds': True}, {'pause_seconds': 19}, {'pause_seconds': 601},
                 {'preparation_seconds': 601}, {'preparation_seconds': 29}):
        assert teacher.post(route, json=data).status_code == 400
    assert teacher.post(route, json={'pause_seconds': 600}).json['world']['wave_pause_seconds'] == 600
    assert teacher.post(route, json={'pause_seconds': 120, 'preparation_seconds': 300}).status_code == 200
    accept(app, students[0][0], bid, tasks[0])
    accept(app, students[1][0], bid, tasks[0])
    changed = teacher.post(route, json={'preparation_seconds': 600}).json['world']
    assert 599 < changed['next_wave_at']-changed['time'] <= 600
    with app.app_context():
        game = db.session.get(CooperativeGame, UUID(bid))
        world = deepcopy(game.world)
        world.update(phase='intermission', wave=1, started_at=0., time=80., wave_started_at=0.,
                     wave_cleared_at=40., next_wave_at=160., ends_at=300.)
        game.world, game.last_tick_at = world, datetime.now(timezone.utc)
        db.session.commit()
    assert teacher.post(route, json={'preparation_seconds': 60}).status_code == 409
    changed = teacher.post(route, json={'pause_seconds': 180}).json['world']
    assert changed['next_wave_at'] == 220
    changed = teacher.post(route, json={'pause_seconds': 20}).json['world']
    assert changed['next_wave_at'] == 90  # Opening start-to-start minimum.
    teacher.post(f'/api/v1/battles/{bid}/cooperative/waves/start')
    active = students[0][0].get(f'/api/v1/battles/{bid}/cooperative').json['world']
    changed = teacher.post(route, json={'pause_seconds': 100}).json['world']
    assert changed['wave_health'] == active['wave_health']
    assert changed['wave_units'] == active['wave_units']


def test_same_solver_cannot_trigger_two_student_preparation_and_solo_can(app):
    teacher, bid, tasks, students = setup_game(app)
    client = students[0][0]
    accept(app, client, bid, tasks[0])
    route = f'/api/v1/battles/{bid}/cooperative'
    state = client.get(route).json
    x, y = build_cell(state['world'])
    assert client.post(route+'/towers', json={'reward_id': state['reward']['id'], 'type': 'rapid', 'x': x, 'y': y}).status_code == 200
    accept(app, client, bid, tasks[1])
    assert client.get(route).json['world']['phase'] == 'preparing'
    # The engine uses one accepted player when the match starts with one participant.
    from app.services import cooperative_engine as engine
    world = engine.new_world(1, 1800)
    engine.begin_countdown(world, 1)
    assert world['phase'] == 'countdown' and world['next_wave_at'] == 180


def test_student_can_finish_after_defeat_with_report_and_no_game_reward(app):
    from app.extensions import db
    from app.models import Battle, CooperativeGame
    from app.services import cooperative_service
    teacher, bid, tasks, students = setup_game(app)
    client = students[0][0]
    route = f'/api/v1/battles/{bid}/cooperative'
    # Keep an unplaced reward: it must not block completing another task after defeat.
    accept(app, client, bid, tasks[0])
    with app.app_context():
        game = db.session.get(CooperativeGame, UUID(bid))
        game.world = {**game.world, 'phase': 'lost', 'base_hp': 0}
        cooperative_service.finish_if_needed(db.session.get(Battle, UUID(bid)), game)
        db.session.commit()
    state = client.get(route).json
    assert state['can_submit'] and not state['can_play']
    x, y = build_cell(state['world'])
    assert client.post(route+'/towers', json={'reward_id': state['reward']['id'], 'type': 'rapid', 'x': x, 'y': y}).status_code == 409
    accept(app, client, bid, tasks[1])
    state = client.get(route).json
    task = next(t for t in state['tasks'] if t['id'] == tasks[1])
    assert task['accepted_after_finish'] and not task['solved']
    assert task['solved_by'] == [{'user_id': students[0][1]['id'], 'name': 'Player 0'}]
    assert state['world']['phase'] == 'lost' and state['world']['base_hp'] == 0
    assert state['participants'][0]['solved'] == 1
    assert client.post(route+f'/tasks/{tasks[1]}/submit', json={'language': 'python', 'source_code': 'print(2)'}).status_code == 409
    report = client.get(route+f'/tasks/{tasks[1]}/submissions').json[0]
    assert report['verdict'] == 'accepted' and report['accepted_after_cooperative_finish']
    client.post(f'/api/v1/battles/{bid}/queue/leave')
    assert client.post(route+f'/tasks/{tasks[2]}/submit', json={'language': 'python', 'source_code': 'print(2)'}).status_code == 403


@pytest.mark.parametrize('revive_before_callback', [True, False])
def test_practice_never_earns_a_tower_and_keeps_its_label_after_revival(app, revive_before_callback):
    from app.extensions import db
    from app.models import Battle, CooperativeGame, CooperativeReward, Submission
    from app.services import cooperative_service, cooperative_engine
    teacher, bid, tasks, students = setup_game(app)
    client = students[0][0]
    route = f'/api/v1/battles/{bid}/cooperative'
    with app.app_context():
        game = db.session.get(CooperativeGame, UUID(bid))
        world = deepcopy(game.world)
        cooperative_engine.start_wave(world)
        world.update(phase='lost', base_hp=0)
        game.world = world
        cooperative_service.finish_if_needed(db.session.get(Battle, UUID(bid)), game)
        db.session.commit()
    sent = client.post(route+f'/tasks/{tasks[0]}/submit', json={'language': 'python', 'source_code': 'print(2)'})
    assert sent.status_code == 202
    sid = sent.json['submission_id']
    callback = {'callback_id': sid, 'job_id': sid, 'status': 'success', 'points': 2, 'max_points': 2}
    if revive_before_callback:
        assert teacher.post(route+'/base/restore').status_code == 200
    assert app.test_client().post('/api/v1/integrations/geekpaste/callback', json=callback).status_code == 200
    if not revive_before_callback:
        assert teacher.post(route+'/base/restore').status_code == 200
    assert app.test_client().post('/api/v1/integrations/geekpaste/callback', json=callback).status_code == 200
    with app.app_context():
        assert db.session.get(Submission, UUID(sid)).cooperative_practice
        assert CooperativeReward.query.count() == 0
    history = client.get(route+f'/tasks/{tasks[0]}/submissions').json
    assert history[0]['accepted_after_cooperative_finish']
    cloned = teacher.post(f'/api/v1/battles/{bid}/submissions/{sid}/recheck')
    assert cloned.status_code == 202
    clone_id = cloned.json['submission_id']
    callback.update(callback_id=clone_id, job_id=clone_id)
    assert app.test_client().post('/api/v1/integrations/geekpaste/callback', json=callback).status_code == 200
    with app.app_context():
        assert db.session.get(Submission, UUID(clone_id)).cooperative_practice
        assert CooperativeReward.query.count() == 0



def test_teacher_difficulty_scales_only_future_waves_and_keeps_automatic_budget(app):
    from app.extensions import db
    from app.models import CooperativeGame
    teacher, bid, _, students = setup_game(app)
    route = f'/api/v1/battles/{bid}/cooperative'
    assert students[0][0].post(route+'/waves/difficulty', json={'percent': 50}).status_code == 403
    for value in (None, True, 24, 301, '50', 50.5):
        assert teacher.post(route+'/waves/difficulty', json={'percent': value}).status_code == 400
    current = teacher.post(route+'/waves/start').json['world']
    assert current['wave_difficulty_percent'] == 100
    changed = teacher.post(route+'/waves/difficulty', json={'percent': 25}).json['world']
    assert changed['wave_health'] == current['wave_health']
    assert changed['wave_units'] == current['wave_units']
    assert changed['wave_difficulty_percent'] == 100
    assert students[0][0].get(route).json['world']['difficulty_percent'] == 25
    with app.app_context():
        game = db.session.get(CooperativeGame, UUID(bid))
        game.world = {**game.world, 'phase': 'intermission', 'enemies': [], 'spawned': game.world['quota'], 'next_wave_at': game.world['time']+60}
        db.session.commit()
    next_wave = teacher.post(route+'/waves/start').json['world']
    assert next_wave['wave'] == 2 and next_wave['wave_difficulty_percent'] == 25
    assert sum(next_wave['wave_health']) == 60
    assert next_wave['adaptive']['wave_budget'] == 240
    # The unspawned monsters in this wave also keep the frozen 25% health.
    from app.services import cooperative_engine as engine
    before = next_wave['wave_health'][:]
    next_wave['difficulty_percent'] = 300
    next_wave['enemies'] = []; next_wave['spawned'] = 0
    for _ in range(next_wave['quota']):
        engine.spawn(next_wave)
    assert [enemy['hp'] for enemy in next_wave['enemies']] == before
    teacher.post(f'/api/v1/battles/{bid}/finish')
    assert teacher.post(route+'/waves/difficulty', json={'percent': 200}).status_code == 409


@pytest.mark.parametrize('lane', [0, 1, 2])
def test_two_starting_barriers_stop_monsters_until_destroyed_and_survive_save(lane):
    import json
    from app.services import cooperative_engine as engine
    world = engine.new_world(6, 300)
    assert len(world['barriers']) == 6
    first, second = [b for b in world['barriers'] if b['lane'] == lane]
    assert 0 < first['distance'] < second['distance'] < len(world['paths'][lane])-1
    engine.start_wave(world)
    world['spawned'] = world['quota']
    enemy = dict(id=100, lane=lane, distance=first['distance']-1., speed=1., kind='heavy', hp=500,
                 max_hp=500, x=0., y=0., angle=0., hit_at=-10)
    world['enemies'] = [enemy]
    engine.advance(world, 1)
    assert enemy['blocked'] and enemy['distance'] == pytest.approx(first['distance']-.65)
    assert first['hp'] == 280 and second['hp'] == 300 and world['base_hp'] == 100
    # Persistence keeps the same damaged objects; a new wave does not replenish them.
    saved = json.loads(json.dumps(world))
    assert saved['barriers'] == world['barriers']
    first['hp'] = 20
    enemy['attack_ready_at'] = world['time']
    engine.advance(world, .1)
    assert first['hp'] == 0
    engine.advance(world, .2)
    assert enemy['distance'] > first['distance']-.65
    enemy['distance'] = second['distance']-1.
    engine.advance(world, 1)
    assert enemy['blocked'] and second['hp'] == 280
    second['hp'] = 20
    enemy['attack_ready_at'] = world['time']
    engine.advance(world, .1)
    assert second['hp'] == 0
    engine.advance(world, 50)
    assert world['base_hp'] == 90  # Only after passing both barricades.
    engine.start_wave(world)
    assert first['hp'] == second['hp'] == 0


def test_towers_can_kill_blocked_monsters_without_barricade_damage_scoring():
    from app.services import cooperative_engine as engine
    world = engine.new_world(6, 300)
    engine.start_wave(world)
    world['spawned'] = world['quota']
    barrier = world['barriers'][0]
    enemy = dict(id=100, lane=0, distance=barrier['distance']-.7, speed=1., kind='crawler', hp=40,
                 max_hp=40, x=0., y=0., angle=0., hit_at=-10)
    world['enemies'] = [enemy]
    x, y = build_cell(world, near=world['paths'][0][barrier['distance']])
    world['towers'] = [dict(id='tower', owner_id='u', x=x, y=y, type='rapid', level=1, damage=0, ready_at=0)]
    engine.advance(world, 8)
    assert not world['enemies'] and world['base_hp'] == 100
    assert world['towers'][0]['damage'] == 40
    assert 0 < barrier['hp'] < barrier['max_hp']
