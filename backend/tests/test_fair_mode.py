from datetime import datetime, timedelta, timezone
from uuid import UUID, uuid4

import pytest

from test_flow import login_dev


@pytest.fixture
def fair(app, monkeypatch):
    from app.services import guard_client
    teacher, student = app.test_client(), app.test_client()
    login_dev(teacher, '2', 'Teacher', 'teacher')
    user = login_dev(student, '4', 'Student', 'student')
    calls, used = [], set()
    state = {'failure': None, 'pending': False, 'evidence': {}}

    def guard(path, actor_id=None, **payload):
        calls.append((path, actor_id, payload))
        if state['failure']:
            raise guard_client.GuardUnavailable(state['failure'])
        if path == 'rooms':
            return {'items': [{'id': 'room-a', 'name': '409'}]}
        if path == 'proofs/start':
            return {'state': 'ready', 'items': [{'id': str(uuid4()), 'token': 'one-use',
                                                'url': 'https://lan.example/v1/browser-proof'}]}
        if path == 'proofs/consume':
            if state['pending']:
                raise guard_client.GuardUnavailable('restriction_pending')
            if payload['proof_id'] in used:
                raise guard_client.GuardUnavailable('proof_not_ready')
            used.add(payload['proof_id'])
            at = datetime.now(timezone.utc).isoformat()
            expected = payload['restriction']
            return {'user_id': payload['user_id'], 'authorized': True, 'method': 'browser_lan_proof',
                    'restriction_id': expected.get('id', 'restriction-one'), 'device_id': 'device-a',
                    'router_id': 'router-a', 'session_id': 'session-a', 'proved_at': at, 'last_confirmed_at': at,
                    **state['evidence']}
        return {'ok': True}

    monkeypatch.setattr(guard_client, 'call', guard)
    battle = teacher.post('/api/v1/battles', json={'title': 'Fair'}).json['id']
    assert teacher.put(f'/api/v1/battles/{battle}/invite', json={'code': 'FAIR123'}).status_code == 200
    configured = teacher.put(f'/api/v1/battles/{battle}/fair-mode', json={'fair_mode': True, 'guard_room_id': 'room-a', 'actor_id': 999})
    assert configured.status_code == 200, configured.json
    assert teacher.post(f'/api/v1/battles/{battle}/open-lobby').status_code == 200
    return teacher, student, user, battle, calls, state


def proof_headers(response):
    assert response.status_code == 428, response.json
    proof = response.json['guard_proof']
    return {'X-Guard-Ticket': proof['ticket'], 'X-Guard-Proofs': ','.join(p['id'] for p in proof['items'])}


def join(student):
    body = {'code': 'FAIR123'}
    headers = proof_headers(student.post('/api/v1/battles/join', json=body))
    response = student.post('/api/v1/battles/join', json=body, headers=headers)
    assert response.status_code == 200, response.json
    return headers


def test_join_requires_fresh_one_use_proof_bound_to_operation_and_browser(app, fair):
    from app.extensions import db
    from app.models import BattleMember, BattleGuardBinding
    teacher, student, user, battle, calls, state = fair
    headers = proof_headers(student.post('/api/v1/battles/join', json={'code': 'FAIR123'}))
    with app.app_context():
        assert db.session.get(BattleMember, (UUID(battle), UUID(user['id']))) is None
    # A ticket cannot authorize a different URL or a different browser session.
    assert student.post(f'/api/v1/battles/{battle}/queue/join', json={'code': 'FAIR123'}, headers=headers).status_code == 403
    other_browser = app.test_client()
    login_dev(other_browser, '4', 'Student', 'student')
    assert other_browser.post('/api/v1/battles/join', json={'code': 'FAIR123'}, headers=headers).status_code == 403
    assert student.post('/api/v1/battles/join', json={'code': 'FAIR123'}, headers=headers).status_code == 200
    assert student.post('/api/v1/battles/join', json={'code': 'FAIR123'}, headers=headers).status_code == 403
    with app.app_context():
        binding = db.session.get(BattleGuardBinding, (UUID(battle), UUID(user['id'])))
        assert (binding.device_id, binding.router_id) == ('device-a', 'router-a')
    assert all(actor == 2 for path, actor, payload in calls if path in {'rooms', 'proofs/start', 'proofs/consume'})
    assert all(payload['user_id'] == 4 and payload['battle_id'] == battle for path, actor, payload in calls if path.startswith('proofs/'))


