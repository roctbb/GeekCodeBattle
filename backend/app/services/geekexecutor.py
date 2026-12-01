"""Battle's adapter for the shared GeekExecutor execution protocol."""
from copy import deepcopy
from hashlib import sha256
from hmac import compare_digest
import json
import time
from datetime import datetime, timezone

from flask import abort, current_app, request
import jwt
import requests
from urllib.parse import urlsplit
from sqlalchemy.dialects.postgresql import insert

from ..extensions import db
from ..models import BattleExecution, CodeRun, ExecutionArtifact, Match, Room, Submission, Task
from ..utils import as_uuid

CLIENT = "geekcodebattle"


def validate_config(config):
    if not config.get('GEEKEXECUTOR_URL'):
        return
    url = urlsplit(config['GEEKEXECUTOR_URL'])
    if (url.scheme not in {'http', 'https'} or not url.hostname or url.username or url.password
            or url.query or url.fragment):
        raise ValueError('GEEKEXECUTOR_URL must be an HTTP(S) service URL without credentials or query')
    _ = url.port
    if len(config.get('GEEKEXECUTOR_SECRET') or '') < 32:
        raise ValueError('GEEKEXECUTOR_SECRET requires at least 32 characters')


def retryable(error):
    return (isinstance(error, (requests.Timeout, requests.ConnectionError))
            or isinstance(error, requests.HTTPError) and error.response is not None
            and (error.response.status_code == 429 or error.response.status_code >= 500))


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


def store(data, *, feedback=False):
    artifact_lock()
    digest = sha256(data).hexdigest()
    db.session.execute(insert(ExecutionArtifact).values(digest=digest, content=data, source_only=not feedback)
                       .on_conflict_do_nothing(index_elements=["digest"]))
    if feedback:
        # Upload tokens are content-scoped, not execution-scoped. Protect these
        # blobs until the protocol can prove that no callback still needs them.
        ExecutionArtifact.query.filter_by(digest=digest).update({'source_only': False}, synchronize_session=False)
    return digest


def artifact_lock():
    # Serialize blob creation with deletion, including attempts in other battles.
    if db.session.get_bind().dialect.name == 'postgresql':
        db.session.execute(db.text('SELECT pg_advisory_xact_lock(734290112)'))


def blob_ids(value):
    if isinstance(value, dict):
        if value.get('type') == 'blob' and isinstance(value.get('blob_id'), str):
            yield value['blob_id']
        for item in value.values():
            yield from blob_ids(item)
    elif isinstance(value, list):
        for item in value:
            yield from blob_ids(item)


def purge_executions(ids):
    """Called in the same transaction, before deleting source attempts."""
    artifact_lock()
    runs = BattleExecution.query.filter(BattleExecution.id.in_(ids)).all()
    candidates = {digest for run in runs for digest in blob_ids(run.snapshot)}
    BattleExecution.query.filter(BattleExecution.id.in_(ids)).delete(synchronize_session=False)
    if candidates:
        for snapshot_value, in db.session.query(BattleExecution.snapshot).yield_per(100):
            candidates.difference_update(blob_ids(snapshot_value))
            if not candidates:
                break
        if candidates:
            ExecutionArtifact.query.filter(ExecutionArtifact.digest.in_(candidates), ExecutionArtifact.source_only.is_(True)).delete(synchronize_session=False)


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
        prepared = []
        for test in tests:
            row = dict(input=field(str(test.get('input', ''))), output=field(str(test.get('expected', ''))),
                       is_public=not bool(test.get('hidden', False)))
            if 'time_limit_ms' in test: row['time_limit'] = test['time_limit_ms'] / 1000
            elif 'time_limit' in test: row['time_limit'] = test['time_limit']
            prepared.append(row)
        cfg = dict(tests=prepared, comparison='trimmed', scoring='proportional',
                   time_limit=cfg['time_limit_ms'] / 1000 if 'time_limit_ms' in cfg else cfg.get('time_limit', 5))
        maximum = len(tests)
    else:
        maximum = int(cfg.get("max_points", 100))
        if maximum < 1:
            raise ValueError("Максимальный балл должен быть положительным.")
    return dict(execution_id=execution_id, submission_id=execution_id, task_id=str(task.id),
                user_id=str(attempt.student_id), course_id=str(room.battle_id), language=attempt.language,
                files=[dict(name="main.cpp" if attempt.language == "cpp" else "main.py", artifact=field(attempt.source_code))],
                answer=dict(mode="code", text=""), task=dict(name=(match.task_snapshot or {}).get('title', task.title), language=attempt.language,
                    points=maximum, public_text=task_text, check_type=check_type, test_mode="io",
                    test_config=cfg, private_instructions=cfg.get("prompt", cfg.get("private_instructions", "")),
                    reference_answer=cfg.get("reference_answer", ""), gpt_model=cfg.get("gpt_model")))


def prepare(execution_id, practice, task_text, check_type, config):
    """Can be committed atomically with the attempt, before any network request."""
    validate_config(current_app.config)
    record_id = as_uuid(execution_id)
    run = db.session.get(BattleExecution, record_id)
    if run is None:
        attempt = db.session.get(CodeRun if practice else Submission, record_id)
        run = BattleExecution(id=record_id, practice=practice,
                              snapshot=snapshot(execution_id, attempt, task_text, check_type, config))
        attempt.external_run_id = execution_id
        db.session.add(run)
    return run


