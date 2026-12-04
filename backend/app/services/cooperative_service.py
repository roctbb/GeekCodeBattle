"""Cooperative lifecycle and rewards. All mutations serialize with checker callbacks."""
from copy import deepcopy
from datetime import datetime, timezone, timedelta
from types import SimpleNamespace

from ..extensions import db, socketio
from ..models import (Battle, BattleMember, CooperativeGame, CooperativeReward, Room, Match,
                      MatchParticipant, Submission, QueueEntry, User, Task, TaskPackage,
                      TaskPackageTask, BattleTask, BattleTaskPackage)
from ..utils import as_uuid
from . import cooperative_engine as engine
from . import cooperative_study as study
from .scoring_service import lock_scoring
from .rooms_service import _as_utc


def game_for(battle_id, lock=False):
    query = CooperativeGame.query.filter_by(battle_id=as_uuid(battle_id))
    if lock:
        lock_scoring()
        query = query.with_for_update().populate_existing()
    return query.first()


def task_for(match, *, copy_config=True):
    from .task_languages import for_match
    data = match.task_snapshot or {}
    return SimpleNamespace(id=match.task_id, title=data.get('title', ''), languages=for_match(match),
        starter_code=deepcopy(data.get('starter_code', {})),
        difficulty=data.get('difficulty', 'easy'), statement_md=data.get('statement_md', ''),
        check_type=data.get('check_type', 'tests'),
        config_json=deepcopy(data.get('config', {})) if copy_config else data.get('config', {}))


def task_snapshot(task):
    from .test_visibility import task_tests, is_hidden, public_test
    return {'id': str(task.id), 'title': task.title, 'statement_md': task.statement_md,
            'difficulty': task.difficulty, 'check_type': task.check_type,
            'languages': deepcopy(task.languages), 'starter_code': deepcopy(task.starter_code or {}),
            'public_tests': [public_test(test) for test in task_tests(task) if isinstance(test, dict) and not is_hidden(test)],
            'config': deepcopy(task.config_json)}


def prepare_package(game, package_id):
    """Validate an append without changing the existing catalog or fixed terrain."""
    package = db.session.get(TaskPackage, package_id)
    if not package:
        raise LookupError('Пакет не найден.')
    matches = Match.query.filter_by(room_id=game.room_id).all()
    issued = {match.task_id for match in matches}
    tasks = (Task.query.join(TaskPackageTask, TaskPackageTask.task_id == Task.id)
             .filter(TaskPackageTask.package_id == package.id, Task.is_active.is_(True))
             .order_by(Task.created_at, Task.id).all())
    tasks = [task for task in tasks if task.id not in issued]
    if not tasks:
        raise ValueError('В пакете нет новых активных задач.')
    members = {uid for (uid,) in db.session.query(MatchParticipant.student_id).join(Match).filter(
        Match.room_id == game.room_id).distinct()}
    members.update(row.user_id for row in QueueEntry.query.filter_by(battle_id=game.battle_id))
    world = game.world
    capacity = sum(engine.buildable(world, x, y) for y in range(world['rows']) for x in range(world['cols'])) + len(world['towers'])
    if max(6, world['players_at_start'], len(members)) * (len(issued) + len(tasks)) > capacity:
        raise ValueError('На карте недостаточно мест для башен. Выберите пакет поменьше.')
    return package, [(task, task_snapshot(task)) for task in tasks], members


def append_package(game, prepared):
    package, tasks, members = prepared
    if not db.session.get(BattleTaskPackage, (game.battle_id, package.id)):
        db.session.add(BattleTaskPackage(battle_id=game.battle_id, package_id=package.id))
    for task, snapshot in tasks:
        if not db.session.get(BattleTask, (game.battle_id, task.id)):
            db.session.add(BattleTask(battle_id=game.battle_id, task_id=task.id))
        match = Match(room_id=game.room_id, task_id=task.id, task_snapshot=snapshot)
        db.session.add(match)
        db.session.flush()
        for uid in members:
            db.session.add(MatchParticipant(match_id=match.id, student_id=uid))
    return len(tasks)


