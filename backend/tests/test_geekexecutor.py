from hashlib import sha256
import json
import time
from uuid import UUID
from types import SimpleNamespace

import jwt
import pytest
from werkzeug.exceptions import UnprocessableEntity

from test_reliability import setup_room


def test_io_report_keeps_skipped_counts_and_does_not_publish_hidden_data(app):
    from app.services.geekexecutor import feedback
    run = SimpleNamespace(id='run', snapshot=dict(task=dict(check_type='tests', points=3, test_config=dict(tests=[
        dict(is_public=False), dict(is_public=True), dict(is_public=True)]))))
    result = dict(execution_id='run', state='partially done', points=0, comment='unused', report=dict(total=3, passed=0, tests=[
        dict(number=1, verdict='skipped', actual=dict(type='inline', text='SECRET OUTPUT')),
        dict(number=2, verdict='wrong_answer'), dict(number=3, verdict='skipped')]))
    with app.app_context():
        payload = feedback(run, result)
        assert payload['tests_passed'] == 0 and payload['tests_total'] == 3
        assert payload['visible_tests_total'] == 2 and payload['hidden_tests_total'] == 1
        assert payload['details'] == [dict(ok=None, verdict='skipped'), dict(ok=False, verdict='wrong_answer'), dict(ok=None, verdict='skipped')]
        assert 'SECRET' not in json.dumps(payload)
        result.pop('report')
        result['statistics'] = dict(tests_passed=0, tests_total=3)
        with pytest.raises(UnprocessableEntity): feedback(run, result)


def test_executor_submissions_grade_once_and_practice_stays_private(app, monkeypatch):
    from app.extensions import db, socketio
    from app.models import CodeRun, Match, ScoreEvent, Submission, Task
    from app.services import checker, geekexecutor, rooms_service

    teacher, _, players, room = setup_room(app)
    player = players[0][0]
    progress_socket = socketio.test_client(app, flask_test_client=player)
    path = "/api/v1/rooms/" + room["room_id"]
    key = "battle-test-key-" * 3
    app.config.update(GEEKEXECUTOR_URL="http://executor", GEEKEXECUTOR_SECRET=key)
    monkeypatch.setattr(rooms_service, "submit_for_check", checker.submit_for_check)
    dispatched = []

    def accept(url, *, data, headers, **kwargs):
        identity = json.loads(data)
        claims = jwt.decode(headers["Authorization"][7:], key, algorithms=["HS256"], audience="geekexecutor",
                            issuer="geekcodebattle")
        assert claims["body_sha256"] == sha256(data).hexdigest() and claims["purpose"] == "code-execution"
        assert url == "http://executor/api/executions"
        dispatched.append(identity["execution_id"])
        class Acknowledgment:
            status_code = 202
            def raise_for_status(self): pass
            def json(self): return dict(accepted=True, execution_id=identity["execution_id"])
        return Acknowledgment()

    monkeypatch.setattr(geekexecutor.requests, "post", accept)

    def call(method, url, purpose, value=None, *, body_override=None):
        raw = json.dumps(value).encode() if value is not None else b""
        now = int(time.time())
        token = jwt.encode(dict(iss="geekexecutor", aud="geekcodebattle", purpose=purpose, iat=now,
                                exp=now + 60, body_sha256=sha256(raw).hexdigest()), key, algorithm="HS256")
        return teacher.open(url, method=method, data=raw if body_override is None else body_override,
                            content_type="application/json", headers={"Authorization": "Bearer " + token})

    tests = [{"input": "2", "expected": "4"}, {"input": "private value", "expected": "private answer", "hidden": True}]
    with app.app_context():
        task = db.session.get(Task, db.session.get(Match, UUID(room["match_id"])).task_id)
        task.config_json = {"tests": tests}
        db.session.commit()
    code = {"source_code": "print(4)", "language": "python"}
    for practice in (True, False):
        response = player.post(path + ("/runs" if practice else "/submit"), json=code)
        assert response.status_code == 202
        ident = response.json["id" if practice else "submission_id"]
        assert dispatched[-1] == ident
        api = "/api/executor/executions/" + ident
        assert teacher.get(api + "/input").status_code == 401
        snapshot = call("GET", api + "/input", "execution-input").json
        assert snapshot["execution_id"] == snapshot["submission_id"] == ident
        maximum = 1 if practice else 2
        assert snapshot["task"]["points"] == maximum
        assert snapshot['task']['test_mode'] == 'io'
        assert snapshot['task']['test_config']['comparison'] == 'trimmed'
        assert snapshot['task']['test_config']['tests'][0]['output']['text'] == '4'
        assert snapshot['task']['test_config']['tests'][0]['is_public'] is True
        assert ("private value" in json.dumps(snapshot)) == (not practice)
        event = dict(execution_id=ident, sequence=2, phase='testing', completed=0, total=maximum,
                     message='private diagnostic must not be public')
        assert teacher.post(api + '/progress', json=event).status_code == 401
        assert call('POST', api + '/progress', 'execution-progress', event).status_code == 200
        assert call('POST', api + '/progress', 'execution-progress', {**event, 'sequence': 1, 'phase': 'preparing'}).status_code == 200
        notifications=[e for e in progress_socket.get_received() if e['name']=='execution_progress']
        assert len(notifications)==1 and notifications[0]['args'][0]['phase']=='testing'
        with app.app_context():
            from app.models import BattleExecution
            progress = db.session.get(BattleExecution, UUID(ident)).progress
            assert progress == {k: event[k] for k in ('execution_id', 'sequence', 'phase', 'completed', 'total')}
        if practice:
            assert player.get(path + '/runs/' + ident).json['execution_progress']['phase'] == 'testing'
        details = [{"number": 1, "verdict": "passed", "actual": {"text": "4", "type": "inline", "bytes": 1, "sha256": sha256(b"4").hexdigest()}}]
        if not practice:
            details.append({"number": 2, "verdict": "passed", "actual": {"text": "private output", "type": "inline"}})
        result = dict(execution_id=ident, state="done", points=maximum, comment="OK",
                      report=dict(tests=details, passed=maximum, total=maximum))
        assert call("POST", api + "/result", "execution-result", result, body_override=b"{}").status_code == 401
        legacy = "/api/v1/integrations/geekpaste/" + ("run-callback" if practice else "callback")
        assert teacher.post(legacy, json={"callback_id": ident}).status_code == 403
        for _ in range(2):
            assert call("POST", api + "/result", "execution-result", result).json == {"state":"ok", "execution_id":ident}
            with app.app_context():
                record = db.session.get(CodeRun if practice else Submission, UUID(ident))
                assert record.verdict == ("completed" if practice else "accepted")
                assert "private" not in record.checker_comment_raw
                assert ScoreEvent.query.count() == (0 if practice else 1)
        if not practice:
            own_history = player.get(path + '/submissions')
            assert own_history.status_code == 200 and own_history.json[0]['id'] == ident
            assert own_history.json[0]['tests'][0]['actual'] == '4'
            assert players[1][0].get(path + '/submissions').json == []
            with app.app_context():
                from app.services.reports_service import submission_out
                sub = db.session.get(Submission, UUID(ident))
                match = db.session.get(Match, sub.match_id)
                report = submission_out(sub, match, db.session.get(Task, match.task_id))
                assert report['tests'][0] == {'number': 1, 'hidden': False, 'passed': True,
                                               'input': '2', 'expected': '4', 'actual': '4'}
                assert report['tests'][1] == {'number': 2, 'hidden': True, 'passed': True}
                assert 'private value' not in json.dumps(report) and 'private output' not in json.dumps(report)
    progress_socket.disconnect()
