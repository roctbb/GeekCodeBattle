"""Real package import, draft lifecycle and checks for common C++ beginner errors."""
import copy
import importlib.util
import json
from pathlib import Path

import pytest

ROOT=Path(__file__).resolve().parents[2]
PACK=ROOT/'task_packs'/'grade8_cpp_chapter2'
spec=importlib.util.spec_from_file_location('grade8_cpp_import',ROOT/'backend/scripts/create_grade8_cpp_battle.py')
importer=importlib.util.module_from_spec(spec)
spec.loader.exec_module(importer)


def test_packages_fit_real_import_contract_and_api_limit():
    packs=importer.load_packs(PACK)
    assert [len(packs[level]['tasks']) for level in importer.LEVELS]==[8,10,6]
    rows=[row for p in packs.values() for row in p['tasks']]
    assert json.loads((PACK/'all.json').read_text())['tasks']==rows
    assert sum(len(t['config']['tests']) for t in rows)==1197
    for path in PACK.glob('*.json'):
        assert path.stat().st_size<4*1024*1024
    assert {p.stem for p in (PACK/'solutions').glob('*.cpp')}=={row['config']['pack_task_id'].split('/')[-1] for row in rows}
    assert {p.stem for p in (PACK/'statements').glob('*.md')}=={row['config']['pack_task_id'].split('/')[-1] for row in rows}
    for row in rows:
        key=row['config']['pack_task_id'].split('/')[-1]
        assert (PACK/'solutions'/f'{key}.cpp').is_file()
        assert (PACK/'statements'/f'{key}.md').read_text().strip().endswith(row['statement_md'])
        tests=row['config']['tests']
        assert len({case['input'] for case in tests})==len(tests)


