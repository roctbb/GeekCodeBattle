"""Battle's adapter for the shared GeekExecutor execution protocol."""
from copy import deepcopy
from hashlib import sha256
from hmac import compare_digest
import json
import time

from flask import abort, current_app, request
import jwt
import requests
from sqlalchemy.dialects.postgresql import insert

from ..extensions import db
from ..models import BattleExecution, CodeRun, ExecutionArtifact, Match, Room, Submission, Task
from ..utils import as_uuid

CLIENT = "geekcodebattle"


def signing_key():
    key = current_app.config["GEEKEXECUTOR_SECRET"]
    if not key or len(key) < 32:
        raise ValueError("GEEKEXECUTOR_SECRET requires at least 32 characters")
    return key


def issue(audience, purpose, ttl=60, **claims):
    now = int(time.time())
    return jwt.encode(dict(claims, iss=CLIENT, aud=audience, purpose=purpose, iat=now, exp=now + ttl),
                      signing_key(), algorithm="HS256")


def verify(token, issuer, purpose, ttl=60):
    try:
        claims = jwt.decode(token, signing_key(), algorithms=["HS256"], audience=CLIENT, issuer=issuer,
                            options={"require": ["iat", "exp", "purpose"]})
        if (claims["purpose"] != purpose or type(claims["iat"]) is not int or type(claims["exp"]) is not int
                or not 0 < claims["exp"] - claims["iat"] <= ttl):
            abort(401)
        return claims
    except (jwt.PyJWTError, ValueError, TypeError):
        abort(401)


def authenticate(purpose):
    claims = verify(request.headers.get("Authorization", "").removeprefix("Bearer "), "geekexecutor", purpose)
    if not compare_digest(str(claims.get("body_sha256", "")), sha256(request.get_data()).hexdigest()):
        abort(401)


def store(data):
    digest = sha256(data).hexdigest()
    db.session.execute(insert(ExecutionArtifact).values(digest=digest, content=data)
                       .on_conflict_do_nothing(index_elements=["digest"]))
    return digest


def field(text):
    raw = text.encode()
    desc = dict(bytes=len(raw), sha256=sha256(raw).hexdigest(), truncated=False)
    if len(raw) <= 65536:
        return dict(desc, type="inline", text=text)
    return dict(desc, type="blob", blob_id=store(raw))


def snapshot(execution_id, attempt, task_text, check_type, config):
    match = db.session.get(Match, attempt.match_id)
    task = db.session.get(Task, match.task_id)
    room = db.session.get(Room, match.room_id)
    cfg = deepcopy(config)
    if check_type == "tests":
        tests = cfg.get("tests", [])
        if not 1 <= len(tests) <= 200:
            raise ValueError("Для проверки нужно от 1 до 200 тестов.")
        for test in tests:
            for key in ("input", "expected"):
                test[key] = field(str(test.get(key, "")))
        maximum = len(tests)
    else:
        maximum = int(cfg.get("max_points", 100))
        if maximum < 1:
            raise ValueError("Максимальный балл должен быть положительным.")
    return dict(execution_id=execution_id, submission_id=execution_id, task_id=str(task.id),
                user_id=str(attempt.student_id), course_id=str(room.battle_id), language=attempt.language,
                files=[dict(name="main.cpp" if attempt.language == "cpp" else "main.py", artifact=field(attempt.source_code))],
                answer=dict(mode="code", text=""), task=dict(name=task.title, language=attempt.language,
                    points=maximum, public_text=task_text, check_type=check_type, test_mode="external",
                    test_config=cfg, private_instructions=cfg.get("prompt", cfg.get("private_instructions", "")),
                    reference_answer=cfg.get("reference_answer", ""), gpt_model=cfg.get("gpt_model")))


