from copy import deepcopy
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from uuid import UUID, uuid4

import pytest

from test_cooperative import setup_game


def test_wave_budgets_are_frozen_bounded_and_follow_task_pace(app):
    from app.services.cooperative_engine import new_world, start_wave, spawn
    world = new_world(6, 1800)
    world.pop('opening')  # Saved natural-v2 matches retain their calibrated opening.
    start_wave(world)
    baseline = sum(world['wave_health'])
    assert world['quota'] == 12
    world['time'] = 60
    start_wave(world)
    assert sum(world['wave_health']) == baseline
    slow = deepcopy(world)
    slow['adaptive']['seconds_per_unit'] = 900
    world['adaptive']['seconds_per_unit'] = 60
    for now in range(120, 721, 60):
        for w in [slow, world]:
            old = sum(w['wave_health'])
            w['time'] = w['adaptive']['last_solution_time'] = now
            start_wave(w)
            assert .85 * old <= sum(w['wave_health']) <= 1.15 * old
    assert sum(world['wave_health']) > sum(slow['wave_health']) * 1.5
    plan = world['wave_health'][:]
    world['adaptive']['seconds_per_unit'] = 900
    for _ in range(world['quota']):
        spawn(world)
    assert [e['max_hp'] for e in world['enemies']] == plan
    assert {e['lane'] for e in world['enemies'] if e['kind'] == 'heavy'} == {0, 1, 2}
    # Stopping submissions no longer softens a new game's pressure.
    world['time'] += 5000
    before = sum(plan)
    start_wave(world)
    assert before * 1.02 < sum(world['wave_health']) <= before * 1.15
    assert world['quota'] <= 90


def test_gentle_opening_freezes_lanes_and_preserves_old_countdown(app):
    from app.services import cooperative_engine as engine
    world = engine.new_world(12, 1800)
    engine.begin_countdown(world, 1)
    assert world['phase'] == 'preparing'
    engine.begin_countdown(world, 2)
    assert world['next_wave_at'] == 180
    engine.advance(world, 179)
    assert world['phase'] == 'countdown' and not world['enemies']
    engine.advance(world, 1)
    assert world['wave'] == 1 and sum(world['wave_health']) == 160
    for number, expected in enumerate(([0], [1], [2], [0, 1], [1, 2], [0, 1, 2]), 1):
        if number > 1:
            world['time'] += 90
            engine.start_wave(world)
        assert world['wave_lanes'] == expected
        preview = world['next_wave_lanes'][:]
        world['opening'] = 'future-profile'  # A running wave has its own frozen lanes.
        world['enemies'] = []
        world['spawned'] = 0
        for _ in range(world['quota']):
            engine.spawn(world)
        assert set(e['lane'] for e in world['enemies']) == set(expected)
        assert world['next_wave_lanes'] == preview
        world['opening'] = 'single-lane-v1'
    old = engine.new_world(6, 1800)
    old.pop('opening')
    old.pop('preparation_seconds')
    old.pop('preparation_required')
    engine.begin_countdown(old)
    assert old['next_wave_at'] == 45


@pytest.mark.parametrize('kind', ['rapid', 'sniper', 'artillery'])
def test_first_wave_can_be_defended_by_one_level_one_tower(app, kind):
    from app.services import cooperative_engine as engine
    world = engine.new_world(12, 1800)
    world['towers'] = [dict(id='tower', owner_id='u', x=6, y=2, type=kind, level=1, damage=0, ready_at=0)]
    engine.start_wave(world)
    assert world['quota'] == 4 and {u['kind'] for u in world['wave_units']} == {'crawler'}
    engine.advance(world, 80)
    assert world['phase'] == 'intermission' and world['base_hp'] == 100
    assert world['kills'] == 4 and world['towers'][0]['damage'] == 160
    assert world['next_wave_at'] >= 90
    assert world['next_wave_at'] >= world['time']


def test_upgrade_keeps_old_wave_and_limits_next_change(app):
    from app.services.cooperative_engine import new_world, spawn, start_wave
    from app.services.cooperative_adaptation import health_weights
    world = new_world(6, 1800)
    world.pop('balance')
    world.pop('tower_types')
    world.update(wave=9, quota=36, phase='wave', started_at=0, time=500)
    spawn(world)
    assert world['enemies'][0]['max_hp'] == round(90 * 1.22 ** 8)
    old = sum(round(h * 1.22 ** 8) for h in health_weights(36))
    start_wave(world)
    assert .85 * old <= sum(world['wave_health']) <= 1.15 * old


