"""One-use, operation-bound LAN proofs protect every active student request."""
from datetime import datetime, timezone, timedelta
from uuid import uuid4

from flask import abort, current_app, g, jsonify, request, session
from itsdangerous import BadData, URLSafeTimedSerializer

from ..extensions import db
from ..models import Battle, BattleGuardBinding, BattleGuardAttempt, QueueEntry, Room, Match
from ..utils import as_uuid
from . import guard_client, guard_cache

LIVE = {'lobby_open', 'running'}
MESSAGE = 'Подключитесь к сети exam выбранного кабинета и авторизуйте это устройство в Guard.'


def denied(message=MESSAGE, status=403, code='guard_authorization_required'):
    response = jsonify(error={'message': message, 'code': code})
    response.status_code = status
    response.headers['Cache-Control'] = 'no-store'
    return response


def guard_error(error):
    messages = {
        'restriction_pending': ('Guard применяет ограничение интернета…', 409, 'guard_restriction_pending'),
        'different_device': ('Батл привязан к другому устройству. Вернитесь на исходное устройство в сети exam.', 403, 'guard_authorization_required'),
        'restriction_busy': ('Предыдущий вход ещё обрабатывается. Повторите через три минуты.', 409, 'guard_authorization_required'),
        'enforcement_unavailable': ('Guard не может ограничить интернет в этой сети. Обратитесь к преподавателю.', 409, 'guard_authorization_required'),
    }
    if error.reason in messages:
        return denied(*messages[error.reason])
    if error.reason in {'forbidden', 'identity_refresh_required', 'device_not_authorized', 'exam_network_required',
                        'invalid_proof', 'fresh_observation_required', 'restriction_missing'}:
        return denied()
    return denied('Не удалось проверить сеть через Guard. Повторите попытку.', 503)


def serializer():
    return URLSafeTimedSerializer(current_app.secret_key, salt='codebattle-guard')


def context(battle, user):
    return [str(battle.id), str(user.id), battle.guard_version, battle.guard_room_id,
            battle.guard_actor_id, session.get('guard_nonce')]


def engaged(battle, user):
    if QueueEntry.query.filter_by(battle_id=battle.id, user_id=user.id).first():
        return True
    if battle.mode == 'cooperative':
        return False
    from .matchmaker_service import _find_active_participant_ids
    return bool(_find_active_participant_ids(battle.id, [user.id]))


def cancel_attempt(client_id, battle_id, user_id, handles=()):
    from .scoring_service import lock_scoring
    lock_scoring()
    lock_admission(battle_id)
    row = db.session.get(BattleGuardAttempt, as_uuid(client_id), populate_existing=True)
    if row is None and handles:
        row = BattleGuardAttempt(id=as_uuid(client_id), battle_id=battle_id, user_id=user_id, proof_ids=[])
        db.session.add(row)
    if row:
        row.proof_ids = sorted(set(row.proof_ids or []) | set(handles))
        row.released = True
    db.session.commit()
    flush_releases()


def finish_attempt(client_id, battle_id, user_id, handle):
    # A successful admission/renewal transfers a newly created lease to its
    # durable binding. Clear only its creating intent, never other tab proofs.
    for row in BattleGuardAttempt.query.filter_by(battle_id=battle_id, user_id=user_id, released=False).all():
        if row.id == as_uuid(client_id) or handle in row.proof_ids:
            db.session.delete(row)


def lock_admission(battle_id):
    # Stop/configuration updates lock the same Battle row. Unrelated scores and
    # other classrooms no longer share the global scoring advisory lock.
    if db.session.get_bind().dialect.name == 'postgresql':
        db.session.execute(db.select(Battle.id).where(Battle.id == battle_id).with_for_update()).scalar_one()


