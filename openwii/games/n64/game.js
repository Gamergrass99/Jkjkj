import { GameLink } from '../../core/net.js';
import { WheelInput } from '../mario-kart/input.js';
import { BUTTONS, steeringInputs, isRomHeader } from './logic.js';
const $ = id => document.getElementById(id);
const players = Array.from({ length: 4 }, () => ({
  wheel: new WheelInput(), captureUntil: -Infinity, lastButtons: -Infinity,
  buttons: {}, sent: new Map(),
}));
let active = false, loading = false, romUrl;
const remote = new GameLink({
  onOrientation(sample, slot) {
    const player = Number.isInteger(slot) && players[slot];
    if (!player || document.hidden) return;
    const now = performance.now();
    if (!player.wheel.sample(sample, now, {
      canCapture: !active || !player.wheel.ref || now < player.captureUntil,
    })) return;
    if (sample.buttons) {
      player.buttons = sample.buttons;
      player.lastButtons = now;
    }
  },
  onCommand(command, slot) {
    const player = Number.isInteger(slot) && players[slot];
    if (!player) return;
    if (command.type === 'home' && slot === 0) location.href = '/';
    if (command.type === 'calibrate' || command.type === 'recentre') recenter(player);
    if (command.type === 'buttons') {
      player.buttons = command.buttons || {};
      player.lastButtons = performance.now();
    }
    if ((command.type === 'button' || command.type === 'button-up')
        && Object.hasOwn(BUTTONS, command.button)) {
      const pressed = command.type === 'button' && command.pressed !== false;
      player.buttons = { ...player.buttons, [command.button]: pressed };
      player.lastButtons = performance.now();
      if (!document.hidden) send(slot, BUTTONS[command.button], Number(pressed));
    }
  },
  onPresence({ slots }) {
    for (const { slot, occupied } of slots || []) {
      if (!occupied && players[slot]) release(slot);
    }
  },
});
remote.socket.on('disconnect', releaseAll);

function recenter(player) {
  player.wheel.reset();
  player.captureUntil = performance.now() + 10000;
}
function recenterAll() { players.forEach(recenter); }
$('center').onclick = recenterAll;
const sensitivity = $('sensitivity');
const sensitivityValue = $('sensitivity-value');
const sensitivityKey = 'openwii.n64.tiltSensitivity';
function renderSensitivity() {
  sensitivityValue.textContent = sensitivity.value + '%';
}
try {
  const saved = Number(localStorage.getItem(sensitivityKey));
  if (saved >= Number(sensitivity.min) && saved <= Number(sensitivity.max)) sensitivity.value = saved;
} catch { /* Storage may be disabled. */ }
renderSensitivity();
sensitivity.addEventListener('input', () => {
  renderSensitivity();
  try { localStorage.setItem(sensitivityKey, sensitivity.value); } catch { /* Optional preference. */ }
});

$('change').onclick = () => location.reload();
function profile() { remote.feedback({ type: 'controller-profile', profile: 'n64' }); }
profile();
const lease = setInterval(profile, 1000);

const panel = $('motion-panel');
const playerMeters = players.map((_, slot) => {
  const row = document.createElement('li');
  const name = 'Player ' + (slot + 1);
  const label = document.createElement('span');
  label.textContent = name + ' · Waiting';
  const meter = document.createElement('meter');
  meter.min = -100;
  meter.max = 100;
  meter.value = 0;
  meter.setAttribute('aria-label', name + ' steering, left to right');
  row.append(label, meter);
  $('motion-players').append(row);
  return { label, meter, name };
});

async function loadPairing() {
  const qr = $('motion-qr');
  const caption = $('motion-pairing');
  try {
    const response = await fetch('/api/pairing', { cache: 'no-store' });
    if (!response.ok) throw new Error('Pairing unavailable');
    const pairing = await response.json();
    if (pairing.lanReady === false) {
      qr.hidden = true;
      caption.textContent = 'Connect the host to Wi-Fi or a hotspot to pair phones.';
      return;
    }
    const link = document.createElement('a');
    link.id = 'motion-link';
    link.href = pairing.url;
    link.textContent = pairing.url;
    caption.replaceChildren('Scan to pair on the same Wi-Fi or hotspot. ', link);
    qr.src = pairing.qr;
    qr.hidden = false;
  } catch {
    qr.hidden = true;
    caption.textContent = 'Use the launcher QR to pair phones.';
  }
}
panel.addEventListener('toggle', () => {
  if (panel.open) loadPairing();
});

