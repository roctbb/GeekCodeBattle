"""Aggregate pace estimates and frozen wave plans, independent of combat damage."""
from math import ceil, floor, sqrt
from statistics import median
from datetime import timezone

KINDS = ('crawler', 'runner', 'crawler', 'heavy', 'crawler', 'runner')
HEALTH = {'crawler': 90, 'runner': 55, 'heavy': 300}
LEVELS = {'easy': 1, 'medium': 2, 'hard': 3}
DEFAULT_SECONDS = 180.
OPENING = 'single-lane-v1'


def wave_lanes(world, number):
    """One-based wave number; shared by the preview and the frozen spawn plan."""
    if world.get('opening') == OPENING:
        return ([0], [1], [2], [0, 1], [1, 2])[number - 1] if 1 <= number <= 5 else [0, 1, 2]
    return [0, 1, 2]


def opening_wave_plan(world):
    number = world['wave'] + 1
    # The first solver must be able to defend the first road, even in a large lobby.
    count = (4, 5, 6, 8, 10)[number - 1]
    budget = (160, 240, 320, 480, 640)[number - 1]
    if number > 3:
        scale = max(.5, world['players_at_start'] / 6)
        count, budget = max(4, round(count * scale)), round(budget * scale)
    health = [budget // count + (n < budget % count) for n in range(count)]
    lanes = wave_lanes(world, number)
    world['wave_style'] = 'normal'
    world['wave_spawn_interval'] = 2.5
    speed = world.get('opening_speeds', [.8] * 5)[number - 1]
    world['wave_units'] = [{'kind': 'crawler', 'speed': speed, 'lane': lanes[n % len(lanes)]} for n in range(count)]
    world.setdefault('adaptive', {})['wave_budget'] = budget
    return health


def estimates(matches, studies):
    tasks, units = [], []
    for match in matches:
        level = LEVELS.get((match.task_snapshot or {}).get('difficulty'), 1)
        samples = sorted((s for s in studies if s.match_id == match.id and s.accepted_seconds is not None),
                         key=lambda s: (s.accepted_submitted_at.replace(tzinfo=timezone.utc).timestamp(), str(s.student_id)))[:3]
        # A first solver is usually faster than the rest of the group.
        seconds = median(s.accepted_seconds for s in samples) if samples else None
        if seconds is not None:
            units.append(seconds * {1: 1.25, 2: 1.1, 3: 1}[len(samples)] / level)
        tasks.append({'task_id': str(match.task_id), 'level': level, 'samples': len(samples), 'seconds': seconds})
    pace = min(900., max(60., median(units))) if units else DEFAULT_SECONDS
    for task in tasks:
        task['estimated_seconds'] = round(task.pop('seconds') or pace * task['level'])
    return pace, tasks


def health_weights(quota):
    return [HEALTH[KINDS[n % len(KINDS)]] for n in range(quota)]


def wave_plan(world):
    """Called once at the boundary. All monsters, including unspawned ones, are frozen."""
    if world.get('balance') in {'natural-v1', 'natural-v2'}:
        return natural_wave_plan(world)
    adaptive = world.setdefault('adaptive', {'seconds_per_unit': DEFAULT_SECONDS, 'last_solution_time': 0.})
    base_quota = max(6, world['players_at_start'] * 2)
    baseline = round(sum(health_weights(base_quota)) * .7)
    previous = adaptive.get('wave_budget')
    if previous is None and world['wave']:
        # Upgrade an existing game without abruptly resetting its difficulty.
        previous = sum(round(h * 1.22 ** min(40, world['wave'] - 1)) for h in health_weights(world['quota']))
    previous = previous or baseline
    if world['wave'] < 2:
        desired = baseline
    else:
        pace = max(60., adaptive.get('seconds_per_unit', DEFAULT_SECONDS))
        elapsed = max(0., world['time'] - (world['started_at'] or 0.))
        desired = baseline * (1 + elapsed / pace)
        silence = world['time'] - adaptive.get('last_solution_time', 0.)
        if silence > max(120., pace * 1.5):
            desired = min(desired, floor(previous * 1.02))
    budget = max(1, min(floor(previous * 1.15), max(ceil(previous * .85), round(desired))))
    quota = min(60, max(6, round(base_quota * sqrt(budget / baseline))))
    if world['wave']:
        quota = min(world['quota'] + 2, max(world['quota'] - 2, quota))
    weights = health_weights(quota)
    raw = [budget * weight / sum(weights) for weight in weights]
    health = [floor(h) for h in raw]
    for index in sorted(range(quota), key=lambda i: raw[i] - health[i], reverse=True)[:budget - sum(health)]:
        health[index] += 1
    adaptive['wave_budget'] = budget
    return health


def natural_wave_plan(world):
    """Clock-driven pressure: long reloads counter heavies, dense waves counter snipers.

    Calibrated for a six-player, 30-minute pilot. Absolute combat time is used so
    extending a match cannot lower the next wave's pressure.
    """
    if world.get('opening') == OPENING and world['wave'] < 5:
        return opening_wave_plan(world)
    adaptive = world.setdefault('adaptive', {'seconds_per_unit': DEFAULT_SECONDS, 'last_solution_time': 0.})
    elapsed = max(0., world['time'] - (world['started_at'] or 0.))
    scale = world['players_at_start'] / 6
    baseline = round(952 * scale)
    pace = max(60., adaptive.get('seconds_per_unit', DEFAULT_SECONDS))
    if world.get('balance') == 'natural-v2':
        pace += .65 * adaptive.get('checker_delay_seconds', 0.)
    factor = (180 / pace) ** (.7 if pace < 180 else 1.5)
    desired = baseline + 25000 * scale * (elapsed / 1800) ** 2.4 * factor
    if world.get('balance') == 'natural-v2':
        desired *= 1 + .08 * max(0., min(1., (elapsed - 1200) / 600))
    previous = adaptive.get('wave_budget', baseline)
    budget = baseline if world['wave'] < 2 else max(ceil(previous * .85), min(floor(previous * 1.15), round(desired)))
    style = 'normal' if world['wave'] < 2 or elapsed < 300 else ('normal', 'swarm', 'heavy', 'swarm')[(world['wave'] - 2) % 4]
    kinds = {'normal': KINDS,
             'swarm': ('runner', 'runner', 'crawler', 'runner', 'crawler', 'runner'),
             'heavy': ('heavy', 'crawler', 'heavy', 'runner', 'crawler', 'heavy')}[style]
    count = 12 if world['wave'] < 2 else round((12 + 2 * int(elapsed // 120)) * {'normal': 1, 'swarm': 1.7, 'heavy': .65}[style])
    count = max(6, round(max(9, min(90, count)) * scale))
    weights = [HEALTH[kinds[n % 6]] for n in range(count)]
    raw = [budget * weight / sum(weights) for weight in weights]
    health = [floor(h) for h in raw]
    for i in sorted(range(count), key=lambda i: raw[i] - health[i], reverse=True)[:budget - sum(health)]:
        health[i] += 1
    world['wave_style'] = style
    world['wave_spawn_interval'] = {'normal': .5, 'swarm': .1, 'heavy': .7}[style]
    boost = 1 + .2 * max(0., min(1., (elapsed - 300) / 1500))
    world['wave_units'] = [{'kind': kinds[n % 6], 'speed': {'crawler': 1.02, 'runner': 1.65 * boost, 'heavy': .65}[kinds[n % 6]]}
                           for n in range(count)]
    adaptive['wave_budget'] = budget
    return health
