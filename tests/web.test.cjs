'use strict';
// Run with node --test tests/web.test.cjs from the repository root.
// All fixtures below are synthetic. These tests never open a port or a browser.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const test = require('node:test');
const vm = require('node:vm');
const { ReadableStream, WritableStream } = require('node:stream/web');

const html = fs.readFileSync(path.join(__dirname, '../web/index.html'), 'utf8');
const code = html.split('<script>')[1].split('</script>')[0];
const core = code.split('// Browser interface.')[0];
const {analyze, serialCheck} = new Function('ReadableStream', 'WritableStream',
  core + '\nreturn {analyze, serialCheck};')(ReadableStream, WritableStream);

const bridge = {usbVendorId: 0x0403, usbProductId: 0x6015};
const identity = ['ELM327 V2.3', 'VLINKER FS R2', '12.3V'];
function fakePort(replies, info = bridge, echo = false) {
  const calls = [];
  let queue, opened = false;
  return {
    calls,
    getInfo() { return info; },
    async open(opts) {
      assert.equal(opts.baudRate, 115200);
      opened = true;
    },
    async close() { opened = false; },
    get opened() { return opened; },
    readable: new ReadableStream({start(controller) {queue = controller;}}),
    writable: new WritableStream({
      write(bytes) {
        const cmd = new TextDecoder().decode(bytes);
        const val = replies[calls.length];
        calls.push(cmd);
        if (val === null) return queue.close();
        if (val === 'SILENCE') return;
        const full = (echo ? cmd : '') + val + '\r\r>';
        for (const part of [full.slice(0, 3), full.slice(3)]) queue.enqueue(new TextEncoder().encode(part));
      }
    })
  };
}

for (const echo of [true, false]) {
  test('only adapter queries, fragmented replies, echo ' + echo, async () => {
    const port = fakePort(identity, bridge, echo);
    assert.deepEqual(await serialCheck(port), {fw:identity[0], kind:identity[1], volts:identity[2]});
    assert.deepEqual(port.calls, ['ATI\r', 'STDI\r', 'ATRV\r']);
    assert.equal(port.opened, false);
  });
}
for (const [label, replies, info, count] of [
  ['unrecognized USB vendor', identity, {...bridge, usbVendorId: 0}, 0],
  ['unrecognized USB product', identity, {...bridge, usbProductId: 0}, 0],
  ['missing USB identifiers', identity, {}, 0],
  ['unexpected firmware', ['OTHER'], bridge, 1],
  ['other adapter', [identity[0], 'Other'], bridge, 2],
  ['invalid voltage', [identity[0], identity[1], '?'], bridge, 3],
  ['disconnection', [null], bridge, 1],
  ['oversized reply', ['a'.repeat(220)], bridge, 1],
  ['invalid control bytes', [identity[0] + '\0'], bridge, 1],
  ['extra prompt', [identity[0] + '>'], bridge, 1],
  ['extra lines', [identity[0] + '\rOK'], bridge, 1],
  ['silence', ['SILENCE'], bridge, 1],
]) {
  test('abort on ' + label, async () => {
    const port = fakePort(replies, info);
    await assert.rejects(serialCheck(port));
    assert.deepEqual(port.calls, ['ATI\r', 'STDI\r', 'ATRV\r'].slice(0, count));
    assert.equal(port.opened, false);
  });
}

function log(...rows) {
  return analyze(rows.map(row => JSON.stringify(row)).join('\n'), 'jsonl');
}
test('reply IDs never establish headlamp identity', () => {
  const result = log(
    {tx:'1902FF', rx:['7E8 03 7F 19 78', '7E8 03 59 02 FF', '7EA 03 59 02 FF', '7EB 03 59 01 FF']},
    {end:'done'}
  );
  assert.deepEqual(result.ids, ['7E8','7EA']);
  assert.deepEqual(result.records, []);
});
test('passive frames and adapter voltage stay separate from lamp health', () => {
  const result = log(
    {cmd:'ATRV', reply:['12.1V']},
    {frames_04B:[[0.1,'04B FF 00 00 00 00 00'],[0.2,'04B FF 00'],[0.5,'04B FF 00 00 00 00 00']]},
    {cmd:'ATRV', reply:['12.4V']},
    {end:'done', high_window:false}
  );
  assert.equal(result.frames, 2);
  assert.match(result.lines.join(' '), /12\.1–12\.4 V/);
  assert.match(result.lines.join(' '), /No confirmed high-beam/);
  assert.deepEqual(result.records, []);
});
test('a high-beam capture label leaves lever position unknown', () => {
  const out = log({frames_04B:[[0,'04B 00 00 00 00 00 00']]}, {end:'done',high_window:true});
  assert.match(out.lines.join(' '), /Lever position unknown/);
});
test('incomplete and stopped sessions remain flagged', () => {
  for (const row of [{end:'stopped'},{end:'done',partial:true},{}]) {
    assert.match(log(row).lines[0], /Incomplete/);
  }
});
test('invalid inputs are rejected', () => {
  for (const [t, format] of [['', 'txt'], ['\0','txt'], ['X'.repeat(3000001),'txt'],
      ['bad','jsonl'], ['null','jsonl'], ['null','json'], ['['.repeat(34)+']'.repeat(34),'json']]) {
    assert.throws(() => analyze(t, format));
  }
});

