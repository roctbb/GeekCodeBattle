from copy import deepcopy
from datetime import datetime, timedelta, timezone
from uuid import UUID, uuid4

import pytest
from test_cooperative import setup_game, build_cell


def test_larger_map_keeps_three_connected_roads_and_slower_opening():
    from app.services import cooperative_engine as engine
    world=engine.new_world(6,1800)
    assert (world['cols'],world['rows'])==(34,22)
    assert [len(path)-1 for path in world['paths']]==[40,40,38]
    for path in world['paths']:
        assert path[-1] in world['base_cells']
        assert len({tuple(p) for p in path})==len(path)
        assert all(abs(a[0]-b[0])+abs(a[1]-b[1])==1 for a,b in zip(path,path[1:]))
    speeds=[]
    for _ in range(3):
        engine.start_wave(world)
        speeds.append(world['wave_units'][0]['speed'])
    assert speeds==[.45,.55,.65]
    legacy=engine.new_world(6,1800)
    legacy.pop('opening_speeds');legacy.pop('tower_combat')
    paths=deepcopy(legacy['paths'])
    engine.start_wave(legacy)
    assert legacy['wave_units'][0]['speed']==.8
    assert legacy['paths']==paths


def test_live_speed_change_settles_elapsed_time_then_affects_current_and_future_units(app,monkeypatch):
    from app.extensions import db
    from app.models import CooperativeGame
    from app.services import cooperative_service as service,cooperative_engine as engine
    teacher,bid,_,students=setup_game(app)
    route=f'/api/v1/battles/{bid}/cooperative/waves/settings'
    assert students[0][0].post(route,json={'speed_percent':50}).status_code==403
    for payload in ({},{'speed_percent':True},{'speed_percent':24},{'speed_percent':301},{'wave_limit':-1},{'wave_limit':101},{'wave_limit':1.5}):
        assert teacher.post(route,json=payload).status_code==400
    origin=datetime.now(timezone.utc)
    class Clock(datetime):
        offset=5
        @classmethod
        def now(cls,tz=None):return origin+timedelta(seconds=cls.offset)
    with app.app_context():
        game=db.session.get(CooperativeGame,UUID(bid));world=deepcopy(game.world)
        engine.start_wave(world)
        world.update(time=0.,started_at=0.,ends_at=300.,quota=1,spawned=1,barriers=[])
        world['enemies']=[dict(id=100,lane=0,distance=0.,x=0.,y=2.,angle=0.,kind='crawler',speed=1.,hp=100,max_hp=100,hit_at=-10)]
        game.world=world;game.last_tick_at=origin;db.session.commit()
    monkeypatch.setattr(service,'datetime',Clock)
    first=teacher.post(route,json={'speed_percent':50,'wave_limit':1}).json['world']
    assert first['time']==5 and first['enemies'][0]['distance']==pytest.approx(5)
    assert first['enemies'][0]['speed']==.5 and first['phase']=='wave'
    Clock.offset=7
    second=teacher.post(route,json={'speed_percent':200}).json['world']
    assert second['enemies'][0]['distance']==pytest.approx(6) and second['enemies'][0]['speed']==2
    second['spawned']=0
    engine.spawn(second)
    assert second['enemies'][-1]['speed']==second['wave_units'][0]['speed']*2
    assert teacher.post(f'/api/v1/battles/{bid}/stop').status_code==200
    paused=teacher.post(route,json={'speed_percent':25}).json
    assert paused['status']=='stopped' and paused['world']['time']==7
    assert paused['world']['enemies'][0]['speed']==.25


def test_wave_limit_waits_for_last_enemy_and_time_remains_a_cap():
    from app.services import cooperative_engine as engine
    world=engine.new_world(6,300);engine.start_wave(world)
    world.update(wave_limit=1,quota=1,spawned=1,barriers=[])
    world['enemies']=[dict(id=100,lane=0,distance=0.,x=0.,y=2.,angle=0.,kind='crawler',speed=1.,hp=100,max_hp=100,hit_at=-10)]
    engine.advance(world,1)
    assert world['phase']=='wave'
    engine.advance(world,50)
    assert world['phase']=='won' and world['wave']==1 and world['base_hp']==96
    engine.start_wave(world)
    assert world['wave']==1
    timed=engine.new_world(6,1);engine.start_wave(timed)
    timed.update(wave_limit=10,quota=0,spawned=0)
    engine.advance(timed,2)
    assert timed['phase']=='won' and timed['wave']==1


