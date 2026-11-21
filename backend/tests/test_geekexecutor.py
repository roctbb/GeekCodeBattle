from hashlib import sha256
import json
import time
from uuid import UUID

import jwt

from test_reliability import setup_room


def test_executor_submissions_grade_once_and_practice_stays_private(app, monkeypatch):
    from app.extensions import db
    from app.models import CodeRun, Match, ScoreEvent, Submission, Task
    from app.services import checker, geekexecutor, rooms_service

    teacher, _, players, room = setup_room(app)
    player = players[0][0]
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
        assert ("private value" in json.dumps(snapshot)) == (not practice)
        details = [{"ok": True, "got": {"text": "4", "type": "inline", "bytes": 1, "sha256": sha256(b"4").hexdigest()}}]
        if not practice:
            details.append({"ok": True, "got": {"text": "private output", "type": "inline"}})
        result = dict(execution_id=ident, state="done", points=maximum, comment="OK",
                      statistics=dict(details=details, tests_passed=maximum, tests_total=maximum,
                                      visible_tests_total=1, visible_tests_passed=1,
                                      hidden_tests_total=maximum-1, hidden_tests_passed=maximum-1))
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
