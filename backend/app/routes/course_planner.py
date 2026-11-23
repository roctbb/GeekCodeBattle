"""Read-only course planner catalog. Checkers, solutions and invite codes stay private."""
import base64
import hashlib
import json
import uuid
from functools import wraps

import jwt
from flask import Blueprint, current_app, g, jsonify, request
from sqlalchemy.orm import load_only

from ..extensions import db
from ..models import User, Battle, Task, TaskPackage
from ..models.task_package import TaskPackageTask

planner_bp = Blueprint('course_planner', __name__, url_prefix='/integrations/course-planner/v1')
TYPES = {'battle': 'Соревнование', 'package': 'Подборка заданий', 'task': 'Задание'}


def failure(code, message, status):
    return jsonify({'code': code, 'message': message}), status


def planner_required(fn):
    @wraps(fn)
    def decorated(*args, **kwargs):
        secret = current_app.config.get('COURSE_PLANNER_SECRET')
        if not secret:
            return failure('integration_not_configured', 'Integration is not configured', 503)
        try:
            auth = request.headers.get('Authorization', '')
            if not auth.startswith('Bearer '):
                raise ValueError('missing bearer')
            claims = jwt.decode(auth[7:], secret, algorithms=['HS256'], audience='geekbattle', issuer='codingprojects',
                                options={'require': ['sub', 'iat', 'exp', 'purpose', 'scope']})
            needed = 'content:read' if request.path.endswith('/detail') else 'catalog:read'
            if claims['purpose'] != 'course-planner' or needed not in set(claims['scope'].split()):
                raise ValueError('invalid purpose or scope')
            if type(claims['iat']) is not int or type(claims['exp']) is not int or not 0 < claims['exp'] - claims['iat'] <= 60:
                raise ValueError('invalid lifetime')
        except (jwt.PyJWTError, ValueError, TypeError, KeyError, AttributeError):
            return failure('integration_unauthorized', 'Unauthorized', 401)
        actor = User.query.filter_by(external_id=str(claims['sub'])).first()
        if not actor or actor.role not in ('teacher', 'admin'):
            return failure('access_denied', 'Forbidden', 403)
        g.planner_actor = actor
        return fn(*args, **kwargs)
    return decorated


@planner_bp.get('/manifest')
@planner_required
def manifest():
    return jsonify({'protocol_version': '1', 'provider_key': 'geekbattle', 'display_name': 'GeekBattle',
                    'resource_types': [{'key': key, 'label': label, 'capabilities': {'children': key == 'package', 'course_deadline': 'planner'}} for key, label in TYPES.items()],
                    'pagination': {'mode': 'cursor', 'default_limit': 25, 'max_limit': 50},
                    'search': {'server_side': True, 'fields': ['title']}})


def query_for(kind):
    if kind == 'battle':
        return Battle.query.options(load_only(Battle.id, Battle.title, Battle.status, Battle.room_size, Battle.created_at))
    if kind == 'package':
        return TaskPackage.query.options(load_only(TaskPackage.id, TaskPackage.name, TaskPackage.updated_at))
    return Task.query.options(load_only(Task.id, Task.title, Task.difficulty, Task.is_active, Task.updated_at))


def card(kind, row):
    frontend = current_app.config['FRONTEND_URL'].rstrip('/')
    title = row.name if kind == 'package' else row.title
    metadata = {'room_size': row.room_size} if kind == 'battle' else ({'difficulty': row.difficulty} if kind == 'task' else {})
    state = row.status if kind == 'battle' else ('active' if kind == 'package' or row.is_active else 'archived')
    revision = hashlib.sha256(json.dumps([str(row.id), title, state, metadata, str(row.created_at if kind == 'battle' else row.updated_at)], sort_keys=True).encode()).hexdigest()
    return {'external_id': str(row.id), 'type': kind, 'type_label': TYPES[kind], 'title': title[:500],
            'open_url': frontend + ('/battles/' if kind == 'battle' else '/packages/') + str(row.id) if kind != 'task' else None,
            'source_revision': revision, 'source_state': state, 'public_metadata': metadata}


def list_response(parent=None):
    kind = request.args.get('type', '') if parent is None else 'task'
    search = request.args.get('query', '').strip()
    if kind and kind not in TYPES or len(search) > 200:
        return failure('invalid_filter', 'Invalid type or query', 422)
    try:
        limit = int(request.args.get('limit', 25))
        if not 1 <= limit <= 50:
            raise ValueError()
    except (ValueError, TypeError):
        return failure('invalid_filter', 'Limit must be between 1 and 50', 422)
    signature = hashlib.sha256(json.dumps([str(g.planner_actor.id), kind, search, str(parent or '')], ensure_ascii=False).encode()).hexdigest()
    after_type, after_id = '', None
    cursor = request.args.get('cursor')
    if cursor:
        try:
            if len(cursor) > 4096:
                raise ValueError()
            data = json.loads(base64.urlsafe_b64decode(cursor.encode()))
            if data['signature'] != signature or data['type'] not in TYPES:
                raise ValueError()
            after_type, after_id = data['type'], uuid.UUID(data['after'])
        except (ValueError, KeyError, TypeError):
            return failure('cursor_expired', 'Refresh the catalog from the first page', 409)
    items = []
    for current_type in ([kind] if kind else sorted(TYPES)):
        if current_type < after_type:
            continue
        query = query_for(current_type)
        if parent is not None:
            query = query.join(TaskPackageTask, TaskPackageTask.task_id == Task.id).filter(TaskPackageTask.package_id == parent)
        model = {'battle': Battle, 'package': TaskPackage, 'task': Task}[current_type]
        title = model.name if current_type == 'package' else model.title
        if search:
            escaped = search.replace('\\', '\\\\').replace('%', '\\%').replace('_', '\\_')
            query = query.filter(title.ilike('%' + escaped + '%', escape='\\'))
        if current_type == after_type and after_id is not None:
            query = query.filter(model.id > after_id)
        rows = query.order_by(model.id).limit(limit + 1 - len(items)).all()
        items.extend(card(current_type, row) for row in rows)
        if len(items) > limit:
            break
    more = len(items) > limit
    items = items[:limit]
    next_cursor = base64.urlsafe_b64encode(json.dumps({'signature': signature, 'type': items[-1]['type'], 'after': items[-1]['external_id']}).encode()).decode() if more else None
    return jsonify({'protocol_version': '1', 'provider_key': 'geekbattle', 'items': items,
                    'page': {'has_more': more, 'next_cursor': next_cursor, 'total_count': None}})


@planner_bp.get('/resources')
@planner_required
def resources():
    return list_response()


@planner_bp.get('/resources/children')
@planner_required
def children():
    try:
        if request.args.get('type') != 'package':
            raise ValueError()
        parent = uuid.UUID(request.args.get('external_id', ''))
    except (ValueError, TypeError, AttributeError):
        return failure('resource_not_found', 'Material not found', 404)
    if not db.session.get(TaskPackage, parent):
        return failure('resource_not_found', 'Material not found', 404)
    return list_response(parent)


@planner_bp.get('/resources/detail')
@planner_required
def detail():
    kind = request.args.get('type')
    try:
        if kind not in TYPES:
            raise ValueError()
        external_id = uuid.UUID(request.args.get('external_id', ''))
    except (ValueError, TypeError, AttributeError):
        return failure('resource_not_found', 'Material not found', 404)
    model = {'battle': Battle, 'package': TaskPackage, 'task': Task}[kind]
    row = query_for(kind).filter(model.id == external_id).first()
    return jsonify(card(kind, row)) if row else failure('resource_not_found', 'Material not found', 404)
