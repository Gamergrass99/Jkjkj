import { clamp } from '../../core/orientation.js';

// EmulatorJS forwards RetroPad IDs to Mupen64Plus-Next. In this core,
// RetroPad B/Y/L2/R map to N64 A/B/Z/R.
export const BUTTONS = Object.freeze({
  A: 11, B: 12, '1': 1, '2': 0, plus: 3,
  up: 4, down: 5, left: 6, right: 7,
});
export function steeringInputs(steer, sensitivity = 1) {
  const axis = Math.round(clamp(steer * sensitivity, -1, 1) * 32767);
  return { 16: Math.max(0, axis), 17: Math.max(0, -axis) };
}
export function isRomHeader(bytes) {
  return ['80371240','37804012','40123780'].includes(Array.from(bytes).map(b=>b.toString(16).padStart(2,'0')).join(''));
}
