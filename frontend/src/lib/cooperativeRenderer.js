// Draw server snapshots; prediction is limited to the next 350 ms of movement.
const light = { map:'#a2a7b0', deep:'#818994', mark:'#727b89', road:'#b58e78', edge:'#d4ac8e', roadMark:'#886c62',
  grid:'#354559', ink:'#263547', metal:'#4a5b70', stone:'#e0e7ed', side:'#91a0af', shadow:'#756f72',
  glow:'#44d7e3', pulse:'#087f99', plasma:'#8672bb', dome:'#8fc4d4', shell:'#666170', shellSide:'#3f3c4c', core:'#ffbd65', enemy:'#d07b49', name:'#263547', nameInk:'#f0f7ff' }
const dark = { map:'#353c49', deep:'#252c38', mark:'#566172', road:'#826555', edge:'#ac8a6b', roadMark:'#574b48',
  grid:'#bfcbda', ink:'#dce6f2', metal:'#475b75', stone:'#b7c7d6', side:'#687b91', shadow:'#1e2530',
  glow:'#a2f3f6', pulse:'#80e9ef', plasma:'#d0b9fa', dome:'#467c9e', shell:'#a49aa9', shellSide:'#655b70', core:'#ffd184', enemy:'#edac73', name:'#172433', nameInk:'#edf6ff' }
