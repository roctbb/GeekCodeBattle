"""Allowed languages are task metadata, frozen when a round starts."""
from ..extensions import db
from ..models import Task


def normalize(value=None):
    if value is None:
        return ['python', 'cpp']
    if not isinstance(value, list) or not value or any(not isinstance(v, str) or v not in {'python', 'cpp'} for v in value):
        raise ValueError('languages must be a non-empty array of python|cpp')
    return list(dict.fromkeys(value))


def for_task(task):
    return normalize(getattr(task, 'languages', None))


def for_match(match):
    snapshot = match.task_snapshot or {}
    if 'languages' in snapshot:
        return normalize(snapshot['languages'])
    return for_task(db.session.get(Task, match.task_id))
