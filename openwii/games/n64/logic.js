import { clamp } from '../../core/orientation.js';

// EmulatorJS forwards RetroPad IDs to Mupen64Plus-Next. In this core,
// RetroPad B/Y/L2/R map to N64 A/B/Z/R.
export const BUTTONS = Object.freeze({
  A: 11, B: 12, '1': 1, '2': 0, plus: 3,
  up: 4, down: 5, left: 6, right: 7,
});
export const XBOX_BUTTONS = Object.freeze({
  xboxA: 0, xboxB: 1, xboxLB: 10, xboxRB: 11, xboxLT: 12, xboxRT: 12,
  plus: 3, up: 4, down: 5, left: 6, right: 7,
});
export const XBOX_C_BUTTONS = Object.freeze({ xboxX: 20, xboxY: 23 });

const PERFORMANCE_OPTIONS = Object.freeze({
  'mupen64plus-43screensize': '320x240',
  'mupen64plus-aspect': '4:3',
  'mupen64plus-EnableNativeResFactor': '1',
});

export function performanceOptions(mode) {
  return mode === 'performance' ? PERFORMANCE_OPTIONS : undefined;
}

export function steeringInputs(steer, sensitivity = 1) {
  const axis = Math.round(clamp(steer * sensitivity, -1, 1) * 32767);
  return { 16: Math.max(0, axis), 17: Math.max(0, -axis) };
}
function romByteOrder(bytes) {
  if (bytes.length < 4) return -1;
  if (bytes[0] === 0x80 && bytes[1] === 0x37 && bytes[2] === 0x12 && bytes[3] === 0x40) return 0;
  if (bytes[0] === 0x37 && bytes[1] === 0x80 && bytes[2] === 0x40 && bytes[3] === 0x12) return 1;
  if (bytes[0] === 0x40 && bytes[1] === 0x12 && bytes[2] === 0x37 && bytes[3] === 0x80) return 3;
  return -1;
}

export function isRomHeader(bytes) {
  return romByteOrder(bytes) !== -1;
}

export function romGraphicsOptions(header) {
  const order = romByteOrder(header);
  if (order < 0 || header.length < 0x34) return undefined;
  const title = Array.from({ length: 20 }, (_, i) => String.fromCharCode(header[(0x20 + i) ^ order]))
    .join('').replace(/[\0 ]+$/g, '');
  if (!/^MARIO\s*KART\s*64$/i.test(title)) return undefined;

  // GLideN64's shader blending can hide the selected box in the MK64 menu.
  // https://github.com/libretro/mupen64plus-libretro-nx/issues/453
  return { 'mupen64plus-EnableLegacyBlending': 'True' };
}
