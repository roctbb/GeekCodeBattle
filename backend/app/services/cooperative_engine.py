"""Deterministic, server-owned TD simulation. Coordinates and distances are in cells."""
from math import hypot, atan2, cos, sin
from copy import deepcopy
from .cooperative_adaptation import OPENING, wave_plan, wave_lanes

TYPES = {
    'rapid': {'damage': 12, 'speed': 2.4, 'range': 2.35},
    'sniper': {'damage': 100, 'speed': .2, 'range': 4.4},
    'artillery': {'damage': 34, 'speed': .9, 'range': 2.9},
}
LEVELS = {'easy': 1, 'medium': 2, 'hard': 3}
COUNTDOWN = 180
INTERMISSION = 20
BARRIER_HEALTH = 300
ENEMY_ATTACK = {'crawler': 8, 'runner': 5, 'heavy': 20}
FINAL_PHASES = {'won', 'lost', 'stopped'}


def expand(points):
    path = [list(points[0])]
    for ex, ey in points[1:]:
        x, y = path[-1]
        while (x, y) != (ex, ey):
            if x != ex:
                x += 1 if ex > x else -1
            else:
                y += 1 if ey > y else -1
            path.append([x, y])
    return path


def game_map(task_count=0, players=6):
    # Reserve the complete catalog for the starting team, with spare capacity
    # for late arrivals to a small lobby. The map stays fixed after start.
    cols, rows = 34, 22
    while True:
        def xy(x, y):
            return [round(x * (cols - 1) / 21), round(y * (rows - 1) / 13)]
        left, top = xy(10, 6)
        right, bottom = xy(11, 7)
        base_cells = [[x, y] for x in range(left, right + 1) for y in range(top, bottom + 1)]
        paths = [expand([xy(x, y) for x, y in points]) for points in [
            [[0, 1], [7, 1], [7, 3], [2, 3], [2, 5], [9, 5], [9, 6], [10, 6]],
            [[21, 1], [14, 1], [14, 3], [19, 3], [19, 5], [13, 5], [13, 6], [11, 6]],
            [[18, 13], [18, 11], [5, 11], [5, 9], [10, 9], [10, 7]],
        ]]
        blocked = {tuple(p) for path in paths for p in path} | {tuple(p) for p in base_cells}
        if cols * rows - len(blocked) >= max(6, players) * task_count:
            return {'cols': cols, 'rows': rows, 'base': [(left + right) / 2, (top + bottom) / 2],
                    'base_cells': base_cells, 'paths': paths}
        cols += 2
        rows += 2


def new_world(players, duration, task_count=0):
    terrain = game_map(task_count, players)
    barriers = [{'id': f'{lane}-{index}', 'lane': lane,
                 'distance': round((len(path) - 1) * fraction), 'hp': BARRIER_HEALTH, 'max_hp': BARRIER_HEALTH}
                for lane, path in enumerate(terrain['paths']) for index, fraction in enumerate((.32, .68))]
    return {
        'version': 2, 'balance': 'natural-v2', 'opening': OPENING,
        'preparation_seconds': COUNTDOWN, 'wave_pause_seconds': 60,
        'difficulty_percent': 100, 'enemy_speed_percent': 100, 'wave_limit': 0,
        'opening_speeds': [.45, .55, .65, .75, .8],
        'tower_combat': {'from_wave': 6, 'every': 6, 'range': 1.8, 'damage': 8,
                         'interval': 2., 'health': [150, 250, 350]},
        'preparation_required': min(2, max(1, players)), 'ready_players': 0,
        'next_wave_lanes': [0], 'tower_types': deepcopy(TYPES),
        'revision': 0, 'time': 0., 'phase': 'preparing', 'wave': 0,
        'players_at_start': max(1, players), 'duration': duration,
        'base_hp': 100, **terrain, 'barriers': barriers,
        'towers': [], 'enemies': [], 'projectiles': [], 'effects': [],
        'sequence': 0, 'kills': 0, 'started_at': None, 'ends_at': None,
        'next_wave_at': None, 'spawn_at': 0., 'spawned': 0, 'quota': 0,
    }


def tower_stats(kind, level, world=None):
    # Existing matches retain their original weapon characteristics.
    legacy = {**TYPES, 'sniper': {'damage': 48, 'speed': .7, 'range': 4.4}}
    base = (world.get('tower_types', legacy) if world is not None else TYPES)[kind]
    return {'damage': round(base['damage'] * (1 + (level - 1) * .7)),
            'speed': base['speed'], 'range': base['range'] + (level - 1) * .28}


