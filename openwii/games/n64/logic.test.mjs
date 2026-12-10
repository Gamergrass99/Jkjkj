import test from 'node:test';
import assert from 'node:assert/strict';
import { WheelInput } from '../mario-kart/input.js';
import { BUTTONS, steeringInputs, isRomHeader, romGraphicsOptions, performanceOptions } from './logic.js';

test('original OpenWii wheel calibrates, steers in both directions, and goes neutral on signal loss', () => {
  const wheel = new WheelInput();
  const sample = (beta, t) => wheel.sample({ alpha: 0, beta, gamma: 0 }, t, { canCapture: true });
  for (let t = 0; t <= 500; t += 25) sample(0, t);
  assert.ok(wheel.armed);
  assert.deepEqual(steeringInputs(wheel.read(500).steer), { 16: 0, 17: 0 });
  sample(12, 525);
  const steer = wheel.read(525).steer;
  const active = steer > 0 ? 16 : 17;
  const opposite = steer > 0 ? 17 : 16;
  assert.ok(steeringInputs(steer)[active] > 0);
  assert.ok(steeringInputs(steer, 0.5)[active] < steeringInputs(steer)[active]);
  sample(-12, 550);
  assert.ok(steeringInputs(wheel.read(550).steer)[opposite] > 0);
  assert.deepEqual(steeringInputs(wheel.read(1100).steer), { 16: 0, 17: 0 });
});
test('ROM byte orders and bad input', () => {
  for (const header of [[128,55,18,64], [55,128,64,18], [64,18,55,128]]) assert.ok(isRomHeader(header));
  assert.ok(!isRomHeader([0,0,0,0]));
});
test('Wii wheel buttons target the expected N64 controls', () => {
  assert.deepEqual(BUTTONS, {
    A: 11, B: 12, '1': 1, '2': 0, plus: 3,
    up: 4, down: 5, left: 6, right: 7,
  });
});

test('Mario Kart menu uses legacy blending in each ROM byte order', () => {
  const header = new Uint8Array(64);
  header.set([0x80, 0x37, 0x12, 0x40]);
  header.set(new TextEncoder().encode('MARIOKART64'), 0x20);
  for (const order of [0, 1, 3]) {
    const encoded = header.map((_, i) => header[i ^ order]);
    assert.deepEqual(romGraphicsOptions(encoded), { 'mupen64plus-EnableLegacyBlending': 'True' });
  }
  header.fill(0, 0x20);
  assert.equal(romGraphicsOptions(header), undefined);
});

test('performance mode reduces the render workload without changing timing', () => {
  assert.equal(performanceOptions('standard'), undefined);
  const options = performanceOptions('performance');
  assert.equal(options['mupen64plus-43screensize'], '320x240');
  assert.equal(options['mupen64plus-EnableNativeResFactor'], '1');
  assert.equal(options['mupen64plus-Framerate'], undefined);
});