def test_snapshot_cleanup_preserves_shared_and_feedback_blobs(app):
    from uuid import uuid4
    from app.extensions import db
    from app.models import BattleExecution, ExecutionArtifact
    from app.services import geekexecutor
    with app.app_context():
        shared = geekexecutor.store(b'shared' * 12000)
        private = geekexecutor.store(b'private' * 12000)
        feedback = geekexecutor.store(b'feedback' * 12000, feedback=True)
        reused_bytes = b'reused-as-feedback' * 5000
        reused = geekexecutor.store(reused_bytes)
        first, second = uuid4(), uuid4()
        blob = lambda digest: {'type': 'blob', 'blob_id': digest}
        db.session.add_all([BattleExecution(id=first, practice=False, snapshot={'data': [blob(shared), blob(private), blob(feedback), blob(reused)]}),
                            BattleExecution(id=second, practice=False, snapshot=blob(shared))])
        db.session.commit()
        key = 'feedback-protocol-test-key' * 2
        app.config['GEEKEXECUTOR_SECRET'] = key
        client = app.test_client()
        def signed(purpose, body):
            now = int(time.time())
            token = jwt.encode(dict(iss='geekexecutor', aud='geekcodebattle', purpose=purpose, iat=now,
                exp=now+60, body_sha256=sha256(body).hexdigest()), key, algorithm='HS256')
            return {'Authorization': 'Bearer '+token}
        body = json.dumps({'ids': [reused]}).encode()
        status = client.post('/api/executor/test-artifacts/status', data=body, content_type='application/json',
                             headers=signed('test-artifacts', body))
        assert status.json == {'missing': [reused]}
        assert client.put('/api/executor/test-artifacts/'+reused, data=reused_bytes,
                          headers=signed('test-artifact-upload', reused_bytes)).status_code == 200
        geekexecutor.purge_executions([first])
        db.session.commit()
        assert BattleExecution.query.filter_by(id=first).count() == 0
        assert ExecutionArtifact.query.filter_by(digest=private).count() == 0
        assert ExecutionArtifact.query.filter_by(digest=shared).count() == 1
        assert ExecutionArtifact.query.filter_by(digest=feedback).count() == 1
        assert geekexecutor.feedback_text(dict(type='blob', blob_id=reused, sha256=reused, bytes=len(reused_bytes)))
