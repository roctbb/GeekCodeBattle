"""Deterministic pilot matrix using the production engine, without database/checker.

Run from the repository root; JSONL output includes all assumptions in each row.
"""
import argparse
from datetime import datetime, timezone
from functools import lru_cache
import itertools
import json
from multiprocessing import Pool
from pathlib import Path
import sys
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.services import cooperative_engine as engine, cooperative_adaptation as adaptation


@lru_cache(None)
def load_pack(path):
    value = json.loads(Path(path).read_text())
    tasks = value['tasks'] if isinstance(value, dict) else value
    return tasks, [adaptation.LEVELS[t['difficulty']] for t in tasks]


def schedule(levels, pace, easy_first, delay, players):
    events = []
    for user in range(players):
        factor = (.75, .85, .95, 1.05, 1.15, 1.25)[user % 6]
        pools = {level: [i for i, l in enumerate(levels) if l == level] for level in (1, 2, 3)}
        for level, ids in pools.items():
            shift = user % 3
            pools[level] = ids[shift:] + ids[:shift]
        at = 0
        while any(pools.values()):
            route = [min(l for l, ids in pools.items() if ids)] if easy_first else (1, 1, 2, 1, 2, 3)
            for level in route:
                if not pools[level]:
                    continue
                task = pools[level].pop(0)
                seconds = round(pace * factor * level)
                at += seconds
                events.append((at + delay, at, user, task, seconds))
                at += delay + 10
    return sorted(events)


def run(case):
    pack, pace, cutoff, strategy, scenario, delay, duration, players = case
    tasks, levels = load_pack(pack)
    matches = [SimpleNamespace(id=i, task_id=i, task_snapshot=t) for i, t in enumerate(tasks)]
    world = engine.new_world(players, duration, len(tasks))
    events = schedule(levels, pace, scenario == 'easy', delay, players)
    index, samples, pending, checker_delays = 0, [], [], []
    bx, by = world['base']
    cells = sorted(((x, y) for x in range(world['cols']) for y in range(world['rows']) if engine.buildable(world, x, y)),
                   key=lambda c: ((c[0]-bx)**2+(c[1]-by)**2, c))
    for now in range(duration * 3 + 2000):
        started = world['started_at']
        while index < len(events) and events[index][0] <= now:
            accepted, sent, user, task, seconds = events[index]
            index += 1
            if started is not None and sent - started >= cutoff:
                continue
            samples.append(SimpleNamespace(match_id=task, student_id=user, accepted_seconds=seconds,
                accepted_submitted_at=datetime.fromtimestamp(sent, timezone.utc)))
            estimated, _ = adaptation.estimates(matches, samples)
            world.setdefault('adaptive', {}).update(seconds_per_unit=round(estimated), last_solution_time=world['time'])
            from statistics import median
            checker_delays = [*checker_delays, min(120, accepted-sent)][-6:]
            world['adaptive']['checker_delay_seconds'] = median(checker_delays)
            engine.begin_countdown(world, len({sample.student_id for sample in samples}))
            pending.append((accepted + 10, user, task))
        while pending and pending[0][0] <= now:
            _, user, task = pending.pop(0)
            n = len(world['towers'])
            kind = 'sniper' if strategy == 'S' else ('sniper', 'rapid', 'artillery')[n % 3]
            used = {(t['x'], t['y']) for t in world['towers']}
            free = [cell for cell in cells if cell not in used]
            x, y = free[0]
            if scenario == 'field':
                radius = engine.tower_stats(kind, levels[task], world)['range']
                def coverage(cell):
                    x, y = cell
                    return sum(1 + j/len(path) for path in world['paths'] for j, (px, py) in enumerate(path)
                               if (px-x)**2+(py-y)**2 <= radius**2)
                x, y = max(free, key=coverage)
            world['towers'].append(dict(id=str(n), owner_id=str(user), type=kind, level=levels[task], x=x, y=y,
                                        damage=0, ready_at=world['time']))
        engine.advance(world, 1)
        if world['phase'] in engine.FINAL_PHASES:
            break
    return dict(pack=pack, pace=pace, cutoff=cutoff, strategy=strategy, scenario=scenario, checker_delay=delay,
                duration=duration, players=players, balance=world['balance'], result=world['phase'], hp=world['base_hp'],
                towers=len(world['towers']), waves=world['wave'], elapsed=round(world['time']-(world['started_at'] or 0)))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--pack', default='task_packs/grade8_cpp_chapter2/all.json')
    parser.add_argument('--paces', default='90,180,300')
    parser.add_argument('--cuts', default='300,900,1500,1650,1800')
    parser.add_argument('--strategies', default='SM')
    parser.add_argument('--scenarios', default='center,easy,field')
    parser.add_argument('--checker-delays', default='0')
    parser.add_argument('--players', type=int, default=6)
    parser.add_argument('--duration', type=int, default=1800)
    parser.add_argument('--workers', type=int, default=4)
    args = parser.parse_args()
    if args.players < 1:
        parser.error('--players must be positive')
    cases = itertools.product([args.pack], map(int, args.paces.split(',')), map(int, args.cuts.split(',')),
                              args.strategies, args.scenarios.split(','), map(int, args.checker_delays.split(',')), [args.duration], [args.players])
    with Pool(args.workers) as pool:
        for result in pool.imap_unordered(run, cases):
            print(json.dumps(result, ensure_ascii=False), flush=True)
