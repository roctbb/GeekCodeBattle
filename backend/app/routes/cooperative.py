from copy import deepcopy
from datetime import datetime, timezone, timedelta

from flask import Blueprint, request, current_app

from ..api.responses import ok, fail
from ..auth import current_user, login_required, role_required
from ..access import can_read_battle
from ..extensions import db, socketio
from ..models import Battle, Match, MatchParticipant, Submission, QueueEntry
from ..utils import as_uuid
from ..services import cooperative_service as service, cooperative_engine as engine, rooms_service
from ..services import cooperative_study as study_service

cooperative_bp = Blueprint('cooperative', __name__, url_prefix='/api/v1/battles/<battle_id>/cooperative')


def battle_for(battle_id):
    try:
        battle = db.session.get(Battle, as_uuid(battle_id))
    except (ValueError, TypeError, AttributeError):
        return None
    return battle if battle and battle.mode == 'cooperative' and can_read_battle(current_user(), battle) else None


@cooperative_bp.get('')
@login_required
def state(battle_id):
    battle = battle_for(battle_id)
    if not battle:
        return fail('Не найдено.', 404)
    if battle.status == 'running':
        service.tick(battle.id)
    return ok(service.payload(battle, current_user()))


@cooperative_bp.post('/study')
@login_required
def study(battle_id):
    battle = battle_for(battle_id)
    if not battle:
        return fail('Не найдено.', 404)
    data = request.get_json(silent=True)
    if not isinstance(data, dict) or type(data.get('sequence')) is not int or not 1 <= data['sequence'] <= 2147483647 or type(data.get('activate')) is not bool:
        return fail('Неверные данные выбранной задачи.', 400)
    try:
        client_id = str(as_uuid(data.get('client_id')))
        task_id = as_uuid(data['task_id']) if data.get('task_id') else None
    except (ValueError, TypeError, AttributeError):
        return fail('Неверные данные выбранной задачи.', 400)
    game = service.game_for(battle.id, lock=True)
    db.session.refresh(battle)
    if not game or not QueueEntry.query.filter_by(battle_id=battle.id, user_id=current_user().id).first():
        return fail('Войдите в лобби.', 403)
    service.synchronize(game, battle, now=study_service.utcnow())
    if battle.status == 'finished':
        db.session.commit()
        service.publish(battle.id, game.world)
    match = None
    if task_id:
        if battle.status != 'running' or game.world['phase'] in engine.FINAL_PHASES:
            return fail('Матч сейчас не идёт.', 409)
        match = Match.query.filter_by(room_id=game.room_id, task_id=task_id).first()
        if not match or not MatchParticipant.query.filter_by(match_id=match.id, student_id=current_user().id).first():
            return fail('Задача не найдена.', 404)
    study_service.select(game, battle, current_user().id, client_id, data['sequence'], match, data['activate'])
    db.session.commit()
    return ok({'recorded': True})


@cooperative_bp.post('/towers')
@login_required
def place_tower(battle_id):
    battle = battle_for(battle_id)
    if not battle:
        return fail('Не найдено.', 404)
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return fail('Ожидается башня и координаты клетки.', 400)
    try:
        service.place(battle, current_user(), data.get('reward_id'), data.get('type'), data.get('x'), data.get('y'))
    except PermissionError as error:
        db.session.rollback()
        return fail(str(error), 403)
    except (ValueError, TypeError, AttributeError) as error:
        db.session.rollback()
        return fail(str(error) if isinstance(error, ValueError) else 'Неверные данные башни.', 409)
    return ok(service.payload(battle, current_user()))


@cooperative_bp.post('/waves/start')
@role_required('teacher', 'admin')
def force_wave(battle_id):
    battle = battle_for(battle_id)
    if not battle:
        return fail('Не найдено.', 404)
    game = service.game_for(battle.id, lock=True)
    db.session.refresh(battle)
    if game:
        service.synchronize(game, battle)
        if battle.status == 'finished':
            db.session.commit()
            service.publish(battle.id, game.world)
    if not game or battle.status != 'running' or game.world['phase'] not in {'preparing', 'countdown', 'intermission'}:
        return fail('Сейчас нельзя начать новую волну.', 409)
    world = deepcopy(game.world)
    if world['ends_at'] is not None and world['time'] >= world['ends_at']:
        return fail('Время матча истекло.', 409)
    engine.start_wave(world)
    world['revision'] += 1
    game.world = world
    db.session.commit()
    service.publish(battle.id, world)
    return ok(service.payload(battle, current_user()))


@cooperative_bp.post('/extend')
@role_required('teacher', 'admin')
def extend(battle_id):
    battle = battle_for(battle_id)
    if not battle:
        return fail('Не найдено.', 404)
    data = request.get_json(silent=True) or {}
    seconds = data.get('seconds') if isinstance(data, dict) else None
    if type(seconds) is not int or not 60 <= seconds <= 3600:
        return fail('Продление: от 60 до 3600 секунд.', 400)
    game = service.game_for(battle.id, lock=True)
    db.session.refresh(battle)
    if game:
        service.synchronize(game, battle)
        if battle.status == 'finished':
            db.session.commit()
            service.publish(battle.id, game.world)
    if not game or battle.status not in {'running', 'stopped'} or game.world['phase'] in engine.FINAL_PHASES:
        return fail('Матч уже завершён.', 409)
    world = deepcopy(game.world)
    if world['duration'] + seconds > 10800:
        return fail('Общая длительность не может превышать три часа.', 400)
    world['duration'] += seconds
    if world['ends_at'] is not None:
        world['ends_at'] += seconds
    world['revision'] += 1
    game.world = world
    battle.duration_seconds = world['duration']
    db.session.commit()
    service.publish(battle.id, world)
    return ok(service.payload(battle, current_user()))