def dispatch(execution_id, practice, task_text, check_type, config):
    signing_key()
    run = prepare(execution_id, practice, task_text, check_type, config)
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
        run.dispatched_at = datetime.now(timezone.utc)
        run.next_dispatch_at = None
        db.session.commit()
        return {"job_id": execution_id}


def recover_deliveries(now=None):
    """The executor deduplicates execution_id, including a lost HTTP acknowledgement."""
    if not current_app.config.get('GEEKEXECUTOR_URL'):
        return 0
    from datetime import timedelta
    from ..models import Battle
    now = now or datetime.now(timezone.utc)
    cutoff = now - timedelta(seconds=15)
    deadline = now - timedelta(seconds=current_app.config['SUBMISSION_CHECK_TIMEOUT_SECONDS'])
    rows = db.session.query(BattleExecution).join(Submission, Submission.id == BattleExecution.id)
    rows = (rows
           .join(Match, Match.id == Submission.match_id).join(Room, Room.id == Match.room_id)
           .join(Battle, Battle.id == Room.battle_id).filter(
               Battle.mode == 'cooperative', Submission.verdict == 'queued', Submission.created_at <= cutoff,
               Submission.created_at > deadline, BattleExecution.dispatched_at.is_(None),
               db.or_(BattleExecution.next_dispatch_at.is_(None), BattleExecution.next_dispatch_at <= now))
           .order_by(db.func.coalesce(BattleExecution.next_dispatch_at, Submission.created_at), Submission.id)
           .with_for_update(of=BattleExecution, skip_locked=True).populate_existing().limit(2).all())
    ids = [row.id for row in rows]
    for row in rows:
        row.dispatch_attempts = (row.dispatch_attempts or 0) + 1
        row.next_dispatch_at = now + timedelta(seconds=min(120, 15 * 2 ** min(row.dispatch_attempts, 3)))
    db.session.commit()  # Claim a retry slot before a slow network call or restart.
    for execution_id in ids:
        try:
            run = db.session.get(BattleExecution, execution_id)
            task = run.snapshot['task']
            dispatch(str(execution_id), False, task['public_text'], task['check_type'], {})
        except Exception as error:
            db.session.rollback()
            current_app.logger.exception('Executor delivery retry failed for %s', execution_id)
            if not retryable(error):
                Submission.query.filter_by(id=execution_id, verdict='queued').update({
                    'verdict': 'internal_error', 'checker_status_raw': 'dispatch_rejected',
                    'checker_comment_raw': 'Проверяющая система отклонила запрос. Сообщите преподавателю.',
                    'callback_received_at': now}, synchronize_session=False)
                db.session.commit()
    return len(ids)


def snapshot_with_urls(run):
    value = deepcopy(run.snapshot)
    fields = [item["artifact"] for item in value["files"]]
    if value["task"]["check_type"] == "tests":
        fields.extend(test[key] for test in value["task"]["test_config"]["tests"] for key in ("input", "output"))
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
    report = value.get("report")
    if task['check_type'] == 'tests' and state != 'execution error' and not isinstance(report, dict):
        abort(422, 'Missing IO report')
    if task["check_type"] == "tests" and isinstance(report, dict):
        configured = task['test_config']['tests']
        raw_details = report.get('tests', [])
        verdicts = {'passed', 'wrong_answer', 'skipped', 'compilation_error', 'runtime_error',
                    'time_limit_exceeded', 'output_limit_exceeded', 'error'}
        if (not isinstance(raw_details, list) or len(raw_details) != len(configured) or report.get('total') != len(configured)
                or any(not isinstance(detail, dict) or detail.get('number') != index + 1 or detail.get('verdict') not in verdicts
                       for index, detail in enumerate(raw_details))
                or report.get('passed') != sum(detail['verdict'] == 'passed' for detail in raw_details)
                or report.get('passed') != points):
            abort(422)
        payload.update(tests_passed=report['passed'], tests_total=report['total'],
                       comment=f"{report['passed']} из {report['total']} тестов пройдено")
        for prefix, public in (('visible', True), ('hidden', False)):
            payload[prefix + '_tests_total'] = sum(test['is_public'] == public for test in configured)
            payload[prefix + '_tests_passed'] = sum(detail['verdict'] == 'passed' for test, detail in zip(configured, raw_details)
                                                   if test['is_public'] == public)
        errors = [detail['verdict'] for detail in raw_details if detail['verdict'] not in ('passed', 'wrong_answer', 'skipped')]
        if errors: payload['error_type'] = 'internal_error' if errors[0] == 'error' else errors[0]
        details = []
        for test, detail in zip(configured, raw_details):
            verdict = detail['verdict']
            row = dict(ok=None if verdict == 'skipped' else verdict == 'passed', verdict=verdict)
            # Never persist hidden output in any field used for student feedback.
            if test['is_public']:
                for source, target in (('actual', 'got'), ('error', 'error')):
                    if isinstance(detail.get(source), dict):
                        row[target] = feedback_text(detail[source])
            elif verdict == 'compilation_error' and isinstance(detail.get('error'), dict):
                row['error'] = feedback_text(detail['error'])
            details.append(row)
        payload["details"] = details
    return payload
