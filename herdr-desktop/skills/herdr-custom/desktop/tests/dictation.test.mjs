// 말로 쓰기 mod 의 순수 함수 — test_dictation.py 가 herdr·gpui 를 가짜로 두고 돌린다.
import test from 'node:test';import a from 'node:assert';
import {chordOf,chordProblem,keyLabel,withChord} from './keys.js';import {parseResult,readState} from './session.js';import {barHeight,tail} from './main.js';
const ev=(key,...m)=>({key,modifiers:{control:m.includes('c'),alt:m.includes('a'),shift:m.includes('s'),platform:m.includes('p')}});
test('chord',()=>{a.equal(chordOf(ev('m','c','s')),'ctrl-shift-m');a.equal(chordOf(ev('shift','s')),null);a.equal(chordOf(ev('f8')),'f8');a.equal(chordOf(ev('-','c')),'ctrl--')});
test('problem',()=>{const b=[{section:'global',keys:'ctrl-shift-t',action:'tab.new'},{keys:'shift-ctrl-k',action:'x'},{keys:'ctrl--',action:'app.zoom_out'},{keys:'ctrl-shift-m',action:'dictation.toggle'}];
 a.equal(chordProblem('ctrl-shift-m',b),null);a.match(chordProblem('ctrl-shift-t',b),/tab.new/);a.match(chordProblem('ctrl-shift-k',b),/이미/);a.match(chordProblem('ctrl--',b),/zoom/);a.ok(chordProblem('ctrl-c',b));a.ok(chordProblem('m',b));a.ok(chordProblem('shift-m',b));a.equal(chordProblem('f8',b),null);a.equal(chordProblem('alt-m',b),null)});
test('label',()=>{a.equal(keyLabel('ctrl-shift-m'),'Ctrl+Shift+M');a.equal(keyLabel('f8'),'F8');a.equal(keyLabel(null),'없음')});
test('withChord',()=>{const r=withChord({global:{a:'x','ctrl-shift-m':'dictation.toggle'},terminal:{q:1}},'f8');a.deepEqual(r,{global:{a:'x',f8:'dictation.toggle'},terminal:{q:1}})});
test('session',()=>{a.equal(parseResult({code:0,stdout:'{"text":"가"}\n'}).text,'가');a.ok(parseResult({code:101,stdout:'',stderr:''}).error);a.deepEqual(readState('{'),{});a.equal(readState('{"phase":"listening","ready":false}').phase,'starting')});
test('bars',()=>{a.equal(barHeight([],0),4);a.ok(barHeight([1],15)===44);a.ok(barHeight(Array(16).fill(1),0)<44);a.equal(tail('가'.repeat(300)).length,181)});