def start(battle):
    from .battles_service import list_battle_tasks
    now = datetime.now(timezone.utc)
    game = game_for(battle.id, lock=True)
    if game:
        game.last_tick_at = now
        db.session.get(Room, game.room_id).status = 'active'
    else:
        entries = QueueEntry.query.filter_by(battle_id=battle.id).all()
        if not entries:
            raise ValueError('Перед стартом в лобби должен войти хотя бы один ученик.')
        tasks = [task for task in list_battle_tasks(battle.id) if task.is_active]
        if not tasks:
            raise ValueError('Добавьте активные задачи перед запуском.')
        room = Room(battle_id=battle.id, status='active', started_at=now)
        db.session.add(room)
        db.session.flush()
        game = CooperativeGame(battle_id=battle.id, room_id=room.id,
            world=engine.new_world(len(entries), battle.duration_seconds, len(tasks)), last_tick_at=now)
        db.session.add(game)
        for task in tasks:
            match = Match(room_id=room.id, task_id=task.id, task_snapshot=task_snapshot(task))
            db.session.add(match)
            db.session.flush()
            for entry in entries:
                db.session.add(MatchParticipant(match_id=match.id, student_id=entry.user_id))
    battle.status = 'running'
    battle.started_at = battle.started_at or now
    battle.stopped_at = None
    db.session.commit()
    return game


def enroll(battle, user):
    game = game_for(battle.id, lock=True)
    if game:
        for match in Match.query.filter_by(room_id=game.room_id).all():
            if not MatchParticipant.query.filter_by(match_id=match.id, student_id=user.id).first():
                db.session.add(MatchParticipant(match_id=match.id, student_id=user.id))
        db.session.flush()


def leaderboard(battle_id, world=None):
    game = game_for(battle_id) if world is None else None
    world = world if world is not None else game.world if game else {}
    rewards = CooperativeReward.query.filter_by(battle_id=as_uuid(battle_id)).all()
    rows = []
    active_ids = {row.user_id for row in QueueEntry.query.filter_by(battle_id=as_uuid(battle_id)).all()}
    for member, user in db.session.query(BattleMember, User).join(User).filter(BattleMember.battle_id == as_uuid(battle_id)).all():
        uid = str(user.id)
        rows.append({'user_id': uid, 'name': user.name,
            'damage': round(sum(t.get('damage', 0) for t in world.get('towers', []) if t['owner_id'] == uid)),
            'solved': sum(r.student_id == user.id for r in rewards),
            'towers': sum(t['owner_id'] == uid for t in world.get('towers', [])),
            'active': user.id in active_ids})
    rows.sort(key=lambda row: (-row['damage'], -row['solved'], row['name'], row['user_id']))
    for index, row in enumerate(rows, 1):
        row['rank'] = index
    return rows


def finish_if_needed(battle, game):
    if game.world['phase'] not in engine.FINAL_PHASES or battle.status == 'finished':
        return False
    from .guard_service import mark_released
    now = datetime.now(timezone.utc)
    study.close(game, battle, now=now)
    battle.status = 'finished'
    battle.finished_at = now
    battle.stopped_at = now
    battle.guard_version += 1
    mark_released(battle.id)
    room = db.session.get(Room, game.room_id)
    room.status, room.finished_at = 'finished', now
    result = {'won': 'win', 'lost': 'loss', 'stopped': 'no_result'}[game.world['phase']]
    ranks = {row['user_id']: row['rank'] for row in leaderboard(battle.id, game.world)}
    for match in Match.query.filter_by(room_id=room.id).all():
        match.finished_at, match.finished_by = now, 'cooperative_' + game.world['phase']
        for participant in MatchParticipant.query.filter_by(match_id=match.id).all():
            participant.result_type = result
            participant.place = ranks.get(str(participant.student_id))
    return True


