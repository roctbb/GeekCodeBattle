from .celery_app import celery
from .services import battles_service


@celery.task(name='app.celery_tasks.recover_executor_deliveries_task', ignore_result=True)
def recover_executor_deliveries_task():
    import redis
    from flask import current_app
    from .services.geekexecutor import recover_deliveries
    # A slow executor must never occupy every combat worker with retry batches.
    lock = redis.from_url(current_app.config['REDIS_URL']).lock('geekcodebattle:delivery-recovery', timeout=90)
    if not lock.acquire(blocking=False):
        return 0
    try:
        return recover_deliveries()
    finally:
        lock.release()


@celery.task(name='app.celery_tasks.tick_cooperative_task', ignore_result=True)
def tick_cooperative_task():
    from .services.cooperative_service import tick_all
    return tick_all()


@celery.task(name='app.celery_tasks.release_guard_restrictions_task', expires=30, ignore_result=True)
def release_guard_restrictions_task():
    from .services.guard_service import flush_releases, renew_restrictions
    flush_releases()
    renew_restrictions()
    # A leave/stop may have committed while the renewal request was in flight.
    flush_releases()


@celery.task(name="app.celery_tasks.tick_all_battles_timeouts_task")
def tick_all_battles_timeouts_task():
    finalized_total = 0
    for battle in battles_service.list_running_battles():
        finalized_total += int(battles_service.tick_timeouts(battle) or 0)
    return finalized_total


@celery.task(name="app.celery_tasks.delayed_tick_battles_task")
def delayed_tick_battles_task(battle_ids):
    finalized_total = 0
    for battle_id in battle_ids or []:
        battle = battles_service.get_battle_or_none(battle_id)
        if not battle:
            continue
        finalized_total += int(battles_service.tick_timeouts(battle) or 0)
    return finalized_total
