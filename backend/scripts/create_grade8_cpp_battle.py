"""Create the grade8_2026 chapter 2 draft with deterministic IDs, atomically.

Validate without a database: python backend/scripts/create_grade8_cpp_battle.py --validate-only
Import: backend/.venv/bin/python backend/scripts/create_grade8_cpp_battle.py --teacher-id UUID
"""
import argparse
import json
import secrets
import sys
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from uuid import UUID, NAMESPACE_URL, uuid5

BACKEND=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(BACKEND))
DEFAULT_PACK_DIR=BACKEND.parent/'task_packs'/'grade8_cpp_chapter2'
LEVELS=('easy','medium','hard')
TITLE='8 класс · Глава 2 · Знакомство с C++'
COLLECTION='geekcodebattle/grade8-2026-cpp-chapter2/v1'
# Retire only IDs created by the first, lesson-derived edition. Never infer
# ownership from task titles or remove other tasks from a teacher's draft.
LESSON_KEYS=('seconds','division','square_color','fibonacci','pattern','digits','minmax',
             'string_length','repair','reverse','rotate','above_average','symmetric','compare',
             'caesar','copy_concat','number_profile','magic','warming','perfect','mines','find',
             'text_report','vigenere')


def load_packs(directory):
    packs={}; keys=set()
    for level in LEVELS:
        pack=json.loads((Path(directory)/f'{level}.json').read_text())
        if pack.get('format')!='task-package-v1' or not pack.get('name') or not pack.get('version'):
            raise ValueError(f'{level}: неверный формат пакета')
        if not isinstance(pack.get('tasks'),list) or not pack['tasks']:
            raise ValueError(f'{level}: пустой список задач')
        for row in pack['tasks']:
            config=row.get('config',{}); key=config.get('pack_task_id')
            if not key or key in keys:
                raise ValueError(f'{level}: отсутствующий или повторяющийся pack_task_id')
            keys.add(key)
            if (row.get('difficulty')!=level or row.get('check_type')!='tests'
                    or row.get('languages')!=['cpp'] or not row.get('title') or not row.get('statement_md')):
                raise ValueError(f'{key}: неверное описание задачи')
            if not config.get('source',{}).get('path'):
                raise ValueError(f'{key}: не указан урок-источник')
            if config['source'].get('design')!='original':
                raise ValueError(f'{key}: нужны авторские задачи по темам главы')
            tests=config.get('tests')
            if (not isinstance(tests,list) or not tests
                    or not any(t.get('hidden') is True for t in tests)
                    or not any(t.get('hidden') is not True for t in tests)):
                raise ValueError(f'{key}: нужны публичные и скрытые тесты')
            for case in tests:
                if (not isinstance(case.get('input'),str) or not isinstance(case.get('expected'),str)
                        or ('hidden' in case and type(case['hidden']) is not bool)):
                    raise ValueError(f'{key}: неверные данные теста')
        packs[level]=pack
    if len({p['version'] for p in packs.values()})!=1:
        raise ValueError('Версии пакетов различаются')
    return packs


