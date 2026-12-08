import { GameLink } from '../../core/net.js';
import { BUTTONS, sampleAxes, stick, analogInputs, isRomHeader } from './logic.js';
const $ = id => document.getElementById(id);
let axes = null, neutral = null, last = -Infinity, lastButtons = -Infinity;
let buttons = {}, sent = new Map(), active = false, loading = false, romUrl;
const remote = new GameLink({
  onOrientation(s, slot) {
    if (slot !== 0) return;
    const next = sampleAxes(s);
    if (!next) return;
    if (performance.now() - last > 500) neutral = null;
    axes = next;
    if (!neutral) neutral = axes;
    last = performance.now();
    if (s.buttons) { buttons = s.buttons; lastButtons = last; }
  },
  onCommand(c, slot) {
    if (slot !== 0) return;
    if (c.type === 'home') { location.href = '/'; return; }
    if (c.type === 'calibrate' || c.type === 'recentre') recenter();
    if (c.type === 'buttons') { buttons = c.buttons || {}; lastButtons = performance.now(); }
    if (c.type === 'button' || c.type === 'button-up') {
      if (Object.prototype.hasOwnProperty.call(BUTTONS,c.button)) {
        buttons = {...buttons,[c.button]:c.type==='button' && c.pressed!==false};
        lastButtons = performance.now();
        if (active) send(BUTTONS[c.button],buttons[c.button]?1:0);
      }
    }
  },
  onPresence(p) { if (!p.controller) { last = lastButtons = -Infinity; neutral = null; } }
});
function recenter() { neutral = axes && performance.now()-last<500 ? axes : null; }
$('center').onclick = recenter;
$('grip').onchange = recenter;
$('change').onclick = () => location.reload();
function profile() { remote.feedback({type:'controller-profile',profile:'wheel'}); }
profile(); const lease = setInterval(profile, 1000);
function send(id, value) {
  const gm = window.EJS_emulator?.gameManager;
  if (!active || !gm || sent.get(id) === value) return;
  // Do not overwrite idle keyboard/touch input every frame.
  if (!sent.has(id) && !value) return;
  gm.simulateInput(0,id,value);
  sent.set(id,value);
}
function release() {
  for (const id of sent.keys()) send(id,0);
  sent.clear(); buttons={}; lastButtons=-Infinity; last=-Infinity; neutral=null;
}
function frame(now) {
  const live = now-last<500 && !document.hidden;
  const enabled = live && $('motion').checked && neutral;
  const pair = enabled ? stick(axes,neutral,$('grip').value==='landscape') : [0,0];
  for (const [id,v] of Object.entries(analogInputs(...pair))) send(Number(id),v);
  for (const [name,id] of Object.entries(BUTTONS)) send(id,live && now-lastButtons<650 && buttons[name]===true ? 1:0);
  $('status').textContent = live ? 'Phone connected' + ($('motion').checked?' · motion active':' · motion off') : 'No motion signal · touch or keyboard available';
  requestAnimationFrame(frame);
}
requestAnimationFrame(frame);
window.addEventListener('blur',release);
document.addEventListener('visibilitychange',()=>{if(document.hidden)release();});
window.addEventListener('pagehide',()=>{release();clearInterval(lease);remote.feedback({type:'controller-profile',profile:'default'});if(romUrl)URL.revokeObjectURL(romUrl);});
$('rom').addEventListener('change',async e=>{
  const file=e.target.files?.[0];
  if(!file || loading)return;
  $('error').textContent='';
  try {
    if(!/\.(z64|n64|v64)$/i.test(file.name) || file.size<4096 || file.size>64*1024*1024 ||
       !isRomHeader(new Uint8Array(await file.slice(0,4).arrayBuffer()))) throw Error('Select a valid .z64, .n64 or .v64 ROM (up to 64 MiB).');
    loading=true;
    romUrl=URL.createObjectURL(file);
    Object.assign(window,{
      EJS_player:'#game', EJS_core:'mupen64plus_next', EJS_gameUrl:romUrl,
      EJS_gameName:file.name, EJS_pathtodata:new URL('./data/',location.href).href,
      EJS_threads:false, EJS_startOnLoaded:true, EJS_disableAutoLang:false,
      EJS_onGameStart:()=>{active=true;sent.clear();recenter();}
    });
    const loader=document.createElement('script');
    loader.src=window.EJS_pathtodata+'loader.js';
    loader.onerror=()=>{$('game').hidden=true;$('setup').hidden=false;$('error').textContent='N64 runtime is missing. Rebuild the Android APK or run android/fetch-n64.sh games/n64/data.';loading=false;URL.revokeObjectURL(romUrl);};
    $('setup').hidden=true;$('game').hidden=false;
    document.head.appendChild(loader);
  } catch(err){$('error').textContent=err.message;}
});