def test_current_members_and_reconnects_still_need_proofs(fair):
    teacher, student, user, battle, calls, state = fair
    join(student)
    for method, path in [('get', f'/battles/{battle}'), ('get', f'/battles/{battle}/queue'),
                         ('get', f'/battles/{battle}/my-room'), ('get', f'/me/results/{battle}'),
                         ('get', '/me/state'), ('post', f'/battles/{battle}/queue/ready'),
                         ('post', f'/battles/{battle}/queue/join')]:
        response = getattr(student, method)('/api/v1' + path)
        assert response.status_code == 428, (path, response.json)
        assert response.headers['Cache-Control'] == 'no-store'
    path = f'/api/v1/battles/{battle}'
    headers = proof_headers(student.get(path))
    assert student.get(path, headers=headers).status_code == 200
    assert calls[-1][2]['restriction'] == {'id': 'restriction-one', 'device_id': 'device-a', 'router_id': 'router-a'}
    assert teacher.get(path).status_code == 200


@pytest.mark.parametrize('failure', ['unavailable', 'enforcement_unavailable', 'different_device', 'exam_network_required'])
def test_guard_failure_never_admits_student(fair, failure):
    teacher, student, user, battle, calls, state = fair
    headers = proof_headers(student.post('/api/v1/battles/join', json={'code': 'FAIR123'}))
    state['failure'] = failure
    assert student.post('/api/v1/battles/join', json={'code': 'FAIR123'}, headers=headers).status_code >= 400
    state['failure'] = None
    assert teacher.get(f'/api/v1/battles/{battle}/queue').json['entries'] == []


@pytest.mark.parametrize('evidence', [
    {'user_id': 5}, {'authorized': False}, {'method': 'public_ip'}, {'restriction_id': None},
    {'proved_at': (datetime.now(timezone.utc) - timedelta(minutes=1)).isoformat()},
    {'last_confirmed_at': (datetime.now(timezone.utc) - timedelta(minutes=1)).isoformat()},
])
def test_untrusted_or_stale_evidence_is_rejected(fair, evidence):
    teacher, student, user, battle, calls, state = fair
    headers = proof_headers(student.post('/api/v1/battles/join', json={'code': 'FAIR123'}))
    state['evidence'] = evidence
    assert student.post('/api/v1/battles/join', json={'code': 'FAIR123'}, headers=headers).status_code == 403


def test_pending_policy_can_retry_same_proof_before_any_admission(fair):
    teacher, student, user, battle, calls, state = fair
    body = {'code': 'FAIR123'}
    headers = proof_headers(student.post('/api/v1/battles/join', json=body))
    state['pending'] = True
    response = student.post('/api/v1/battles/join', json=body, headers=headers)
    assert response.status_code == 409 and response.json['error']['code'] == 'guard_restriction_pending'
    assert teacher.get(f'/api/v1/battles/{battle}/queue').json['entries'] == []
    state['pending'] = False
    assert student.post('/api/v1/battles/join', json=body, headers=headers).status_code == 200


def test_leave_and_finish_release_only_battle_lease_and_failed_release_retries(app, fair):
    from app.extensions import db
    from app.models import BattleGuardBinding
    from app.services.guard_service import flush_releases
    teacher, student, user, battle, calls, state = fair
    join(student)
    state['failure'] = 'unavailable'
    assert student.post(f'/api/v1/battles/{battle}/queue/leave').status_code == 200
    with app.app_context():
        assert BattleGuardBinding.query.one().released is True
    state['failure'] = None
    with app.app_context():
        flush_releases()
        assert BattleGuardBinding.query.count() == 0
    assert calls[-1] == ('restrictions/sync', None, {'renew': [], 'release': ['restriction-one']})
    join(student)
    assert teacher.post(f'/api/v1/battles/{battle}/finish').status_code == 200
    assert student.get(f'/api/v1/me/results/{battle}').status_code == 200
    with app.app_context():
        assert BattleGuardBinding.query.count() == 0


