(() => {
    if (window.__TAURI__ || window.__TAURI_INTERNALS__ || window.Android ||
        window.chrome?.webview || window.ipc || window.webkit?.messageHandlers) throw Error('Bridge exposed');
    // An opaque sandbox can deny a read. Android can instead disable the
    // storage object. A readable, non-empty host context is never acceptable.
    function isolated(read) {
        try {
            if (read()) throw Error('Private context exposed');
        } catch (e) {
            if (!(e instanceof DOMException && e.name === 'SecurityError')) throw e;
        }
    }
    if (window !== parent) {
        if (origin !== 'null' || window.credentialless !== true) throw Error('Frame isolation missing');
        isolated(() => parent.document);
    }
    isolated(() => document.cookie);
    isolated(() => window.localStorage?.length);
    isolated(() => window.sessionStorage?.length);
    const title = document.createElement('strong');
    title.className = 'title';
    title.textContent = 'Trail journal';
    document.getElementById('view').append(title, '  ·  Creek crossing  /  09:30');
    if (getComputedStyle(title).color !== 'rgb(34, 85, 136)' ||
        document.querySelector('img').naturalWidth !== 1) throw Error('Original resources unavailable');
})();
