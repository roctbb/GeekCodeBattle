from flask import Blueprint, request, session
import secrets
from sqlalchemy.exc import IntegrityError

from ..api.responses import ok, fail
from ..api.serializers import battle_out, task_out, task_package_out
from ..auth import login_required, role_required, current_user
from ..access import can_read_battle
from ..services import battles_service, matchmaker_service, realtime_service, presence_runtime
from ..models import Battle, BattleMember
from ..services.standings_service import battle_standings
from ..services import guard_client, guard_service
from ..extensions import db


battles_bp = Blueprint("battles", __name__, url_prefix="/api/v1")


@battles_bp.get('/guard/rooms')
@role_required('teacher', 'admin')
def guard_rooms():
    try:
        return ok(guard_client.call('rooms', guard_service.external_id(current_user())))
    except guard_client.GuardUnavailable as error:
        return guard_service.guard_error(error)


@battles_bp.put('/battles/<battle_id>/fair-mode')
@role_required('teacher', 'admin')
def configure_fair_mode(battle_id):
    battle = battles_service.get_battle_or_none(battle_id)
    if not battle:
        return fail('Not found', 404)
    data = request.get_json(silent=True)
    if not isinstance(data, dict) or type(data.get('fair_mode')) is not bool:
        return fail('Укажите, включён ли честный режим.', 422)
    if battle.status not in {'draft', 'stopped'}:
        return fail('Менять честный режим можно до открытия лобби или после остановки батла.', 409)
    enabled, room_id = data['fair_mode'], data.get('guard_room_id')
    actor = guard_service.external_id(current_user()) if enabled else None
    db.session.rollback()
    if enabled:
        if not isinstance(room_id, str) or not 1 <= len(room_id) <= 36:
            return fail('Выберите кабинет Guard.', 422)
        try:
            rooms = guard_client.call('rooms', actor).get('items', [])
        except guard_client.GuardUnavailable as error:
            return guard_service.guard_error(error)
        if not any(isinstance(room, dict) and room.get('id') == room_id for room in rooms):
            return fail('Кабинет Guard недоступен.', 403)
    battle = battles_service.get_battle_for_transition(battle_id)
    if battle.status not in {'draft', 'stopped'}:
        return fail('Состояние батла изменилось. Повторите действие.', 409)
    guard_service.mark_released(battle.id)
    battle.fair_mode = enabled
    battle.guard_room_id = room_id if enabled else None
    battle.guard_actor_id = actor
    battle.guard_version += 1
    db.session.commit()
    guard_service.flush_releases()
    return ok(battle_out(battle, include_invite=True))


@battles_bp.get("/battles")
@login_required
def list_battles():
    user = current_user()
    rows = battles_service.list_battles()
    if user.role not in {"teacher", "admin"}:
        rows = Battle.query.join(BattleMember).filter(BattleMember.user_id == user.id).order_by(Battle.created_at.desc()).all()
    return ok([battle_out(b, include_invite=user.role in {"teacher", "admin"}) for b in rows])


@battles_bp.post("/battles")
@role_required("teacher", "admin")
def create_battle():
    data = request.get_json() or {}
    title = (data.get("title") or "").strip()
    if not title:
        return fail("title is required", 400)
    room_size = data.get("room_size", 2)
    try:
        room_size = int(room_size)
    except (TypeError, ValueError):
        return fail("room_size must be integer", 400)
    if room_size < 2:
        return fail("room_size must be >= 2", 400)
    mode = data.get('mode', 'duel')
    duration = data.get('duration_seconds', 1800)
    if not isinstance(mode, str) or mode not in {'duel', 'cooperative'}:
        return fail('Неизвестный режим батла.', 400)
    if type(duration) is not int or not 300 <= duration <= 10800:
        return fail('Длительность: от 5 до 180 минут.', 400)

    package_ids = data.get("package_ids", [])
    if package_ids is None:
        package_ids = []
    if not isinstance(package_ids, list):
        return fail("package_ids must be list", 400)

    battle = battles_service.create_battle(
        title=title,
        created_by=session["user_id"],
        room_size=room_size,
        package_ids=package_ids,
        mode=mode, duration_seconds=duration,
    )
    return ok(battle_out(battle, include_invite=True), 201)


