from flask import session


def user_out(user):
    return {
        "id": str(user.id),
        "external_id": user.external_id,
        "name": user.name,
        "avatar_url": session.get("avatar_url") if session.get("user_id") == str(user.id) else None,
        "role": user.role,
        "rating": user.rating,
        "season_points": user.season_points,
        "win_streak": user.win_streak,
        "loss_streak": user.loss_streak,
    }


def battle_out(battle, include_invite=False):
    data = {
        "id": str(battle.id),
        "title": battle.title,
        "mode": battle.mode,
        "duration_seconds": battle.duration_seconds,
        "status": battle.status,
        "room_size": battle.room_size,
        "fair_mode": battle.fair_mode,
        "started_at": battle.started_at.isoformat() if battle.started_at else None,
        "finished_at": battle.finished_at.isoformat() if battle.finished_at else None,
        "stopped_at": battle.stopped_at.isoformat() if battle.stopped_at else None,
        "created_by": str(battle.created_by),
    }

    if include_invite:
        data["invite_code"] = battle.invite_code
        data['guard_room_id'] = battle.guard_room_id
    return data


def task_out(task):
    from ..services.task_languages import for_task
    from ..services.task_starters import for_task as starters_for_task
    return {
        "id": str(task.id),
        "title": task.title,
        "statement_md": task.statement_md,
        "difficulty": task.difficulty,
        "check_type": task.check_type,
        "config": task.config_json,
        "languages": for_task(task),
        "starter_code": starters_for_task(task),
        "is_active": task.is_active,
        "created_by": str(task.created_by),
    }


def task_package_out(package, task_count=None):
    return {
        "id": str(package.id),
        "name": package.name,
        "description": package.description,
        "created_by": str(package.created_by),
        "created_at": package.created_at.isoformat() if package.created_at else None,
        "updated_at": package.updated_at.isoformat() if package.updated_at else None,
        "task_count": task_count,
    }


def participant_out(p):
    return {
        "student_id": str(p.student_id),
        "result_type": p.result_type,
        "accepted_at": p.accepted_at.isoformat() if p.accepted_at else None,
        "surrendered_at": p.surrendered_at.isoformat() if p.surrendered_at else None,
        "disconnected_at": p.disconnected_at.isoformat() if p.disconnected_at else None,
        "progress": float(p.progress) if p.progress is not None else None,
        "place": p.place,
        "is_disconnected": p.is_disconnected,
        "is_online": not bool(p.is_disconnected),
    }