const sides = (t, format) => analyze(t, format).records.map(r => r.side).join('');
test('separate headlamps, front SAM and unrelated module', () => {
  const report = [
    'XENTRY Quick test','E2n9 - Right headlamp','B123455 not configured',
    'SCN coding unsuccessful','E1n9 - Left headlamp','B000012 stored',
    'N10/1 Front SAM','B040011 Active','ESP - Brake','B111111 unrelated'
  ];
  for (const newline of ['\n','\r\n']) assert.equal(sides(report.join(newline)), 'RRLS');
});
test('module names in multiple languages', () => {
  assert.equal(sides('Kurztest\nScheinwerfer rechts\nB1234\nScheinwerfer links\nB2345'), 'RL');
  assert.equal(sides('Prueba rápida\nFaro derecho\nCodificación pendiente\nSAM delantera\nB2345'), 'RS');
});
test('unrelated sections end the current module', () => {
  for (const label of ['N3/9 - CDI','ECU: Other','E2n7','ABS','Engine control - Other','']) {
    assert.equal(sides('XENTRY\nE2n9\n'+label+'\nB110055 stored'), '');
  }
});
test('no right lamp attribution from a SAM fault description', () => {
  assert.equal(sides('XENTRY\nSAM FRONT\nB100016 Right headlamp fault'), 'S');
});
test('a descriptive mention cannot start a new section', () => {
  assert.equal(sides('XENTRY\nFront SAM\nCheck supply to right headlamp\nB100016 stored'), 'S');
  assert.equal(sides('XENTRY\nECU: E2n9\nB100016 stored'), 'R');
});
test('side references in ambiguous headers are skipped', () => {
  assert.equal(sides('XENTRY\nSG SW L SG SW R B000000\nB100055'), '');
});
test('a purchase or note provides no diagnostic record', () => {
  assert.equal(sides('E2n9 B011255'), '');
  for (const type of ['Estimate','Factura','Invoice','Nota del propietario']) {
    assert.equal(sides(type+'\nXENTRY\nE2n9 - B011255'), '');
  }
});
test('JSON records must contain their own module', () => {
  const t = JSON.stringify([{ecu:'SG SW R',dtc:'B123455'}, {ecu:'SG SW L',dtc:'B123456'},
    {ecu:'E2n9', more:[{dtc:'B222255'}]}, {unit:'Front SAM',dtc:'B222211',description:'Right headlamp'}]);
  assert.equal(sides(t,'json'), 'RLS');
});
test('simple CSV expects a module in the first field', () => {
  assert.equal(sides('System,DTC,Status\nSG SW R,B102356,Actual\nSG SW L,B102355,Stored\nOther,B100016,Right headlamp','csv'), 'RL');
});
test('redact probable identifiers and restrict result volume', () => {
  const token = 'X'.repeat(17);
  const x = analyze('XENTRY\n'+('E2n9\nB111100 '+token+'\n').repeat(45));
  assert.equal(x.records.length,36);
  assert.ok(x.records.every(r=>!r.masked.includes(token)));
});
test('USB is optional and user inputs are never rendered as HTML', () => {
  assert.match(html, /connect-src 'none'/);
  assert.doesNotMatch(html, /\.innerHTML|\.outerHTML|fetch\(|localStorage|<script\s+src=/);
  const nodes = new Map();
  function make(tag) {
    return {tag, value:'', children:[],
      append(n){this.children.push(n);},
      replaceChildren(){this.children=[];},
      querySelector(s){return this.children.find(n=>n.tag===s);}
    };
  }
  for(const [,id] of html.matchAll(/ id="([^"]+)"/g)) nodes.set(id,make('control'));
  const get = id=>nodes.get(id);
  const document = {createElement:make, getElementById:get};
  vm.runInNewContext(code, {document,navigator:{}});
  assert.equal(get('probe').disabled,true);
  get('sample').onclick();
  const shown = () => JSON.stringify(get('results').children);
  assert.match(shown(),/Synthetic sample/);
  assert.match(shown(),/Right headlamp/);
  assert.equal(get('print').disabled,false);
  get('paste').oninput();
  assert.equal(get('print').disabled,true);
  assert.doesNotMatch(shown(),/Synthetic sample/);
  get('paste').value='XENTRY\nE2n9\nB100055 example';
  get('review').onclick();
  assert.match(shown(), /B100055/);
  get('clear').onclick();
  assert.doesNotMatch(shown(), /B100055/);
  assert.equal(get('paste').value,'');
});

test('multiple sessions in one JSONL file are rejected', () => {
  assert.throws(() => log({end:'done'}, {end:'done'}), /Choose one session per log/);
});
test('all repository examples can be reviewed', () => {
  const example = name => fs.readFileSync(path.join(__dirname, '../examples', name), 'utf8');
  const lights = analyze(example('lights.jsonl'), 'jsonl');
  assert.equal(lights.frames, 6);
  assert.match(lights.lines.join(' '), /12\.6–12\.7 V/);
  assert.deepEqual(analyze(example('powertrain.jsonl'), 'jsonl').ids, ['7E8']);
  assert.equal(sides(example('report.txt')), 'RRLS');
});