def test_cases_reject_common_wrong_solutions():
    rows=json.loads((PACK/'all.json').read_text())['tasks']
    cases={row['config']['pack_task_id'].split('/')[-1]:row['config']['tests'] for row in rows}
    assert all(row['config']['source']['design']=='original' for row in rows)
    assert not ({row['config']['pack_task_id'].split('/')[-1] for row in rows} & set(importer.LESSON_KEYS))
    assert any(c['input']=='0 1\n' and c['expected']=='0 0' for c in cases['delivery'])
    # Closing time is excluded, including intervals crossing midnight.
    assert any(c['input']=='1320 120 120\n' and c['expected']=='CLOSED' for c in cases['pickup'])
    assert any(int(c['expected'])>2**31-1 for c in cases['deposits'])
    # Incoming objects cannot be sent on again during the same simultaneous step.
    assert any(c['input']=='4\n1 0 0 0\n' and c['expected']=='0 1 0 0' for c in cases['shelves'])
    def wrong_integer_mean(data):
        n,*a=map(int,data.split()); total=sum(a)
        mean=(abs(total)//n)*(-1 if total<0 else 1)
        return str(min(range(n),key=lambda i:abs(a[i]-mean))+1)
    assert any(wrong_integer_mean(c['input'])!=c['expected'] for c in cases['nearest_mean'])
    # C++ truncates negative averages towards zero, not towards minus infinity.
    assert any(c['input']=='1 2\n-2 -1\n' and c['expected']=='-1 -1' for c in cases['blur'])
    assert any(c['input']=='cat scatter cat\ncat\ndog\n' and c['expected']=='dog scatter dog' for c in cases['whole_words'])
    # Ignore blank lines as transmission data, but count them in line numbers.
    assert any(c['input']=='\na\n\nb\n' and c['expected']=='2 2 2 1' for c in cases['transmission'])
    assert any(c['input']=='adgbecf\n3\n' and c['expected']=='abcdefg' for c in cases['column_note'])


def add_teacher(db,User,role='teacher'):
    user=User(external_id='grade8-'+role,name='Teacher' if role=='teacher' else 'Student',role=role)
    db.session.add(user); db.session.commit()
    return user


def test_atomic_import_idempotence_manual_edits_and_hidden_tests(app,client):
    from app.extensions import db
    from app.models import User,Task,TaskPackage,Battle,BattleTask,BattleTaskPackage
    from app.services.reports_service import public_task
    from app.services.matchmaker_service import _choose_task_for_group
    from uuid import uuid4
    with app.app_context():
        teacher=add_teacher(db,User); teacher_id=teacher.id
        packs=importer.load_packs(PACK)
        battle,created,added=importer.create_battle(packs,teacher.id)
        battle_id=battle.id
        assert created and added==24 and battle.status=='draft' and battle.room_size==2 and battle.invite_code
        assert Task.query.count()==24 and TaskPackage.query.count()==3
        assert BattleTask.query.filter_by(battle_id=battle.id).count()==24
        assert BattleTaskPackage.query.filter_by(battle_id=battle.id).count()==3
        for task in Task.query.all():
            public=public_task(task)
            assert 'config' not in public and 'source' not in public
            assert len(public['public_tests'])==2
            assert all(t.get('hidden') is not True for t in public['public_tests'])
        student_id=uuid4()
        for rating,level in [(1000,'easy'),(1200,'medium'),(1600,'hard')]:
            assert _choose_task_for_group(battle.id,[student_id],{student_id:rating}).difficulty==level
        battle.title='Моя группа'; first=Task.query.first(); first.statement_md='Правка преподавателя'
        first_id=first.id; db.session.commit()
        same,created,added=importer.create_battle(packs,teacher.id)
        assert not created and not added and same.id==battle_id and same.title=='Моя группа'
        assert db.session.get(Task,first_id).statement_md=='Правка преподавателя'
        same.status='running'; db.session.commit()
        assert importer.create_battle(packs,teacher.id)[1:]==(False,0)
        assert Battle.query.count()==1 and Task.query.count()==24
    with client.session_transaction() as session:
        session['user_id']=str(teacher_id)
    response=client.get(f'/api/v1/battles/{battle_id}/tasks')
    assert response.status_code==200 and len(response.json)==24


def test_json_import_through_teacher_api(app,client):
    from app.extensions import db
    from app.models import User,Task
    with app.app_context():
        teacher=add_teacher(db,User); teacher_id=teacher.id
    with client.session_transaction() as session:
        session['user_id']=str(teacher_id)
    payload=json.loads((PACK/'all.json').read_text())
    response=client.post('/api/v1/task-packages/import',json=payload)
    assert response.status_code==201
    assert not response.json['errors'] and len(response.json['created_ids'])==24
    with app.app_context():
        assert Task.query.count()==24
        assert sum(len(t.config_json['tests']) for t in Task.query.all())==1197


def test_failed_import_rolls_back_and_student_cannot_own_battle(app):
    from app.extensions import db
    from app.models import User,Task,TaskPackage,Battle
    with app.app_context():
        teacher=add_teacher(db,User); student=add_teacher(db,User,'student')
        packs=importer.load_packs(PACK)
        with pytest.raises(ValueError,match='преподавателя'):
            importer.create_battle(packs,student.id)
        packs['hard']['tasks'][-1].pop('statement_md')
        with pytest.raises(KeyError):
            importer.create_battle(packs,teacher.id)
        assert Battle.query.count()==Task.query.count()==TaskPackage.query.count()==0


def test_new_tasks_cannot_be_added_to_running_battle(app):
    from app.extensions import db
    from app.models import User,Task
    with app.app_context():
        teacher=add_teacher(db,User); packs=importer.load_packs(PACK)
        battle,_,_=importer.create_battle(packs,teacher.id)
        battle.status='running'; db.session.commit()
        extra=copy.deepcopy(packs['hard']['tasks'][-1]); extra['config']['pack_task_id']+='/new'
        packs['hard']['tasks'].append(extra)
        with pytest.raises(ValueError,match='черновик'):
            importer.create_battle(packs,teacher.id)
        assert Task.query.count()==24


def test_import_into_pre_invite_schema_without_migration(app):
    from app.extensions import db
    from app.models import User,Task,Battle
    from sqlalchemy import Table,Column,MetaData,inspect,select
    with app.app_context():
        teacher=add_teacher(db,User)
        Battle.__table__.drop(db.engine)
        table=Table('battles',MetaData(),*(Column(c.name,c.type,primary_key=c.primary_key)
                    for c in Battle.__table__.columns if c.name not in {'invite_code','stopped_at'}))
        table.create(db.engine)
        packs=importer.load_packs(PACK)
        battle,created,added=importer.create_battle(lesson_edition(packs),teacher.id)
        assert created and added==24 and battle.status=='draft'
        assert Task.query.count()==24
        assert db.session.execute(select(table.c.title)).scalar_one()==importer.TITLE
        assert 'invite_code' not in {c['name'] for c in inspect(db.engine).get_columns('battles')}
        same,created,added=importer.create_battle(packs,teacher.id,replace_lesson_tasks=True)
        assert not created and added==24 and same.id==battle.id
        assert Task.query.count()==24
        assert all(t.config_json['source']['design']=='original' for t in Task.query.all())
        assert importer.create_battle(packs,teacher.id)[1:]==(False,0)


def lesson_edition(packs):
    old=copy.deepcopy(packs)
    for row,key in zip([row for pack in old.values() for row in pack['tasks']],importer.LESSON_KEYS):
        row['title']='Задание из урока '+key
        row['config']['pack_task_id']='grade8-cpp-ch2/'+key
        row['config']['source']['design']='lesson-derived'
    return old


def test_replacement_keeps_draft_and_removes_only_retired_pack_links(app):
    from app.extensions import db
    from app.models import User,Task,TaskPackage,TaskPackageTask,Battle,BattleTask
    with app.app_context():
        teacher=add_teacher(db,User)
        packs=importer.load_packs(PACK)
        battle,_,_=importer.create_battle(lesson_edition(packs),teacher.id)
        battle_id=battle.id
        old_task=Task.query.first()
        # Another package can legitimately keep using a previously imported task.
        other=TaskPackage(name='Другая подборка',created_by=teacher.id)
        db.session.add(other); db.session.flush()
        db.session.add(TaskPackageTask(package_id=other.id,task_id=old_task.id))
        old_id=old_task.id; other_id=other.id
        battle.title='Название преподавателя'; db.session.commit()
        with pytest.raises(ValueError,match='replace-lesson-tasks'):
            importer.create_battle(packs,teacher.id)
        same,created,added=importer.create_battle(packs,teacher.id,replace_lesson_tasks=True)
        assert same.id==battle_id and same.title=='Название преподавателя'
        assert not created and added==24 and Battle.query.count()==1
        assert Task.query.count()==25
        assert db.session.get(TaskPackageTask,(other_id,old_id)) is not None
        assert BattleTask.query.filter_by(battle_id=battle_id).count()==24
        active=Task.query.join(BattleTask,BattleTask.task_id==Task.id).filter(BattleTask.battle_id==battle_id).all()
        assert all(t.config_json['source']['design']=='original' for t in active)
        assert all(db.session.get(TaskPackageTask,(other_id,t.id)) is None for t in active)
        # The shared old task does not trigger another replacement on rerun.
        assert importer.create_battle(packs,teacher.id)[1:]==(False,0)


def test_failed_replacement_restores_previous_tasks_and_package_membership(app):
    from app.extensions import db
    from app.models import User,Task,TaskPackageTask,BattleTask
    with app.app_context():
        teacher=add_teacher(db,User); packs=importer.load_packs(PACK)
        battle,_,_=importer.create_battle(lesson_edition(packs),teacher.id)
        original_ids={t.id for t in Task.query.all()}
        packs['hard']['tasks'][-1].pop('statement_md')
        with pytest.raises(KeyError):
            importer.create_battle(packs,teacher.id,replace_lesson_tasks=True)
        assert {t.id for t in Task.query.all()}==original_ids
        assert BattleTask.query.filter_by(battle_id=battle.id).count()==24
        assert TaskPackageTask.query.count()==24


def test_replacement_refuses_drafts_with_room_history(app):
    from app.extensions import db
    from app.models import User,Task,Room
    with app.app_context():
        teacher=add_teacher(db,User); packs=importer.load_packs(PACK)
        battle,_,_=importer.create_battle(lesson_edition(packs),teacher.id)
        db.session.add(Room(battle_id=battle.id,status='finished')); db.session.commit()
        with pytest.raises(ValueError,match='историей раундов'):
            importer.create_battle(packs,teacher.id,replace_lesson_tasks=True)
        assert Task.query.count()==24
        assert all(t.config_json['source']['design']=='lesson-derived' for t in Task.query.all())
