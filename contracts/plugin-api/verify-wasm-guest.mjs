// Execute the trusted authoring fixture against the frozen mailbox calling convention.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

const fixture = name => readFileSync(new URL('../fixtures/wasm-guest-v1/' + name, import.meta.url));
const contract = JSON.parse(readFileSync(new URL('./wasm-guest-v1.json', import.meta.url)));
const golden = JSON.parse(fixture('golden.json'));
const { mailbox, handler, bridge } = contract;
assert.deepEqual(handler.parameters, ['i32']);
assert.deepEqual(handler.results, []);
assert.deepEqual(bridge.parameters, ['i32']);
assert.deepEqual(bridge.results, ['i32']);
assert.equal(mailbox.type, 'immutable i32');
const compiled = new WebAssembly.Module(fixture('callback.wasm'));
assert.deepEqual(WebAssembly.Module.imports(compiled), [{ module: bridge.module, name: bridge.name, kind: 'function' }]);
const encode = obj => new TextEncoder().encode(JSON.stringify(obj));
const decode = bytes => JSON.parse(new TextDecoder('utf-8', { fatal: true }).decode(bytes));
let calls = 0;
function view(length) {
  assert(Number.isInteger(length) && length > 0 && length <= mailbox.capacityBytes);
  const memory = instance.exports[contract.memory.export];
  const offset = instance.exports[mailbox.offsetExport].value >>> 0;
  assert(offset + mailbox.capacityBytes <= memory.buffer.byteLength);
  return new Uint8Array(memory.buffer, offset, length);
}
const instance = new WebAssembly.Instance(compiled, {
  [bridge.module]: { [bridge.name](length) {
    const request = decode(view(length));
    assert.deepEqual(request, golden.exchanges[calls].request);
    const response = encode(golden.exchanges[calls].result);
    view(response.length).set(response);
    ++calls;
    return response.length;
  } },
});
assert.throws(() => { instance.exports[mailbox.offsetExport].value = 0; }, TypeError);
const event = encode(golden.events[0]);
view(event.length).set(event);
assert.equal(instance.exports[handler.export](event.length), undefined);
assert.equal(calls, 2);
assert.deepEqual(decode(view(encode(golden.exchanges[1].result).length)), golden.exchanges[1].result);
console.log('PASS compiled Wasm guest event and synchronous Query and TEXT Action round trips');
