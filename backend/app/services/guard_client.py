"""CodeBattle uses a dedicated machine key, never the Exam or browser key."""
from datetime import datetime, timezone
from urllib.parse import urlsplit

import jwt
import requests
from .http_client import post
from flask import current_app


class GuardUnavailable(Exception):
    def __init__(self, reason):
        self.reason = reason


def call(path, actor_id=None, **payload):
    if path not in {'rooms', 'proofs/start', 'proofs/consume', 'restrictions/sync'}:
        raise ValueError('Unsupported Guard operation')
    origin = current_app.config['GUARD_URL']
    secret = current_app.config['GUARD_SERVICE_SECRET']
    parsed = urlsplit(origin)
    if not origin or not secret:
        raise GuardUnavailable('not_configured')
    if (not parsed.hostname or parsed.username or parsed.password or parsed.path not in {'', '/'}
            or parsed.query or parsed.fragment or (parsed.scheme != 'https' and not (
                parsed.scheme == 'http' and parsed.hostname in {'localhost', '127.0.0.1', '::1'}))):
        raise GuardUnavailable('invalid_guard_origin')
    at = int(datetime.now(timezone.utc).timestamp())
    token = jwt.encode({'sub': 'geekcodebattle', 'aud': 'guard:battles', 'iat': at, 'exp': at + 30},
                       secret, algorithm='HS256')
    try:
        response = post(origin.rstrip('/') + '/api/v1/internal/battles/network/' + path,
            json={**({'actor_id': actor_id} if actor_id is not None else {}), **payload},
            headers={'Authorization': 'Bearer ' + token}, timeout=(3, 5), allow_redirects=False)
        if len(response.content) > 2 * 1024 * 1024:
            raise GuardUnavailable('invalid_response')
        data = response.json()
        if not isinstance(data, dict):
            raise ValueError()
        if response.status_code != 200:
            raise GuardUnavailable(data.get('error', 'unavailable'))
        return data
    except (requests.RequestException, ValueError):
        raise GuardUnavailable('unavailable') from None


# Include failures as well as successful requests in dependency timing.
_original_call = call

def call(path, actor_id=None, **payload):
    from time import monotonic
    from flask import g, has_request_context
    started = monotonic()
    try:
        return _original_call(path, actor_id, **payload)
    finally:
        if has_request_context() and path in {'proofs/start', 'proofs/consume'}:
            name = 'guard_' + path.rsplit('/', 1)[1]
            setattr(g, name, getattr(g, name, 0) + (monotonic() - started) * 1000)
