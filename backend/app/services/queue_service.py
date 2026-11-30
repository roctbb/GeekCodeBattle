from ..extensions import db
from ..models import Battle, QueueEntry
from ..utils import as_uuid


def get_battle_or_none(battle_id):
    try:
        return db.session.get(Battle, as_uuid(battle_id))
    except (ValueError, TypeError, AttributeError):
        return None


def join_queue(*, battle_id, user_id):
    existing = QueueEntry.query.filter_by(battle_id=as_uuid(battle_id), user_id=as_uuid(user_id)).first()
    if existing:
        return existing, False

    entry = QueueEntry(battle_id=as_uuid(battle_id), user_id=as_uuid(user_id), is_ready=False)
    db.session.add(entry)
    db.session.commit()
    return entry, True


def leave_queue(*, battle_id, user_id):
    from .scoring_service import lock_scoring
    lock_scoring()
    existing = QueueEntry.query.filter_by(battle_id=as_uuid(battle_id), user_id=as_uuid(user_id)).first()
    if not existing:
        return False
    from .matchmaker_service import _find_active_participant_ids
    from . import guard_service
    battle = get_battle_or_none(battle_id)
    if battle and battle.mode == 'cooperative':
        from . import cooperative_service, cooperative_study
        game = cooperative_service.game_for(battle.id, lock=True)
        if game:
            cooperative_study.close(game, battle, as_uuid(user_id))
    if (battle and battle.mode == 'cooperative') or not _find_active_participant_ids(as_uuid(battle_id), [as_uuid(user_id)]):
        guard_service.mark_released(as_uuid(battle_id), as_uuid(user_id))
    db.session.delete(existing)
    db.session.commit()
    guard_service.flush_releases()
    return True


def set_ready(*, battle_id, user_id):
    existing = QueueEntry.query.filter_by(battle_id=as_uuid(battle_id), user_id=as_uuid(user_id)).first()
    if not existing:
        return None
    existing.is_ready = True
    db.session.commit()
    return existing
