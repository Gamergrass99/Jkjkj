import { axesFromSample, dot, clamp, gripTilt } from '../../core/orientation.js';

import { shapeSteer, STEER_FULL, trayRead } from '../alien-attack/logic.js';

// EmulatorJS forwards RetroPad IDs to Mupen64Plus-Next. In this core,
// RetroPad B/Y/L2/R map to N64 A/B/Z/R.
export const BUTTONS = Object.freeze({
  A: 11, B: 12, '1': 1, '2': 0, plus: 3,
  up: 4, down: 5, left: 6, right: 7,
});
export function sampleAxes(sample) {
  if (!sample) return null;
  const v = sample.quat || [sample.alpha, sample.beta, sample.gamma];
  if (!Array.isArray(v) || v.length !== (sample.quat ? 4 : 3) || !v.every(Number.isFinite)) return null;
  if (sample.quat && Math.abs(Math.hypot(...v) - 1) > 0.05) return null;
  return axesFromSample(sample);
}
export function shape(v, sensitivity = 1) {
  const dead = Math.sin(4 * Math.PI / 180), full = Math.sin(35 * Math.PI / 180);
  return Math.sign(v) * clamp((Math.abs(v) - dead) * sensitivity / (full - dead), 0, 1);
}
export function stick(axes, neutral, grip = 'portrait', sensitivity = 1) {
  const forward = dot(axes.z, neutral.y);
  if (grip === 'portrait') {
    const bank = gripTilt(axes).bank - gripTilt(neutral).bank;
    return [shape(Math.sin(bank * Math.PI / 180), sensitivity), shape(forward, sensitivity)];
  }

  // The original Kart wheel measures how far the long edge dips. A screen
  // normal alone misses turns made in the plane of an upright phone.
  const ref = { sy: grip === 'landscape-right' ? 1 : -1, bank0: 0 };
  ref.bank0 = trayRead(neutral, ref).bank;
  const bank = trayRead(axes, ref).bank;
  const pitch = dot(axes.z, neutral.x) * -ref.sy;
  return [clamp(shapeSteer(bank) * sensitivity / STEER_FULL, -1, 1), shape(pitch, sensitivity)];
}
export function analogInputs(x, y) {
  const n = v => Math.round(clamp(v, 0, 1) * 32767);
  return {16:n(x),17:n(-x),18:n(y),19:n(-y)};
}
export function isRomHeader(bytes) {
  return ['80371240','37804012','40123780'].includes(Array.from(bytes).map(b=>b.toString(16).padStart(2,'0')).join(''));
}
