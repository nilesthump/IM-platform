import type {CustomBinding} from '../../../shared/plugin-sdk/src/host.js';
import {SurfaceFailure} from '../../../shared/plugin-sdk/src/preflight.js';
import {WireFailure} from '../../../shared/protocol-sdk/src/send/wire.js';

function challenge() {
  return Array.from(crypto.getRandomValues(new Uint8Array(32)), b => b.toString(16).padStart(2,'0')).join('');
}

// The only supported deployment pair. Pin the embedding page to the exact
// frame URL (including its configured TLS port) before creating any guest.
let endpoint: string | undefined;
function renderer() {
  if (location.protocol !== 'https:' || location.hostname !== 'localhost' || window !== window.top) return;
  if (!endpoint) {
    const url = new URL('/frame', location.origin);
    url.hostname = 'render.localhost';
    const csp = document.createElement('meta');
    csp.httpEquiv = 'Content-Security-Policy';
    csp.content = 'frame-src ' + url.href;
    document.head.append(csp);
    endpoint = url.href;
  }
  return endpoint;
}

export function mountFrame(region:HTMLElement, binding:CustomBinding, signal:AbortSignal,
                           bind:(id:string)=>Promise<void>, release:(id:string)=>Promise<void>,
                           loaded:()=>void, failed:(reason:string)=>void) {
  const src = renderer();
  const frame = document.createElement('iframe');
  if (!src || !('credentialless' in frame) || !frame.sandbox) return failed('isolation');
  frame.setAttribute('credentialless', '');
  frame.setAttribute('sandbox', 'allow-scripts');
  frame.referrerPolicy = 'no-referrer';
  frame.title = region.getAttribute('aria-label')!;
  if (Reflect.get(frame, 'credentialless') !== true) return failed('isolation');
  const nonce = challenge(), confirmation = challenge();
  let load: string | undefined, port: MessagePort | undefined;
  let delivered = false, confirmed = false, navigated = false;
  const start = async (id:string, channel:MessagePort) => {
    try {
      await bind(id);
      if (signal.aborted) return;
      const {entry, style, images} = binding.bundle;
      channel.postMessage({entry, style, images, confirmation});
      channel.close();
      delivered = true;
    } catch (error) {
      if (error instanceof SurfaceFailure || error instanceof WireFailure) {
        failed(error instanceof SurfaceFailure ? error.reason : 'wire');
        return;
      }
      if (signal.aborted && error instanceof DOMException && error.name === 'AbortError') return;
      failed('failed');
      throw error;
    }
  };

  function message(event:MessageEvent) {
    if (signal.aborted || event.source !== frame.contentWindow) return;
    const data = event.data;
    if (event.origin !== 'null' || !data || typeof data !== 'object') return failed('source');
    if (!load && data.type === 'surface.ready' && Object.keys(data).length === 3 &&
        data.nonce === nonce && typeof data.loadId === 'string' && /^[a-f0-9]{64}$/.test(data.loadId) &&
        event.ports.length === 1) {
      port = event.ports[0];
      load = data.loadId;
      void start(data.loadId, port);
      return;
    }
    for (const extra of event.ports) extra.close();
    if (!delivered || event.ports.length || Object.keys(data).length !== 2 ||
        data.confirmation !== confirmation) return failed('channel');
    if (data.type === 'surface.failed') return failed('renderer');
    if (data.type !== 'surface.loaded' || confirmed) return failed('channel');
    confirmed = true;
    loaded();
  }

  frame.onload = () => {
    if (navigated) return failed('navigation');
    navigated = true;
  };
  frame.onerror = () => failed('frame');
  window.addEventListener('message', message, {signal});
  document.addEventListener('securitypolicyviolation', event => {
    if (event.effectiveDirective === 'frame-src') failed('navigation');
  }, {signal});
  signal.addEventListener('abort', () => {
    port?.close();
    frame.remove();
    if (load) void release(load);
  }, {once:true});
  frame.src = src + '#' + nonce;
  region.append(frame);
}
