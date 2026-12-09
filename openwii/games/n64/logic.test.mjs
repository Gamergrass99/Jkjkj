import test from 'node:test';
import assert from 'node:assert/strict';
import { BUTTONS, shape, sampleAxes, stick, analogInputs, isRomHeader } from './logic.js';
test('neutral and dead zone',()=>{let a=sampleAxes({alpha:0,beta:0,gamma:0});assert.deepEqual(stick(a,a),[0,0]);assert.equal(shape(.02),0);});
test('tilt maps to full analog right and up',()=>{const a=sampleAxes({alpha:0,beta:0,gamma:0});const x=sampleAxes({alpha:0,beta:0,gamma:45});const y=sampleAxes({alpha:0,beta:45,gamma:0});assert.equal(stick(x,a)[0],1);assert.equal(stick(y,a)[1],-1);assert.deepEqual(analogInputs(1,-1),{16:32767,17:0,18:0,19:32767});});
test('ROM byte orders and bad input',()=>{for(const h of [[128,55,18,64],[55,128,64,18],[64,18,55,128]])assert.ok(isRomHeader(h));assert.ok(!isRomHeader([0,0,0,0]));assert.equal(sampleAxes({quat:[1,2]}),null);});
test('tilt sensitivity scales output after the dead zone', () => {
  assert.equal(shape(0.02, 2), 0);
  assert.ok(shape(0.2, 0.5) < shape(0.2, 1));
  assert.ok(shape(0.2, 2) > shape(0.2, 1));
  assert.equal(shape(0.8, 2), 1);
});
test('Wii wheel buttons target the expected N64 controls', () => {
  assert.deepEqual(BUTTONS, {
    A: 11, B: 12, '1': 1, '2': 0, plus: 3,
    up: 4, down: 5, left: 6, right: 7,
  });
});
test('wheel steering works upright and reverses for the opposite sideways grip', () => {
  const y = z => ({ x: 0, y: Math.sqrt(1 - z * z), z });
  const x = { x: 0, y: 0, z: 1 };
  const z = { x: 1, y: 0, z: 0 };
  const neutral = { x, y: y(0), z };
  const turned = { x, y: y(0.2), z };
  assert.deepEqual(stick(neutral, neutral, 'landscape'), [0, 0]);
  assert.ok(stick(turned, neutral, 'landscape')[0] > 0);
  assert.ok(stick(turned, neutral, 'landscape-right')[0] < 0);
  assert.ok(stick(turned, neutral, 'landscape', 0.5)[0] < stick(turned, neutral, 'landscape')[0]);
  assert.deepEqual(stick(turned, turned, 'landscape'), [0, 0]);
});