def dispatch(execution_id, practice, task_text, check_type, config):
    signing_key()
    record_id = as_uuid(execution_id)
    run = db.session.get(BattleExecution, record_id)
    if run is None:
        attempt = db.session.get(CodeRun if practice else Submission, record_id)
        run = BattleExecution(id=record_id, practice=practice,
                              snapshot=snapshot(execution_id, attempt, task_text, check_type, config))
        attempt.external_run_id = execution_id
        db.session.add(run)
        db.session.commit()  # The executor can fetch its snapshot before the POST returns.
    body = json.dumps(dict(execution_id=execution_id, submission_id=execution_id), separators=(",", ":")).encode()
    url = current_app.config["GEEKEXECUTOR_URL"].rstrip("/") + "/api/executions"
    for attempt_number in range(2):
        token = issue("geekexecutor", "code-execution", body_sha256=sha256(body).hexdigest())
        try:
            response = requests.post(url, data=body, headers={"Authorization": "Bearer " + token,
                                     "Content-Type": "application/json"}, timeout=(3, 10), allow_redirects=False)
        except (requests.Timeout, requests.ConnectionError):
            if attempt_number == 0:
                continue
            raise
        if attempt_number == 0 and response.status_code >= 500:
            continue
        response.raise_for_status()
        ack = response.json()
        if response.status_code != 202 or ack.get("accepted") is not True or ack.get("execution_id") != execution_id:
            raise ValueError("GeekExecutor did not acknowledge the execution")
        return {"job_id": execution_id}


def snapshot_with_urls(run):
    value = deepcopy(run.snapshot)
    fields = [item["artifact"] for item in value["files"]]
    if value["task"]["check_type"] == "tests":
        fields.extend(test[key] for test in value["task"]["test_config"]["tests"] for key in ("input", "expected"))
    for item in fields:
        if item["type"] == "blob":
            digest = item["blob_id"]
            token = issue(CLIENT, "execution-artifact", ttl=300, blob_id=digest)
            base = current_app.config["GEEKEXECUTOR_CALLBACK_BASE_URL"] or current_app.config["BACKEND_URL"]
            item["download_url"] = base.rstrip("/") + "/api/executor/artifacts/" + digest + "?token=" + token
    return value


def feedback_text(item):
    if item.get("type") == "inline" and isinstance(item.get("text"), str):
        raw = item["text"].encode()
    elif item.get("type") == "blob" and item.get("blob_id") == item.get("sha256"):
        artifact = db.session.get(ExecutionArtifact, item["blob_id"])
        if not artifact:
            abort(422)
        raw = artifact.content
    else:
        abort(422)
    if len(raw) != item.get("bytes") or sha256(raw).hexdigest() != item.get("sha256"):
        abort(422)
    limit = 64 * 1024
    preview = raw[:limit].decode("utf-8", errors="replace")
    return preview + "\n… (вывод сокращён)" if len(raw) > limit or item.get("truncated") else preview


def feedback(run, value):
    task = run.snapshot["task"]
    state, points = value.get("state"), value.get("points")
    if (value.get("execution_id") != str(run.id) or state not in ("done", "partially done", "execution error")
            or type(points) is not int or not 0 <= points <= task["points"]):
        abort(422)
    payload = dict(callback_id=str(run.id), job_id=str(run.id), status="error" if state == "execution error" else "success",
                   points=points, max_points=task["points"], comment=value.get("comment", ""))
    stats = value.get("statistics")
    if task["check_type"] == "tests" and isinstance(stats, dict):
        for key in ("tests_passed", "tests_total", "visible_tests_passed", "visible_tests_total",
                    "hidden_tests_passed", "hidden_tests_total", "error_type"):
            if key in stats:
                payload[key] = stats[key]
        details = []
        for test, detail in zip(task["test_config"]["tests"], stats.get("details", [])):
            row = {"ok": detail.get("ok")}
            # Never persist hidden output in any field used for student feedback.
            if not test.get("hidden"):
                for key in ("got", "error"):
                    if isinstance(detail.get(key), dict):
                        row[key] = feedback_text(detail[key])
            details.append(row)
        payload["details"] = details
    return payload
