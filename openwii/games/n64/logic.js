import { axesFromSample, dot, clamp } from '../../core/orientation.js';

export const BUTTONS = Object.freeze({ A: 0, B: 1, '1': 12, '2': 3, up: 4, down: 5, left: 6, right: 7 });
export function sampleAxes(sample) {
  if (!sample) return null;
  const v = sample.quat || [sample.alpha, sample.beta, sample.gamma];
  if (!Array.isArray(v) || v.length !== (sample.quat ? 4 : 3) || !v.every(Number.isFinite)) return null;
  if (sample.quat && Math.abs(Math.hypot(...v) - 1) > 0.05) return null;
  return axesFromSample(sample);
}
export function shape(v) {
  const dead = Math.sin(4 * Math.PI / 180), full = Math.sin(35 * Math.PI / 180);
  return Math.sign(v) * clamp((Math.abs(v) - dead) / (full - dead), 0, 1);
}
export function stick(axes, neutral, landscape = false) {
  const x = dot(axes.z, neutral.x), y = dot(axes.z, neutral.y);
  return landscape ? [shape(-y), shape(x)] : [shape(x), shape(y)];
}
export function analogInputs(x, y) {
  const n = v => Math.round(clamp(v, 0, 1) * 32767);
  return {16:n(x),17:n(-x),18:n(y),19:n(-y)};
}
export function isRomHeader(bytes) {
  return ['80371240','37804012','40123780'].includes(Array.from(bytes).map(b=>b.toString(16).padStart(2,'0')).join(''));
}