def test_natural_profile_freezes_weapons_and_composition_and_gives_clearance_time(app):
    from app.services import cooperative_engine as engine
    world = engine.new_world(6, 1800)
    assert engine.tower_stats('sniper', 1, world) == {'damage': 100, 'speed': .2, 'range': 4.4}
    legacy = deepcopy(world)
    legacy.pop('tower_types')
    assert engine.tower_stats('sniper', 1, legacy)['speed'] == .7
    engine.start_wave(world)
    for now in range(60, 1201, 60):
        world['time'] = now
        engine.start_wave(world)
    world['time'] = 1260
    engine.start_wave(world)
    plan = deepcopy(world['wave_units'])
    hp = world['wave_health'][:]
    world['adaptive']['seconds_per_unit'] = 900
    for _ in range(world['quota']):
        engine.spawn(world)
    assert [(e['kind'], e['speed'], e['max_hp']) for e in world['enemies']] == [(u['kind'], u['speed'], h) for u, h in zip(plan, hp)]
    world['enemies'] = []
    engine.advance(world, .1)
    assert world['phase'] == 'intermission'
    assert world['next_wave_at'] >= world['wave_started_at'] + 60
    assert world['next_wave_at'] >= world['time'] + 20


def test_estimates_first_three_distinct_students_and_unknown_levels(app):
    from app.services.cooperative_adaptation import estimates
    matches = [SimpleNamespace(id='a', task_id='a', task_snapshot={'difficulty': 'easy'}),
               SimpleNamespace(id='b', task_id='b', task_snapshot={'difficulty': 'hard'})]
    now = datetime.now(timezone.utc)
    samples = [SimpleNamespace(match_id='a', student_id=str(i), accepted_seconds=s,
                              accepted_submitted_at=now + timedelta(seconds=i))
               for i, s in enumerate([20, 180, 240, 1])]
    pace, tasks = estimates(matches, samples[:1])
    assert pace == 60 and tasks[0]['samples'] == 1
    pace, tasks = estimates(matches, samples)
    assert pace == 180 and tasks[0]['estimated_seconds'] == 180
    assert tasks[1]['estimated_seconds'] == 540 and tasks[1]['samples'] == 0
    assert estimates(matches, [])[0] == 180


@pytest.fixture
def session(app, monkeypatch):
    from app.extensions import db
    from app.models import CooperativeGame
    from app.services import cooperative_study
    teacher, bid, tasks, students = setup_game(app)
    now = [datetime.now(timezone.utc)]
    origin = now[0]
    monkeypatch.setattr(cooperative_study, 'utcnow', lambda: now[0])
    with app.app_context():
        db.session.get(CooperativeGame, UUID(bid)).last_tick_at = origin
        db.session.commit()
    client, user = students[0]
    cid = str(uuid4())
    seq = [0]

    def advance_ticks(seconds):
        from app.services import cooperative_service, rooms_service
        with app.app_context():
            game = db.session.get(CooperativeGame, UUID(bid))
            tick_at = rooms_service._as_utc(game.last_tick_at)
            target = origin + timedelta(seconds=seconds)
            while tick_at < target:
                tick_at = min(target, tick_at + timedelta(seconds=1))
                cooperative_service.tick(bid, now=tick_at)

    def focus(seconds, task=0, client_id=cid, sequence=None, activate=True):
        advance_ticks(seconds)
        now[0] = origin + timedelta(seconds=seconds)
        seq[0] += 1
        return client.post(f'/api/v1/battles/{bid}/cooperative/study', json={
            'client_id': client_id, 'sequence': sequence or seq[0],
            'task_id': tasks[task] if task is not None else None, 'activate': activate})

    def send(seconds, task=0):
        advance_ticks(seconds)
        now[0] = origin + timedelta(seconds=seconds)
        response = client.post(f'/api/v1/battles/{bid}/cooperative/tasks/{tasks[task]}/submit',
                               json={'language': 'python', 'source_code': 'print(2)'})
        assert response.status_code == 202, response.json
        return response.json['submission_id']

    def result(sid, seconds, accepted=True):
        now[0] = origin + timedelta(seconds=seconds)
        response = app.test_client().post('/api/v1/integrations/geekpaste/callback', json={
            'callback_id': sid, 'job_id': sid, 'status': 'success' if accepted else 'failed',
            'points': 2 if accepted else 0, 'max_points': 2})
        assert response.status_code == 200, response.json

    return SimpleNamespace(teacher=teacher, bid=bid, tasks=tasks, students=students,
                           focus=focus, send=send, result=result, origin=origin, now=now)