def reopen(battle, game):
    """Prepare a finished field for an explicit teacher-controlled resume."""
    battle.status, battle.finished_at = 'stopped', None
    battle.stopped_at = datetime.now(timezone.utc)
    game.last_tick_at = battle.stopped_at
    room = db.session.get(Room, game.room_id)
    room.status, room.finished_at = 'paused', None
    for match in Match.query.filter_by(room_id=game.room_id).all():
        match.finished_at, match.finished_by = None, None
        for participant in MatchParticipant.query.filter_by(match_id=match.id).all():
            participant.result_type, participant.place = None, None


def publish(battle_id, world):
    socketio.emit('cooperative_state', {'battle_id': str(battle_id), 'world': world}, room=f'battle:{battle_id}')
    if world['phase'] in engine.FINAL_PHASES:
        from .guard_service import flush_releases
        from .realtime_service import emit_battle_status_changed
        flush_releases()
        emit_battle_status_changed(battle_id, 'finished')


def synchronize(game, battle, now=None):
    """Settle combat before a command. An outage freezes the game, never replays it.

    Small scheduler delays are simulated normally. A gap above ten seconds is
    treated as downtime, including for commands that arrive before the first tick.
    """
    if battle.status != 'running' or game.world['phase'] in engine.FINAL_PHASES:
        return False
    now = now or datetime.now(timezone.utc)
    elapsed = max(0., (now - _as_utc(game.last_tick_at)).total_seconds())
    if elapsed < .04:
        return False
    world = deepcopy(game.world)
    if elapsed > 10:
        from ..models import CooperativeStudyFocus, CooperativeTaskStudy
        for focus in CooperativeStudyFocus.query.filter_by(battle_id=battle.id).all():
            if focus.match_id:
                measurement = db.session.get(CooperativeTaskStudy, (focus.match_id, focus.student_id))
                if measurement:
                    measurement.complete_history = False
            focus.match_id = None
        world['recovery_count'] = world.get('recovery_count', 0) + 1
        world['revision'] += 1
    else:
        engine.advance(world, elapsed)
    game.world = world
    game.last_tick_at = now
    finish_if_needed(battle, game)
    return True


def tick(battle_id, now=None):
    game = game_for(battle_id, lock=True)
    if not game:
        db.session.rollback()
        return
    battle = db.session.get(Battle, game.battle_id, populate_existing=True)
    if battle.status != 'running':
        db.session.rollback()
        return
    now = now or datetime.now(timezone.utc)
    if not synchronize(game, battle, now):
        db.session.rollback()
        return
    world = game.world
    db.session.commit()
    publish(battle_id, world)


def tick_all():
    ids = [row[0] for row in db.session.query(CooperativeGame.battle_id).join(Battle).filter(Battle.status == 'running').all()]
    db.session.rollback()
    for battle_id in ids:
        try:
            tick(battle_id)
        except Exception:
            from flask import current_app
            db.session.rollback()
            current_app.logger.exception('Cooperative simulation failed for %s', battle_id)
    return len(ids)


def pause(battle, finish=False):
    from .guard_service import mark_released
    game = game_for(battle.id, lock=True)
    if game:
        synchronize(game, battle)
    if battle.status == 'finished':
        db.session.commit()
        if game:
            publish(battle.id, game.world)
        return
    if game:
        study.close(game, battle)
    if finish and game:
        world = deepcopy(game.world)
        world['phase'] = 'stopped'
        game.world = world
        finish_if_needed(battle, game)
    elif finish:
        battle.status = 'finished'
        battle.finished_at = datetime.now(timezone.utc)
        battle.stopped_at = battle.finished_at
        battle.guard_version += 1
        mark_released(battle.id)
    else:
        battle.status = 'stopped'
        battle.stopped_at = datetime.now(timezone.utc)
        battle.guard_version += 1
        mark_released(battle.id)
        if game:
            db.session.get(Room, game.room_id).status = 'paused'
    db.session.commit()
    from .guard_service import flush_releases
    flush_releases()


