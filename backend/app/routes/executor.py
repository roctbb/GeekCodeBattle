from hashlib import sha256
import re

from flask import Blueprint, Response, abort, jsonify, request

from ..extensions import db
from ..models import BattleExecution, ExecutionArtifact
from ..services import geekexecutor, integrations_service
from werkzeug.wsgi import get_input_stream

executor_bp = Blueprint("executor", __name__, url_prefix="/api/executor")
DIGEST = re.compile(r"[0-9a-f]{64}")


@executor_bp.after_request
def private_response(response):
    response.headers["Cache-Control"] = "private, no-store"
    return response


@executor_bp.get("/executions/<uuid:execution_id>/input")
def execution_input(execution_id):
    geekexecutor.authenticate("execution-input")
    return jsonify(geekexecutor.snapshot_with_urls(db.get_or_404(BattleExecution, execution_id)))


@executor_bp.post("/executions/<uuid:execution_id>/progress")
def execution_progress(execution_id):
    geekexecutor.authenticate("execution-progress")
    db.get_or_404(BattleExecution, execution_id)
    value = request.get_json()
    if not isinstance(value, dict) or value.get("execution_id") != str(execution_id):
        abort(422)
    return jsonify(state="ok")


@executor_bp.post("/executions/<uuid:execution_id>/result")
def execution_result(execution_id):
    geekexecutor.authenticate("execution-result")
    run = db.get_or_404(BattleExecution, execution_id)
    value = request.get_json()
    if not isinstance(value, dict):
        abort(422)
    payload = geekexecutor.feedback(run, value)
    if run.practice:
        if integrations_service.apply_run_result(execution_id, payload) is None:
            abort(404)
    elif integrations_service.apply_checker_result(payload) is None:
        abort(404)
    return jsonify(state="ok", execution_id=str(execution_id))


@executor_bp.post("/test-artifacts/status")
def artifact_status():
    geekexecutor.authenticate("test-artifacts")
    value = request.get_json()
    ids = value.get("ids") if isinstance(value, dict) else None
    if not isinstance(ids, list) or len(ids) > 200 or any(not isinstance(i, str) or not DIGEST.fullmatch(i) for i in ids):
        abort(422)
    present = set(db.session.scalars(db.select(ExecutionArtifact.digest).where(ExecutionArtifact.digest.in_(ids))))
    return jsonify(missing=[i for i in ids if i not in present])


@executor_bp.put("/test-artifacts/<digest>")
def upload_artifact(digest):
    claims = geekexecutor.verify(request.headers.get("Authorization", "").removeprefix("Bearer "),
                                 "geekexecutor", "test-artifact-upload")
    if not DIGEST.fullmatch(digest) or claims.get("body_sha256") != digest:
        abort(401)
    raw = get_input_stream(request.environ, max_content_length=32 * 1024 * 1024).read()
    if sha256(raw).hexdigest() != digest:
        abort(422)
    geekexecutor.store(raw)
    db.session.commit()
    return jsonify(state="ok")


@executor_bp.get("/artifacts/<digest>")
def download_artifact(digest):
    claims = geekexecutor.verify(request.args.get("token", ""), geekexecutor.CLIENT, "execution-artifact", ttl=300)
    if not DIGEST.fullmatch(digest) or claims.get("blob_id") != digest:
        abort(401)
    return Response(db.get_or_404(ExecutionArtifact, digest).content, mimetype="application/octet-stream")