@battles_bp.get("/battles/<battle_id>")
@login_required
def get_battle(battle_id):
    battle = battles_service.get_battle_or_none(battle_id)
    if not battle:
        return fail("Not found", 404)
    if not can_read_battle(current_user(), battle):
        return fail("Forbidden", 403)
    battles_service.tick_timeouts(battle)
    return ok(battle_out(battle, include_invite=current_user().role in {"teacher", "admin"}))


@battles_bp.patch("/battles/<battle_id>")
@role_required("teacher", "admin")
def update_battle(battle_id):
    battle = battles_service.get_battle_or_none(battle_id)
    if not battle:
        return fail("Not found", 404)

    data = request.get_json() or {}
    if not isinstance(data, dict):
        return fail('Ожидаются настройки батла.', 400)
    if 'duration_seconds' in data:
        from ..models import CooperativeGame
        duration = data['duration_seconds']
        if battle.mode != 'cooperative' or CooperativeGame.query.filter_by(battle_id=battle.id).first():
            return fail('Во время матча используйте продление во вкладке общего поля.', 409)
        if type(duration) is not int or not 300 <= duration <= 10800:
            return fail('Длительность: от 5 до 180 минут.', 400)
        battle.duration_seconds = duration
    title = None
    if "title" in data:
        title = (data.get("title") or "").strip()
        if not title:
            return fail("title cannot be empty", 400)

    battle = battles_service.update_battle(battle, title=title)
    return ok(battle_out(battle, include_invite=True))


@battles_bp.post("/battles/<battle_id>/open-lobby")
@role_required("teacher", "admin")
def open_lobby(battle_id):
    battle = battles_service.get_battle_for_transition(battle_id)
    if not battle:
        return fail("Not found", 404)
    if battle.status not in {"draft", "stopped"}:
        return fail("Invalid status transition", 409)
    if not battle.invite_code:
        return fail("Привяжите инвайт перед открытием лобби.", 422)
    opened = battles_service.open_lobby(battle)
    realtime_service.emit_battle_status_changed(opened.id, opened.status)
    return ok(battle_out(opened, include_invite=True))


@battles_bp.post("/battles/<battle_id>/start")
@role_required("teacher", "admin")
def start_battle(battle_id):
    battle = battles_service.get_battle_for_transition(battle_id)
    if not battle:
        return fail("Not found", 404)
    if battle.status not in {"lobby_open", "stopped", "draft"}:
        return fail("Invalid status transition", 400)
    if not battle.invite_code:
        return fail("Привяжите инвайт перед запуском батла.", 422)
    if not battles_service.list_battle_tasks(battle.id):
        return fail("Добавьте задачи перед запуском батла.", 422)
    try:
        started = battles_service.start_battle(battle)
    except ValueError as error:
        db.session.rollback()
        return fail(str(error), 422)
    created_rooms = matchmaker_service.run_matchmaking(started.id)
    realtime_service.emit_battle_status_changed(started.id, started.status)
    for room in created_rooms:
        realtime_service.emit_match_found(room)
    return ok({"battle": battle_out(started, include_invite=True), "created_rooms": created_rooms})


@battles_bp.post("/battles/<battle_id>/stop")
@role_required("teacher", "admin")
def stop_battle(battle_id):
    battle = battles_service.get_battle_for_transition(battle_id)
    if not battle:
        return fail("Not found", 404)
    if battle.status != "running":
        return fail("Battle is not running", 400)
    stopped = battles_service.stop_battle(battle)
    realtime_service.emit_battle_status_changed(stopped.id, stopped.status)
    realtime_service.emit_leaderboard_updated(stopped.id)
    return ok(battle_out(stopped, include_invite=True))


@battles_bp.post("/battles/<battle_id>/finish")
@role_required("teacher", "admin")
def finish_battle(battle_id):
    battle = battles_service.get_battle_for_transition(battle_id)
    if not battle:
        return fail("Not found", 404)
    finished = battles_service.finish_battle(battle)
    realtime_service.emit_battle_status_changed(finished.id, finished.status)
    realtime_service.emit_leaderboard_updated(finished.id)
    return ok(battle_out(finished, include_invite=True))