def require_access(battle, user, *, operation=None, ticket=None, proof_ids=None, admission=False):
    if not battle or not battle.fair_mode or battle.status not in LIVE or user.role in {'teacher', 'admin'}:
        return
    if not battle.guard_room_id or not battle.guard_actor_id:
        abort(denied('Для честного режима преподаватель должен выбрать кабинет Guard.', 409))
    if not admission and not engaged(battle, user):
        db.session.rollback()
        abort(denied('Вы вышли из лобби. Для продолжения войдите по инвайту заново.', 403))
    session.setdefault('guard_nonce', str(uuid4()))
    operation = operation or [request.method, request.path]
    original = context(battle, user)
    binding = db.session.get(BattleGuardBinding, (battle.id, user.id))
    if binding and binding.released:
        abort(denied('Guard ещё снимает предыдущее ограничение. Повторите вход через несколько секунд.', 409))
    expected = ({'id': binding.restriction_id, 'device_id': binding.device_id, 'router_id': binding.router_id}
                if binding else {})
    payload = dict(battle_id=str(battle.id), user_id=external_id(user), room_id=battle.guard_room_id)
    actor = battle.guard_actor_id
    cache_context = ['battle', original, expected, user.role]
    cacheable = not admission and request.method == 'GET' and bool(expected)
    if cacheable and not ticket and guard_cache.get(cache_context):
        g.guard_access_context = original
        return
    # Network calls must not hold Battle/scoring locks.
    db.session.rollback()
    if not ticket:
        client_id = str(uuid4())
        from .guard_service import lock_admission
        lock_admission(battle.id)
        db.session.refresh(battle)
        if context(battle, user) != original or battle.status not in LIVE or (not admission and not engaged(battle, user)):
            db.session.rollback()
            abort(denied('Условия батла изменились. Повторите вход.', 409))
        db.session.add(BattleGuardAttempt(id=as_uuid(client_id), battle_id=battle.id, user_id=user.id, proof_ids=[], released=False))
        db.session.commit()  # A concurrent leave can cancel even the in-flight proofs/start.
        try:
            data = guard_client.call('proofs/start', actor, client_id=client_id, **payload,
                                     **({'router_id': expected['router_id']} if expected else {}))
        except guard_client.GuardUnavailable as error:
            cancel_attempt(client_id, battle.id, user.id)
            abort(guard_error(error))
        items = data.get('items')
        if data.get('state') != 'ready' or not isinstance(items, list) or not 1 <= len(items) <= 4:
            cancel_attempt(client_id, battle.id, user.id)
            abort(denied('Нет доступного роутера с сетью exam. Проверьте настройки Guard.', 503))
        if any(not isinstance(item, dict) or any(not isinstance(item.get(key), str) or not item[key]
               for key in ('id', 'url', 'token')) for item in items):
            cancel_attempt(client_id, battle.id, user.id)
            abort(denied('Guard вернул неверные данные проверки.', 503))
        handles = [item['id'] for item in items]
        lock_admission(battle.id)
        db.session.refresh(battle)
        attempt = db.session.get(BattleGuardAttempt, as_uuid(client_id), populate_existing=True)
        if (not attempt or attempt.released or context(battle, user) != original or battle.status not in LIVE
                or not battle.fair_mode or (not admission and not engaged(battle, user))):
            db.session.rollback()
            cancel_attempt(client_id, battle.id, user.id, handles)
            abort(denied('Вход отменён. Войдите по инвайту заново.', 409))
        attempt.proof_ids = handles
        db.session.commit()
        ticket = serializer().dumps({'context': original, 'operation': operation, 'expected': expected,
                                     'client_id': client_id, 'proof_ids': [item['id'] for item in items]})
        response = jsonify(guard_proof={'ticket': ticket, 'items': items})
        response.status_code = 428
        response.headers['Cache-Control'] = 'no-store'
        abort(response)
    if (not isinstance(ticket, str) or len(ticket) > 4096 or not isinstance(proof_ids, list)
            or not 1 <= len(proof_ids) <= 4 or any(not isinstance(p, str) or not 1 <= len(p) <= 36 for p in proof_ids)):
        abort(denied())
    try:
        claims = serializer().loads(ticket, max_age=45)
        if (claims['context'] != original or claims['operation'] != operation or claims['expected'] != expected
                or not set(proof_ids) <= set(claims['proof_ids'])):
            abort(denied())
    except (BadData, KeyError, TypeError):
        abort(denied('Подтверждение Guard истекло. Повторите действие.'))
    from .guard_service import lock_admission
    lock_admission(battle.id)
    db.session.refresh(battle)
    attempt = db.session.get(BattleGuardAttempt, as_uuid(claims['client_id']), populate_existing=True)
    if (not attempt or attempt.released or attempt.battle_id != battle.id or attempt.user_id != user.id
            or not set(proof_ids) <= set(attempt.proof_ids) or context(battle, user) != original
            or battle.status not in LIVE or not battle.fair_mode or (not admission and not engaged(battle, user))):
        db.session.rollback()
        abort(denied('Вход отменён или подтверждение уже использовано. Повторите вход.', 403))
    db.session.rollback()
    candidate = None
    for proof_id in dict.fromkeys(proof_ids):
        try:
            data = guard_client.call('proofs/consume', actor, **payload, client_id=claims['client_id'],
                                     proof_id=proof_id, restriction=expected)
        except guard_client.GuardUnavailable as error:
            if error.reason == 'proof_not_ready':
                continue
            if error.reason == 'restriction_missing' and expected:
                BattleGuardBinding.query.filter_by(battle_id=battle.id, user_id=user.id,
                    restriction_id=expected['id']).update({'released': True}, synchronize_session=False)
                db.session.commit()
            if error.reason != 'restriction_pending':
                cancel_attempt(claims['client_id'], battle.id, user.id)
            abort(guard_error(error))
        if valid_evidence(data, payload['user_id'], expected):
            candidate = data
            break
    if not candidate:
        cancel_attempt(claims['client_id'], battle.id, user.id)
        abort(denied())
    from .guard_service import lock_admission
    lock_admission(battle.id)
    db.session.refresh(battle)
    db.session.refresh(user)
    binding = db.session.get(BattleGuardBinding, (battle.id, user.id), populate_existing=True)
    attempt = db.session.get(BattleGuardAttempt, as_uuid(claims['client_id']), populate_existing=True)
    if (context(battle, user) != original or battle.status not in LIVE or not battle.fair_mode
            or not attempt or attempt.released or (not admission and not engaged(battle, user))
            or (expected and not binding)
            or (binding and (binding.released or binding.restriction_id != candidate['restriction_id']))):
        db.session.rollback()
        handles = [] if BattleGuardBinding.query.filter_by(restriction_id=candidate['restriction_id'], released=False).first() else [candidate['restriction_id']]
        db.session.rollback()
        cancel_attempt(claims['client_id'], battle.id, user.id, handles)
        abort(denied('Условия батла изменились. Повторите вход.', 409))
    if not binding:
        attempt.proof_ids = sorted(set(attempt.proof_ids) | {candidate['restriction_id']})
    if admission:
        g.guard_admission_attempt = str(attempt.id)
        g.guard_admission_candidate = {key: candidate[key] for key in ('restriction_id', 'device_id', 'router_id')}
    else:
        if not binding:
            db.session.add(BattleGuardBinding(battle_id=battle.id, user_id=user.id,
                restriction_id=candidate['restriction_id'], device_id=candidate['device_id'],
                router_id=candidate['router_id'], released=False))
        finish_attempt(attempt.id, battle.id, user.id, candidate['restriction_id'])
    db.session.commit()
    if cacheable:
        guard_cache.put(cache_context, candidate)
    g.guard_access_context = original