def test_switches_checker_wait_and_callback_delay_do_not_distort_sample(app, session):
    from app.models import CooperativeTaskStudy as Study, CooperativeSubmissionTiming as Timing, Match
    s = session
    assert s.focus(0).status_code == 200
    s.focus(20)
    s.focus(30, 2)  # 30 seconds on easy, then 20 seconds on hard.
    s.focus(50)
    sid = s.send(60)
    # The checker takes 60 seconds. Work on another task must still count.
    s.focus(70, 2)
    s.focus(90, 2)
    s.focus(110, 2)
    s.result(sid, 120, accepted=False)
    s.focus(120)
    s.focus(140)
    accepted = s.send(150)
    s.focus(170)
    s.focus(190)
    s.result(accepted, 200)
    s.result(accepted, 201)  # Redelivery must not change the sample.
    with app.app_context():
        user_id = UUID(s.students[0][1]['id'])
        matches = {str(m.task_id): m for m in Match.query.all()}
        easy = Study.query.filter_by(match_id=matches[s.tasks[0]].id, student_id=user_id).one()
        hard = Study.query.filter_by(match_id=matches[s.tasks[2]].id, student_id=user_id).one()
        assert easy.accepted_seconds == pytest.approx(70)  # 30+10+30; both waits excluded.
        assert hard.active_seconds == pytest.approx(70)  # 20+50, even while easy is checking.
        assert Timing.query.filter_by(submission_id=UUID(accepted)).one().active_seconds == pytest.approx(70)
    student_state = s.students[0][0].get(f'/api/v1/battles/{s.bid}/cooperative').json
    teacher_state = s.teacher.get(f'/api/v1/battles/{s.bid}/cooperative').json
    assert 'adaptation' not in student_state
    assert next(t for t in teacher_state['adaptation']['tasks'] if t['task_id'] == s.tasks[0])['samples'] == 1
    assert 'active_seconds' not in str(student_state) and 'student_id' not in str(student_state['world'])


def test_unknown_history_and_lost_lease_are_not_fast_samples(app, session):
    from app.models import CooperativeTaskStudy as Study
    s = session
    s.focus(0)
    s.focus(100)  # An unexplained gap invalidates the measurement, not a 30s solution.
    s.focus(120)
    sid = s.send(120)
    s.result(sid, 130)
    # A participant who never opened the solving view also gives no timing sample.
    other = s.students[1][0]
    response = other.post(f'/api/v1/battles/{s.bid}/cooperative/tasks/{s.tasks[1]}/submit',
                          json={'language': 'python', 'source_code': 'print(2)'})
    s.result(response.json['submission_id'], 140)
    with app.app_context():
        assert Study.query.count() == 2
        assert all(row.accepted_seconds is None for row in Study.query.all())


def test_pause_leave_and_multiple_tabs(app, session):
    from app.extensions import db
    from app.models import CooperativeTaskStudy as Study, CooperativeGame, CooperativeStudyFocus as Focus
    s = session
    s.focus(0)
    s.focus(20)
    s.focus(25, 2, sequence=1)  # Reordered old selection is ignored.
    other_tab = str(uuid4())
    s.focus(25, 2, client_id=other_tab, activate=False)  # Background tab cannot take over.
    with app.app_context():
        assert Study.query.count() == 1
    s.focus(25, 2, client_id=other_tab)  # Explicit selection takes ownership.
    s.focus(30, None, activate=False)  # Old tab cannot clear the new selection.
    s.focus(40, 2, client_id=other_tab, activate=False)
    assert s.teacher.post(f'/api/v1/battles/{s.bid}/stop').status_code == 200
    with app.app_context():
        rows = Study.query.order_by(Study.active_seconds).all()
        assert sorted(row.active_seconds for row in rows) == [15, 25]
        assert Focus.query.one().match_id is None
    s.now[0] = s.origin + timedelta(seconds=1000)
    assert s.teacher.post(f'/api/v1/battles/{s.bid}/start').status_code == 200
    # Resume in the same logical clock, after a long wall-clock pause.
    with app.app_context():
        db.session.get(CooperativeGame, UUID(s.bid)).last_tick_at = s.now[0]
        db.session.commit()
    s.focus(1000)
    s.focus(1020)
    assert s.students[0][0].post(f'/api/v1/battles/{s.bid}/queue/leave').status_code == 200
    with app.app_context():
        assert sorted(row.active_seconds for row in Study.query.all()) == [15, 45]
        assert Focus.query.one().match_id is None