def prepare_tower(world, tower):
    if world.get('tower_combat'):
        health = world['tower_combat']['health'][tower['level'] - 1]
        tower.setdefault('hp', health)
        tower.setdefault('max_hp', health)
    return tower


def buildable(world, x, y):
    return (type(x) is int and type(y) is int and 0 <= x < world['cols'] and 0 <= y < world['rows']
            and [x, y] not in world['base_cells']
            and all([x, y] not in path for path in world['paths'])
            and not any(t['x'] == x and t['y'] == y for t in world['towers']))


def covers_road(world, kind, level, x, y):
    radius = tower_stats(kind, level, world)['range']
    return any(hypot(px - x, py - y) <= radius for path in world['paths'] for px, py in path)


def begin_countdown(world, ready_players=1):
    world['ready_players'] = ready_players
    if world['phase'] == 'preparing' and ready_players >= world.get('preparation_required', 1):
        world['phase'] = 'countdown'
        world['countdown_started_at'] = world['time']
        world['next_wave_at'] = world['time'] + world.get('preparation_seconds', 45)


def start_wave(world):
    if world['phase'] in FINAL_PHASES:
        return
    if wave_limit_reached(world):
        world['phase'] = 'won'
        return
    if world['started_at'] is None:
        world['started_at'] = world['time']
        world['ends_at'] = world['time'] + world['duration']
    world['phase'] = 'wave'
    world['wave_started_at'] = world['time']
    health = wave_plan(world)
    world['wave_difficulty_percent'] = world.get('difficulty_percent', 100)
    # Keep automatic pace/budget calibration separate from a teacher's override.
    # This array freezes every unit, including monsters that have not spawned yet.
    world['wave_health'] = [max(1, round(hp * world['wave_difficulty_percent'] / 100)) for hp in health]
    world['wave'] += 1
    world['wave_lanes'] = wave_lanes(world, world['wave'])
    world['next_wave_lanes'] = wave_lanes(world, world['wave'] + 1)
    world['quota'] = len(world['wave_health'])
    world['spawned'] = 0
    world['spawn_at'] = world['time']
    world['next_wave_at'] = None


def position(world, enemy, distance=None):
    path = world['paths'][enemy['lane']]
    distance = min(len(path) - 1.000001, max(0, enemy['distance'] if distance is None else distance))
    i = int(distance)
    f = distance - i
    a, b = path[i], path[i + 1]
    return [a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f,
            atan2(b[1] - a[1], b[0] - a[0])]


def effect(world, kind, x, y, **extra):
    world['sequence'] += 1
    world['effects'].append({'id': world['sequence'], 'kind': kind, 'x': x, 'y': y,
                             'at': world['time'], **extra})
    world['effects'] = world['effects'][-80:]


def damage(world, enemy, amount, tower):
    if enemy['hp'] <= 0:
        return
    actual = min(enemy['hp'], amount)
    enemy['hp'] -= actual
    enemy['hit_at'] = world['time']
    tower['damage'] = round(tower.get('damage', 0) + actual, 4)
    if enemy['hp'] <= 0:
        world['kills'] += 1
        effect(world, 'shatter', enemy['x'], enemy['y'])


