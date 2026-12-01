<template>
  <div ref="host" class="cooperative-field" :style="{ minHeight: `${minimumHeight}px` }">
    <button ref="board" type="button" class="cooperative-board" aria-label="Общее поле: стрелки выбирают клетку, Enter открывает установку" @keydown="onKey" @click="onClick">
      <canvas ref="canvas" :aria-label="world?.barriers?.length?'Три дороги к колонии, на каждой два заслона с полосками здоровья. Имена владельцев подписаны над башнями.':'Три дороги к колонии. Имена владельцев подписаны над башнями.'"></canvas>
    </button>
    <slot :point="selectedPoint" :width="geometry.width || 300" />
  </div>
</template>
<script setup>
import { inject, onMounted, onUnmounted, reactive, ref, watch } from 'vue'
import { THEME_CONTEXT } from '../../composables/useTheme'
import { createCooperativeRenderer } from '../../lib/cooperativeRenderer'
const props=defineProps({world:Object,players:Array,meId:String,ghost:Object,selected:String,paused:Boolean,minimumHeight:{type:Number,default:0},effects:{type:Boolean,default:true}})
const emit=defineEmits(['cell','geometry'])
const host=ref(),canvas=ref(),board=ref(),geometry=reactive({width:0}),selectedPoint=reactive({x:0,y:0}),theme=inject(THEME_CONTEXT,ref('light'))
let renderer,observer,frame=0,received=performance.now(),cursor=[0,0]
const motion=matchMedia('(prefers-reduced-motion: reduce)')
function render(){
  if(!renderer||!props.world)return
  const offset=props.paused||document.hidden||motion.matches||props.world.phase!=='wave'?0:Math.min(.35,Math.max(0,(performance.now()-received)/1000))
  renderer.draw(props.world,{theme:theme.value,players:props.players,meId:props.meId,ghost:props.ghost,selected:props.selected,offset,paused:props.paused,ambientTime:performance.now()/1000,effects:props.effects&&!motion.matches})
  const anchor=props.ghost||props.world.towers.find(t=>t.id===props.selected)
  if(anchor){const p=renderer.point(anchor.x,anchor.y);selectedPoint.x=p[0];selectedPoint.y=p[1]}
}
function loop(){frame=0;if(!document.hidden){render();if(!motion.matches&&props.world&&((!props.paused&&props.world.phase==='wave')||props.effects))frame=requestAnimationFrame(loop)}}
function start(){if(!frame&&!document.hidden)frame=requestAnimationFrame(loop)}
function resize(){if(!renderer||!props.world)return;Object.assign(geometry,renderer.resize(host.value.clientWidth,props.world));emit('geometry',{...geometry});render()}
function onClick(event){if(!renderer)return;const rect=canvas.value.getBoundingClientRect();const cell=event.detail===0?cursor:renderer.cellAt((event.clientX-rect.left)*geometry.width/rect.width,(event.clientY-rect.top)*geometry.height/rect.height);cursor=cell;emit('cell',{x:cell[0],y:cell[1]})}
function onKey(event){const delta={ArrowLeft:[-1,0],ArrowRight:[1,0],ArrowUp:[0,-1],ArrowDown:[0,1]}[event.key];if(!delta||!props.world)return;event.preventDefault();cursor=[Math.max(0,Math.min(props.world.cols-1,cursor[0]+delta[0])),Math.max(0,Math.min(props.world.rows-1,cursor[1]+delta[1]))];emit('cell',{x:cursor[0],y:cursor[1]})}
watch(()=>props.world,()=>{received=performance.now();resize();start()})
watch(()=>[props.ghost,props.selected,theme.value,props.effects],render,{deep:true})
watch(()=>props.paused,()=>{cancelAnimationFrame(frame);frame=0;render();start()})
watch(()=>props.effects,()=>{cancelAnimationFrame(frame);frame=0;render();start()})
function visibility(){if(document.hidden){cancelAnimationFrame(frame);frame=0}else{received=performance.now();start()}}
onMounted(()=>{renderer=createCooperativeRenderer(canvas.value);observer=new ResizeObserver(resize);observer.observe(host.value);document.addEventListener('visibilitychange',visibility);motion.addEventListener('change',visibility);resize();start()})
onUnmounted(()=>{cancelAnimationFrame(frame);observer?.disconnect();document.removeEventListener('visibilitychange',visibility);motion.removeEventListener('change',visibility)})
</script>
<style scoped>
.cooperative-field{position:relative;min-width:0;background:light-dark(#a2a7b0,#353c49)}
.cooperative-board{display:block;width:100%;border:0;padding:0;background:transparent;line-height:0;text-align:left}
canvas{display:block;width:100%;touch-action:manipulation}
</style>