def test_study_rejects_foreign_tasks_invalid_input_and_nonparticipants(app, session):
    s = session
    client = s.students[0][0]
    route = f'/api/v1/battles/{s.bid}/cooperative/study'
    body = {'client_id': str(uuid4()), 'sequence': 1, 'activate': True, 'task_id': str(uuid4())}
    assert client.post(route, json=body).status_code == 404
    assert client.post(route, json={**body, 'sequence': True}).status_code == 400
    assert client.post(route, json={**body, 'client_id': 'invalid'}).status_code == 400
    assert s.teacher.post(route, json={**body, 'task_id': s.tasks[0]}).status_code == 403


def test_timing_is_committed_before_synchronous_callback_and_deleted_with_game(app, session, monkeypatch):
    from app.models import CooperativeTaskStudy as Study, CooperativeSubmissionTiming as Timing, CooperativeStudyFocus as Focus
    from app.services import rooms_service
    s = session
    s.focus(0)
    s.focus(20)

    def immediate_checker(**kwargs):
        # The external checker can call back before its submit HTTP request returns.
        s.result(kwargs['callback_id'], 50)
        return {'job_id': kwargs['callback_id']}

    monkeypatch.setattr(rooms_service, 'submit_for_check', immediate_checker)
    s.send(30)
    with app.app_context():
        assert Study.query.one().accepted_seconds == 30
        assert Timing.query.one().active_seconds == 30
    assert s.teacher.post(f'/api/v1/battles/{s.bid}/finish').status_code == 200
    assert s.teacher.delete(f'/api/v1/battles/{s.bid}').status_code == 200
    with app.app_context():
        assert Study.query.count() == Timing.query.count() == Focus.query.count() == 0


def test_submission_report_keeps_test_verdicts_but_hides_private_data(app, session):
    s = session
    sid = s.send(30)
    response = app.test_client().post('/api/v1/integrations/geekpaste/callback', json={
        'callback_id': sid, 'job_id': sid, 'status': 'success', 'points': 1, 'max_points': 2,
        'details': [{'ok': False, 'got': '3'}, {'ok': True, 'got': 'SECRET_OUTPUT', 'error': 'SECRET_ERROR'}]})
    assert response.status_code == 200
    task = next(t for t in s.students[0][0].get(f'/api/v1/battles/{s.bid}/cooperative').json['tasks'] if t['id'] == s.tasks[0])
    report = task['submission']['tests']
    assert report[0] == {'number': 1, 'hidden': False, 'passed': False, 'input': '1', 'expected': '2', 'actual': '3'}
    assert report[1] == {'number': 2, 'hidden': True, 'passed': True}
    assert 'SECRET' not in str(task)


def test_checker_delay_is_private_bounded_and_excludes_pauses(app):
    from app.extensions import db
    from app.models import Battle, CooperativeGame, CooperativeSubmissionTiming, Submission
    from app.services import cooperative_study
    teacher, bid, tasks, students = setup_game(app)
    client = students[0][0]
    response = client.post(f'/api/v1/battles/{bid}/cooperative/tasks/{tasks[0]}/submit',
        json={'language': 'python', 'source_code': 'print(2)'})
    sid = UUID(response.json['submission_id'])
    with app.app_context():
        game = db.session.get(CooperativeGame, UUID(bid))
        battle = db.session.get(Battle, UUID(bid))
        submission = db.session.get(Submission, sid)
        now = datetime.now(timezone.utc)
        submission.created_at = now - timedelta(seconds=300)
        timing = db.session.get(CooperativeSubmissionTiming, sid)
        timing.game_clock = 0
        game.world = {**game.world, 'time': 300.}
        game.last_tick_at = now
        cooperative_study.record_checker_delay(game, battle, submission, now=now)
        assert game.checker_delays == [120.]
        assert game.world['adaptive']['battle_seconds_per_unit'] == 258
        assert 'checker_delays' not in game.world
        # A pause breaks equality of elapsed game time and elapsed wall time.
        timing.game_clock = 200
        cooperative_study.record_checker_delay(game, battle, submission, now=now)
        assert game.checker_delays == [120.]
        game.world = {**game.world, 'balance': 'natural-v1'}
        timing.game_clock = 0
        cooperative_study.record_checker_delay(game, battle, submission, now=now)
        assert game.world['adaptive']['battle_seconds_per_unit'] == 180