function send(slot, id, value) {
  const gm = window.EJS_emulator?.gameManager;
  const { sent } = players[slot];
  if (!active || !gm || (sent.get(id) || 0) === value) return;
  gm.simulateInput(slot, id, value);
  if (value) sent.set(id, value);
  else sent.delete(id);
}
function release(slot) {
  const player = players[slot];
  for (const id of player.sent.keys()) send(slot, id, 0);
  player.sent.clear();
  Object.assign(player, {
    wheel: new WheelInput(), captureUntil: -Infinity, buttons: {}, lastButtons: -Infinity,
  });
}
function releaseAll() { players.forEach((_, slot) => release(slot)); }
function frame(now) {
  const connected = [];
  const motion = $('motion').checked;
  players.forEach((player, slot) => {
    const { live, steer } = player.wheel.read(now);
    if (live) connected.push('P' + (slot + 1) + (player.wheel.armed ? ' ready' : ' level phone'));
    const inputs = steeringInputs(motion && !document.hidden ? steer : 0, sensitivity.valueAsNumber / 100);
    for (const [id, value] of Object.entries(inputs)) send(slot, Number(id), value);
    if (panel.open) {
      const { label, meter, name } = playerMeters[slot];
      const state = !live ? 'Waiting' : !motion ? 'Motion off' : player.wheel.armed ? 'Ready' : 'Level phone';
      const text = name + ' · ' + state;
      if (label.textContent !== text) label.textContent = text;
      const percent = Math.round((inputs[16] - inputs[17]) * 100 / 32767);
      if (meter.value !== percent) meter.value = percent;
    }
    const buttonsLive = !document.hidden && now - player.lastButtons < 650;
    for (const [name, id] of Object.entries(BUTTONS)) {
      send(slot, id, Number(buttonsLive && player.buttons[name] === true));
    }
  });
  const status = connected.length ? connected.join(', ') + ' connected' : 'Scan the launcher QR to pair phones';
  if ($('status').textContent !== status) $('status').textContent = status;
  requestAnimationFrame(frame);
}
requestAnimationFrame(frame);
window.addEventListener('blur', releaseAll);
document.addEventListener('visibilitychange', () => { if (document.hidden) releaseAll(); });
window.addEventListener('pagehide', () => {
  releaseAll();
  clearInterval(lease);
  remote.feedback({ type: 'controller-profile', profile: 'default' });
  if (romUrl) URL.revokeObjectURL(romUrl);
});
async function loadRom(file) {
  if (!file || loading) return;
  loading = true;
  $('error').textContent='';
  try {
    if(!/\.(z64|n64|v64)$/i.test(file.name) || file.size<4096 || file.size>64*1024*1024 ||
       !isRomHeader(new Uint8Array(await file.slice(0,4).arrayBuffer()))) throw Error('Select a valid .z64, .n64 or .v64 ROM (up to 64 MiB).');
    romUrl=URL.createObjectURL(file);
    Object.assign(window,{
      EJS_player:'#game', EJS_core:'mupen64plus_next', EJS_gameUrl:romUrl,
      EJS_gameName:file.name, EJS_pathtodata:new URL('./data/',location.href).href,
      EJS_threads:false, EJS_startOnLoaded:true, EJS_disableAutoLang:false,
      EJS_onGameStart:()=>{active=true;players.forEach(player => player.sent.clear());}
    });
    const loader=document.createElement('script');
    loader.src=window.EJS_pathtodata+'loader.js';
    loader.onerror=()=>{$('game').hidden=true;$('setup').hidden=false;$('error').textContent='N64 runtime is missing. Run android/fetch-n64.sh games/n64/data.';loading=false;URL.revokeObjectURL(romUrl);};
    $('setup').hidden=true;$('game').hidden=false;
    document.head.appendChild(loader);
  } catch (error) {
    loading = false;
    $('error').textContent = error.message;
  }
}

$('rom').addEventListener('change', event => loadRom(event.target.files?.[0]));
const savedRom = $('saved-rom');
const loadButton = $('load-rom');
savedRom.addEventListener('change', () => { loadButton.disabled = !savedRom.value; });

async function refreshRoms() {
  try {
    const response = await fetch('/api/n64-roms');
    if (response.status === 403) {
      $('rom-folder').hidden = true;
      return;
    }
    if (!response.ok) throw new Error('Could not read the ROM folder.');
    const names = await response.json();
    const selected = savedRom.value;
    savedRom.replaceChildren(new Option(names.length ? 'Choose a ROM' : 'ROM folder is empty', ''));
    for (const name of names) savedRom.add(new Option(name, name));
    savedRom.value = names.includes(selected) ? selected : '';
    loadButton.disabled = !savedRom.value;
    $('error').textContent = '';
  } catch (error) {
    $('error').textContent = error.message;
  }
}

$('refresh-roms').addEventListener('click', refreshRoms);
loadButton.addEventListener('click', async () => {
  const name = savedRom.value;
  if (!name || loading) return;
  loadButton.disabled = true;
  try {
    const response = await fetch('/api/n64-roms/file?name=' + encodeURIComponent(name));
    if (!response.ok) throw new Error('Could not open that ROM. Check it is still in the folder and under 64 MiB.');
    await loadRom(new File([await response.blob()], name));
  } catch (error) {
    $('error').textContent = error.message;
  } finally {
    loadButton.disabled = !savedRom.value;
  }
});
refreshRoms();
