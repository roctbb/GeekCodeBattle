from flask import Flask, jsonify
from flask_cors import CORS
from flask import session, request, g
from time import monotonic
from flask_socketio import join_room, leave_room
from werkzeug.middleware.proxy_fix import ProxyFix

from .config import Config
from .celery_app import init_celery
from .extensions import db, migrate, socketio
from .services import presence_service, presence_runtime, realtime_service, battles_service


_socket_user_by_sid = {}
_socket_count_by_user = {}
_socket_scope_by_sid = {}


def _normalize_scope_value(value):
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def _update_socket_scopes_for_sid(sid, *, battle_id=None, room_id=None, match_id=None):
    if not sid:
        return

    next_scope = {
        "battle": _normalize_scope_value(battle_id),
        "room": _normalize_scope_value(room_id),
        "match": _normalize_scope_value(match_id),
    }
    prev_scope = _socket_scope_by_sid.get(sid, {})

    for scope_name in ("battle", "room", "match"):
        prev_id = prev_scope.get(scope_name)
        next_id = next_scope.get(scope_name)
        if prev_id and prev_id != next_id:
            leave_room(f"{scope_name}:{prev_id}")
        if next_id:
            join_room(f"{scope_name}:{next_id}")

    _socket_scope_by_sid[sid] = next_scope


def _mark_user_online(user_id):
    state = presence_service.set_user_online(user_id)
    if state.get("changed"):
        realtime_service.emit_presence_updated(
            battle_ids=state.get("battle_ids"),
            room_ids=state.get("room_ids"),
            match_ids=state.get("match_ids"),
        )
    return state


def _mark_user_offline(user_id):
    state = presence_service.set_user_offline(user_id)
    if state.get("changed"):
        realtime_service.emit_presence_updated(
            battle_ids=state.get("battle_ids"),
            room_ids=state.get("room_ids"),
            match_ids=state.get("match_ids"),
        )
    return state