def spawn(world):
    n = world['spawned']
    plan = world.get('wave_units')
    kind = plan[n]['kind'] if plan else ['crawler', 'runner', 'crawler', 'heavy', 'crawler', 'runner'][n % 6]
    base_hp = {'crawler': 90, 'runner': 55, 'heavy': 300}[kind]
    hp = world['wave_health'][n] if 'wave_health' in world else round(base_hp * (1.22 ** min(40, world['wave'] - 1)))
    world['sequence'] += 1
    lane = plan[n].get('lane') if plan else None
    unit = {'id': world['sequence'], 'lane': lane if lane is not None else (n + world['wave'] - 1 + n // 6) % 3, 'kind': kind, 'distance': 0.,
            'hp': hp, 'max_hp': hp, 'speed': {'crawler': 1.02, 'runner': 1.65, 'heavy': .65}[kind],
            'hit_at': -10}
    if plan:
        unit['speed'] = plan[n]['speed']
    unit['base_speed'] = unit['speed']
    unit['speed'] *= world.get('enemy_speed_percent', 100) / 100
    combat = world.get('tower_combat')
    if combat and world['wave'] >= combat['from_wave'] and n % combat['every'] == 3:
        unit.update(attacks_towers=True, attack_range=combat['range'],
                    attack_damage=combat['damage'], attack_interval=combat['interval'])
    unit['x'], unit['y'], unit['angle'] = position(world, unit)
    world['enemies'].append(unit)
    world['spawned'] += 1
    world['spawn_at'] += world.get('wave_spawn_interval', .65)


def shoot(world, tower, target):
    ability = tower_stats(tower['type'], tower['level'], world)
    pivot = tower['y'] - (.73 if tower['type'] == 'sniper' else .53)
    angle = atan2(target['y'] - pivot, target['x'] - tower['x'])
    tower['angle'] = angle
    tower['fired_at'] = world['time']
    tower['ready_at'] = world['time'] + 1 / ability['speed']
    reach = .76 if tower['type'] == 'sniper' else .56 if tower['type'] == 'rapid' else 0
    ox, oy = tower['x'] + cos(angle) * reach, pivot + sin(angle) * reach
    if tower['type'] == 'sniper':
        effect(world, 'beam', target['x'], target['y'], from_x=ox, from_y=oy)
        damage(world, target, ability['damage'], tower)
        effect(world, 'spark', target['x'], target['y'])
        return
    world['sequence'] += 1
    shot = {'id': world['sequence'], 'kind': 'pulse' if tower['type'] == 'rapid' else 'plasma',
            'tower_id': tower['id'], 'target_id': target['id'], 'damage': ability['damage'],
            'x': ox, 'y': oy, 'from_x': ox, 'from_y': oy, 'at': world['time']}
    if shot['kind'] == 'pulse':
        effect(world, 'pulse', target['x'], target['y'], from_x=ox, from_y=oy)
    if shot['kind'] == 'plasma':
        shot['duration'] = .58 + hypot(target['x'] - tower['x'], target['y'] - tower['y']) * .055
        speed = 0 if target.get('blocked') else target['speed']
        shot['to_x'], shot['to_y'], _ = position(world, target, target['distance'] + speed * shot['duration'] * .86)
    world['projectiles'].append(shot)


def intermission_deadline(world):
    opening = world.get('opening') == OPENING and world['wave'] <= 5
    pause = world.get('wave_pause_seconds', 45 if opening else INTERMISSION)
    cleared = world.get('wave_cleared_at', world['time'])
    deadline = cleared + pause
    if world.get('balance') in {'natural-v1', 'natural-v2'}:
        deadline = max(deadline, world['wave_started_at'] + (90 if opening else 60))
    return deadline


def wave_limit_reached(world):
    return bool(world.get('wave_limit') and world['wave'] >= world['wave_limit'])


def set_enemy_speed(world, percent):
    previous = world.get('enemy_speed_percent', 100) / 100
    for enemy in world['enemies']:
        enemy.setdefault('base_speed', enemy['speed'] / previous)
        enemy['speed'] = enemy['base_speed'] * percent / 100
    world['enemy_speed_percent'] = percent


def step(world, dt):
    world['time'] = round(world['time'] + dt, 6)
    now = world['time']
    world['effects'] = [e for e in world['effects'] if now - e['at'] < .6]
    if world['phase'] == 'intermission' and (wave_limit_reached(world)
            or world['ends_at'] is not None and now >= world['ends_at']):
        world['phase'] = 'won'
        return
    if world['phase'] in {'countdown', 'intermission'} and now >= world['next_wave_at']:
        if world['ends_at'] is not None and now >= world['ends_at']:
            world['phase'] = 'won'
            return
        start_wave(world)
    if world['phase'] != 'wave':
        return
    while world['spawned'] < world['quota'] and now >= world['spawn_at']:
        spawn(world)
    for tower in world['towers']:
        prepare_tower(world, tower)
    barriers = sorted(world.get('barriers', []), key=lambda b: b['distance'])
    for enemy in world['enemies']:
        if enemy['hp'] <= 0:
            continue
        enemy['blocked'] = False
        enemy.pop('attacking_tower', None)
        if enemy.get('attacks_towers'):
            targets = [t for t in world['towers'] if t.get('hp', 0) > 0
                       and hypot(t['x'] - enemy['x'], t['y'] - enemy['y']) <= enemy['attack_range']]
            if targets:
                target = min(targets, key=lambda t: hypot(t['x'] - enemy['x'], t['y'] - enemy['y']))
                enemy['blocked'] = True
                enemy['attacking_tower'] = target['id']
                enemy['angle'] = atan2(target['y'] - enemy['y'], target['x'] - enemy['x'])
                if now >= enemy.get('tower_attack_ready_at', 0):
                    target['hp'] = max(0, target['hp'] - enemy['attack_damage'])
                    target['hit_at'] = now
                    enemy['tower_attack_ready_at'] = now + enemy['attack_interval']
                    effect(world, 'enemy-shot', target['x'], target['y'], from_x=enemy['x'], from_y=enemy['y'])
                    if not target['hp']:
                        target['destroyed_at'] = now
                        effect(world, 'blast', target['x'], target['y'])
                continue
        distance = enemy['distance'] + enemy['speed'] * dt
        barrier = next((b for b in barriers
                        if b['lane'] == enemy['lane'] and b['hp'] > 0 and b['distance'] >= enemy['distance']), None)
        if barrier and distance >= barrier['distance'] - .65:
            distance = max(enemy['distance'], barrier['distance'] - .65)
            enemy['blocked'] = True
            if now >= enemy.get('attack_ready_at', 0):
                barrier['hp'] = max(0, barrier['hp'] - ENEMY_ATTACK[enemy['kind']])
                enemy['attack_ready_at'] = now + 1
                barrier['hit_at'] = now
                px, py = world['paths'][barrier['lane']][barrier['distance']]
                effect(world, 'shatter' if barrier['hp'] == 0 else 'spark', px, py)
        enemy['distance'] = distance
        enemy['x'], enemy['y'], enemy['angle'] = position(world, enemy)
        if enemy['distance'] >= len(world['paths'][enemy['lane']]) - 1:
            enemy['hp'] = 0
            world['base_hp'] = max(0, world['base_hp'] - {'heavy': 10, 'crawler': 4, 'runner': 3}[enemy['kind']])
            effect(world, 'base', *world['base'])
    if world['base_hp'] <= 0:
        world['phase'] = 'lost'
        return
    for tower in world['towers']:
        if tower.get('hp', 1) <= 0:
            continue
        ability = tower_stats(tower['type'], tower['level'], world)
        targets = [e for e in world['enemies'] if e['hp'] > 0 and hypot(e['x'] - tower['x'], e['y'] - tower['y']) <= ability['range']]
        if targets:
            target = min(targets, key=lambda e: len(world['paths'][e['lane']]) - 1 - e['distance'])
            tower['angle'] = atan2(target['y'] - tower['y'] + .6, target['x'] - tower['x'])
            if now >= tower.get('ready_at', 0):
                shoot(world, tower, target)
    enemies = {e['id']: e for e in world['enemies']}
    towers = {t['id']: t for t in world['towers']}
    live_shots = []
    for shot in world['projectiles']:
        tower, target = towers.get(shot['tower_id']), enemies.get(shot['target_id'])
        if not tower:
            continue
        if shot['kind'] == 'pulse':
            if not target or target['hp'] <= 0:
                continue
            dx, dy = target['x'] - shot['x'], target['y'] - shot['y']
            distance = hypot(dx, dy)
            if distance <= 10 * dt:
                damage(world, target, shot['damage'], tower)
                effect(world, 'spark', target['x'], target['y'])
                continue
            shot['x'] += dx / distance * 10 * dt
            shot['y'] += dy / distance * 10 * dt
        elif now - shot['at'] >= shot['duration']:
            for enemy in world['enemies']:
                if hypot(enemy['x'] - shot['to_x'], enemy['y'] - shot['to_y']) <= .82:
                    damage(world, enemy, shot['damage'], tower)
            effect(world, 'blast', shot['to_x'], shot['to_y'])
            continue
        live_shots.append(shot)
    world['projectiles'] = live_shots
    world['enemies'] = [e for e in world['enemies'] if e['hp'] > 0]
    if world['spawned'] == world['quota'] and not world['enemies']:
        world['projectiles'] = []
        if now >= world['ends_at'] or wave_limit_reached(world):
            world['phase'] = 'won'
        else:
            world['phase'] = 'intermission'
            world['wave_cleared_at'] = now
            world['next_wave_at'] = intermission_deadline(world)


def advance(world, seconds):
    while seconds > .000001 and world['phase'] not in FINAL_PHASES:
        dt = min(.1, seconds)
        step(world, dt)
        seconds -= dt
    if world['phase'] in FINAL_PHASES:
        world['projectiles'] = []
        world['effects'] = []
    world['revision'] += 1
    return world
