import assert from 'node:assert/strict'
import {init} from './ready-plugin.js'
let time=0, next, posts=0, phase='ReadyCheck',gameMode='CLASSIC',response='None',online=true
Date.now=()=>time
globalThis.setTimeout=fn=>{next=fn}
globalThis.fetch=async (url,opts)=>{
 if(url.startsWith('http')&&!online)throw Error()
 if(opts.method==='POST') {assert.equal(url,'/lol-matchmaking/v1/ready-check/accept'); posts++}
 return {ok:true,json:async()=> url.startsWith('http')?{app:'TFTLab',delay:2,tftOnly:true}:url.endsWith('session')?{phase,gameData:{queue:{gameMode}}}:{state:'InProgress',playerResponse:response}}
}
init(); await new Promise(resolve=>setImmediate(resolve))
async function step(ms=600){time+=ms;await next()}
await step(3000);assert.equal(posts,0)
gameMode='TFT';await step();await step(1900);assert.equal(posts,0)
phase='Lobby';await step();phase='ReadyCheck';await step();online=false;await step(3000);assert.equal(posts,0)
online=true;await step();await step(2000);assert.equal(posts,1);await step(3000);assert.equal(posts,1)
phase='Lobby';await step();phase='ReadyCheck';response='Declined';await step();await step(5000);assert.equal(posts,1)
console.log('ready checks OK')