@cooperative_bp.get('/tasks/<task_id>/submissions')
@login_required
def submissions(battle_id, task_id):
    from ..services.reports_service import submission_out
    battle = battle_for(battle_id)
    game = service.game_for(battle.id) if battle else None
    if not game:
        return fail('Не найдено.', 404)
    try:
        match = Match.query.filter_by(room_id=game.room_id, task_id=as_uuid(task_id)).first()
    except (ValueError, TypeError, AttributeError):
        match = None
    if not match:
        return fail('Задача не найдена.', 404)
    rows = Submission.query.filter_by(match_id=match.id, student_id=current_user().id).order_by(Submission.created_at.desc(), Submission.id.desc()).limit(30).all()
    return ok([submission_out(row, match, service.task_for(match)) for row in rows])


@cooperative_bp.post('/tasks/<task_id>/submit')
@login_required
def submit(battle_id, task_id):
    from .rooms import _callback_base_url
    battle = battle_for(battle_id)
    if not battle:
        return fail('Не найдено.', 404)
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return fail('Ожидается решение.', 400)
    code, language = data.get('source_code'), data.get('language')
    if not isinstance(code, str) or not code.strip() or language not in {'python', 'cpp'}:
        return fail('Укажите код решения и язык python или cpp.', 400)
    if len(code.encode('utf-8')) > 256 * 1024:
        return fail('Слишком большой исходный код.', 413)
    game = service.game_for(battle.id, lock=True)
    db.session.refresh(battle)
    if game:
        service.synchronize(game, battle, now=study_service.utcnow())
        if battle.status == 'finished':
            db.session.commit()
            service.publish(battle.id, game.world)
    if not game or battle.status != 'running' or game.world['phase'] in engine.FINAL_PHASES:
        return fail('Матч сейчас не идёт.', 409)
    if not QueueEntry.query.filter_by(battle_id=battle.id, user_id=current_user().id).first():
        return fail('Войдите в лобби.', 403)
    if service.pending_reward(battle.id, current_user().id):
        return fail('Сначала установите заработанную башню.', 409)
    try:
        match = Match.query.filter_by(room_id=game.room_id, task_id=as_uuid(task_id), finished_at=None).first()
    except (ValueError, TypeError, AttributeError):
        match = None
    if not match:
        return fail('Задача не найдена.', 404)
    participant = MatchParticipant.query.filter_by(match_id=match.id, student_id=current_user().id).first()
    if not participant:
        return fail('Вы не участвуете в матче.', 403)
    from ..services.task_languages import for_match
    if language not in for_match(match):
        return fail('Этот язык не разрешён для задачи.', 400)
    if participant.accepted_at:
        return fail('Эта задача уже решена.', 409)
    pending = Submission.query.join(Match).filter(Match.room_id == game.room_id,
        Submission.student_id == current_user().id, Submission.verdict == 'queued').all()
    cutoff = datetime.now(timezone.utc) - timedelta(seconds=current_app.config['SUBMISSION_CHECK_TIMEOUT_SECONDS'])
    for row in pending:
        if rooms_service._as_utc(row.created_at) > cutoff:
            return fail('Предыдущее решение ещё проверяется.', 409)
        row.verdict, row.checker_status_raw = 'internal_error', 'timeout'
        row.checker_comment_raw = 'Проверяющая система не ответила. Повторите отправку.'
        row.callback_received_at = datetime.now(timezone.utc)
    submission = rooms_service.create_submission(match_id=match.id, student_id=current_user().id, language=language, source_code=code, commit=False)
    study_service.capture(game, battle, submission)
    task = service.task_for(match)
    if current_app.config.get('GEEKEXECUTOR_URL'):
        from ..services.geekexecutor import prepare
        try:
            prepare(str(submission.id), False, task.statement_md, task.check_type, task.config_json)
        except ValueError:
            db.session.rollback()
            return fail('Проверяющая система неверно настроена. Сообщите преподавателю.', 503)
    db.session.commit()
    try:
        rooms_service.submit_to_checker(submission=submission,
            callback_url=_callback_base_url() + '/api/v1/integrations/geekpaste/callback',
            task_text=task.statement_md, check_type=task.check_type, check_config=task.config_json)
    except Exception as error:
        if current_app.config.get('GEEKEXECUTOR_URL'):
            from ..services.geekexecutor import retryable
            if not retryable(error):
                db.session.rollback()
                rooms_service.mark_submission_checker_error(submission, 'Проверяющая система отклонила запрос. Сообщите преподавателю.')
                return fail('Проверяющая система отклонила запрос. Сообщите преподавателю.', 502)
            # The persisted delivery is retried by beat with the same execution_id.
            db.session.rollback()
            current_app.logger.warning('Executor delivery deferred for %s: %s', submission.id, type(error).__name__)
            return ok({'submission_id': str(submission.id), 'status': 'queued'}, 202)
        if rooms_service.mark_submission_checker_error(submission, error):
            submission.callback_received_at = datetime.now(timezone.utc)
            db.session.commit()
            return fail('Не удалось отправить решение на проверку. Повторите попытку.', 502)
    socketio.emit('cooperative_updated', {'battle_id': battle_id}, room=f'user:{current_user().id}')
    return ok({'submission_id': str(submission.id), 'status': submission.verdict}, 202)
