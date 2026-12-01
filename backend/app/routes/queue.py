from datetime import datetime, timezone

from flask import Blueprint, session, current_app, request
from sqlalchemy import or_

from ..api.responses import ok, fail
from ..auth import login_required, current_user
from ..access import can_read_battle, is_battle_member
from ..services import queue_service, matchmaker_service, realtime_service, presence_runtime
from ..models import QueueEntry, User, MatchParticipant, Match, Room
from ..extensions import db


queue_bp = Blueprint("queue", __name__, url_prefix="/api/v1")


def _as_utc(dt):
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt


@queue_bp.get("/battles/<battle_id>/queue")
@login_required
def queue_state(battle_id):
    battle = queue_service.get_battle_or_none(battle_id)
    if not battle:
        return fail("Battle not found", 404)
    if not can_read_battle(current_user(), battle):
        return fail("Forbidden", 403)
    queue_rows = (
        db.session.query(QueueEntry, User)
        .join(User, User.id == QueueEntry.user_id)
        .filter(QueueEntry.battle_id == battle.id)
        .order_by(QueueEntry.enqueued_at.asc())
        .all()
    )

    queue_by_user = {e.user_id: (e, u) for e, u in queue_rows}
    if battle.mode == 'cooperative':
        from ..models import CooperativeGame
        game = db.session.get(CooperativeGame, battle.id)
        entries = []
        for entry, user in queue_rows:
            online = presence_runtime.is_online(str(user.id))
            status = ('offline' if not online else 'playing' if battle.status == 'running'
                      else 'paused' if battle.status == 'stopped' else 'waiting')
            entries.append({'user_id': str(user.id), 'name': user.name, 'rating': user.rating,
                'status': status, 'is_ready': False, 'is_fighting': False, 'is_online': online,
                'enqueued_at': entry.enqueued_at.isoformat(), 'match_id': None,
                'room_id': str(game.room_id) if game else None})
        return ok({'battle_id': str(battle.id), 'status': battle.status, 'entries': entries,
                   'matchmaking': {'reason': 'cooperative', 'room_size': None, 'min_players_to_start': 1,
                                   'ready_total': 0, 'ready_eligible': 0, 'active_total': len(entries),
                                   'can_start_now': battle.status == 'lobby_open' and bool(entries)}})
    active_rows = (
        db.session.query(MatchParticipant.student_id, Match.id, Room.id, MatchParticipant.is_disconnected)
        .join(Match, Match.id == MatchParticipant.match_id)
        .join(Room, Room.id == Match.room_id)
        .filter(
            Room.battle_id == battle.id,
            Room.status == "active",
            Match.finished_at.is_(None),
            MatchParticipant.accepted_at.is_(None),
            or_(MatchParticipant.result_type.is_(None), MatchParticipant.result_type != "loss"),
        )
        .all()
    )
    active_by_user = {
        student_id: {"match_id": str(match_id), "room_id": str(room_id), "is_online": not bool(is_disconnected)}
        for student_id, match_id, room_id, is_disconnected in active_rows
    }

    user_ids = set(queue_by_user.keys()) | set(active_by_user.keys())
    users = {}
    if user_ids:
        users = {
            u.id: u
            for u in db.session.query(User).filter(User.id.in_(list(user_ids))).all()
        }

    all_entries = []
    for uid in user_ids:
        queue_info = queue_by_user.get(uid)
        active_info = active_by_user.get(uid)
        user = users.get(uid) or (queue_info[1] if queue_info else None)
        if user is None:
            continue

        if active_info:
            status = "fighting"
            is_ready = False
            enqueued_at = queue_info[0].enqueued_at.isoformat() if queue_info else None
        else:
            is_ready = bool(queue_info[0].is_ready) if queue_info else False
            status = "ready" if is_ready else "not_ready"
            enqueued_at = queue_info[0].enqueued_at.isoformat() if queue_info else None

        all_entries.append(
            {
                "user_id": str(uid),
                "name": user.name,
                "rating": user.rating,
                "status": status,
                "is_ready": is_ready,
                "is_fighting": status == "fighting",
                "is_online": active_info.get("is_online") if active_info else presence_runtime.is_online(str(uid)),
                "enqueued_at": enqueued_at,
                "match_id": active_info.get("match_id") if active_info else None,
                "room_id": active_info.get("room_id") if active_info else None,
            }
        )

    status_rank = {"fighting": 0, "ready": 1, "not_ready": 2}
    all_entries.sort(key=lambda x: (status_rank.get(x.get("status"), 9), x.get("name", "").lower()))

    room_size = max(2, int(battle.room_size or 2))
    min_players_to_start = 2 if room_size == 2 else room_size
    delay_seconds = max(0, int(current_app.config.get("MATCHMAKING_DELAY_SECONDS", 10) or 0))

    ready_queue_entries = [entry for entry, _ in queue_rows if bool(entry.is_ready)]
    eligible_ready_entries = [entry for entry in ready_queue_entries if entry.user_id not in active_by_user]
    ready_eligible_count = len(eligible_ready_entries)

    oldest_ready_at = None
    oldest_wait_seconds = 0
    wait_left_seconds = delay_seconds
    if eligible_ready_entries:
        oldest_ready_at = min(_as_utc(entry.enqueued_at) for entry in eligible_ready_entries)
        oldest_wait_seconds = max(0, int((datetime.now(timezone.utc) - oldest_ready_at).total_seconds()))
        wait_left_seconds = max(0, delay_seconds - oldest_wait_seconds)

    enough_players = ready_eligible_count >= min_players_to_start
    can_start_now = enough_players and wait_left_seconds <= 0

    if battle.status != "running":
        reason = "battle_not_running"
    elif not enough_players:
        reason = "not_enough_ready"
    elif not can_start_now:
        reason = "waiting_delay"
    else:
        reason = "ready_to_match"

    return ok(
        {
            "battle_id": str(battle.id),
            "status": battle.status,
            "entries": all_entries,
            "matchmaking": {
                "reason": reason,
                "room_size": room_size,
                "min_players_to_start": min_players_to_start,
                "delay_seconds": delay_seconds,
                "ready_total": len(ready_queue_entries),
                "ready_eligible": ready_eligible_count,
                "active_total": len(active_by_user),
                "oldest_ready_enqueued_at": oldest_ready_at.isoformat() if oldest_ready_at else None,
                "oldest_ready_wait_seconds": oldest_wait_seconds,
                "wait_left_seconds": wait_left_seconds,
                "can_start_now": can_start_now,
            },
        }
    )


