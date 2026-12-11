import { GameLink } from '../../core/net.js';
import { WheelInput } from '../mario-kart/input.js';
import { RomMenuPointer } from './menu-pointer.js';
import { BUTTONS, XBOX_BUTTONS, XBOX_C_BUTTONS, steeringInputs, isRomHeader, romGraphicsOptions, performanceOptions } from './logic.js';
const $ = id => document.getElementById(id);
const androidHost = navigator.userAgent.includes(' OpenWiiAndroid');
if (androidHost) $('rom-folder-help').textContent = 'Imported ROMs appear here.';

const menuPointer = new RomMenuPointer($('n64-hand'), $('pointer-speed'), $('n64-debug'));
window.addEventListener('resize', () => menuPointer.resize());
const graphicsMode = $('graphics-mode');
const graphicsKey = 'openwii.n64.graphics';
try {
  if (localStorage.getItem(graphicsKey) === 'standard') graphicsMode.value = 'standard';
} catch { /* Storage may be disabled. */ }
graphicsMode.addEventListener('change', () => {
  try { localStorage.setItem(graphicsKey, graphicsMode.value); } catch { /* Optional preference. */ }
});

const buttonIds = [...new Set([...Object.values(BUTTONS), ...Object.values(XBOX_BUTTONS)])];
const wiiButtons = Object.entries(BUTTONS);
const xboxButtons = Object.entries(XBOX_BUTTONS);
const xboxCButtons = Object.entries(XBOX_C_BUTTONS);
const debugOutput = $('n64-debug');
const motionEnabled = $('motion');
const statusOutput = $('status');
let lastStatusAt = -Infinity;
const players = Array.from({ length: 4 }, () => ({
  wheel: new WheelInput(), captureUntil: -Infinity, lastButtons: -Infinity,
  buttons: {}, sent: new Map(), xbox: null,
}));
let active = false, loading = false, romUrl;
const remote = new GameLink({
  onOrientation(sample, slot) {
    const player = Number.isInteger(slot) && players[slot];
    if (!player || document.hidden) return;
    const now = performance.now();
    if (!loading && slot === 0) menuPointer.sample(sample, now);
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
    if (command.type === 'calibrate' || command.type === 'recentre') {
      recenter(player);
      if (slot === 0) menuPointer.center();
    }
    if (slot === 0) {
      if (command.type === 'speed') menuPointer.changeSpeed(command.factor, performance.now());
      if (command.type === 'debug') $('n64-debug').hidden = !$('n64-debug').hidden;
      const pressed = command.type === 'button' && command.pressed !== false;
      if (command.type === 'home' || (!loading && pressed && command.button === 'B')) {
        location.href = '/';
        return;
      }
      if (!loading && pressed && (command.button === 'A' || command.button === '2')) {
        menuPointer.select(performance.now());
        return;
      }
      if (!loading && command.type === 'menu-direction') menuPointer.move(command.direction);
    }
    if (active && command.type === 'xbox-stick') {
      const axis = value => Number.isFinite(value) ? Math.max(-1, Math.min(1, value)) : 0;
      player.xbox = command.enabled === true
        ? { x: axis(command.x), y: axis(command.y), rx: axis(command.rx), ry: axis(command.ry), at: performance.now() } : null;
    }
    if (command.type === 'buttons') {
      player.buttons = command.buttons || {};
      player.lastButtons = performance.now();
    }
    if (command.type === 'button' || command.type === 'button-up') {
      const button = command.button;
      const mapping = player.xbox ? XBOX_BUTTONS : BUTTONS;
      const analog = player.xbox && Object.hasOwn(XBOX_C_BUTTONS, button);
      const watchSteering = button === 'watchLeft' || button === 'watchRight';
      if (!analog && !watchSteering && !Object.hasOwn(mapping, button)) return;
      const pressed = command.type === 'button' && command.pressed !== false;
      player.buttons = { ...player.buttons, [button]: pressed };
      player.lastButtons = performance.now();
      if (!watchSteering && !document.hidden) {
        if (analog) send(slot, XBOX_C_BUTTONS[button], pressed ? 32767 : 0);
        else {
          const id = mapping[button];
          const held = Object.entries(mapping).some(([name, value]) => value === id && player.buttons[name] === true);
          send(slot, id, Number(held));
        }
      }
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
function recenterAll() {
  players.forEach(recenter);
  menuPointer.center();
}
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
function profile() {
  remote.feedback({ type: 'controller-profile', profile: active ? 'n64' : 'default' });
}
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
    caption.replaceChildren('On each phone, scan the QR or type this address in your browser: ', link);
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
  if (slot === 0) menuPointer.reset();
  const player = players[slot];
  for (const id of player.sent.keys()) send(slot, id, 0);
  player.sent.clear();
  Object.assign(player, {
    wheel: new WheelInput(), captureUntil: -Infinity, buttons: {}, lastButtons: -Infinity, xbox: null,
  });
}
function releaseAll() { players.forEach((_, slot) => release(slot)); }
function frame(now) {
  menuPointer.update(now, !loading && !document.hidden);
  const connected = [];
  const steering = [];
  const motion = motionEnabled.checked;
  const debugVisible = !debugOutput.hidden;
  const refreshStatus = now - lastStatusAt >= 100;
  const showSteering = panel.open || debugVisible;
  if (refreshStatus) lastStatusAt = now;
  players.forEach((player, slot) => {
    const { live, steer } = player.wheel.read(now);
    if (refreshStatus && live) connected.push('P' + (slot + 1) + (player.wheel.armed ? ' ready' : ' level phone'));
    const xbox = player.xbox;
    const xboxLive = xbox && !document.hidden && now - xbox.at < 500;
    const buttonsLive = !document.hidden && now - player.lastButtons < 650;
    const touchLeft = buttonsLive && player.buttons.watchLeft === true;
    const touchRight = buttonsLive && player.buttons.watchRight === true;
    const inputSteer = touchLeft || touchRight ? Number(touchRight) - Number(touchLeft)
      : motion && !document.hidden ? steer * sensitivity.valueAsNumber / 100 : 0;
    const inputs = xbox
      ? steeringInputs(xboxLive ? xbox.x : 0)
      : steeringInputs(inputSteer);
    for (const [id, value] of Object.entries(inputs)) send(slot, Number(id), value);
    const y = xboxLive ? xbox.y * 32767 : 0;
    send(slot, 18, Math.max(0, Math.round(y)));
    send(slot, 19, Math.max(0, Math.round(-y)));
    if (showSteering) {
      const { label, meter, name } = playerMeters[slot];
      const state = !live ? 'Waiting' : !motion ? 'Motion off' : player.wheel.armed ? 'Ready' : 'Level phone';
      const text = name + ' · ' + state;
      if (label.textContent !== text) label.textContent = text;
      const percent = Math.round((inputs[16] - inputs[17]) * 100 / 32767);
      if (meter.value !== percent) meter.value = percent;
      if (debugVisible) steering.push('P' + (slot + 1) + ': ' + state + ' ' + percent + '%');
    }
    if (!buttonsLive && !xboxLive && !player.sent.size) return;
    const mapping = xbox ? xboxButtons : wiiButtons;
    let digital = 0;
    if (buttonsLive) {
      for (const [name, id] of mapping) {
        if (player.buttons[name] === true) digital |= 1 << id;
      }
    }
    for (const id of buttonIds) send(slot, id, (digital >> id) & 1);
    const rightX = xboxLive ? xbox.rx : 0;
    const rightY = xboxLive ? xbox.ry : 0;
    const rightAxes = [rightX, -rightX, rightY, -rightY];
    rightAxes.forEach((axis, index) => {
      const id = 20 + index;
      const pressed = xbox && buttonsLive && xboxCButtons.some(([name, input]) => input === id && player.buttons[name] === true);
      send(slot, id, pressed ? 32767 : Math.max(0, Math.round(axis * 32767)));
    });
  });
  if (debugVisible) debugOutput.textContent += '\n' + steering.join(' · ');
  if (refreshStatus) {
    const status = connected.length ? connected.join(', ') + ' connected' : 'Scan the launcher QR to pair phones';
    if (statusOutput.textContent !== status) statusOutput.textContent = status;
  }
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
async function loadRom(file, persist = false) {
  if (!file || loading) return;
  loading = true;
  $('error').textContent='';
  try {
    const header = new Uint8Array(await file.slice(0, 64).arrayBuffer());
    if (!/\.(z64|n64|v64)$/i.test(file.name) || file.size < 4096 || file.size > 64 * 1024 * 1024
        || !isRomHeader(header)) throw Error('Select a valid .z64, .n64 or .v64 ROM (up to 64 MiB).');
    if (persist && androidHost) {
      const response = await fetch('/api/n64-roms/file?name=' + encodeURIComponent(file.name), {
        method: 'POST', headers: { 'Content-Type': 'application/octet-stream' }, body: file,
      });
      if (!response.ok) throw new Error('Could not save this ROM. Check the file name and available storage.');
    }
    romUrl=URL.createObjectURL(file);
    Object.assign(window,{
      EJS_player:'#game', EJS_core:'mupen64plus_next', EJS_gameUrl:romUrl,
      EJS_gameName:file.name, EJS_pathtodata:new URL('./data/',location.href).href,
      EJS_defaultOptions: { ...performanceOptions(graphicsMode.value), ...romGraphicsOptions(header) },
      EJS_threads:false, EJS_startOnLoaded:true, EJS_disableAutoLang:true,
      EJS_onGameStart: () => {
        active = true;
        players.forEach(player => player.sent.clear());
        profile();
      }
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

$('rom').addEventListener('change', event => loadRom(event.target.files?.[0], true));
const romList = $('saved-roms');
const romStatus = $('rom-list-status');
let fetchingRom = false;

async function loadSavedRom(name) {
  if (loading || fetchingRom) return;
  fetchingRom = true;
  romStatus.textContent = 'Opening ' + name + '…';
  try {
    const response = await fetch('/api/n64-roms/file?name=' + encodeURIComponent(name));
    if (!response.ok) throw new Error('Could not open that ROM. Check it is still in the folder and under 64 MiB.');
    await loadRom(new File([await response.blob()], name));
  } catch (error) {
    $('error').textContent = error.message;
  } finally {
    fetchingRom = false;
    romStatus.textContent = '';
  }
}

async function refreshRoms() {
  try {
    const response = await fetch('/api/n64-roms');
    if (response.status === 403) {
      $('refresh-roms').hidden = true;
      romStatus.textContent = 'Open the localhost launcher to browse the ROM folder.';
      return;
    }
    if (!response.ok) throw new Error('Could not read the ROM folder.');
    const names = await response.json();
    romList.replaceChildren();
    for (const name of names) {
      const tile = document.createElement('button');
      tile.type = 'button';
      tile.className = 'rom-tile';
      tile.dataset.phoneAction = '';
      tile.textContent = name;
      tile.addEventListener('click', () => loadSavedRom(name));
      romList.append(tile);
    }
    romStatus.textContent = names.length ? '' : 'ROM folder is empty.';
  } catch (error) {
    romStatus.textContent = error.message;
  }
}

$('refresh-roms').addEventListener('click', refreshRoms);
refreshRoms();
