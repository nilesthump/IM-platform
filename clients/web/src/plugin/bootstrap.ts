// The isolated site serves this strict TypeScript source verbatim as one classic script.
// No imports, credentials or dynamic evaluation. The guest never receives the port.
(() => {
  const tag = document.currentScript;
  const view = document.getElementById('view');
  if (!(tag instanceof HTMLScriptElement) || !view || window.parent === window ||
      window.origin !== 'null' || Reflect.get(window, 'credentialless') !== true) {
    throw new Error('Isolated frame unavailable');
  }
  const site = tag.dataset.parent;
  const nonce = location.hash.slice(1);
  const loadId = new URL(tag.src).pathname.match(/^\/boot\/([a-f0-9]{64})\.js$/)?.[1];
  if (!site || new URL(site).origin !== site || !site.startsWith('https://') ||
      !loadId || !/^[a-f0-9]{64}$/.test(nonce)) {
    throw new Error('Invalid frame identity');
  }

  const send = window.parent.postMessage.bind(window.parent);
  const {port1, port2} = new MessageChannel();
  port1.onmessage = event => {
    // Only the host has the transferred endpoint. Consume it before starting the guest.
    port1.close();
    const {entry, style, images, confirmation} = event.data;
    const hash = /^[a-f0-9]{64}$/;
    if (typeof confirmation !== 'string' || !hash.test(confirmation) ||
        !Array.isArray(images) || images.length > 31 ||
        ![entry, ...images, ...(style === null ? [] : [style])].every(
          value => typeof value === 'string' && hash.test(value))) {
      throw new Error('Invalid file plan');
    }

    // An error invalidates an earlier load signal. A result cannot request a host action.
    let failed = false;
    const fail = () => {
      if (failed) return;
      failed = true;
      send({type: 'surface.failed', confirmation}, site);
    };
    addEventListener('error', fail);
    addEventListener('unhandledrejection', fail);
    addEventListener('securitypolicyviolation', fail);
    addEventListener('pagehide', fail);
    const start = async () => {
      // Fail this load if the platform cannot lock the network constructors.
      for (const name of ['RTCPeerConnection', 'webkitRTCPeerConnection', 'WebTransport']) {
        Object.defineProperty(window, name, {value:undefined, configurable:false, writable:false});
      }
      const root = '/r/' + loadId + '/';
      const resources = [];
      if (style !== null) {
        const link = document.createElement('link');
        link.rel = 'stylesheet';
        link.href = root + style;
        resources.push(link);
      }
      for (const digest of new Set(images)) {
        const image = document.createElement('img');
        image.alt = '';
        image.dataset.digest = digest;
        resources.push(image);
      }
      for (const element of resources) {
        const ok = await new Promise(resolve => {
          element.onload = () => resolve(true);
          element.onerror = () => resolve(false);
          if (element instanceof HTMLLinkElement) document.head.append(element);
          else {
            element.src = root + element.dataset.digest;
            view.append(element);
          }
        });
        if (!ok || failed) return fail();
      }
      const script = document.createElement('script');
      script.src = root + entry;
      script.onerror = fail;
      script.onload = () => {
        if (!failed) send({type: 'surface.loaded', confirmation}, site);
      };
      document.head.append(script);
    };
    // The fixed loader owns this promise. Retire immediately on failure even
    // where the browser suppresses opaque-origin rejection notifications.
    return start().catch(error => {
      fail();
      throw error;
    });
  };
  send({type: 'surface.ready', nonce, loadId}, site, [port2]);
})();