@queue_bp.post("/battles/<battle_id>/queue/join")
@login_required
def queue_join(battle_id):
    battle = queue_service.get_battle_or_none(battle_id)
    if not battle:
        return fail("Battle not found", 404)

    from ..services.invites_service import admit
    data = request.get_json(silent=True) or {}
    joined, error = admit(current_user(), code=data.get('code') if isinstance(data, dict) else None, battle_id=battle.id)
    if error:
        return fail(*error)
    realtime_service.emit_queue_updated(battle.id, {"battle_id": str(battle.id)})
    return ok({"status": "joined", "created_rooms": []})



@queue_bp.post("/battles/<battle_id>/queue/leave")
@login_required
def queue_leave(battle_id):
    battle = queue_service.get_battle_or_none(battle_id)
    if not battle:
        return fail("Battle not found", 404)

    removed = queue_service.leave_queue(battle_id=battle_id, user_id=session["user_id"])
    realtime_service.emit_queue_updated(battle.id, {"battle_id": str(battle.id)})
    return ok({"status": "left" if removed else "not_in_queue"})


@queue_bp.post("/battles/<battle_id>/queue/ready")
@login_required
def queue_ready(battle_id):
    battle = queue_service.get_battle_or_none(battle_id)
    if not battle:
        return fail("Battle not found", 404)

    if not is_battle_member(current_user(), battle):
        return fail("Для входа нужен инвайт преподавателя.", 403)
    if battle.status not in {"lobby_open", "running"}:
        return fail("Батл остановлен или завершён.", 409)
    entry = queue_service.set_ready(battle_id=battle_id, user_id=session["user_id"])
    if not entry:
        return fail("Join queue first", 400)
    created_rooms = matchmaker_service.run_matchmaking(battle.id) if battle.status == "running" else []
    realtime_service.emit_queue_updated(battle.id, {"battle_id": str(battle.id)})
    for room in created_rooms:
        realtime_service.emit_match_found(room)
    return ok({"status": "ready", "created_rooms": created_rooms})
