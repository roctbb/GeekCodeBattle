from copy import deepcopy
from datetime import datetime, timedelta, timezone
from uuid import UUID, uuid4

from test_cooperative import setup_game, accept, build_cell


def new_package(teacher, count=1):
    row={'title':'Новая задача','statement_md':'Solve next','difficulty':'medium','check_type':'tests',
         'languages':['python'],'starter_code':{'python':'# TODO next\n'},
         'config':{'tests':[{'input':'1','expected':'2'},{'input':'PRIVATE_NEXT','expected':'PRIVATE_ANSWER','hidden':True}]}}
    response=teacher.post('/api/v1/task-packages/import',json={'name':'Следующий этап','tasks':[{**row,'title':f'Новая {i}'} for i in range(count)]})
    assert response.status_code==201,response.json
    return response.json['package']['id'],response.json['created_ids']


def test_append_package_is_atomic_preserves_snapshots_and_grants_new_tasks_to_all_members(app):
    from app.extensions import db
    from app.models import Match,MatchParticipant,Task,TaskPackageTask
    teacher,bid,old_tasks,students=setup_game(app)
    route=f'/api/v1/battles/{bid}/cooperative'
    accept(app,students[0][0],bid,old_tasks[0])
    before=students[0][0].get(route).json
    x,y=build_cell(before['world'])
    assert students[0][0].post(route+'/towers',json={'reward_id':before['reward']['id'],'type':'rapid','x':x,'y':y}).status_code==200
    pid,tasks=new_package(teacher)
    assert students[0][0].post(route+'/extend',json={'seconds':300,'package_id':pid}).status_code==403
    assert teacher.post(route+'/extend',json={'seconds':300,'package_id':pid}).status_code==409
    teacher.post(f'/api/v1/battles/{bid}/stop')
    before=teacher.get(route).json
    with app.app_context():
        matches=Match.query.filter_by(room_id=UUID(before['room_id'])).all()
        original={m.id:deepcopy(m.task_snapshot) for m in matches}
        db.session.get(Task,UUID(old_tasks[0])).title='Позднее редактирование'
        db.session.add(TaskPackageTask(package_id=UUID(pid),task_id=UUID(old_tasks[0])))
        db.session.commit()
    result=teacher.post(route+'/extend',json={'seconds':300,'package_id':pid})
    assert result.status_code==200,result.json
    state=result.json
    assert state['added_tasks']==1 and state['status']=='stopped'
    assert state['world']['duration']==before['world']['duration']+300
    for field in ('paths','base_cells','towers','barriers','time'):
        assert state['world'][field]==before['world'][field]
    assert len(state['tasks'])==4 and 'PRIVATE_NEXT' not in str(state)
    added=next(t for t in state['tasks'] if t['id']==tasks[0])
    assert added['starter_code']=={'python':'# TODO next\n'}
    with app.app_context():
        for mid,snapshot in original.items():assert db.session.get(Match,mid).task_snapshot==snapshot
        match=Match.query.filter_by(room_id=UUID(before['room_id']),task_id=UUID(tasks[0])).one()
        assert {str(p.student_id) for p in MatchParticipant.query.filter_by(match_id=match.id)}=={p['id'] for _,p in students}
    duplicate=teacher.post(route+'/extend',json={'seconds':300,'package_id':pid})
    assert duplicate.status_code==409
    unchanged=teacher.get(route).json
    assert len(unchanged['tasks'])==4 and unchanged['world']['duration']==state['world']['duration']
    teacher.post(f'/api/v1/battles/{bid}/start')
    accept(app,students[0][0],bid,tasks[0])
    assert students[0][0].get(route).json['reward']['level']==2


def test_invalid_package_preserves_a_winning_tick_and_valid_package_reopens_paused(app):
    from app.extensions import db
    from app.models import Battle,CooperativeGame,Match
    teacher,bid,_,_=setup_game(app)
    pid,tasks=new_package(teacher)
    route=f'/api/v1/battles/{bid}/cooperative'
    with app.app_context():
        game=db.session.get(CooperativeGame,UUID(bid))
        game.world={**game.world,'phase':'intermission','time':299.,'started_at':0.,'ends_at':300.,'wave':3,'next_wave_at':320.}
        game.last_tick_at=datetime.now(timezone.utc)-timedelta(seconds=2)
        db.session.commit()
    missing=teacher.post(route+'/extend',json={'seconds':300,'package_id':str(uuid4())})
    assert missing.status_code==404
    with app.app_context():
        assert db.session.get(Battle,UUID(bid)).status=='finished'
        assert db.session.get(CooperativeGame,UUID(bid)).world['phase']=='won'
    result=teacher.post(route+'/extend',json={'seconds':300,'package_id':pid})
    assert result.status_code==200 and result.json['status']=='stopped'
    assert len(result.json['tasks'])==4 and result.json['added_tasks']==1
    with app.app_context():
        assert Match.query.filter_by(room_id=UUID(result.json['room_id']),task_id=UUID(tasks[0]),finished_at=None).count()==1


def test_package_that_would_overfill_fixed_map_does_not_change_the_battle(app):
    teacher,bid,_,_=setup_game(app)
    route=f'/api/v1/battles/{bid}/cooperative'
    pid,_=new_package(teacher,120)
    teacher.post(f'/api/v1/battles/{bid}/stop')
    before=teacher.get(route).json
    response=teacher.post(route+'/extend',json={'seconds':300,'package_id':pid})
    assert response.status_code==409 and 'недостаточно мест' in response.json['error']['message']
    after=teacher.get(route).json
    assert len(after['tasks'])==len(before['tasks']) and after['world']==before['world']
    assert teacher.get(f'/api/v1/battles/{bid}/task-packages').json==[]


def test_solution_notifications_use_unique_rewards_and_never_announce_practice_or_duplicates(app,monkeypatch):
    from app.extensions import db,socketio
    from app.models import Battle,CooperativeGame
    from app.services import cooperative_service
    teacher,bid,tasks,students=setup_game(app)
    events=[]
    monkeypatch.setattr(socketio,'emit',lambda event,data=None,*args,**kw:events.append((data,kw)) if event=='cooperative_updated' else None)
    teacher.patch('/api/v1/tasks/'+tasks[0],json={'title':'Позднее название'})
    callback=accept(app,students[0][0],bid,tasks[0])
    app.test_client().post('/api/v1/integrations/geekpaste/callback',json=callback)
    notices=[(e,kw) for e,kw in events if 'solution' in e]
    assert len(notices)==1
    event,delivery=notices[0]
    assert event['battle_id']==bid and delivery['room']=='battle:'+bid
    assert event['solution']['title']=='easy' and event['solution']['name']=='Player 0'
    assert set(event['solution'])=={'id','task_id','title','name','user_id','level'}
    assert 'SECRET' not in str(event) and 'source_code' not in str(event)
    with app.app_context():
        game=db.session.get(CooperativeGame,UUID(bid));game.world={**game.world,'phase':'lost','base_hp':0}
        cooperative_service.finish_if_needed(db.session.get(Battle,UUID(bid)),game);db.session.commit()
    accept(app,students[0][0],bid,tasks[1])
    assert len([e for e,_ in events if 'solution' in e])==1
