import time
import uuid

import jwt

from app.extensions import db
from app.models import User, Battle, Task, TaskPackage
from app.models.task_package import TaskPackageTask

SECRET = 'course-planner-test-signing-key-at-least-32-bytes'


def headers(subject='42', **extra):
    now = int(time.time())
    return {'Authorization': 'Bearer ' + jwt.encode({'iss': 'codingprojects', 'aud': 'geekbattle', 'sub': subject,
            'purpose': 'course-planner', 'scope': 'catalog:read content:read', 'iat': now, 'exp': now + 60, **extra}, SECRET, algorithm='HS256')}


def seed(app):
    app.config['COURSE_PLANNER_SECRET'] = SECRET
    with app.app_context():
        teacher = User(external_id='42', name='Teacher', role='teacher')
        student = User(external_id='43', name='Student', role='student')
        db.session.add_all([teacher, student])
        db.session.flush()
        tasks = [Task(id=uuid.UUID(int=(0xA << 124) + i), title=f'Task {i:03d}', statement_md='PRIVATE_STATEMENT', difficulty='easy',
                      check_type='tests', config_json={'tests': ['PRIVATE_TEST']}, created_by=teacher.id) for i in range(1, 62)]
        db.session.add_all(tasks)
        battle = Battle(title='Round', created_by=teacher.id, invite_code='PRIVATE_INVITE')
        package = TaskPackage(name='Pack', created_by=teacher.id)
        db.session.add_all([battle, package])
        db.session.flush()
        db.session.add(TaskPackageTask(package_id=package.id, task_id=tasks[0].id))
        db.session.commit()
        return str(package.id), str(battle.id)


def test_planner_uses_signed_external_identity_and_source_roles(app, client):
    seed(app)
    path = '/integrations/course-planner/v1/manifest'
    assert client.get(path).status_code == 401
    assert client.get(path, headers=headers('43')).status_code == 403
    assert client.get(path, headers=headers(aud='wrong')).status_code == 401
    assert client.get(path, headers=headers(exp=int(time.time()) + 600)).status_code == 401
    assert client.get(path, headers=headers()).status_code == 200


def test_planner_catalog_is_paginated_searchable_and_private_data_is_not_serialized(app, client):
    package, battle = seed(app)
    path = '/integrations/course-planner/v1/resources'
    first = client.get(path, query_string={'type': 'task'}, headers=headers())
    assert first.status_code == 200
    assert len(first.json['items']) == 25
    assert b'PRIVATE' not in first.data
    second = client.get(path, query_string={'type': 'task', 'cursor': first.json['page']['next_cursor']}, headers=headers())
    assert second.json['items'][0]['external_id'] == str(uuid.UUID(int=(0xA << 124) + 26))
    search = client.get(path, query_string={'type': 'task', 'query': '061'}, headers=headers())
    assert [row['title'] for row in search.json['items']] == ['Task 061']
    assert client.get(path, query_string={'limit': 500}, headers=headers()).status_code == 422
    assert client.get(path, query_string={'type': 'task', 'query': '061', 'cursor': first.json['page']['next_cursor']}, headers=headers()).status_code == 409
    detail = client.get(path + '/detail', query_string={'type': 'battle', 'external_id': battle}, headers=headers())
    assert detail.status_code == 200
    assert b'PRIVATE_INVITE' not in detail.data
    children = client.get(path + '/children', query_string={'type': 'package', 'external_id': package}, headers=headers())
    assert len(children.json['items']) == 1
    assert children.json['items'][0]['external_id'] == str(uuid.UUID(int=(0xA << 124) + 1))
