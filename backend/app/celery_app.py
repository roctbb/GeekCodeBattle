import os

from celery import Celery


celery = Celery("geekcodebattle")


def init_celery(app):
    celery.conf.update(
        broker_url=app.config["CELERY_BROKER_URL"],
        result_backend=app.config["CELERY_RESULT_BACKEND"],
        task_default_queue=os.getenv("CELERY_QUEUE", "geekcodebattle"),
        timezone="UTC",
        enable_utc=True,
    )
    poll_seconds = max(1, int(app.config.get("ROUND_TIMEOUT_POLL_SECONDS", 2)))
    celery.conf.beat_schedule = {
        'recover-executor-deliveries': {'task': 'app.celery_tasks.recover_executor_deliveries_task', 'schedule': 15},
        'tick-cooperative': {'task': 'app.celery_tasks.tick_cooperative_task', 'schedule': .25},
        'release-guard-restrictions': {
            'task': 'app.celery_tasks.release_guard_restrictions_task',
            'schedule': 30,
        },
        "tick-round-timeouts": {
            "task": "app.celery_tasks.tick_all_battles_timeouts_task",
            "schedule": poll_seconds,
        }
    }
    celery.conf.imports = ("app.celery_tasks",)

    class AppContextTask(celery.Task):
        def __call__(self, *args, **kwargs):
            with app.app_context():
                return self.run(*args, **kwargs)

    celery.Task = AppContextTask
    return celery