@battles_bp.delete("/battles/<battle_id>")
@role_required("teacher", "admin")
def delete_battle(battle_id):
    battle = battles_service.get_battle_or_none(battle_id)
    if not battle:
        return fail("Not found", 404)

    deleted, err = battles_service.delete_finished_battle(battle)
    if err == "battle_not_finished":
        return fail("Only finished battles can be deleted", 400)
    if err == "scoring_history_exists":
        return fail("Scored battles must be retained for rating history", 409)
    if err == 'guard_release_pending':
        return fail('Guard ещё снимает ограничения. Повторите удаление позже.', 409)
    if not deleted:
        return fail("Delete failed", 400)

    return ok({"deleted": True, "battle_id": battle_id})


@battles_bp.get("/battles/<battle_id>/leaderboard")
@login_required
def leaderboard(battle_id):
    battle = battles_service.get_battle_or_none(battle_id)
    if not battle:
        return fail("Not found", 404)
    if not can_read_battle(current_user(), battle):
        return fail("Forbidden", 403)
    battles_service.tick_timeouts(battle)

    if battle.mode == 'cooperative':
        from ..services.cooperative_service import leaderboard as cooperative_leaderboard
        rows = cooperative_leaderboard(battle.id)
        return ok({'battle_id': str(battle.id), 'participants': [
            {**row, 'season_points': row['damage'], 'rating': 0, 'is_online': presence_runtime.is_online(row['user_id'])}
            for row in rows]})
    rows = battle_standings(battle.id)
    return ok({"battle_id": str(battle.id), "participants": [
        {**row, "is_online": presence_runtime.is_online(row["user_id"])} for row in rows
    ]})


@battles_bp.get("/battles/<battle_id>/logs")
@role_required("teacher", "admin")
def battle_logs(battle_id):
    battle = battles_service.get_battle_or_none(battle_id)
    if not battle:
        return fail("Not found", 404)
    return ok(battles_service.list_battle_rooms_log(battle.id))


@battles_bp.get("/battles/<battle_id>/rooms/<room_id>/logs")
@role_required("teacher", "admin")
def battle_room_logs(battle_id, room_id):
    battle = battles_service.get_battle_or_none(battle_id)
    if not battle:
        return fail("Not found", 404)
    data = battles_service.get_battle_room_log_or_none(battle.id, room_id)
    if not data:
        return fail("Room not found in battle", 404)
    return ok(data)


@battles_bp.get("/battles/<battle_id>/submissions/<submission_id>")
@role_required("teacher", "admin")
def battle_submission(battle_id, submission_id):
    battle = battles_service.get_battle_or_none(battle_id)
    if not battle:
        return fail("Not found", 404)
    data = battles_service.get_battle_submission_or_none(battle.id, submission_id)
    if not data:
        return fail("Submission not found in battle", 404)
    return ok(data)


@battles_bp.post("/battles/<battle_id>/submissions/<submission_id>/recheck")
@role_required("teacher", "admin")
def battle_submission_recheck(battle_id, submission_id):
    battle = battles_service.get_battle_or_none(battle_id)
    if not battle:
        return fail("Not found", 404)

    from .rooms import _callback_base_url
    callback_url = _callback_base_url() + "/api/v1/integrations/geekpaste/callback"
    result, err = battles_service.recheck_battle_submission(
        battle_id=battle.id,
        submission_id=submission_id,
        callback_url=callback_url,
    )
    if err == "submission_not_found":
        return fail("Submission not found in battle", 404)
    if err == "checker_submit_failed":
        return fail("Failed to submit to checker", 502)

    return ok(
        {
            "submission_id": str(result["submission"].id),
            "status": "queued",
            "external": result["external"],
        },
        202,
    )


@battles_bp.get("/battles/<battle_id>/tasks")
@role_required("teacher", "admin")
def battle_tasks(battle_id):
    battle = battles_service.get_battle_or_none(battle_id)
    if not battle:
        return fail("Not found", 404)
    return ok([task_out(t) for t in battles_service.list_battle_tasks(battle.id)])