def test_settings_require_teacher_room_access_and_closed_lobby(fair):
    teacher, student, user, battle, calls, state = fair
    path = f'/api/v1/battles/{battle}/fair-mode'
    assert student.put(path, json={'fair_mode': False}).status_code == 403
    assert teacher.put(path, json={'fair_mode': False}).status_code == 409
    assert student.get('/api/v1/guard/rooms').status_code == 403
    draft = teacher.post('/api/v1/battles', json={'title': 'Draft'}).json['id']
    assert teacher.put(f'/api/v1/battles/{draft}/fair-mode', json={'fair_mode': True, 'guard_room_id': 'room-b'}).status_code == 403
    assert teacher.put(f'/api/v1/battles/{draft}/fair-mode', json={'fair_mode': 'true'}).status_code == 422


def test_stop_during_proof_consumption_cannot_admit_student(app, fair, monkeypatch):
    from app.extensions import db
    from app.models import Battle, BattleGuardBinding
    from app.services import guard_client
    teacher, student, user, battle, calls, state = fair
    headers = proof_headers(student.post('/api/v1/battles/join', json={'code': 'FAIR123'}))
    original = guard_client.call
    def stop_before_return(path, actor_id=None, **payload):
        result = original(path, actor_id, **payload)
        if path == 'proofs/consume':
            row = db.session.get(Battle, UUID(battle))
            row.status = 'stopped'
            row.guard_version += 1
            db.session.commit()
        return result
    monkeypatch.setattr(guard_client, 'call', stop_before_return)
    assert student.post('/api/v1/battles/join', json={'code': 'FAIR123'}, headers=headers).status_code == 409
    with app.app_context():
        assert BattleGuardBinding.query.count() == 0
    assert calls[-1][0] == 'restrictions/sync'


def test_socket_scopes_require_separate_lan_proof(app, fair):
    from app.extensions import socketio
    teacher, student, user, battle, calls, state = fair
    join(student)
    sock = socketio.test_client(app, flask_test_client=student)
    scopes = {'battle_id': battle}
    reply = sock.emit('subscribe', scopes, callback=True)
    proof = reply['guard_proof']
    guard = {'ticket': proof['ticket'], 'proof_ids': [p['id'] for p in proof['items']]}
    assert sock.emit('subscribe', {**scopes, 'guard': guard}, callback=True)['status'] == 'subscribed'
    assert 'error' in sock.emit('subscribe', {**scopes, 'guard': guard}, callback=True)
    sock.disconnect()


def test_active_room_read_submit_run_and_match_cannot_bypass_guard(app, fair):
    from test_reliability import setup_room
    from app.extensions import db
    from app.models import Battle, User, BattleGuardBinding
    teacher, student, user, battle, calls, state = fair
    teacher, active_battle, players, room = setup_room(app)
    pupil, identity = players[0]
    with app.app_context():
        row = db.session.get(Battle, UUID(active_battle))
        row.fair_mode, row.guard_room_id, row.guard_actor_id = True, 'room-a', 2
        db.session.get(User, UUID(identity['id'])).external_id = '40'
        db.session.commit()
    for method, path in [('get', f"/rooms/{room['room_id']}"), ('get', f"/rooms/{room['room_id']}/submissions"), ('post', f"/rooms/{room['room_id']}/submit"),
                         ('post', f"/rooms/{room['room_id']}/runs"), ('post', f"/rooms/{room['room_id']}/surrender"),
                         ('get', f"/matches/{room['match_id']}"), ('get', f"/matches/{room['match_id']}/participants")]:
        assert getattr(pupil, method)('/api/v1' + path).status_code == 428
    path = f"/api/v1/rooms/{room['room_id']}"
    headers = proof_headers(pupil.get(path))
    assert pupil.get(path, headers=headers).status_code == 200
    assert teacher.post(f'/api/v1/battles/{active_battle}/stop').status_code == 200
    with app.app_context():
        assert BattleGuardBinding.query.filter_by(battle_id=UUID(active_battle)).count() == 0
    assert pupil.get(path).status_code == 200