def external_id(user):
    try:
        value = int(user.external_id)
        if value <= 0:
            raise ValueError()
        return value
    except (ValueError, TypeError):
        abort(denied('Для честного режима войдите через GeekClass.', 403))


def valid_evidence(data, user_id, expected):
    if data.get('user_id') != user_id or data.get('authorized') is not True or data.get('method') != 'browser_lan_proof':
        return False
    if any(not isinstance(data.get(key), str) or not 1 <= len(data[key]) <= 36
           for key in ('session_id', 'device_id', 'router_id', 'restriction_id')):
        return False
    if expected and (data['restriction_id'], data['device_id'], data['router_id']) != (
            expected['id'], expected['device_id'], expected['router_id']):
        return False
    try:
        at = datetime.now(timezone.utc)
        return all(0 <= (at - datetime.fromisoformat(data[key].replace('Z', '+00:00'))).total_seconds() <= ttl
                   for key, ttl in (('proved_at', 45), ('last_confirmed_at', 20)))
    except (ValueError, TypeError, KeyError, AttributeError):
        return False


def mark_released(battle_id, user_id=None):
    lock_admission(battle_id)
    query = BattleGuardBinding.query.filter_by(battle_id=battle_id)
    if user_id:
        query = query.filter_by(user_id=user_id)
    query.update({'released': True}, synchronize_session=False)
    attempts = BattleGuardAttempt.query.filter_by(battle_id=battle_id)
    if user_id:
        attempts = attempts.filter_by(user_id=user_id)
    attempts.update({'released': True}, synchronize_session=False)


