import re
from flask import g
from sqlalchemy import or_
from ..extensions import db
from ..models import Battle, BattleMember, User, QueueEntry, Match, Room, MatchParticipant
from .scoring_service import lock_scoring


def normalize_invite(value):
    if not isinstance(value, str):
        return None
    code = value.strip().upper()
    return code if re.fullmatch(r"[A-Z0-9][A-Z0-9_-]{3,31}", code) else None


def reject_admission(battle, user, message, status):
    # Guard proof is consumed by middleware before admission. Clean it up for
    # every rejection if this request did not already own a queue entry.
    attempt_id = getattr(g, 'guard_admission_attempt', None)
    if battle and attempt_id:
        from .guard_service import cancel_attempt
        cancel_attempt(attempt_id, battle.id, user.id)
    else:
        db.session.rollback()
    return None, (message, status)


def admit(user, *, code=None, battle_id=None):
    """Persist admission independently from transient matchmaking rows."""
    lock_scoring()
    db.session.query(User).filter_by(id=user.id).with_for_update().first()
    battle = (Battle.query.filter_by(id=battle_id).first() if battle_id
              else Battle.query.filter_by(invite_code=normalize_invite(code)).first() if normalize_invite(code) else None)
    if not battle:
        return None, ("Инвайт не найден. Проверьте код преподавателя.", 404)
    member = db.session.get(BattleMember, (battle.id, user.id))
    if not member and (not battle.invite_code or normalize_invite(code) != battle.invite_code):
        return reject_admission(battle, user, 'Для входа нужен инвайт преподавателя.', 403)
    if battle.status not in {"lobby_open", "running"}:
        return reject_admission(battle, user, 'Батл сейчас закрыт для входа.', 409)
    guard_attempt = None
    if battle.fair_mode and user.role == 'student':
        from ..models import BattleGuardAttempt
        attempt_id = getattr(g, 'guard_admission_attempt', None)
        from ..utils import as_uuid
        guard_attempt = db.session.get(BattleGuardAttempt, as_uuid(attempt_id), populate_existing=True) if attempt_id else None
        if not guard_attempt or guard_attempt.released or (guard_attempt.battle_id, guard_attempt.user_id) != (battle.id, user.id):
            return None, ('Вход отменён. Войдите по инвайту заново.', 409)
    other_queue = QueueEntry.query.join(Battle).filter(
        QueueEntry.user_id == user.id, QueueEntry.battle_id != battle.id,
        Battle.status.in_(["lobby_open", "running"])).first()
    active = db.session.query(Match.id).join(Room).join(MatchParticipant).join(Battle, Battle.id == Room.battle_id).filter(
        Battle.mode != 'cooperative',
        MatchParticipant.student_id == user.id, Match.finished_at.is_(None),
        MatchParticipant.accepted_at.is_(None),
        or_(MatchParticipant.result_type.is_(None), MatchParticipant.result_type != 'loss')).first()
    if other_queue or active:
        return reject_admission(battle, user, 'Сначала завершите текущий раунд или выйдите из другого лобби.', 409)
    if not member:
        db.session.add(BattleMember(battle_id=battle.id, user_id=user.id))
    entry = QueueEntry.query.filter_by(battle_id=battle.id, user_id=user.id).first()
    if not entry:
        db.session.add(QueueEntry(battle_id=battle.id, user_id=user.id, is_ready=False))
    if battle.mode == 'cooperative':
        db.session.flush()
        from .cooperative_service import enroll
        enroll(battle, user)
    if guard_attempt:
        from .guard_service import finish_attempt
        from ..models import BattleGuardBinding
        binding = db.session.get(BattleGuardBinding, (battle.id, user.id), populate_existing=True)
        candidate = g.guard_admission_candidate
        if binding and (binding.released or binding.restriction_id != candidate['restriction_id']):
            db.session.rollback()
            return None, ('Вход отменён. Войдите по инвайту заново.', 409)
        if not binding:
            binding = BattleGuardBinding(battle_id=battle.id, user_id=user.id, released=False, **candidate)
            db.session.add(binding)
        finish_attempt(guard_attempt.id, battle.id, user.id, binding.restriction_id)
    db.session.commit()
    return battle, None
