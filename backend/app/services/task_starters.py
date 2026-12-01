"""Public editor scaffolds, separate from checker configuration and solutions."""
from copy import deepcopy


def normalize(value):
    if value is None:
        return {}
    if not isinstance(value, dict) or any(key not in {'python', 'cpp'} for key in value):
        raise ValueError('starter_code должен содержать шаблоны для python и/или cpp.')
    try:
        invalid = any(not isinstance(code, str) or len(code.encode('utf-8')) > 256 * 1024 for code in value.values())
    except UnicodeError:
        invalid = True
    if invalid:
        raise ValueError('Шаблон должен быть строкой не больше 256 КиБ.')
    return deepcopy(value)


def for_task(task):
    return deepcopy(getattr(task, 'starter_code', None) or {})


def for_match(match, task):
    snapshot = (match.task_snapshot or {}) if match else {}
    return deepcopy(snapshot.get('starter_code', {})) if match and match.task_snapshot else for_task(task)
