package im.platform.client.ui.components

import android.net.Uri
import android.view.View
import android.webkit.*
import android.widget.FrameLayout
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.compose.ui.viewinterop.AndroidView
import im.platform.client.ui.GuestLease
import java.util.UUID
import java.util.concurrent.ConcurrentHashMap

// The only endpoint is captured by this fixed code before the classic script
// exists. No request, account, message, auth proof or host action crosses it.
private const val BOOT = """
window.addEventListener('message', function attach(event) {
    if (event.data !== 'attach' || event.ports.length !== 1) return;
    const send = event.ports[0].postMessage.bind(event.ports[0]);
    let rejected = false;
    function fail(event) {
        if (rejected) return;
        rejected = true;
        if (event instanceof ErrorEvent) {
            send('line ' + event.lineno + (event.error instanceof TypeError ? ' type' : ' other'));
        } else if (event === 'image' || event === 'style') send(event);
        else send('failed');
    }
    window.addEventListener('error', fail, true);
    window.addEventListener('unhandledrejection', fail);
    window.addEventListener('securitypolicyviolation', fail);
    try {
        for (const image of document.images) if (!image.complete || !image.naturalWidth) return fail('image');
        for (const css of document.querySelectorAll('link[rel=stylesheet]')) if (!css.sheet) return fail('style');
        try {
            if (window.localStorage == null) send('local missing');
            if (window.sessionStorage == null) send('session missing');
        } catch (e) {
            if (!(e instanceof DOMException && e.name === 'SecurityError')) throw e;
            send('storage denied');
        }
        const entry = document.createElement('script');
        entry.onload = () => { if (!rejected) send('loaded'); };
        entry.onerror = fail;
        entry.src = '/ui/render.bundle.js';
        document.body.appendChild(entry);
    } catch (error) {
        fail();
        throw error;
    }
}, {once:true});
"""

private class Resource(val mime: String, val bytes: ByteArray)
private val headers = mapOf("X-Content-Type-Options" to "nosniff", "Cache-Control" to "no-store")

internal class LocalResources(private val guest: GuestLease) {
    val origin = "https://" + UUID.randomUUID() + ".invalid"
    private val files = ConcurrentHashMap<String, Resource>()

    init {
        // Paths have already matched the Registry ASCII allowlist. The signed
        // policy is the response CSP; a second policy only tightens isolation.
        val html = buildString {
            append("""<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">""")
            append("""<meta http-equiv="Content-Security-Policy" content="worker-src 'none'; child-src 'none'; frame-src 'none'; object-src 'none'">""")
            append("""<script src="/boot.js"></script>""")
            for ((path, bytes) in guest.script.files) {
                val mime = when {
                    path == "ui/render.bundle.js" -> "application/javascript"
                    path == "ui/render.css" -> {
                        append("""<link rel="stylesheet" href="/$path">""")
                        "text/css"
                    }
                    path.endsWith(".bmp") -> {
                        append("""<img hidden src="/$path">""")
                        "image/bmp"
                    }
                    else -> error("Unexpected verified resource")
                }
                files["$origin/$path"] = Resource(mime, bytes)
            }
            append("""<div id="view"></div>""")
        }
        // WebView requests the site's icon independently of the bundle. A
        // null stream reports a resource failure even for this implicit GET.
        files["$origin/favicon.ico"] = Resource("image/x-icon", byteArrayOf())
        files["$origin/"] = Resource("text/html", html.encodeToByteArray())
        files["$origin/boot.js"] = Resource("application/javascript", BOOT.encodeToByteArray())
    }

    fun close() = files.clear()

    fun read(method: String, url: String, main: Boolean): WebResourceResponse {
        val document = url == "$origin/"
        val resource = if (guest.active && method == "GET" && main == document) files.remove(url) else null
        if (resource == null || !guest.active) {
            return WebResourceResponse("text/plain", "UTF-8", 403, "Forbidden", headers, null)
        }
        if (url == "$origin/favicon.ico") {
            return WebResourceResponse(resource.mime, null, 204, "No Content", headers, resource.bytes.inputStream())
        }
        val responseHeaders = if (document) headers + ("Content-Security-Policy" to guest.script.csp) else headers
        return WebResourceResponse(resource.mime, if (resource.mime == "image/bmp") null else "UTF-8",
            200, "OK", responseHeaders, resource.bytes.inputStream())
    }
}