def reward_acceptance(submission, match):
    """Called in the same transaction as the verdict; callbacks may be repeated or late."""
    if submission.cooperative_practice:
        return
    room = db.session.get(Room, match.room_id)
    game = game_for(room.battle_id, lock=True)
    if game:
        synchronize(game, db.session.get(Battle, game.battle_id))
    if not game or match.finished_at or game.world['phase'] in engine.FINAL_PHASES:
        return
    participant = MatchParticipant.query.filter_by(match_id=match.id, student_id=submission.student_id).first()
    if not participant:
        return
    battle = db.session.get(Battle, game.battle_id)
    study.completed(game, battle, submission)
    participant.progress = max(float(participant.progress or 0), float(submission.progress_value or 0))
    if submission.verdict != 'accepted':
        return
    participant.accepted_at = participant.accepted_at or datetime.now(timezone.utc)
    exists = CooperativeReward.query.filter_by(battle_id=game.battle_id, student_id=submission.student_id, task_id=match.task_id).first()
    if exists:
        return
    reward = CooperativeReward(battle_id=game.battle_id, student_id=submission.student_id,
        task_id=match.task_id, level=engine.LEVELS.get(task_for(match).difficulty, 1))
    db.session.add(reward)
    study.refresh_pace(game)
    study.record_checker_delay(game, battle, submission)
    world = deepcopy(game.world)
    ready = db.session.query(CooperativeReward.student_id).filter_by(battle_id=game.battle_id).distinct().count()
    engine.begin_countdown(world, ready)
    world['revision'] += 1
    game.world = world
    db.session.flush()
    return reward


def pending_reward(battle_id, user_id):
    return CooperativeReward.query.filter_by(battle_id=as_uuid(battle_id), student_id=as_uuid(user_id), placed_at=None).order_by(CooperativeReward.created_at, CooperativeReward.id).first()