def create_battle(packs,teacher_id,*,replace_lesson_tasks=False):
    from app.extensions import db
    from app.models import User,Task,TaskPackage,TaskPackageTask,Battle,BattleTask,BattleTaskPackage,Room,Match
    from sqlalchemy import Column,MetaData,Table,inspect,select

    teacher_id=UUID(str(teacher_id))
    teacher=db.session.get(User,teacher_id)
    if teacher is None or teacher.role not in {'teacher','admin'}:
        raise ValueError('Нужен UUID существующего преподавателя или администратора')
    namespace=uuid5(NAMESPACE_URL,f'{COLLECTION}/{teacher_id}')
    battle_id=uuid5(namespace,'battle')
    columns={c['name'] for c in inspect(db.session.connection()).get_columns('battles')}
    legacy=not {'invite_code','stopped_at'}<=columns
    if legacy:
        # Content import is also valid on 0003/0004. Do not migrate an existing
        # database as a side effect; omit columns absent from its battle table.
        table=Table('battles',MetaData(),*(Column(c.name,c.type) for c in Battle.__table__.columns if c.name in columns))
        existing=db.session.execute(select(table).where(table.c.id==battle_id).with_for_update()).mappings().first()
        battle=SimpleNamespace(**existing) if existing else None
    else:
        battle=Battle.query.filter_by(id=battle_id).with_for_update().first()
    old_ids={uuid5(namespace,'grade8-cpp-ch2/'+key) for key in LESSON_KEYS}
    package_ids=[uuid5(namespace,'package/'+level) for level in LEVELS]
    linked_ids={tid for (tid,) in db.session.query(BattleTask.task_id).filter(
        BattleTask.battle_id==battle_id,BattleTask.task_id.in_(old_ids)).all()}
    linked_ids.update(tid for (tid,) in db.session.query(TaskPackageTask.task_id).filter(
        TaskPackageTask.package_id.in_(package_ids),TaskPackageTask.task_id.in_(old_ids)).all())
    obsolete=Task.query.filter(Task.id.in_(linked_ids),Task.created_by==teacher_id).all()
    obsolete=[t for t in obsolete if t.config_json.get('pack_task_id') in
              {'grade8-cpp-ch2/'+key for key in LESSON_KEYS}]
    if obsolete and not replace_lesson_tasks:
        raise ValueError('В базе есть первая подборка из уроков; замените её флагом --replace-lesson-tasks')
    pending=[(level,row,uuid5(namespace,row['config']['pack_task_id']))
             for level,pack in packs.items() for row in pack['tasks']
             if db.session.get(Task,uuid5(namespace,row['config']['pack_task_id'])) is None]
    if battle is not None and not pending and not obsolete:
        return battle,False,0
    if battle is not None and battle.status!='draft':
        raise ValueError('Добавление задач разрешено только в черновик')
    if obsolete and db.session.query(Room.id).filter_by(battle_id=battle_id).first():
        raise ValueError('Нельзя заменять задачи батла с историей раундов')
    created=battle is None
    try:
        if created:
            values=dict(id=battle_id,title=TITLE,status='draft',room_size=2,created_by=teacher_id)
            if 'invite_code' in columns:
                values['invite_code']=secrets.token_hex(6).upper()
            if legacy:
                values.update(created_at=datetime.now(timezone.utc),updated_at=datetime.now(timezone.utc))
                db.session.execute(table.insert().values(**values))
                battle=SimpleNamespace(**values)
            else:
                battle=Battle(**values)
                db.session.add(battle); db.session.flush()
        if obsolete:
            ids=[task.id for task in obsolete]
            BattleTask.query.filter(BattleTask.battle_id==battle_id,BattleTask.task_id.in_(ids)).delete(synchronize_session=False)
            TaskPackageTask.query.filter(TaskPackageTask.package_id.in_(package_ids),TaskPackageTask.task_id.in_(ids)).delete(synchronize_session=False)
            for task in obsolete:
                used=(db.session.query(BattleTask.task_id).filter_by(task_id=task.id).first()
                      or db.session.query(TaskPackageTask.task_id).filter_by(task_id=task.id).first()
                      or db.session.query(Match.id).filter_by(task_id=task.id).first())
                if not used:
                    db.session.delete(task)
            db.session.flush()
        for level,pack in packs.items():
            package_id=uuid5(namespace,'package/'+level)
            package=db.session.get(TaskPackage,package_id)
            if package is None:
                package=TaskPackage(id=package_id,name=pack['name'],description=pack.get('description'),created_by=teacher_id)
                db.session.add(package); db.session.flush()
            elif obsolete:
                package.description=pack.get('description')
            if db.session.get(BattleTaskPackage,(battle_id,package_id)) is None:
                db.session.add(BattleTaskPackage(battle_id=battle_id,package_id=package_id))
            for row_level,row,task_id in pending:
                if row_level!=level:
                    continue
                config={**row['config'],'_package':{k:pack.get(k) for k in ('name','description','version')}}
                task=Task(id=task_id,title=row['title'],statement_md=row['statement_md'],difficulty=level,
                          check_type='tests',config_json=config,languages=row['languages'],created_by=teacher_id)
                db.session.add(task); db.session.flush()
                db.session.add(TaskPackageTask(package_id=package_id,task_id=task_id))
                db.session.add(BattleTask(battle_id=battle_id,task_id=task_id))
        db.session.commit()
        return battle,created,len(pending)
    except Exception:
        db.session.rollback()
        raise


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--pack-dir',type=Path,default=DEFAULT_PACK_DIR)
    parser.add_argument('--teacher-id',type=UUID)
    parser.add_argument('--validate-only',action='store_true')
    parser.add_argument('--replace-lesson-tasks',action='store_true',
                        help='Заменить первую подборку из уроков авторскими задачами в черновике')
    args=parser.parse_args()
    try:
        packs=load_packs(args.pack_dir)
        counts={level:len(pack['tasks']) for level,pack in packs.items()}
        if args.validate_only:
            print(json.dumps(dict(valid=True,tasks=counts),ensure_ascii=False)); return
        if args.teacher_id is None:
            parser.error('--teacher-id обязателен без --validate-only')
        from app import create_app
        with create_app({'AUTO_CREATE_DB':False,'ROUND_TIMEOUT_BACKGROUND_ENABLED':False}).app_context():
            battle,created,added=create_battle(packs,args.teacher_id,replace_lesson_tasks=args.replace_lesson_tasks)
            print(json.dumps(dict(created=created,battle_id=str(battle.id),title=battle.title,
                                  status=battle.status,added_tasks=added,tasks=counts),ensure_ascii=False))
    except (ValueError,OSError) as exc:
        parser.exit(1,f'{exc}\n')


if __name__=='__main__':
    main()