def test_guard_transport_uses_dedicated_signed_key_and_never_redirects(app, monkeypatch):
    import jwt
    from types import SimpleNamespace
    from app.services import guard_client
    app.config.update(GUARD_URL='https://guard.example', GUARD_SERVICE_SECRET='test-battle-key-' * 3)
    calls = []
    def post(url, **kwargs):
        calls.append((url, kwargs))
        return SimpleNamespace(status_code=200, content=b'{}', json=lambda: {'items': []})
    monkeypatch.setattr(guard_client, 'post', post)
    with app.app_context():
        assert guard_client.call('rooms', 2) == {'items': []}
        url, options = calls[0]
        claims = jwt.decode(options['headers']['Authorization'][7:], app.config['GUARD_SERVICE_SECRET'],
                            algorithms=['HS256'], audience='guard:battles')
        assert claims['sub'] == 'geekcodebattle'
        assert claims['exp'] - claims['iat'] == 30
        assert options['json'] == {'actor_id': 2}
        assert options['allow_redirects'] is False and options['timeout'] == (3, 5)
        assert url == 'https://guard.example/api/v1/internal/battles/network/rooms'
        app.config['GUARD_URL'] = 'https://guard.example/unsafe'
        with pytest.raises(guard_client.GuardUnavailable):
            guard_client.call('rooms', 2)
    assert len(calls) == 1


def test_left_tab_cannot_recreate_guard_binding_and_repeated_leave_releases_orphans(app, fair):
    from app.extensions import db
    from app.models import BattleGuardBinding
    teacher, student, user, battle, calls, state = fair
    join(student)

    path = f'/api/v1/battles/{battle}'
    old_read = proof_headers(student.get(path))
    assert student.post(f'/api/v1/battles/{battle}/queue/leave').status_code == 200
    starts = sum(path == 'proofs/start' for path, _, _ in calls)
    assert student.get(path).status_code == 403
    assert student.get(path, headers=old_read).status_code == 403
    assert sum(path == 'proofs/start' for path, _, _ in calls) == starts
    with app.app_context():
        db.session.add(BattleGuardBinding(battle_id=UUID(battle), user_id=UUID(user['id']),
            restriction_id='old-orphan', device_id='device-a', router_id='router-a', released=False))
        db.session.commit()
    response = student.post(f'/api/v1/battles/{battle}/queue/leave')
    assert response.status_code == 200 and response.json['status'] == 'not_in_queue'
    with app.app_context():
        assert BattleGuardBinding.query.count() == 0
    join(student)


def test_old_tab_poll_does_not_cancel_explicit_reentry(fair):
    _, student, _, battle, _, _ = fair
    join(student)
    student.post(f'/api/v1/battles/{battle}/queue/leave')
    body = {'code': 'FAIR123'}
    headers = proof_headers(student.post('/api/v1/battles/join', json=body))
    assert student.get(f'/api/v1/battles/{battle}/queue').status_code == 403
    assert student.post('/api/v1/battles/join', json=body, headers=headers).status_code == 200


def test_rejected_unrelated_request_does_not_cancel_admission(fair):
    _, student, _, battle, _, _ = fair
    body = {'code': 'FAIR123'}
    headers = proof_headers(student.post('/api/v1/battles/join', json=body))
    assert student.post(f'/api/v1/battles/{battle}/queue/join', json={'code': 'WRONG'}).status_code == 403
    assert student.post('/api/v1/battles/join', json=body, headers=headers).status_code == 200


