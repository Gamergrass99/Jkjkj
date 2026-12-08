import test from 'node:test';
import assert from 'node:assert/strict';
import { shape, sampleAxes, stick, analogInputs, isRomHeader } from './logic.js';
test('neutral and dead zone',()=>{let a=sampleAxes({alpha:0,beta:0,gamma:0});assert.deepEqual(stick(a,a),[0,0]);assert.equal(shape(.02),0);});
test('tilt maps to full analog right and up',()=>{const a=sampleAxes({alpha:0,beta:0,gamma:0});const x=sampleAxes({alpha:0,beta:0,gamma:45});const y=sampleAxes({alpha:0,beta:45,gamma:0});assert.equal(stick(x,a)[0],1);assert.equal(stick(y,a)[1],-1);assert.deepEqual(analogInputs(1,-1),{16:32767,17:0,18:0,19:32767});});
test('ROM byte orders and bad input',()=>{for(const h of [[128,55,18,64],[55,128,64,18],[64,18,55,128]])assert.ok(isRomHeader(h));assert.ok(!isRomHeader([0,0,0,0]));assert.equal(sampleAxes({quat:[1,2]}),null);});
