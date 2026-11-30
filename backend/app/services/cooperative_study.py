"""One server-timed task per student; browser heartbeats only renew a short lease.

No client durations are trusted. Per-student measurements stay out of public worlds.
Callers hold the same game/scoring lock as submissions and checker callbacks.
"""
from copy import deepcopy
from statistics import median
from datetime import datetime, timedelta, timezone

from ..extensions import db
from ..models import (Battle, Match, Submission, CooperativeStudyFocus as Focus,
                      CooperativeTaskStudy as Study, CooperativeSubmissionTiming as Timing)
from .rooms_service import _as_utc
from .cooperative_adaptation import estimates

LEASE_SECONDS = 30


def utcnow():
    return datetime.now(timezone.utc)


def clock(game, battle, now):
    running = battle.status == 'running' and game.world['phase'] not in {'won', 'lost', 'stopped'}
    return game.world['time'] + (max(0., (now - _as_utc(game.last_tick_at)).total_seconds()) if running else 0.)


def settle(game, battle, focus, now, resolved_id=None):
    if not focus or not focus.match_id:
        return
    study = db.session.get(Study, (focus.match_id, focus.student_id))
    current = clock(game, battle, now)
    if study and focus.last_seen_at and focus.accounted_at:
        start = _as_utc(focus.accounted_at)
        end = min(now, _as_utc(focus.last_seen_at) + timedelta(seconds=LEASE_SECONDS))
        pending = db.session.get(Submission, study.pending_submission_id) if study.pending_submission_id else None
        if pending:
            if pending.verdict == 'queued':
                start = end
            else:
                callback = now if pending.id == resolved_id else pending.callback_received_at
                # Missing completion time is ambiguous: skip it rather than count checker latency.
                start = max(start, _as_utc(callback) if isinstance(callback, datetime) else now)
                study.pending_submission_id = None
        if study.sample_submission_id is None:
            study.active_seconds += min(max(0., current - focus.accounted_clock), max(0., (end - start).total_seconds()))
            if now > _as_utc(focus.last_seen_at) + timedelta(seconds=LEASE_SECONDS):
                study.complete_history = False
    focus.accounted_clock, focus.accounted_at = current, now


def select(game, battle, student_id, client_id, sequence, match, activate, now=None):
    now = now or utcnow()
    focus = db.session.get(Focus, (battle.id, student_id))
    if focus and ((focus.client_id == client_id and sequence <= focus.sequence)
                  or (focus.client_id != client_id and not activate)):
        return
    if not focus:
        focus = Focus(battle_id=battle.id, student_id=student_id)
        db.session.add(focus)
    settle(game, battle, focus, now)
    if match:
        study = db.session.get(Study, (match.id, student_id))
        if not study:
            previous = Submission.query.filter_by(match_id=match.id, student_id=student_id).first()
            db.session.add(Study(match_id=match.id, student_id=student_id,
                                 active_seconds=0., complete_history=previous is None))
    focus.match_id = match.id if match else None
    focus.client_id, focus.sequence = client_id, sequence
    focus.accounted_clock, focus.accounted_at, focus.last_seen_at = clock(game, battle, now), now, now


def close(game, battle, student_id=None, now=None):
    now = now or utcnow()
    query = Focus.query.filter_by(battle_id=battle.id)
    if student_id is not None:
        query = query.filter_by(student_id=student_id)
    for focus in query.all():
        settle(game, battle, focus, now)
        focus.match_id = None


def capture(game, battle, submission, now=None):
    now = now or utcnow()
    settle(game, battle, db.session.get(Focus, (battle.id, submission.student_id)), now)
    study = db.session.get(Study, (submission.match_id, submission.student_id))
    if not study:
        study = Study(match_id=submission.match_id, student_id=submission.student_id,
                      active_seconds=0., complete_history=False)
        db.session.add(study)
    db.session.add(Timing(submission_id=submission.id,
                          active_seconds=study.active_seconds if study.complete_history else None,
                          game_clock=clock(game, battle, now)))
    study.pending_submission_id = submission.id


def completed(game, battle, submission, now=None):
    now = now or utcnow()
    settle(game, battle, db.session.get(Focus, (battle.id, submission.student_id)), now, submission.id)
    study = db.session.get(Study, (submission.match_id, submission.student_id))
    if not study:
        return
    if study.pending_submission_id == submission.id:
        study.pending_submission_id = None
    if submission.verdict == 'accepted' and study.sample_submission_id is None:
        timing = db.session.get(Timing, submission.id)
        study.sample_submission_id = submission.id
        study.accepted_submitted_at = submission.created_at
        if timing and timing.active_seconds is not None and timing.active_seconds >= 15:
            study.accepted_seconds = timing.active_seconds


def diagnostics(game):
    matches = Match.query.filter_by(room_id=game.room_id).all()
    studies = Study.query.filter(Study.match_id.in_([m.id for m in matches])).all()
    pace, tasks = estimates(matches, studies)
    return {'seconds_per_unit': round(pace), 'tasks': tasks}


def refresh_pace(game):
    info = diagnostics(game)
    world = deepcopy(game.world)
    adaptive = world.setdefault('adaptive', {})
    adaptive['seconds_per_unit'] = info['seconds_per_unit']
    adaptive['battle_seconds_per_unit'] = round(info['seconds_per_unit'] + (.65 * adaptive.get('checker_delay_seconds', 0.) if world.get('balance') == 'natural-v2' else 0))
    adaptive['last_solution_time'] = world['time']
    game.world = world


def record_checker_delay(game, battle, submission, now=None):
    """Only a first earned reward from an ordinary send contributes a sample.

    Rechecks have no Timing record. Pauses/outages are excluded by comparing the
    game clock with wall time, so human waiting cannot soften combat pressure.
    """
    timing = db.session.get(Timing, submission.id)
    if battle.status != 'running' or not timing or timing.game_clock is None:
        return
    now = now or utcnow()
    wall = (now - _as_utc(submission.created_at)).total_seconds()
    game_delay = clock(game, battle, now) - timing.game_clock
    if wall < 0 or wall > 600 or abs(wall - game_delay) > 2:
        return
    delays = [*(game.checker_delays or []), min(120., max(0., wall))][-6:]
    game.checker_delays = delays
    world = deepcopy(game.world)
    adaptive = world.setdefault('adaptive', {})
    adaptive['checker_delay_seconds'] = round(median(delays), 3)
    adaptive['battle_seconds_per_unit'] = round(adaptive.get('seconds_per_unit', 180) + (.65 * median(delays) if world.get('balance') == 'natural-v2' else 0))
    game.world = world