def payload(battle, user):
    from .reports_service import public_task, submission_out
    from sqlalchemy.orm import defer
    from flask import current_app
    game = game_for(battle.id)
    matches = Match.query.filter_by(room_id=game.room_id).order_by(Match.created_at, Match.id).all() if game else []
    rewards = CooperativeReward.query.filter_by(battle_id=battle.id, student_id=user.id).all()
    solved = {r.task_id for r in rewards}
    catalog = []
    if game:
        solvers = {}
        for task_id, solver_id, name in db.session.query(Match.task_id, User.id, User.name).select_from(Submission).join(
                Match, Match.id == Submission.match_id).join(User, User.id == Submission.student_id).filter(
                Match.room_id == game.room_id, Submission.verdict == 'accepted').distinct().order_by(User.name, User.id, Match.task_id).all():
            solvers.setdefault(task_id, []).append({'user_id': str(solver_id), 'name': name})
        latest_ids = db.session.query(Submission.id.label('id'), db.func.row_number().over(
            partition_by=Submission.match_id, order_by=(Submission.created_at.desc(), Submission.id.desc())
        ).label('position')).filter(Submission.student_id == user.id,
            Submission.match_id.in_([match.id for match in matches])).subquery()
        latest_by_match = {row.match_id: row for row in Submission.query.join(latest_ids, Submission.id == latest_ids.c.id)
            .filter(latest_ids.c.position == 1).options(defer(Submission.source_code)).all()}
        timeout = int(current_app.config.get('SUBMISSION_CHECK_TIMEOUT_SECONDS', 600) or 0)
        cutoff = datetime.now(timezone.utc) - timedelta(seconds=timeout)
        expired = [row for row in latest_by_match.values() if timeout > 0 and row.verdict == 'queued'
                   and _as_utc(row.created_at) <= cutoff]
        for row in expired:
            # A checker callback may have accepted the row since this snapshot was read.
            Submission.query.filter_by(id=row.id, verdict='queued').filter(Submission.created_at <= cutoff).update({
                'verdict': 'internal_error', 'progress_value': 0, 'checker_status_raw': 'timeout',
                'checker_comment_raw': 'Проверяющая система не ответила. Повторите отправку.',
                'callback_received_at': datetime.now(timezone.utc)}, synchronize_session=False)
        if expired:
            db.session.commit()
            for row in expired:
                db.session.refresh(row)
        for match in matches:
            latest = latest_by_match.get(match.id)
            # Serialization only reads test visibility; do not copy private fixtures.
            task = task_for(match, copy_config=False)
            item = {**public_task(task), 'check_type': task.check_type, 'match_id': str(match.id),
                    'level': engine.LEVELS.get(task.difficulty, 1), 'solved': task.id in solved,
                    'solved_by': solvers.get(task.id, [])}
            item['submission'] = submission_out(latest, match, task, include_source=False) if latest else None
            item['accepted_after_finish'] = bool(latest and latest.verdict == 'accepted' and task.id not in solved)
            catalog.append(item)
    reward = pending_reward(battle.id, user.id)
    board = leaderboard(battle.id)
    return {'battle_id': str(battle.id), 'status': battle.status,
        'room_id': str(game.room_id) if game else None, 'world': game.world if game else None,
        'tasks': catalog, 'participants': board, 'leaderboard': board,
        **({'adaptation': study.diagnostics(game)} if game and user.role in {'teacher', 'admin'} else {}),
        'can_play': bool(QueueEntry.query.filter_by(battle_id=battle.id, user_id=user.id).first()) and battle.status == 'running',
        'can_submit': bool(QueueEntry.query.filter_by(battle_id=battle.id, user_id=user.id).first()) and (
            battle.status == 'running' or bool(game and battle.status == 'finished' and game.world['phase'] == 'lost')),
        'reward': {'id': str(reward.id), 'task_id': str(reward.task_id), 'level': reward.level} if reward else None}


def place(battle, user, reward_id, kind, x, y):
    game = game_for(battle.id, lock=True)
    db.session.refresh(battle)
    if game:
        synchronize(game, battle)
        # Preserve a final outcome even when this command can no longer build.
        if battle.status == 'finished':
            db.session.commit()
            publish(battle.id, game.world)
    if not game or battle.status != 'running' or game.world['phase'] in engine.FINAL_PHASES:
        raise ValueError('Матч сейчас не идёт.')
    if not QueueEntry.query.filter_by(battle_id=battle.id, user_id=user.id).first():
        raise PermissionError('Войдите в лобби.')
    reward = CooperativeReward.query.filter_by(id=as_uuid(reward_id), battle_id=battle.id, student_id=user.id).first()
    if not reward:
        raise PermissionError('Башня не заработана этим участником.')
    if reward.placed_at:
        if (reward.tower_type, reward.x, reward.y) == (kind, x, y):
            db.session.rollback()
            return game
        raise ValueError('Установленную башню нельзя изменить.')
    if kind not in engine.TYPES or not engine.buildable(game.world, x, y):
        raise ValueError('Выберите свободную клетку вне дорог и колонии.')
    reward.tower_type, reward.x, reward.y, reward.placed_at = kind, x, y, datetime.now(timezone.utc)
    world = deepcopy(game.world)
    world['towers'].append(engine.prepare_tower(world, {'id': str(reward.id), 'owner_id': str(user.id), 'x': x, 'y': y,
        'type': kind, 'level': reward.level, 'damage': 0, 'angle': -.35, 'fired_at': -10, 'ready_at': world['time']}))
    world['revision'] += 1
    game.world = world
    db.session.commit()
    publish(battle.id, world)
    return game