def flush_releases():
    from .scoring_service import lock_scoring
    lock_scoring()
    BattleGuardAttempt.query.filter(BattleGuardAttempt.created_at < datetime.now(timezone.utc) - timedelta(seconds=60)).update(
        {'released': True}, synchronize_session=False)
    attempts = [(row.id, list(row.proof_ids)) for row in BattleGuardAttempt.query.filter_by(released=True).all()]
    for _, proof_ids in attempts:
        if proof_ids:
            BattleGuardBinding.query.filter(BattleGuardBinding.restriction_id.in_(proof_ids)).update(
                {'released': True}, synchronize_session=False)
    handles = sorted(set(row.restriction_id for row in BattleGuardBinding.query.filter_by(released=True).all())
                     | {handle for _, proof_ids in attempts for handle in proof_ids})
    db.session.commit()  # Expiry, ownership and the cancellation snapshot are serialized with admit.
    for offset in range(0, len(handles), 200):
        chunk = handles[offset:offset + 200]
        try:
            guard_client.call('restrictions/sync', renew=[], release=chunk)
        except guard_client.GuardUnavailable as error:
            current_app.logger.warning('Guard release failed: %s', error.reason)
            return
        lock_scoring()
        BattleGuardBinding.query.filter(BattleGuardBinding.restriction_id.in_(chunk),
                                       BattleGuardBinding.released.is_(True)).delete(synchronize_session=False)
        db.session.commit()
    # Empty intents may be removed too: a late proofs/start response recreates a
    # released intent and immediately cancels its returned handles, never admits.
    lock_scoring()
    for attempt_id, _ in attempts:
        row = BattleGuardAttempt.query.filter_by(id=attempt_id, released=True).with_for_update().populate_existing().first()
        if row and set(row.proof_ids) <= set(handles):
            db.session.delete(row)
    db.session.commit()


def renew_restrictions():
    """Keep admitted devices restricted while pupils work outside the browser."""
    from .scoring_service import lock_scoring
    from ..models import User
    lock_scoring()
    rows = (db.session.query(BattleGuardBinding, Battle, User)
            .join(Battle, Battle.id == BattleGuardBinding.battle_id)
            .join(User, User.id == BattleGuardBinding.user_id)
            .filter(BattleGuardBinding.released.is_(False), Battle.fair_mode.is_(True),
                    Battle.status.in_(LIVE)).all())
    handles = sorted({binding.restriction_id for binding, battle, user in rows if engaged(battle, user)})
    db.session.commit()  # Never hold admission/leave locks during a Guard request.
    renewed = 0
    for offset in range(0, len(handles), 200):
        chunk = handles[offset:offset + 200]
        try:
            # Guard only extends existing leases; a concurrent release cannot be undone.
            guard_client.call('restrictions/sync', renew=chunk, release=[])
        except guard_client.GuardUnavailable as error:
            current_app.logger.warning('Guard renewal failed: %s', error.reason)
            break
        renewed += len(chunk)
    return renewed


def request_guard():
    from ..auth import current_user
    from ..access import can_read_battle, can_read_room, can_read_match
    from .battles_service import get_battle_or_none
    user = current_user()
    if not user or user.role in {'teacher', 'admin'} or not request.endpoint:
        return
    session.setdefault('guard_nonce', str(uuid4()))
    if request.endpoint == 'queue.queue_leave':
        return  # Leaving must remain possible when LAN access is lost.
    values = request.view_args or {}
    battle = None
    if request.endpoint == 'battles.join_by_invite':
        from .invites_service import normalize_invite
        data = request.get_json(silent=True)
        code = normalize_invite(data.get('code')) if isinstance(data, dict) else None
        battle = Battle.query.filter_by(invite_code=code).first() if code else None
    elif values.get('battle_id'):
        battle = get_battle_or_none(values['battle_id'])
        if battle and not can_read_battle(user, battle):
            # queue/join can admit a new member, but still needs the right invite.
            data = request.get_json(silent=True)
            from .invites_service import normalize_invite
            if (request.endpoint != 'queue.queue_join' or not isinstance(data, dict)
                    or not battle.invite_code or normalize_invite(data.get('code')) != battle.invite_code):
                return
    elif values.get('room_id') or values.get('match_id'):
        try:
            if values.get('room_id'):
                room = db.session.get(Room, as_uuid(values['room_id']))
                allowed = can_read_room(user, room)
            else:
                match = db.session.get(Match, as_uuid(values['match_id']))
                allowed = can_read_match(user, match)
                room = db.session.get(Room, match.room_id) if match else None
            battle = db.session.get(Battle, room.battle_id) if room and allowed else None
        except (ValueError, TypeError, AttributeError):
            return
    elif request.endpoint in {'auth.my_state', 'auth.bootstrap'}:
        from .player_state import player_state
        state = player_state(user)
        g.guard_player_state = state
        battle = get_battle_or_none(state['battle_id']) if state['battle_id'] else None
    require_access(battle, user, ticket=request.headers.get('X-Guard-Ticket'),
                   proof_ids=request.headers.get('X-Guard-Proofs', '').split(','),
                   admission=request.endpoint in {'battles.join_by_invite', 'queue.queue_join'})