export const towerStats = (type, level, world) => {
  const b = { rapid:[12,2.4,2.35], sniper:[48,.7,4.4], artillery:[34,.9,2.9] }[type] || [12,2.4,2.35]
  const frozen = world?.tower_types?.[type]
  return { damage:Math.round((frozen?.damage ?? b[0])*(1+(level-1)*.7)), speed:frozen?.speed ?? b[1], range:(frozen?.range ?? b[2])+(level-1)*.28 }
}
export const coversRoad = (world, type, level, x, y) => world.paths.some(path => path.some(([px,py]) => Math.hypot(px-x,py-y) <= towerStats(type,level,world).range))
export function columnName(index) {let name='';for(let n=index+1;n>0;n=Math.floor((n-1)/26))name=String.fromCharCode(65+(n-1)%26)+name;return name}
export function isBuildable(world, x, y) {
  return Number.isInteger(x) && Number.isInteger(y) && x>=0 && y>=0 && x<world.cols && y<world.rows &&
    !world.base_cells.some(p=>p[0]===x&&p[1]===y) && !world.paths.some(path=>path.some(p=>p[0]===x&&p[1]===y)) &&
    !world.towers.some(t=>t.x===x&&t.y===y)
}
export function createCooperativeRenderer(canvas) {
  const ctx=canvas.getContext('2d'), ground=document.createElement('canvas'), gc=ground.getContext('2d')
  let geometry={width:0}, cacheKey='', palette=light
  const idleAngles=new Map()
  let lastAmbientTime=null
  const point=(x,y)=>[geometry.left+(x+.5)*geometry.cell,geometry.top+(y+.5)*geometry.cell]
  const ellipse=(c,x,y,rx,ry,fill)=>{c.beginPath();c.ellipse(x,y,Math.max(0,rx),Math.max(0,ry),0,0,Math.PI*2);c.fillStyle=fill;c.fill()}
  const rect=(c,x,y,w,h,r,fill)=>{c.beginPath();c.roundRect(x,y,w,h,r);c.fillStyle=fill;c.fill()}
  const poly=(c,points,fill)=>{c.beginPath();points.forEach((p,i)=>i?c.lineTo(...p):c.moveTo(...p));c.closePath();c.fillStyle=fill;c.fill()}
  const random=(x,y)=>{const a=Math.sin(x*12.98+y*78.23)*43758.54;return a-Math.floor(a)}
  function resize(width, world) {
    width=Math.max(220,width)
    const left=width<430?17:24,top=30,cell=(width-left-11)/world.cols,height=top+cell*world.rows+16,dpr=Math.min(devicePixelRatio||1,2)
    if(canvas.width!==Math.round(width*dpr)||canvas.height!==Math.round(height*dpr)) {
      canvas.width=Math.round(width*dpr);canvas.height=Math.round(height*dpr);canvas.style.height=height+'px';cacheKey=''
    }
    geometry={left,top,cell,width,height,dpr};ctx.setTransform(dpr,0,0,dpr,0,0)
    return geometry
  }
  function paintGround(world, theme) {
    const {width,height,cell:c,left,top,dpr}=geometry,key=JSON.stringify([width,theme,world.paths])
    if(cacheKey===key)return
    cacheKey=key;ground.width=canvas.width;ground.height=canvas.height;gc.setTransform(dpr,0,0,dpr,0,0)
    gc.fillStyle=palette.map;gc.fillRect(0,0,width,height)
    for(let y=0;y<world.rows;y++)for(let x=0;x<world.cols;x++){
      const px=left+x*c,py=top+y*c
      gc.globalAlpha=random(x,y)*.16;gc.fillStyle=palette.deep;gc.fillRect(px,py,c,c);gc.globalAlpha=1
      if(random(x+9,y)>.72){gc.strokeStyle=palette.mark;gc.lineWidth=1;gc.beginPath();gc.moveTo(px+c*.1,py+c*.6);gc.lineTo(px+c*.4,py+c*.5);gc.lineTo(px+c*.6,py+c*.8);gc.stroke()}
    }
    for(const path of world.paths)for(const [x,y] of path){
      const px=left+x*c,py=top+y*c;gc.fillStyle=palette.road;gc.fillRect(px,py,c+.5,c+.5)
      gc.strokeStyle=palette.roadMark;gc.globalAlpha=.5;gc.beginPath();gc.moveTo(px+c*.16,py+c*.5);gc.lineTo(px+c*.45,py+c*.6);gc.stroke();gc.globalAlpha=1
    }
    gc.globalAlpha=.2;gc.fillStyle=palette.metal;world.base_cells.forEach(([x,y])=>gc.fillRect(left+x*c,top+y*c,c,c));gc.globalAlpha=1
    gc.strokeStyle=palette.grid;gc.lineWidth=.6;gc.globalAlpha=.23;gc.beginPath()
    for(let x=0;x<=world.cols;x++){gc.moveTo(left+x*c,top);gc.lineTo(left+x*c,top+world.rows*c)}
    for(let y=0;y<=world.rows;y++){gc.moveTo(left,top+y*c);gc.lineTo(left+world.cols*c,top+y*c)}
    gc.stroke();gc.globalAlpha=1
    gc.textAlign='center';gc.textBaseline='middle';gc.font='400 11px system-ui';gc.fillStyle=palette.ink
    for(let x=0;x<world.cols;x+=width<430?3:1)gc.fillText(columnName(x),left+(x+.5)*c,top+world.rows*c+9)
    for(let y=0;y<world.rows;y+=width<430?2:1)gc.fillText(y+1,left*.42,top+(y+.5)*c)
    world.paths.forEach((path,i)=>{const p=point(...path[0]);ellipse(gc,...p,Math.max(6,c*.29),Math.max(6,c*.29),palette.metal);gc.fillStyle=palette.stone;gc.fillText(i+1,...p)})
  }
  function drawEnemy(enemy, time, world, offset, effects) {
    const path=world.paths[enemy.lane],d=Math.min(path.length-1.00001,enemy.distance+(enemy.blocked?0:enemy.speed*offset)),i=Math.floor(d),f=d-i
    const x=path[i][0]+(path[i+1][0]-path[i][0])*f,y=path[i][1]+(path[i+1][1]-path[i][1])*f,p=point(x,y)
    const heavy=enemy.kind==='heavy',runner=enemy.kind==='runner',s=geometry.cell/30*(heavy?1.2:runner?.82:.88)
    ctx.save();ctx.translate(...p);ctx.scale(s,s);ellipse(ctx,0,5,heavy?14:12,5,palette.roadMark);ctx.save();ctx.rotate(enemy.attacking_tower?enemy.angle:Math.atan2(path[i+1][1]-path[i][1],path[i+1][0]-path[i][0]))
    ctx.strokeStyle=palette.shellSide;ctx.lineWidth=heavy?3:2;ctx.lineCap='round'
    for(const side of [-1,1])for(let n=0;n<(runner?2:3);n++){
      const lx=-6+n*(runner?11:6),reach=runner?12:heavy?14:10,stride=effects?Math.sin(d*11+n*2.2+side)*2:0
      ctx.beginPath();ctx.moveTo(lx,side*3);ctx.lineTo(lx-3+stride,side*reach*.7);ctx.lineTo(lx+3+stride,side*reach);ctx.stroke()
    }
    if(runner){poly(ctx,[[-14,0],[-5,-6],[5,-5],[13,0],[5,5],[-5,6]],palette.shellSide);poly(ctx,[[-12,-1],[-4,-7],[6,-4],[9,0],[-3,2]],palette.shell);rect(ctx,-3,-1,12,2,1,palette.core)}
    else if(heavy){poly(ctx,[[-13,-5],[-7,-11],[5,-11],[13,-4],[13,5],[5,10],[-8,10],[-14,4]],palette.shellSide);poly(ctx,[[-12,-5],[-7,-11],[0,-9],[-2,1],[-10,4]],palette.shell);poly(ctx,[[1,-10],[8,-8],[14,-3],[10,3],[2,1]],palette.shell);ctx.strokeStyle=palette.core;ctx.lineWidth=2;ctx.beginPath();ctx.moveTo(0,-8);ctx.lineTo(-1,1);ctx.lineTo(8,4);ctx.stroke()}
    else{poly(ctx,[[-10,-4],[-4,-9],[5,-8],[11,-1],[7,7],[-5,8],[-11,3]],palette.shellSide);poly(ctx,[[-10,-4],[-4,-9],[5,-8],[9,-2],[0,2],[-9,1]],palette.shell);ellipse(ctx,4,-1,4,3,palette.core)}
    if(enemy.attacks_towers){rect(ctx,3,-4,12,8,2,palette.shellSide);rect(ctx,10,-2,7,4,1,palette.enemy)}
    if(effects&&time-enemy.hit_at<.1){ctx.globalAlpha=.35;ellipse(ctx,0,0,8,5,palette.core);ctx.globalAlpha=1}
    ctx.restore();rect(ctx,-7,-19,14,2,1,palette.roadMark);rect(ctx,-7,-19,14*Math.max(0,enemy.hp/enemy.max_hp),2,1,palette.enemy);ctx.restore()
  }
  function drawTower(t,time,ghost,meId,effects){
    const armor=t.level>=3?{metal:'#a67a35',stone:'#f0cd84',side:'#795a2f',glow:'#ffe2a2'}:t.level===2?{metal:'#306d7a',stone:'#8bd7dd',side:'#4b8794',glow:'#a2f3f6'}:palette
    const p=point(t.x,t.y),s=geometry.cell/30,recoil=effects?Math.max(0,1-(time-(t.fired_at??-10))/.14)*2:0
    ctx.save();ctx.translate(...p);ctx.scale(s,s);if(ghost)ctx.globalAlpha=.72
    if(t.hp<=0){
      ellipse(ctx,0,6,13,5,palette.deep)
      for(const [x,y] of [[-8,1],[-1,-3],[6,3]])poly(ctx,[[x-4,y],[x,y-4],[x+5,y],[x+2,y+4]],palette.metal)
      rect(ctx,-3,-9,5,11,1,palette.side)
      ctx.restore();return
    }
    ellipse(ctx,1,8,13,5,palette.shadow)
    if(t.owner_id===meId){ctx.strokeStyle=palette.pulse;ctx.lineWidth=1.5;ctx.beginPath();ctx.ellipse(0,6,13,7,0,0,Math.PI*2);ctx.stroke()}
    poly(ctx,[[-12,-2],[-7,-7],[7,-7],[12,-2],[12,5],[7,9],[-7,9],[-12,5]],armor.metal)
    poly(ctx,[[-10,-3],[-6,-7],[6,-7],[10,-3],[7,2],[-7,2]],armor.stone)
    ctx.fillStyle=armor.glow;ctx.fillRect(-10,3,3,2);ctx.fillRect(7,3,3,2)
    if(t.type==='rapid'){
      rect(ctx,-5,-15,10,13,2,armor.side);ctx.save();ctx.translate(0,-16);ctx.rotate(t.angle??-.35);ctx.translate(-recoil,0)
      rect(ctx,-8,-6,16,12,3,armor.metal);rect(ctx,-7,-5,9,7,2,armor.stone);ctx.strokeStyle=armor.metal;ctx.lineWidth=4
      ctx.beginPath();ctx.moveTo(3,-3);ctx.lineTo(16,-3);ctx.moveTo(3,3);ctx.lineTo(16,3);ctx.stroke();ctx.fillStyle=armor.glow;ctx.fillRect(15,-5,3,3);ctx.fillRect(15,2,3,3);ctx.restore()
    }else if(t.type==='sniper'){
      rect(ctx,-4,-22,8,20,2,armor.side);ellipse(ctx,0,-22,8,4,armor.metal);ctx.save();ctx.translate(0,-22);ctx.rotate(t.angle??-.35);ctx.translate(-recoil,0)
      rect(ctx,-8,-4,14,8,2,armor.stone);ctx.fillStyle=armor.metal;ctx.fillRect(4,-5,18,3);ctx.fillRect(4,2,18,3);ctx.fillStyle=armor.glow;ctx.fillRect(4,-1,18,2);rect(ctx,20,-5,3,10,1,armor.side);ctx.restore()
    }else{
      rect(ctx,-9,-12,18,10,3,armor.side);ctx.save();ctx.translate(0,recoil);ctx.rotate((t.angle??-.35)+Math.PI/2);rect(ctx,-7,-24,14,19,4,armor.metal);ellipse(ctx,0,-23,8,5,armor.stone);ellipse(ctx,0,-24,5,3,palette.plasma);ellipse(ctx,0,-24,2,1.5,armor.glow);ctx.restore()
    }
    ctx.fillStyle=armor.glow;for(let i=0;i<t.level;i++)ctx.fillRect(-5+i*4,8,2.6,2.6)
    if(t.hp<t.max_hp){rect(ctx,-12,-32,24,3,1,palette.deep);rect(ctx,-12,-32,24*Math.max(0,t.hp/t.max_hp),3,1,t.hp/t.max_hp<.3?palette.enemy:palette.pulse)}
    ctx.restore()
  }
  function drawBase(world,ambientTime,effects){
    const p=point(...world.base),s=geometry.cell/30;ctx.save();ctx.translate(...p);ctx.scale(s,s)
    ellipse(ctx,0,13,25,10,palette.deep);ellipse(ctx,0,7,23,11,palette.metal);ellipse(ctx,0,3,23,10,palette.stone)
    ctx.fillStyle=palette.dome;ctx.beginPath();ctx.ellipse(0,-1,21,27,0,Math.PI,Math.PI*2);ctx.lineTo(21,3);ctx.ellipse(0,3,21,8,0,0,Math.PI);ctx.fill()
    rect(ctx,-7,-13,14,16,2,palette.metal);ctx.strokeStyle=palette.glow;ctx.lineWidth=1
    for(const width of [21,10]){ctx.beginPath();ctx.ellipse(0,-1,width,27,0,Math.PI,Math.PI*2);ctx.stroke()}
    ellipse(ctx,0,3,22,8,palette.side);ellipse(ctx,0,1,21,6,palette.metal);rect(ctx,-5,0,10,10,2,palette.stone);rect(ctx,-3,3,6,7,1,palette.pulse)
    ctx.globalAlpha=effects?.55+.45*(.5+.5*Math.sin(ambientTime*2)):1
    rect(ctx,-3,-20,6,22,2,palette.glow);rect(ctx,-15,2,4,3,1,palette.glow);rect(ctx,11,2,4,3,1,palette.glow)
    ctx.globalAlpha=1
    ctx.restore();rect(ctx,p[0]-30,p[1]+geometry.cell*.9-9,60,18,4,palette.name);ctx.font='500 11px system-ui';ctx.textAlign='center';ctx.textBaseline='middle';ctx.fillStyle=palette.nameInk;ctx.fillText('Колония',p[0],p[1]+geometry.cell*.9)
  }
  function drawBarrier(barrier,world){
    const path=world.paths[barrier.lane],cell=path[barrier.distance]
    if(!cell)return
    const p=point(...cell),s=geometry.cell/30
    const before=path[Math.max(0,barrier.distance-1)],after=path[Math.min(path.length-1,barrier.distance+1)]
    ctx.save();ctx.translate(...p);ctx.scale(s,s)
    if(barrier.hp<=0){
      ctx.globalAlpha=.5
      for(const [x,y] of [[-8,1],[-1,-3],[6,3]])poly(ctx,[[x-3,y],[x,y-3],[x+4,y],[x+2,y+3]],palette.metal)
      ctx.restore();return
    }
    ctx.rotate(Math.atan2(after[1]-before[1],after[0]-before[0])+Math.PI/2)
    ellipse(ctx,0,3,14,6,palette.shadow)
    poly(ctx,[[-13,-3],[-10,-8],[10,-8],[13,-3],[13,5],[-13,5]],palette.metal)
    rect(ctx,-11,-6,22,6,1,palette.stone)
    for(let x=-8;x<=8;x+=8){rect(ctx,x-1,-6,2,12,0,palette.side);rect(ctx,x-2,-4,4,2,0,palette.glow)}
    ctx.restore()
    const width=Math.max(22,geometry.cell*.85),y=p[1]-geometry.cell*.58
    rect(ctx,p[0]-width/2,y,width,5,2,palette.deep)
    rect(ctx,p[0]-width/2,y,width*Math.max(0,barrier.hp/barrier.max_hp),5,2,barrier.hp/barrier.max_hp<.3?palette.enemy:palette.pulse)
  }
  function drawEffects(world,time){
    for(const shot of world.projectiles){
      let x=shot.x,y=shot.y,lift=0
      if(shot.kind==='plasma'){const t=Math.min(1,(time-shot.at)/shot.duration);x=shot.from_x+(shot.to_x-shot.from_x)*t;y=shot.from_y+(shot.to_y-shot.from_y)*t;lift=Math.sin(t*Math.PI)*geometry.cell*1.35}
      const p=point(x,y);ellipse(ctx,p[0],p[1]-lift,geometry.cell*(shot.kind==='plasma'?.13:.065),geometry.cell*(shot.kind==='plasma'?.13:.065),shot.kind==='plasma'?palette.plasma:palette.glow)
    }
    for(const e of world.effects){
      const life=e.kind==='beam'?.3:e.kind==='pulse'?.28:.55,age=time-e.at;if(age<0||age>life)continue
      const t=age/life,p=point(e.x,e.y),c=geometry.cell;ctx.save();ctx.globalAlpha=1-t
      if(e.kind==='beam'||e.kind==='pulse'||e.kind==='enemy-shot'){
        const from=point(e.from_x,e.from_y),head=e.kind==='beam'?1:Math.min(1,t*1.6),tail=e.kind==='beam'?0:Math.max(0,head-.22);ctx.lineCap='round';ctx.strokeStyle=e.kind==='enemy-shot'?palette.enemy:palette.pulse;ctx.lineWidth=e.kind==='beam'?Math.max(2,c*.1):2;ctx.beginPath();ctx.moveTo(from[0]+(p[0]-from[0])*tail,from[1]+(p[1]-from[1])*tail);ctx.lineTo(from[0]+(p[0]-from[0])*head,from[1]+(p[1]-from[1])*head);ctx.stroke();ctx.strokeStyle=e.kind==='enemy-shot'?palette.core:palette.glow;ctx.lineWidth=1;ctx.stroke()
      }else if(e.kind==='blast'||e.kind==='base'){
        const r=c*(e.kind==='base'?1:.82)*(.15+t*.85);ctx.globalAlpha=(1-t)*.18;ellipse(ctx,...p,r,r,palette.plasma);ctx.globalAlpha=1-t;ctx.strokeStyle=palette.plasma;ctx.lineWidth=2;ctx.beginPath();ctx.arc(...p,r,0,Math.PI*2);ctx.stroke()
      }else{
        ctx.fillStyle=e.kind==='shatter'?palette.core:palette.glow
        for(let i=0;i<6;i++){const a=i*Math.PI/3,d=c*(.05+t*.45);ctx.fillRect(p[0]+Math.cos(a)*d-1,p[1]+Math.sin(a)*d-1,2.5,2.5)}
      }ctx.restore()
    }
  }
  function names(towers,players,meId,world){
    const base=point(...world.base),placed=[{x:base[0]-30,y:base[1]+geometry.cell*.9-9,w:60,h:18}]
    ctx.save();ctx.font='500 11px system-ui';ctx.textAlign='center';ctx.textBaseline='middle'
    for(const tower of [...towers].sort((a,b)=>a.y-b.y||a.x-b.x)){
      const p=point(tower.x,tower.y),name=(players.find(p=>p.user_id===tower.owner_id)?.name||'Участник')+(tower.owner_id===meId?' · вы':''),w=ctx.measureText(name).width+12,h=17
      let x=Math.max(5,Math.min(geometry.width-w-5,p[0]-w/2)),y=Math.max(2,p[1]-geometry.cell*(tower.type==='sniper'?1.12:.96)-h),best=null,cost=Infinity
      for(let row=0;row<=Math.ceil(y/20);row++)for(let col=-2;col<=2;col++){
        const nx=Math.max(5,Math.min(geometry.width-w-5,x+col*(w+5))),ny=Math.max(2,y-row*20),c=Math.abs(nx-x)+Math.abs(ny-y)*1.15
        if(c<cost&&!placed.some(b=>nx<b.x+b.w+3&&nx+w>b.x-3&&ny<b.y+b.h+2&&ny+h>b.y-2)){cost=c;best={x:nx,y:ny}}
      }
      if(best){x=best.x;y=best.y}placed.push({x,y,w,h});rect(ctx,x,y,w,h,4,palette.name);ctx.fillStyle=palette.nameInk;ctx.fillText(name,x+w/2,y+h/2)
    }ctx.restore()
  }
  function draw(world,{theme='light',players=[],meId,ghost,selected,offset=0,ambientTime=0,paused=false,effects=true}={}){
    if(!world||!geometry.width)return
    palette=theme==='dark'?dark:light;paintGround(world,theme);ctx.globalAlpha=1;ctx.drawImage(ground,0,0,geometry.width,geometry.height)
    const c=geometry.cell,time=world.time+offset,preview=ghost||world.towers.find(t=>t.id===selected&&!(t.hp<=0))
    const ambientDelta=lastAmbientTime===null?0:Math.min(.1,Math.max(0,ambientTime-lastAmbientTime))
    lastAmbientTime=ambientTime
    const lanes=world.phase==='wave'?world.wave_lanes:world.next_wave_lanes
    if(lanes?.length && lanes.length<3 && !['won','lost','stopped'].includes(world.phase)){
      ctx.save();ctx.strokeStyle=palette.pulse;ctx.lineWidth=2
      for(const lane of lanes){const p=point(...world.paths[lane][0]);ctx.beginPath();ctx.arc(...p,Math.max(9,c*.44),0,Math.PI*2);ctx.stroke()}
      ctx.restore()
    }
    if(preview){const p=point(preview.x,preview.y),r=towerStats(preview.type,preview.level,world).range*c;ctx.save();ctx.fillStyle=palette.pulse;ctx.globalAlpha=.13;ctx.beginPath();ctx.arc(...p,r,0,Math.PI*2);ctx.fill();ctx.globalAlpha=.9;ctx.strokeStyle=palette.pulse;ctx.lineWidth=1.3;ctx.stroke();ctx.restore()}
    for(const barrier of world.barriers||[])drawBarrier(barrier,world)
    world.enemies.forEach(e=>drawEnemy(e,time,world,offset,effects))
    for(const tower of world.towers){
      const radius=towerStats(tower.type,tower.level,world).range
      const active=!paused&&world.phase==='wave'&&world.enemies.some(e=>e.hp>0&&Math.hypot(e.x-tower.x,e.y-tower.y)<=radius)
      const angle=effects&&!active?(idleAngles.get(tower.id)??tower.angle??-.35)+ambientDelta*.35:tower.angle
      idleAngles.set(tower.id,angle)
      drawTower({...tower,angle},time,false,meId,effects)
    }
    drawBase(world,ambientTime,effects)
    if(ghost)drawTower(ghost,time,true,meId,effects)
    if(effects)drawEffects(world,time)
    names(ghost?[...world.towers,ghost]:world.towers,players,meId,world)
  }
  return {resize,draw,point,cellAt:(x,y)=>[Math.floor((x-geometry.left)/geometry.cell),Math.floor((y-geometry.top)/geometry.cell)]}
}