def test_limit_finish_releases_guard_and_winner_can_extend_without_resetting_field(app,monkeypatch):
    from app.extensions import db
    from app.models import Battle,BattleGuardBinding,CooperativeGame,Match,Room
    from app.services import cooperative_engine as engine,guard_client
    teacher,bid,_,students=setup_game(app)
    route=f'/api/v1/battles/{bid}/cooperative'
    released=[]
    monkeypatch.setattr(guard_client,'call',lambda path,**kw:released.extend(kw.get('release',[])) or {})
    handle=str(uuid4())
    with app.app_context():
        game=db.session.get(CooperativeGame,UUID(bid));world=deepcopy(game.world)
        engine.start_wave(world)
        world.update(time=100.,phase='intermission',wave=3,wave_cleared_at=100.,next_wave_at=160.)
        world['towers']=[dict(id='tower',owner_id=students[0][1]['id'],x=3,y=3,type='rapid',level=1,hp=0,max_hp=150,damage=73)]
        world['barriers'][0]['hp']=123
        game.world=world;game.last_tick_at=datetime.now(timezone.utc)
        db.session.add(BattleGuardBinding(battle_id=UUID(bid),user_id=UUID(students[0][1]['id']),restriction_id=handle,device_id=str(uuid4()),router_id=str(uuid4()),released=False))
        db.session.commit()
    assert teacher.post(route+'/waves/settings',json={'wave_limit':2}).status_code==409
    won=teacher.post(route+'/waves/settings',json={'wave_limit':3})
    assert won.status_code==200 and won.json['status']=='finished' and won.json['world']['phase']=='won'
    assert released==[handle]
    with app.app_context():
        assert BattleGuardBinding.query.count()==0
        assert all(m.finished_by=='cooperative_won' for m in Match.query.filter_by(room_id=UUID(won.json['room_id'])))
    extended=teacher.post(route+'/extend',json={'seconds':300})
    assert extended.status_code==200
    state=extended.json;world=state['world']
    assert state['status']=='stopped' and world['phase']=='intermission' and world['wave']==3
    assert world['ends_at']-world['time']==300 and world['wave_limit']==0
    assert world['towers']==won.json['world']['towers'] and world['barriers']==won.json['world']['barriers']
    assert state['leaderboard'][0]['damage']==73
    with app.app_context():
        assert db.session.get(Battle,UUID(bid)).finished_at is None
        assert db.session.get(Room,UUID(state['room_id'])).status=='paused'
        assert all(m.finished_at is None for m in Match.query.filter_by(room_id=UUID(state['room_id'])))
    assert teacher.post(f'/api/v1/battles/{bid}/start').status_code==200
    assert teacher.post(route+'/waves/start').json['world']['wave']==4


def test_only_some_later_monsters_can_attack_towers_and_legacy_matches_keep_their_rules():
    from app.services import cooperative_engine as engine
    for number in (1,5,6):
        world=engine.new_world(6,1800);world['wave']=number-1
        engine.start_wave(world)
        while world['spawned']<world['quota']:engine.spawn(world)
        attackers=[e for e in world['enemies'] if e.get('attacks_towers')]
        if number<6:assert not attackers
        else:assert 0<len(attackers)<len(world['enemies'])
    world.pop('tower_combat');world['enemies']=[];world['spawned']=0
    while world['spawned']<world['quota']:engine.spawn(world)
    assert not any(e.get('attacks_towers') for e in world['enemies'])


def attacker_world():
    from app.services import cooperative_engine as engine
    world=engine.new_world(6,1800);engine.start_wave(world)
    world['quota']=world['spawned']=1
    x,y=world['paths'][0][3];tx,ty=build_cell(world,near=(x,y))
    tower=dict(id='tower',owner_id='owner',x=tx,y=ty,type='rapid',level=1,damage=73,ready_at=1000)
    engine.prepare_tower(world,tower);world['towers']=[tower]
    world['enemies']=[dict(id=100,lane=0,distance=3.,x=x,y=y,angle=0.,kind='crawler',speed=1.,hp=500,max_hp=500,
                           hit_at=-10,attacks_towers=True,attack_range=1.8,attack_damage=8,attack_interval=2.)]
    return world,tower


def test_tower_destruction_stops_firing_retains_contribution_and_leaves_occupied_rubble():
    from app.services import cooperative_engine as engine
    world,tower=attacker_world();tower['hp']=8;tower['ready_at']=0
    engine.advance(world,.1)
    assert tower['hp']==0 and 'destroyed_at' in tower and tower['damage']==73
    assert not world['projectiles'] and world['towers']==[tower]
    assert not engine.buildable(world,tower['x'],tower['y'])
    enemy=world['enemies'][0];distance=enemy['distance']
    engine.advance(world,.2)
    assert enemy['distance']>distance and not enemy.get('attacking_tower')


def test_monster_attack_cooldown_does_not_depend_on_tick_rate_or_movement_speed():
    from app.services import cooperative_engine as engine
    world,tower=attacker_world()
    engine.set_enemy_speed(world,300)
    engine.advance(world,.1)
    assert tower['hp']==142 and world['enemies'][0]['blocked']
    engine.advance(world,1.)
    assert tower['hp']==142
    engine.advance(world,1.1)
    assert tower['hp']==134 and tower['damage']==73
    assert [engine.prepare_tower(world,{'level':level})['hp'] for level in (1,2,3)]==[150,250,350]