def create_app(config=None) -> Flask:
    app = Flask(__name__)
    app.config.from_object(Config)
    if config:
        app.config.update(config)
    from .services.geekexecutor import validate_config
    validate_config(app.config)
    if app.config["PROXY_FIX_ENABLED"]:
        # The container proxy forwards one trusted protocol value and appends an IP.
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=2, x_proto=1)

    origins = [app.config["FRONTEND_URL"].rstrip("/")]
    CORS(app, supports_credentials=True, origins=origins)

    db.init_app(app)
    migrate.init_app(app, db)
    socketio.init_app(app, cors_allowed_origins=origins,
                     message_queue=app.config["SOCKETIO_MESSAGE_QUEUE"] or None,
                     channel="geekcodebattle", async_mode=app.config["SOCKETIO_ASYNC_MODE"])
    init_celery(app)
    from . import models  # noqa: F401

    from .routes.auth import auth_bp
    from .routes.battles import battles_bp
    from .routes.tasks import tasks_bp
    from .routes.queue import queue_bp
    from .routes.rooms import rooms_bp
    from .routes.matches import matches_bp
    from .routes.executor import executor_bp
    from .routes.integrations import integrations_bp
    from .routes.results import results_bp
    from .routes.course_planner import planner_bp
    from .routes.cooperative import cooperative_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(battles_bp)
    app.register_blueprint(tasks_bp)
    app.register_blueprint(queue_bp)
    app.register_blueprint(rooms_bp)
    app.register_blueprint(matches_bp)
    app.register_blueprint(executor_bp)
    app.register_blueprint(integrations_bp)
    app.register_blueprint(results_bp)
    app.register_blueprint(planner_bp)
    app.register_blueprint(cooperative_bp)
    app.register_blueprint(planner_bp, url_prefix='/api/integrations/course-planner/v1', name='course_planner_api')

    @app.before_request
    def start_api_timing():
        g.api_started = monotonic()

    from .services.guard_service import request_guard
    app.before_request(request_guard)

    @app.after_request
    def private_api(response):
        response.headers.add('Server-Timing', f"app;dur={(monotonic()-getattr(g, 'api_started', monotonic()))*1000:.1f}")
        for name in ('guard_start', 'guard_consume'):
            if hasattr(g, name):
                response.headers.add('Server-Timing', f'{name};dur={getattr(g, name):.1f}')
        if getattr(g, 'guard_cache_hit', False):
            response.headers.add('Server-Timing', 'guard_cache;desc="hit";dur=0')
        if request.path.startswith('/api/'):
            response.headers['Cache-Control'] = 'no-store'
        if request.method == 'GET' and response.status_code == 200 and response.is_json and len(response.get_data()) > 2048:
            import hashlib
            etag = hashlib.sha256(response.get_data()).hexdigest()
            response.set_etag(etag)
            if request.if_none_match.contains(etag):
                response.status_code = 304
                response.set_data(b'')
        return response

    @socketio.on("subscribe")
    def handle_subscribe(data):
        from .auth import current_user
        from .access import allowed_scopes
        user = current_user()
        if user is None:
            return {"error": "Unauthorized"}
        if not isinstance(data, dict):
            return {"error": "Invalid subscription"}
        scopes = allowed_scopes(user, data)
        if scopes is None:
            return {"error": "Forbidden"}
        from .models import Battle, Room, Match
        from .utils import as_uuid
        from .services.guard_service import require_access
        from werkzeug.exceptions import HTTPException
        battle_ids = {scopes['battle_id']} if scopes['battle_id'] else set()
        if scopes['room_id']:
            battle_ids.add(str(db.session.get(Room, as_uuid(scopes['room_id'])).battle_id))
        if scopes['match_id']:
            match = db.session.get(Match, as_uuid(scopes['match_id']))
            battle_ids.add(str(db.session.get(Room, match.room_id).battle_id))
        if len(battle_ids) > 1:
            return {'error': 'Forbidden'}
        proof = data.get('guard') if isinstance(data.get('guard'), dict) else {}
        try:
            for battle_id in battle_ids:
                require_access(db.session.get(Battle, as_uuid(battle_id)), user,
                    operation=['socket', scopes], ticket=proof.get('ticket'), proof_ids=proof.get('proof_ids'))
        except HTTPException as error:
            return error.response.get_json() if error.response else {'error': 'Forbidden'}
        sid = request.sid
        previous_battle = _socket_scope_by_sid.get(sid, {}).get("battle")
        if previous_battle:
            leave_room(f"staff:battle:{previous_battle}")
        _update_socket_scopes_for_sid(
            sid, **scopes,
        )
        if user.role in {"teacher", "admin"} and scopes["battle_id"]:
            join_room(f"staff:battle:{scopes['battle_id']}")
        user_id = session.get("user_id")
        if user_id:
            join_room(f"user:{user_id}")
            if sid and sid not in _socket_user_by_sid:
                _socket_user_by_sid[sid] = str(user_id)
                _socket_count_by_user[str(user_id)] = _socket_count_by_user.get(str(user_id), 0) + 1
                if _socket_count_by_user[str(user_id)] == 1:
                    presence_runtime.set_online(str(user_id))
                    _mark_user_online(user_id)
        return {"status": "subscribed"}

    @socketio.on("connect")
    def handle_connect():
        from .auth import current_user
        user = current_user()
        user_id = str(user.id) if user else None
        sid = request.sid
        if not user_id or not sid:
            return False
        join_room(f"user:{user_id}")
        if user.role in {"teacher", "admin"}:
            join_room("staff")
        if sid in _socket_user_by_sid:
            return
        user_key = str(user_id)
        _socket_user_by_sid[sid] = user_key
        _socket_count_by_user[user_key] = _socket_count_by_user.get(user_key, 0) + 1
        if _socket_count_by_user[user_key] == 1:
            presence_runtime.set_online(user_key)
            _mark_user_online(user_id)

    @socketio.on("disconnect")
    def handle_disconnect():
        sid = request.sid
        _socket_scope_by_sid.pop(sid, None)
        user_key = _socket_user_by_sid.pop(sid, None)
        if not user_key:
            return
        current = _socket_count_by_user.get(user_key, 0)
        next_count = max(0, current - 1)
        if next_count == 0:
            _socket_count_by_user.pop(user_key, None)
            presence_runtime.set_offline(user_key)
            _mark_user_offline(user_key)
        else:
            _socket_count_by_user[user_key] = next_count

    @app.get("/api/v1/health")
    def health():
        from sqlalchemy import text
        try:
            db.session.execute(text("SELECT 1"))
            if app.config["SOCKETIO_MESSAGE_QUEUE"]:
                import redis
                redis.from_url(app.config["SOCKETIO_MESSAGE_QUEUE"], socket_connect_timeout=2,
                               socket_timeout=2).ping()
        except Exception:
            db.session.rollback()
            return jsonify({"status": "unavailable"}), 503
        return jsonify({"status": "ok"})

    if app.config.get("AUTO_CREATE_DB", False):
        with app.app_context():
            try:
                db.create_all()
            except Exception:
                # Database may be unavailable during local import checks.
                pass

    return app
