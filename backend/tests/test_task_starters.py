from copy import deepcopy
from uuid import UUID
import importlib.util
import json
from pathlib import Path

import sqlalchemy as sa
from alembic.migration import MigrationContext
from alembic.operations import Operations

from test_flow import login_dev
from test_cooperative import setup_game
from test_reliability import setup_room


def test_starters_roundtrip_validation_and_clear(app):
    teacher=app.test_client()
    login_dev(teacher,'starter-teacher','Teacher','teacher')
    row=dict(title='Starter',statement_md='Solve',difficulty='easy',check_type='tests',
             config={'tests':[{'input':'1','expected':'2'}]},starter_code={'python':'# TODO\n','cpp':'int main(){}\n'})
    imported=teacher.post('/api/v1/task-packages/import',json={'name':'Starters','tasks':[row]})
    assert imported.status_code==201 and not imported.json['errors']
    pid=imported.json['package']['id']; tid=imported.json['created_ids'][0]
    assert teacher.get(f'/api/v1/tasks/{tid}').json['starter_code']==row['starter_code']
    assert teacher.get(f'/api/v1/task-packages/{pid}/export').json['tasks'][0]['starter_code']==row['starter_code']
    for value in ('code',{'java':'code'},{'python':3},{'python':'x'*(256*1024+1)}):
        assert teacher.patch(f'/api/v1/tasks/{tid}',json={'starter_code':value}).status_code==400
    assert teacher.patch(f'/api/v1/tasks/{tid}',json={'starter_code':{}}).json['starter_code']=={}


def test_cooperative_and_duel_serve_their_issued_starter(app):
    from app.models import Match,Task
    from app.extensions import db
    _,bid,tasks,students=setup_game(app)
    with app.app_context():
        match=Match.query.filter_by(task_id=UUID(tasks[0])).one()
        match.task_snapshot={**deepcopy(match.task_snapshot),'starter_code':{'python':'# issued coop'}}
        db.session.get(Task,match.task_id).starter_code={'python':'# later edit'}
        db.session.commit()
    catalog=students[0][0].get(f'/api/v1/battles/{bid}/cooperative').json['tasks']
    assert next(t for t in catalog if t['id']==tasks[0])['starter_code']=={'python':'# issued coop'}
    _,_,players,room=setup_room(app)
    with app.app_context():
        match=db.session.get(Match,UUID(room['match_id']))
        match.task_snapshot={**deepcopy(match.task_snapshot),'starter_code':{'python':'# issued duel'}}
        db.session.get(Task,match.task_id).starter_code={'python':'# later edit'}
        db.session.commit()
    assert players[0][0].get('/api/v1/rooms/'+room['room_id']).json['task']['starter_code']=={'python':'# issued duel'}


def test_starter_migration_moves_only_known_pack_scaffolds_and_preserves_issued_version():
    path=Path(__file__).parents[1]/'migrations/versions/0019_task_starter_code.py'
    spec=importlib.util.spec_from_file_location('starter_migration',path)
    migration=importlib.util.module_from_spec(spec);spec.loader.exec_module(migration)
    def statement(code):
        return 'Solve.\n\n## Шаблон решения\n\nСкопируйте полную программу в редактор и заполните функцию с `TODO`. Чтение и вывод уже готовы. Можно отправить и собственную полную программу.\n\n```python\n'+code+'\n```\n\nLimits.\n'
    with sa.create_engine('sqlite://').begin() as connection:
        connection.execute(sa.text('CREATE TABLE tasks (id TEXT PRIMARY KEY, statement_md TEXT, config_json JSON)'))
        connection.execute(sa.text('CREATE TABLE matches (id TEXT PRIMARY KEY, task_id TEXT, task_snapshot JSON)'))
        for id,config in [('known',{'pack_task_id':'cooperative-2026/grade10_signals/01_window'}),('unknown',{})]:
            connection.execute(sa.text('INSERT INTO tasks VALUES (:id,:statement,:config)'),{'id':id,'statement':statement('# TODO library'),'config':json.dumps(config)})
        connection.execute(sa.text('INSERT INTO matches VALUES (:id,:task,:snapshot)'),{'id':'round','task':'known','snapshot':json.dumps({'statement_md':statement('# TODO issued'),'config':{'tests':[{'hidden':True}]}})})
        with Operations.context(MigrationContext.configure(connection)):
            migration.upgrade()
            rows={r['id']:r for r in connection.execute(sa.text('SELECT * FROM tasks')).mappings()}
            assert json.loads(rows['known']['starter_code'])=={'python':'# TODO library\n'}
            assert rows['known']['statement_md']=='Solve.\n\nLimits.\n'
            assert json.loads(rows['unknown']['starter_code'])=={} and '## Шаблон решения' in rows['unknown']['statement_md']
            frozen=json.loads(connection.execute(sa.text('SELECT task_snapshot FROM matches')).scalar_one())
            assert frozen['starter_code']=={'python':'# TODO issued\n'}
            assert frozen['config']=={'tests':[{'hidden':True}]}
            migration.downgrade()
            assert '# TODO library' in connection.execute(sa.text("SELECT statement_md FROM tasks WHERE id='known'")).scalar_one()

            migration.upgrade()
            assert json.loads(connection.execute(sa.text("SELECT starter_code FROM tasks WHERE id='known'")).scalar_one()) == {'python':'# TODO library\n'}
            snapshot=json.loads(connection.execute(sa.text('SELECT task_snapshot FROM matches')).scalar_one())
            assert snapshot['starter_code']=={'python':'# TODO issued\n'}


def test_starter_migration_rejects_modified_intro_and_unrelated_sections():
    path=Path(__file__).parents[1]/'migrations/versions/0019_task_starter_code.py'
    spec=importlib.util.spec_from_file_location('starter_migration_strict',path)
    migration=importlib.util.module_from_spec(spec);spec.loader.exec_module(migration)
    for middle in ('Авторское пояснение.\n\n', '## Дополнение\n\n'):
        text='## Шаблон решения\n\n'+migration.INTRO+'\n\n'+middle+'```python\n# TODO\n```\n'
        assert migration.split_starter(text) is None