@battles_bp.get("/battles/<battle_id>/task-packages")
@role_required("teacher", "admin")
def battle_task_packages(battle_id):
    battle = battles_service.get_battle_or_none(battle_id)
    if not battle:
        return fail("Not found", 404)
    packages = battles_service.list_battle_task_packages(battle.id)
    return ok([task_package_out(p) for p in packages])


@battles_bp.post("/battles/<battle_id>/task-packages/<package_id>")
@role_required("teacher", "admin")
def add_task_package(battle_id, package_id):
    battle = battles_service.get_battle_or_none(battle_id)
    if not battle:
        return fail("Not found", 404)
    if _catalog_locked(battle):
        return fail('Каталог кооператива зафиксирован при старте.', 409)
    package, err = battles_service.add_task_package_to_battle(battle, package_id)
    if err == "package_not_found":
        return fail("Package not found", 404)
    return ok(task_package_out(package))


@battles_bp.delete("/battles/<battle_id>/task-packages/<package_id>")
@role_required("teacher", "admin")
def remove_task_package(battle_id, package_id):
    battle = battles_service.get_battle_or_none(battle_id)
    if not battle:
        return fail("Not found", 404)
    if _catalog_locked(battle):
        return fail('Каталог кооператива зафиксирован при старте.', 409)
    removed = battles_service.remove_task_package_from_battle(battle, package_id)
    return ok({"removed": removed})


@battles_bp.post("/battles/<battle_id>/tasks/<task_id>")
@role_required("teacher", "admin")
def add_task(battle_id, task_id):
    battle = battles_service.get_battle_or_none(battle_id)
    if not battle:
        return fail("Not found", 404)
    if _catalog_locked(battle):
        return fail('Каталог кооператива зафиксирован при старте.', 409)
    task, err = battles_service.add_task_to_battle(battle, task_id)
    if err == "task_not_found":
        return fail("Task not found", 404)
    return ok(task_out(task))


@battles_bp.delete("/battles/<battle_id>/tasks/<task_id>")
@role_required("teacher", "admin")
def remove_task(battle_id, task_id):
    battle = battles_service.get_battle_or_none(battle_id)
    if not battle:
        return fail("Not found", 404)
    if _catalog_locked(battle):
        return fail('Каталог кооператива зафиксирован при старте.', 409)
    removed = battles_service.remove_task_from_battle(battle, task_id)
    return ok({"removed": removed})


def _catalog_locked(battle):
    from ..models import CooperativeGame
    if battle.mode == 'cooperative':
        from ..services.scoring_service import lock_scoring
        lock_scoring()
    return battle.mode == 'cooperative' and CooperativeGame.query.filter_by(battle_id=battle.id).first() is not None


@battles_bp.put("/battles/<battle_id>/invite")
@role_required("teacher", "admin")
def set_battle_invite(battle_id):
    from ..services.invites_service import normalize_invite
    battle = battles_service.get_battle_for_transition(battle_id)
    if not battle:
        return fail("Not found", 404)
    if battle.status == "finished":
        return fail("Завершённый батл нельзя изменять.", 409)
    data = request.get_json(silent=True) or {}
    if not isinstance(data, dict):
        return fail("Ожидается код инвайта.", 400)
    code = secrets.token_hex(4).upper() if data.get('generate') else normalize_invite(data.get('code'))
    if not code:
        return fail("Инвайт: 4–32 латинские буквы, цифры, дефис или подчёркивание.", 422)
    battle.invite_code = code
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return fail("Этот инвайт уже привязан к другому батлу.", 409)
    return ok({"invite_code": code})


@battles_bp.post("/battles/join")
@login_required
def join_by_invite():
    from ..services.invites_service import admit
    data = request.get_json(silent=True) or {}
    if not isinstance(data, dict):
        return fail("Введите инвайт преподавателя.", 400)
    battle, error = admit(current_user(), code=data.get('code'))
    if error:
        return fail(*error)
    realtime_service.emit_queue_updated(battle.id, {"battle_id": str(battle.id)})
    return ok(battle_out(battle))