def test_crash_before_admit_leaves_only_cancellable_intent(app, fair, monkeypatch):
    from app.extensions import db
    from app.models import BattleGuardAttempt, BattleGuardBinding, QueueEntry
    from app.services import invites_service, guard_service
    _, student, _, _, calls, _ = fair
    body = {'code': 'FAIR123'}
    headers = proof_headers(student.post('/api/v1/battles/join', json=body))
    class ProcessStopped(Exception):
        pass
    def crash(*args, **kwargs):
        raise ProcessStopped()
    with monkeypatch.context() as patch:
        patch.setattr(invites_service, 'admit', crash)
        with pytest.raises(ProcessStopped):
            student.post('/api/v1/battles/join', json=body, headers=headers)
    with app.app_context():
        assert BattleGuardBinding.query.count() == QueueEntry.query.count() == 0
        attempt = BattleGuardAttempt.query.one()
        attempt.created_at = datetime.now(timezone.utc)-timedelta(seconds=61)
        db.session.commit()
        guard_service.flush_releases()
        assert BattleGuardAttempt.query.count() == BattleGuardBinding.query.count() == 0
    assert any(path == 'restrictions/sync' and 'restriction-one' in payload['release'] for path, _, payload in calls)
    join(student)


@pytest.mark.parametrize('action', ['leave', 'stop', 'finish'])
def test_pending_admission_can_be_cancelled_before_binding_exists(app, fair, action):
    from app.models import BattleGuardAttempt, BattleGuardBinding, QueueEntry
    teacher, student, user, battle, calls, state = fair
    if action == 'stop':
        task = teacher.post('/api/v1/tasks', json={'title': 'A', 'statement_md': 'A', 'difficulty': 'easy',
            'check_type': 'tests', 'config': {'tests': [{'input': '1', 'expected': '2'}]}}).json['id']
        teacher.post(f'/api/v1/battles/{battle}/tasks/{task}')
        assert teacher.post(f'/api/v1/battles/{battle}/start').status_code == 200
    body = {'code': 'FAIR123'}
    headers = proof_headers(student.post('/api/v1/battles/join', json=body))
    state['pending'] = True
    assert student.post('/api/v1/battles/join', json=body, headers=headers).json['error']['code'] == 'guard_restriction_pending'
    if action == 'leave':
        assert student.post(f'/api/v1/battles/{battle}/queue/leave').status_code == 200
    else:
        assert teacher.post(f'/api/v1/battles/{battle}/{action}').status_code == 200
    assert any(path == 'restrictions/sync' and headers['X-Guard-Proofs'] in payload['release'] for path, _, payload in calls)
    state['pending'] = False
    assert student.post('/api/v1/battles/join', json=body, headers=headers).status_code >= 400
    with app.app_context():
        assert BattleGuardAttempt.query.count() == BattleGuardBinding.query.count() == QueueEntry.query.count() == 0


@pytest.mark.parametrize('phase', ['proofs/start', 'proofs/consume'])
def test_leave_cancels_an_inflight_guard_request(app, fair, monkeypatch, phase):
    from app.models import BattleGuardAttempt, BattleGuardBinding, QueueEntry
    from app.services import guard_client
    teacher, student, user, battle, calls, state = fair
    original = guard_client.call
    def leave_before_response(path, actor_id=None, **payload):
        result = original(path, actor_id, **payload)
        if path == phase:
            assert student.post(f'/api/v1/battles/{battle}/queue/leave').status_code == 200
        return result
    body = {'code': 'FAIR123'}
    if phase == 'proofs/start':
        monkeypatch.setattr(guard_client, 'call', leave_before_response)
        assert student.post('/api/v1/battles/join', json=body).status_code == 409
    else:
        headers = proof_headers(student.post('/api/v1/battles/join', json=body))
        monkeypatch.setattr(guard_client, 'call', leave_before_response)
        assert student.post('/api/v1/battles/join', json=body, headers=headers).status_code == 409
    with app.app_context():
        assert BattleGuardAttempt.query.count() == BattleGuardBinding.query.count() == QueueEntry.query.count() == 0


