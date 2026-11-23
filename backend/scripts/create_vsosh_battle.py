"""Import or extend the curated draft battle atomically, without duplicating tasks.

Run from the repository root; see task_packs/vsosh_9_11/README.md.
"""
import argparse
import json
import secrets
import sys
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from uuid import UUID, NAMESPACE_URL, uuid5

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))
DEFAULT_PACK_DIR = BACKEND.parent / 'task_packs' / 'vsosh_9_11'
LEVELS = ('easy', 'medium', 'hard')
# The original release used its version in UUIDs. Freeze that namespace so
# subsequent content releases extend the same collection instead of cloning it.
COLLECTION_ID = '1.0.0'


def load_packs(directory):
    packs, keys = {}, set()
    for level in LEVELS:
        pack = json.loads((Path(directory) / f'{level}.json').read_text())
        if pack.get('format') != 'task-package-v1' or not pack.get('version') or not pack.get('name'):
            raise ValueError(f'{level}: invalid package metadata')
        if not isinstance(pack.get('tasks'), list) or not pack['tasks']:
            raise ValueError(f'{level}: no tasks')
        for task in pack['tasks']:
            config = task.get('config', {})
            key = config.get('pack_task_id')
            if not key or key in keys:
                raise ValueError(f'{level}: duplicate/missing pack_task_id')
            keys.add(key)
            if task.get('difficulty') != level or task.get('check_type') != 'tests':
                raise ValueError(f'{key}: invalid difficulty/check_type')
            if not task.get('title') or not task.get('statement_md') or not config.get('source', {}).get('url'):
                raise ValueError(f'{key}: missing statement/source')
            tests = config.get('tests', [])
            if (not tests or not any(t.get('hidden') is True for t in tests)
                    or not any(not t.get('hidden', False) for t in tests)):
                raise ValueError(f'{key}: public and hidden tests required')
            for test in tests:
                if not isinstance(test.get('input'), str) or not isinstance(test.get('expected'), str):
                    raise ValueError(f'{key}: tests must contain strings')
        packs[level] = pack
    if len({p['version'] for p in packs.values()}) != 1:
        raise ValueError('Package versions differ')
    return packs


def create_battle(packs, teacher_id):
    from app.extensions import db
    from app.models import User, Task, TaskPackage, TaskPackageTask, Battle, BattleTask, BattleTaskPackage
    from sqlalchemy import Table, Column, MetaData, select, inspect

    teacher_id = UUID(str(teacher_id))
    teacher = db.session.get(User, teacher_id)
    if not teacher or teacher.role not in {'teacher', 'admin'}:
        raise ValueError('Укажите UUID существующего преподавателя или администратора')
    namespace = uuid5(NAMESPACE_URL, f'geekcodebattle/vsosh-9-11/{COLLECTION_ID}/{teacher_id}')
    battle_id = uuid5(namespace, 'battle')
    # Content import also works on the pre-invite schema (0003/0004). Inspect
    # columns: ORM Battle SELECT/INSERT references the new columns. Keep model
    # types because SQLite reflection does not recognize PostgreSQL's UUID.
    # No schema migrations or updates to pre-existing battles are necessary.
    present = {c['name'] for c in inspect(db.session.connection()).get_columns('battles')}
    table = Table('battles', MetaData(), *(Column(c.name, c.type) for c in Battle.__table__.columns if c.name in present))
    existing = db.session.execute(select(table).where(table.c.id == battle_id).with_for_update()).mappings().first()
    pending = [(level,row,uuid5(namespace,row['config']['pack_task_id']))
               for level,pack in packs.items() for row in pack['tasks']
               if db.session.get(Task,uuid5(namespace,row['config']['pack_task_id'])) is None]
    if existing and not pending:
        return SimpleNamespace(**existing,added_tasks=0), False
    if existing and existing['status'] != 'draft':
        raise ValueError('Расширение разрешено только для черновика; создайте отдельный батл для нового набора')
    try:
        years = [row['config']['source']['year'] for pack in packs.values() for row in pack['tasks']]
        title = f'ВсОШ {min(years)}–{max(years)} · Сильные 9–11'
        if existing:
            values = dict(existing)
            if values['title'] == 'ВсОШ 2022–2024 · Сильные 9–11':
                values['title'] = title
                db.session.execute(table.update().where(table.c.id==battle_id).values(title=title,updated_at=datetime.now(timezone.utc)))
        else:
            values = dict(id=battle_id, title=title, status='draft', room_size=2, created_by=teacher_id,
                          created_at=datetime.now(timezone.utc), updated_at=datetime.now(timezone.utc))
            if 'invite_code' in table.c:
                values['invite_code'] = secrets.token_hex(6).upper()
            db.session.execute(table.insert().values(**values))
        battle = SimpleNamespace(**values)
        for level, pack in packs.items():
            package_id = uuid5(namespace, f'package/{level}')
            package = db.session.get(TaskPackage,package_id)
            if package is None:
                package = TaskPackage(id=package_id, name=pack['name'], description=pack['description'], created_by=teacher_id)
                db.session.add(package)
                db.session.flush()
            elif (package.description or '').startswith('ВсОШ 2022–2024, сильные участники'):
                package.description = pack['description']
            if db.session.get(BattleTaskPackage,(battle.id,package.id)) is None:
                db.session.add(BattleTaskPackage(battle_id=battle.id, package_id=package.id))
            for task_level,row,task_id in pending:
                if task_level != level:
                    continue
                config = {**row['config'], '_package': {k: pack.get(k) for k in ('name','version','description')}}
                task = Task(id=task_id, title=row['title'], statement_md=row['statement_md'],
                            difficulty=row['difficulty'], check_type=row['check_type'],
                            config_json=config, created_by=teacher_id)
                db.session.add(task)
                db.session.flush()
                db.session.add(TaskPackageTask(package_id=package.id, task_id=task.id))
                db.session.add(BattleTask(battle_id=battle.id, task_id=task.id))
        db.session.commit()
        battle.added_tasks = len(pending)
        return battle, not bool(existing)
    except Exception:
        db.session.rollback()
        raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--pack-dir', type=Path, default=DEFAULT_PACK_DIR)
    parser.add_argument('--teacher-id', type=UUID)
    parser.add_argument('--validate-only', action='store_true', help='Проверить JSON без подключения к БД')
    args = parser.parse_args()
    try:
        packs = load_packs(args.pack_dir)
        counts = {level: len(pack['tasks']) for level, pack in packs.items()}
        if args.validate_only:
            print(json.dumps({'valid': True, 'tasks': counts}, ensure_ascii=False))
            return
        if not args.teacher_id:
            parser.error('--teacher-id required unless --validate-only')
        from app import create_app
        with create_app().app_context():
            battle, created = create_battle(packs, args.teacher_id)
            print(json.dumps(dict(created=created, battle_id=str(battle.id), title=battle.title,
                                  status=battle.status, added_tasks=battle.added_tasks, tasks=counts), ensure_ascii=False))
    except (ValueError, OSError) as exc:
        parser.exit(1, f'{exc}\n')


if __name__ == '__main__':
    main()
