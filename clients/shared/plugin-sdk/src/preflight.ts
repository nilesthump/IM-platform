// Validate the signed pair as one artifact. Only UI files enter the guest bundle.
import { object, parse } from '../../protocol-sdk/src/send/wire.js';

export class SurfaceFailure extends Error {
  constructor(readonly reason: string, options?: ErrorOptions) { super(reason, options); }
}
export function check(ok: unknown, reason: string): asserts ok {
  if (!ok) throw new SurfaceFailure(reason);
}

export interface Selection {
  pluginId: string;
  version: string;
  purpose: string;
  packageHash: string;
}
type Text = { component: 'text'; text: string; tone: 'normal' | 'muted' | 'emphasis' };
type Stack = { component: 'stack'; direction: 'row' | 'column'; gap: 'none' | 'small' | 'medium'; children: Text[] };
export type Checked = { kind: 'declarative'; view: Text | Stack } | { kind: 'custom' };
export interface Bundle {
  entry: string;
  style: string | null;
  images: string[];
  files: {path: string; sha256: string; bytes: Uint8Array}[];
}

const csp = "default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self'; connect-src 'none'; base-uri 'none'; form-action 'none'";
const slots = ['page', 'modal', 'panel', 'menu', 'form', 'toolbar', 'message_renderer', 'conversation_surface'];
const css = /^[ \t\r\n]*(?:\.[a-z][a-z0-9-]{0,47}[ \t\r\n]*\{[ \t\r\n]*(?:(?:background-color|color)[ \t\r\n]*:[ \t\r\n]*#[a-fA-F0-9]{6}[ \t\r\n]*;[ \t\r\n]*)+\}[ \t\r\n]*)+$/;

function list(value: unknown, allowed: string[]): string[] {
  check(Array.isArray(value) && value.length > 0 && value.length <= allowed.length &&
    new Set(value).size === value.length && value.every(item => allowed.includes(item)), 'manifest');
  return value;
}

type Slot = 'conversation_surface' | 'message_renderer';
const requiredPoll = ['ui.message_renderer', 'event.message.created', 'event.poll.vote',
  'action.send_plugin_message', 'action.record_vote'];

function manifest(value: unknown, selected: Selection, client: 'WEB' | 'DESKTOP', slot: Slot) {
  const type = (value as {executionType?: unknown})?.executionType;
  const business = type === 'BUSINESS', custom = business || type === 'CUSTOM_UI';
  const keys = ['apiVersion', 'type', 'pluginId', 'version', 'executionType', 'signerKey', 'platforms',
    'minimumHostApi', 'slots', 'capabilities', 'permissions', 'rendererEntry'];
  if (custom) keys.push('csp');
  if (business) keys.push('backendEntry');
  const m = object(value, keys);
  const poll = business && m.apiVersion === '2.2';
  check(m.type === 'manifest' && (poll || (m.apiVersion === '2.1' && (custom || type === 'DECLARATIVE_UI'))), 'format');
  check(m.pluginId === selected.pluginId && m.version === selected.version, 'identity');
  check(m.minimumHostApi === (poll ? '1.2' : '1.1') &&
    list(m.platforms, ['WEB', 'DESKTOP', 'MOBILE']).includes(client), 'compatibility');
  const declared = list(m.slots, poll ? ['message_renderer', 'conversation_surface'] : slots);
  const permitted = [...slots.map(s => 'ui.' + s), 'query.conversation', 'query.members',
    'query.messages', 'query.friendship', 'action.send_message', 'action.ui'];
  if (business) permitted.push('action.plugin_state', 'event.message.created', 'event.member.joined', 'event.plugin.lifecycle');
  const perms = list(m.permissions, poll ? [...requiredPoll, 'ui.conversation_surface'] : permitted);
  const capabilities = list(m.capabilities, ['ui', 'queries', 'actions', 'events']);
  const used = new Set<string>(perms.map(p => p.startsWith('ui.') ? 'ui' : p.startsWith('query.') ? 'queries' :
    p.startsWith('event.') ? 'events' : 'actions'));
  check((slot !== 'message_renderer' || poll) && declared.includes(slot) &&
    (!poll || requiredPoll.every(permission => perms.includes(permission))) &&
    slots.every(s => declared.includes(s) === perms.includes('ui.' + s)) &&
    capabilities.length === used.size && capabilities.every(c => used.has(c)), 'permissions');
  const entry = custom ? 'ui/render.bundle.js' : 'ui/view.json';
  check(m.rendererEntry === entry && (!business || m.backendEntry === 'backend/plugin.wasm'), 'entry');
  check(!custom || m.csp === csp, 'csp');
  return {custom, business, entry, key: decode(m.signerKey, 32)};
}

// Registry checks section framing, not runtime execution. Never instantiate a module here.
function wasm(bytes: Uint8Array) {
  check([0,97,115,109,1,0,0,0].every((byte, i) => bytes[i] === byte), 'backend');
  let at = 8, previous = 0;
  while (at < bytes.length) {
    const section = bytes[at++];
    const order = section === 12 ? 10 : section >= 10 ? section + 1 : section;
    check(section <= 12 && (!section || order > previous), 'backend');
    if (section) previous = order;
    let size = 0, shift = 0;
    for (;;) {
      const byte = bytes[at++];
      check(byte !== undefined && (shift < 28 || byte < 16), 'backend');
      size += (byte & 127) * 2 ** shift;
      if (byte < 128) break;
      shift += 7;
    }
    at += size;
    check(at <= bytes.length, 'backend');
  }
}

// Registry signed objects contain ASCII keys and String leaves only.
function canonical(value: unknown): string {
  if (typeof value === 'string') return JSON.stringify(value);
  if (Array.isArray(value)) return '[' + value.map(canonical).join(',') + ']';
  check(value !== null && typeof value === 'object', 'format');
  const data = value as Record<string, unknown>;
  return '{' + Object.keys(data).sort().map(k => JSON.stringify(k) + ':' + canonical(data[k])).join(',') + '}';
}

function decode(value: unknown, length?: number) {
  check(typeof value === 'string' && value.length <= 1398104 && value.length % 4 === 0 &&
    /^[A-Za-z0-9+/]*={0,2}$/.test(value), 'base64');
  const binary = atob(value);
  check(btoa(binary) === value && (length === undefined || binary.length === length), 'base64');
  return Uint8Array.from(binary, c => c.charCodeAt(0));
}

async function hash(bytes: Uint8Array<ArrayBuffer>) {
  const digest = await crypto.subtle.digest('SHA-256', bytes);
  return Array.from(new Uint8Array(digest), b => b.toString(16).padStart(2, '0')).join('');
}

export function utf8(bytes: Uint8Array) {
  try {
    return new TextDecoder('utf-8', {fatal: true, ignoreBOM: true}).decode(bytes);
  } catch (error) {
    // A malformed network or resource byte sequence must not be repaired.
    if (error instanceof TypeError) throw new SurfaceFailure('utf8', {cause: error});
    throw error;
  }
}

async function verify(key: Uint8Array<ArrayBuffer>, signature: Uint8Array<ArrayBuffer>, input: Uint8Array<ArrayBuffer>) {
  try {
    const publicKey = await crypto.subtle.importKey('raw', key, 'Ed25519', false, ['verify']);
    check(await crypto.subtle.verify('Ed25519', publicKey, signature, input), 'signature');
  } catch (error) {
    // Older WebViews cannot verify Ed25519. Never bypass signature verification.
    if (error instanceof DOMException && (error.name === 'NotSupportedError' || error.name === 'DataError')) {
      throw new SurfaceFailure(error.name === 'NotSupportedError' ? 'crypto-unavailable' : 'key', {cause: error});
    }
    throw error;
  }
}

function bitmap(bytes: Uint8Array) {
  check(bytes.length >= 54, 'bitmap');
  const header = new DataView(bytes.buffer, bytes.byteOffset, 54);
  const u32 = (at: number) => header.getUint32(at, true);
  const w = u32(18), h = u32(22);
  const size = h * 4 * Math.ceil(w * 3 / 4);
  check(w >= 1 && w <= 1024 && h >= 1 && h <= 1024 && header.getUint16(0, true) === 0x4d42 &&
    u32(2) === bytes.length && u32(6) === 0 && u32(10) === 54 && u32(14) === 40 &&
    header.getUint16(26, true) === 1 && header.getUint16(28, true) === 24 && u32(30) === 0 &&
    [0, size].includes(u32(34)) && u32(46) === 0 && u32(50) === 0 && bytes.length === size + 54, 'bitmap');
}

function literal(value: unknown): Text {
  const hasTone = value != null && Object.hasOwn(value, 'tone');
  const v = object(value, hasTone ? ['component', 'text', 'tone'] : ['component', 'text']);
  const tone = hasTone ? v.tone : 'normal';
  check(v.component === 'text' && typeof v.text === 'string' && v.text.length > 0 && v.text.length <= 8192 &&
    !/[\ud800-\udfff]/u.test(v.text) && [...v.text].length <= 4096 &&
    (tone === 'normal' || tone === 'muted' || tone === 'emphasis'), 'literal');
  return {component: 'text', text: v.text, tone};
}

function view(text: string): Stack | Text {
  const v = parse(text, 1048576, {numbers: 'none', maxValues: 512});
  if ((v as {component?: unknown})?.component !== 'stack') return literal(v);
  const {direction, gap, children} = object(v, ['component', 'direction', 'gap', 'children']);
  check((direction === 'row' || direction === 'column') && (gap === 'none' || gap === 'small' || gap === 'medium') &&
    Array.isArray(children) && children.length > 0 && children.length <= 32, 'stack');
  return {component: 'stack', direction, gap, children: children.map(literal)};
}

export async function preflight(response: Uint8Array, requestId: string, selected: Selection,
                                client: 'WEB' | 'DESKTOP', slot: Slot = 'conversation_surface') {
  check(response.length <= 8388608, 'size');
  const reply = object(parse(utf8(response), 8388608, {numbers: 'none', maxValues: 512}), ['requestId', 'packageHash', 'package']);
  check(reply.requestId === requestId && reply.packageHash === selected.packageHash, 'binding');
  const pkg = object(reply.package, ['files', 'manifest', 'payloads', 'signature']);
  const {custom, business, entry, key} = manifest(pkg.manifest, selected, client, slot);
  const {files, payloads} = pkg;
  check(Array.isArray(files) && files.length >= 1 && files.length <= 32 &&
    Array.isArray(payloads) && payloads.length === files.length, 'inventory');
  const encoder = new TextEncoder();
  check(crypto.subtle, 'crypto-unavailable');
  check(await hash(encoder.encode(canonical(pkg))) === selected.packageHash, 'hash');
  await verify(key, decode(pkg.signature, 64), encoder.encode(canonical({files, manifest: pkg.manifest})));

  let total = 0, previous = '', paired = false;
  let renderer: Checked | undefined;
  const bundle: Bundle = {entry:'', style:null, images:[], files:[]};
  for (const [i, row] of files.entries()) {
    const {path, role, sha256} = object(row, ['path', 'role', 'sha256']);
    const payload = object(payloads[i], ['path', 'base64']);
    check(typeof path === 'string' && previous < path && payload.path === path, 'inventory');
    previous = path;
    const backend = business && path === 'backend/plugin.wasm';
    check(role === (backend ? 'BACKEND' : path === entry ? 'RENDERER' : 'RESOURCE'), 'role');
    const bytes = decode(payload.base64);
    total += bytes.length;
    check(bytes.length <= 1048576 && total <= 4194304, 'size');
    check(typeof sha256 === 'string' && await hash(bytes) === sha256, 'file-hash');
    if (backend) {
      wasm(bytes);
      paired = true;
      continue;
    }
    check(path === entry || (custom && path === 'ui/render.css') ||
      /^ui\/assets\/[a-z0-9-]{1,48}\.(txt|bmp)$/.test(path), 'path');
    if (custom && !path.endsWith('.txt')) {
      bundle.files.push({path, sha256, bytes});
      if (path === entry) bundle.entry = sha256;
      else if (path === 'ui/render.css') bundle.style = sha256;
      else bundle.images.push(sha256);
    }
    if (path.endsWith('.bmp')) {
      bitmap(bytes);
      continue;
    }
    const text = utf8(bytes);
    check(!/[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]/.test(text), 'text');
    if (path === entry) {
      check(text.trim(), 'entry');
      renderer = custom ? {kind: 'custom'} : {kind: 'declarative', view: view(text)};
    } else if (path === 'ui/render.css') {
      check(css.test(text), 'css');
    }
  }
  check(!business || paired, 'backend');
  check(renderer, 'entry');
  return {checked: renderer, bundle: custom ? bundle : undefined};
}
