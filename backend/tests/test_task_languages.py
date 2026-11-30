from copy import deepcopy
from uuid import UUID

from test_flow import login_dev
from test_reliability import setup_room
from test_cooperative import setup_game


def test_import_export_keeps_fixed_and_package_default_languages(app):
    client=app.test_client()
    login_dev(client,'language-teacher','Teacher','teacher')
    task={'title':'Only C++','statement_md':'Solve','difficulty':'easy','check_type':'tests','config':{'tests':[{'input':'1','expected':'2'}]}}
    response=client.post('/api/v1/task-packages/import',json={'name':'C++ pack','languages':['cpp'],'tasks':[task,{**task,'title':'Only Python','languages':['python']}]})
    assert response.status_code==201
    tasks=client.get('/api/v1/task-packages/'+response.json['package']['id']).json['tasks']
    assert {t['title']:t['languages'] for t in tasks}=={'Only C++':['cpp'],'Only Python':['python']}
    exported=client.get('/api/v1/tasks/export').json['tasks']
    assert {t['title']:t['languages'] for t in exported}=={'Only C++':['cpp'],'Only Python':['python']}
    assert client.post('/api/v1/tasks',json={**task,'languages':[]}).status_code==400
    assert client.patch('/api/v1/tasks/'+tasks[0]['id'],json={'languages':['java']}).status_code==400


def test_duel_freezes_languages_and_rejects_other_language(app):
    from app.models import Match, Task
    from app.extensions import db
    teacher,bid,players,room=setup_room(app)
    with app.app_context():
        match=db.session.get(Match,UUID(room['match_id']))
        match.task_snapshot={**match.task_snapshot,'languages':['cpp']}
        db.session.get(Task,match.task_id).languages=['python']
        db.session.commit()
    client=players[0][0]
    path='/api/v1/rooms/'+room['room_id']
    assert client.get(path).json['task']['languages']==['cpp']
    assert client.post(path+'/submit',json={'language':'python','source_code':'print(2)'}).status_code==400
    assert client.post(path+'/submit',json={'language':'cpp','source_code':'int main(){}'}).status_code==202


def test_cooperative_task_uses_its_frozen_language(app):
    from app.models import Match, Task
    from app.extensions import db
    teacher,bid,tasks,students=setup_game(app)
    with app.app_context():
        match=Match.query.filter_by(task_id=UUID(tasks[0])).one()
        match.task_snapshot={**deepcopy(match.task_snapshot),'languages':['cpp']}
        db.session.get(Task,match.task_id).languages=['python']
        db.session.commit()
    client=students[0][0]
    path=f'/api/v1/battles/{bid}/cooperative'
    task=next(t for t in client.get(path).json['tasks'] if t['id']==tasks[0])
    assert task['languages']==['cpp']
    path+=f'/tasks/{tasks[0]}/submit'
    assert client.post(path,json={'language':'python','source_code':'print(2)'}).status_code==400
    assert client.post(path,json={'language':'cpp','source_code':'int main(){}'}).status_code==202


def test_language_migration_restores_known_packs_and_preserves_unknown_tasks():
    import importlib.util
    import json
    from pathlib import Path
    import sqlalchemy as sa
    from alembic.migration import MigrationContext
    from alembic.operations import Operations
    root=Path(__file__).parents[2]
    path=root/'backend/migrations/versions/0013_task_languages.py'
    spec=importlib.util.spec_from_file_location('task_language_migration',path)
    migration=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(migration)
    python_task=json.loads((root/'task_packs/grade7_python/tasks_grade7_python.json').read_text())[0]
    with sa.create_engine('sqlite://').begin() as connection:
        connection.execute(sa.text('CREATE TABLE tasks (id TEXT PRIMARY KEY, title TEXT NOT NULL, statement_md TEXT NOT NULL, difficulty TEXT NOT NULL, check_type TEXT NOT NULL, config_json JSON NOT NULL)'))
        for id,config in [('python',python_task['config']),('cpp',{'pack_task_id':'grade8-cpp-ch2/delivery'}),('unknown',{'tests':[]} )]:
            connection.execute(sa.text('INSERT INTO tasks VALUES (:id,:title,:statement_md,:difficulty,:check_type,:config)'),{**python_task,'id':id,'config':json.dumps(config)})
        with Operations.context(MigrationContext.configure(connection)):
            migration.upgrade()
            rows={id:json.loads(languages) for id,languages in connection.execute(sa.text('SELECT id,languages FROM tasks'))}
            assert rows=={'python':['python'],'cpp':['cpp'],'unknown':['python','cpp']}
            migration.downgrade()
        assert connection.execute(sa.text('SELECT count(*) FROM tasks')).scalar()==3