def test_guard_renews_admitted_devices_without_browser_requests(app, fair):
    from app.services.guard_service import renew_restrictions
    teacher,student,user,battle,calls,state=fair
    join(student);calls.clear()
    with app.app_context():
        for _ in range(8):
            assert renew_restrictions()==1
    assert calls==[('restrictions/sync',None,{'renew':['restriction-one'],'release':[]})]*8


@pytest.mark.parametrize('excluded',['stopped','finished','disabled','left','released'])
def test_guard_does_not_renew_inactive_admissions(app,fair,excluded):
    from app.extensions import db
    from app.models import Battle,BattleGuardBinding,QueueEntry
    from app.services.guard_service import renew_restrictions
    teacher,student,user,battle,calls,state=fair
    join(student);calls.clear()
    with app.app_context():
        row=db.session.get(Battle,UUID(battle))
        if excluded in ('stopped','finished'):row.status=excluded
        elif excluded=='disabled':row.fair_mode=False
        elif excluded=='left':QueueEntry.query.filter_by(battle_id=row.id).delete()
        else:BattleGuardBinding.query.one().released=True
        db.session.commit()
        assert renew_restrictions()==0
    assert not calls


def test_guard_renewal_failure_retains_the_binding_for_the_next_beat(app,fair):
    from app.models import BattleGuardBinding
    from app.services.guard_service import renew_restrictions
    teacher,student,user,battle,calls,state=fair
    join(student)
    with app.app_context():
        state['failure']='unavailable'
        assert renew_restrictions()==0
        assert BattleGuardBinding.query.one().released is False
        state['failure']=None
        assert renew_restrictions()==1


def test_guard_leave_committed_during_renewal_is_flushed_immediately(app,fair,monkeypatch):
    from app.extensions import db
    from app.models import BattleGuardBinding
    from app.services import guard_client,guard_service
    from app.celery_tasks import release_guard_restrictions_task
    teacher,student,user,battle,calls,state=fair
    join(student);sent=[]
    def guard(path,**payload):
        sent.append(payload)
        if payload['renew']:
            guard_service.mark_released(UUID(battle),UUID(user['id']))
            db.session.commit()
        return {'ok':True}
    monkeypatch.setattr(guard_client,'call',guard)
    with app.app_context():
        release_guard_restrictions_task.run()
        assert BattleGuardBinding.query.count()==0
    assert sent==[{'renew':['restriction-one'],'release':[]},{'renew':[],'release':['restriction-one']}]


def test_guard_renewals_batch_large_lobbies(app,fair):
    from app.extensions import db
    from app.models import BattleGuardBinding,QueueEntry,User
    from app.services.guard_service import renew_restrictions
    teacher,student,user,battle,calls,state=fair
    join(student);calls.clear()
    with app.app_context():
        for i in range(200):
            pupil=User(name='Renew QA',role='student',external_id='renew-'+str(i))
            db.session.add(pupil);db.session.flush()
            db.session.add(QueueEntry(battle_id=UUID(battle),user_id=pupil.id))
            db.session.add(BattleGuardBinding(battle_id=UUID(battle),user_id=pupil.id,
                restriction_id=str(uuid4()),device_id='device-'+str(i),router_id='router-a',released=False))
        db.session.commit()
        assert renew_restrictions()==201
    assert [len(payload['renew']) for _,_,payload in calls]==[200,1]


def test_cached_reads_never_admit_or_submit_and_leave_invalidates_access(app, fair, monkeypatch):
    from app.services import guard_cache
    _, student, _, battle, calls, _ = fair
    join(student)
    monkeypatch.setattr(guard_cache, 'get', lambda context: {'confirmed': True})
    calls.clear()
    assert student.get('/api/v1/me/bootstrap').status_code == 200
    assert not calls
    assert student.post(f'/api/v1/battles/{battle}/queue/ready').status_code == 428
    assert student.post(f'/api/v1/battles/{battle}/queue/leave').status_code == 200
    assert student.get('/api/v1/me/bootstrap').status_code == 200
    assert student.get(f'/api/v1/battles/{battle}/queue').status_code == 403