@Composable
internal fun SurfaceWebView(guest: GuestLease, result: (GuestLease, String?) -> Unit) {
    AndroidView(modifier = Modifier.fillMaxWidth().height(60.dp),
        factory = { context ->
            val frame = FrameLayout(context)
            if (guest.active) {
                if (WebView.getCurrentWebViewPackage() == null) {
                    frame.post { result(guest, "WebView unavailable") }
                } else {
                    mount(frame, guest, result)
                }
            }
            frame
        },
        onRelease = { guest.revoke() })
}

private fun mount(frame: FrameLayout, guest: GuestLease, result: (GuestLease, String?) -> Unit) {
    val source = LocalResources(guest)
    val view = WebView(frame.context)
    var port: WebMessagePort? = null
    var loaded = false
    var diagnostic = ""
    fun fail(reason: String) {
        // Dismantle outside the WebView callback. Ignore only an already-retired view.
        frame.post { if (guest.active) result(guest, reason) }
    }
    guest.release = {
        source.close()
        frame.removeView(view)
        // Preserve both a channel failure and any native teardown failure.
        try {
            port?.close()
        } catch (error: Throwable) {
            try { view.destroy() } catch (cleanup: Throwable) {
                if (error !== cleanup) error.addSuppressed(cleanup)
            }
            throw error
        }
        view.destroy()
    }
    view.apply {
        isSaveEnabled = false
        importantForAutofill = View.IMPORTANT_FOR_AUTOFILL_NO_EXCLUDE_DESCENDANTS
        with(settings) {
            allowFileAccess = false
            allowContentAccess = false
            blockNetworkLoads = true
            cacheMode = WebSettings.LOAD_NO_CACHE
            domStorageEnabled = false
            javaScriptCanOpenWindowsAutomatically = false
            setSupportMultipleWindows(false)
            javaScriptEnabled = true
        }
        CookieManager.getInstance().setAcceptThirdPartyCookies(this, false)
        setDownloadListener { _, _, _, _, _ -> fail("download denied") }
        webChromeClient = object : WebChromeClient() {
            override fun onConsoleMessage(message: ConsoleMessage): Boolean {
                if (message.messageLevel() == ConsoleMessage.MessageLevel.ERROR) fail("script error$diagnostic ${message.lineNumber()}")
                return true // Guest text is never logged.
            }

            override fun onPermissionRequest(request: PermissionRequest) {
                request.deny()
                fail("permission denied")
            }

            override fun onJsAlert(v: WebView, url: String, text: String, dialog: JsResult): Boolean {
                dialog.cancel()
                fail("dialog denied")
                return true
            }

            override fun onJsConfirm(v: WebView, url: String, text: String, dialog: JsResult) =
                onJsAlert(v, url, text, dialog)

            override fun onJsPrompt(v: WebView, url: String, text: String, value: String?, dialog: JsPromptResult) =
                onJsAlert(v, url, text, dialog)
        }
        webViewClient = object : WebViewClient() {
            override fun shouldOverrideUrlLoading(v: WebView, request: WebResourceRequest): Boolean {
                fail("navigation denied")
                return true
            }

            override fun shouldInterceptRequest(v: WebView, request: WebResourceRequest) =
                source.read(request.method, request.url.toString(), request.isForMainFrame)

            override fun onReceivedError(v: WebView, request: WebResourceRequest, error: WebResourceError) =
                fail("resource error ${error.errorCode}")

            override fun onRenderProcessGone(v: WebView, detail: RenderProcessGoneDetail): Boolean {
                fail("renderer stopped")
                return true
            }

            override fun onPageFinished(v: WebView, url: String) {
                if (!guest.active) return
                if (port != null || url != source.origin + "/" || v.url != url) {
                    fail("document identity")
                    return
                }
                val pair = v.createWebMessageChannel()
                port = pair[0]
                pair[0].setWebMessageCallback(object : WebMessagePort.WebMessageCallback() {
                    override fun onMessage(p: WebMessagePort, message: WebMessage) {
                        if (!guest.active) return
                        if (p !== port || loaded || !message.ports.isNullOrEmpty()) {
                            fail("invalid channel: same=${p === port} loaded=$loaded")
                            return
                        }
                        val value = message.data.orEmpty()
                        if (value in setOf("local missing", "session missing", "storage denied")) {
                            diagnostic += " $value"
                            return
                        }
                        if (value != "loaded") {
                            fail("guest rejected$diagnostic " + value.takeIf { Regex("line [0-9]{1,3} (type|other)|image|style|failed").matches(it) })
                            return
                        }
                        loaded = true
                        result(guest, null)
                    }
                })
                v.postWebMessage(WebMessage("attach", arrayOf(pair[1])), Uri.parse(source.origin))
            }
        }
        frame.addView(this)
        loadUrl(source.origin + "/")
    }
}
