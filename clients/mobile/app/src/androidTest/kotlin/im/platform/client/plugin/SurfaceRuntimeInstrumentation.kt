package im.platform.client.plugin

import android.app.Activity
import android.app.Instrumentation
import android.content.Context
import android.content.Intent
import android.graphics.Bitmap
import android.graphics.Rect
import android.view.InputDevice
import android.view.MotionEvent
import android.view.inspector.WindowInspector
import im.platform.client.ui.i18n.translate
import android.os.Build
import android.os.Bundle
import android.os.SystemClock
import android.view.View
import android.view.ViewGroup
import android.view.accessibility.AccessibilityNodeInfo
import android.view.inputmethod.InputMethodManager
import android.webkit.CookieManager
import android.webkit.WebView
import androidx.lifecycle.ViewModelProvider
import im.platform.client.MainActivity
import im.platform.client.ui.Appearance
import im.platform.client.ui.UiRefFixtureTrust
import im.platform.client.ui.WorkspaceViewModel
import java.io.File
import java.security.MessageDigest
import java.util.Base64
import java.util.concurrent.FutureTask
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.withTimeoutOrNull
import org.json.JSONArray
import org.json.JSONObject

/** Only for disposable emulators. The coordinator owns the HTTPS fixture,
 * group changes, adb reverse and installed package identity checks. */
class SurfaceRuntimeInstrumentation : Instrumentation() {
    private lateinit var args: Bundle
    private lateinit var runId: String
    private lateinit var group: String
    private lateinit var output: File
    private lateinit var activity: MainActivity
    private lateinit var vm: WorkspaceViewModel
    private val shots = JSONArray()
    private val observations = JSONArray()
    private var actor = ""
    private val taps = JSONArray()
    private val fix get() = args.getString("mode") == "fix"

    override fun onCreate(arguments: Bundle?) {
        super.onCreate(arguments)
        args = checkNotNull(arguments)
        start()
    }

    private fun await(step: String, done: () -> Boolean) {
        val end = SystemClock.elapsedRealtime() + 45000
        while (!done()) {
            check(SystemClock.elapsedRealtime() < end) {
                "Timed out at $step. " + if (::vm.isInitialized)
                    "connection=${vm.state.value.connection}, sync=${vm.state.value.sync}, panel=${vm.panel.value.status}, revision=${vm.panel.value.revision}"
                else "Waiting for activity"
            }
            Thread.sleep(60)
        }
    }

    private fun <T> main(block: () -> T): T {
        val task = FutureTask<T> { block() }
        runOnMainSync(task)
        return task.get()
    }

    private fun root(): AccessibilityNodeInfo? {
        uiAutomation.clearCache()
        return uiAutomation.rootInActiveWindow
    }

    private fun find(node: AccessibilityNodeInfo?, match: (AccessibilityNodeInfo) -> Boolean): AccessibilityNodeInfo? {
        node ?: return null
        if (node.isVisibleToUser && match(node)) return node
        for (i in 0 until node.childCount) find(node.getChild(i), match)?.let { return it }
        return null
    }

    private fun control(label: String): AccessibilityNodeInfo? = find(root()) {
        it.text?.toString() == label || it.contentDescription?.toString() == label
    }

    private fun click(label: String) {
        await("action $label") {
            var node = control(label)
            while (node != null && !node.isClickable) node = node.parent
            if (node == null && (label == "Sign out" || label == "Refresh session")) {
                find(root()) { it.isScrollable && it.performAction(AccessibilityNodeInfo.ACTION_SCROLL_FORWARD) }
            }
            node != null && node.isEnabled && node.performAction(AccessibilityNodeInfo.ACTION_CLICK)
        }
        waitForIdleSync()
        Thread.sleep(240)
    }

    private fun fill(secret: Boolean, value: String) {
        await("login field") {
            val edit = find(root()) { it.isEditable && it.isEnabled && it.isPassword == secret }
            edit?.performAction(AccessibilityNodeInfo.ACTION_SET_TEXT, Bundle().apply {
                putCharSequence(AccessibilityNodeInfo.ACTION_ARGUMENT_SET_TEXT_CHARSEQUENCE, value)
            }) == true
        }
        waitForIdleSync()
    }

    private fun login(key: String, account: JSONObject) {
        actor = key
        fill(false, account.getString("username"))
        fill(true, account.getString("password"))
        main {
            (activity.getSystemService(Context.INPUT_METHOD_SERVICE) as InputMethodManager)
                .hideSoftInputFromWindow(activity.window.decorView.windowToken, 0)
        }
        click("Sign in")
        await("login $key") {
            val s = vm.state.value
            s.session?.userId == account.getString("userId") && s.connection == "ready" &&
                s.groups.any { it.conversationId == group } && !s.busy
        }
        if (control("Conversation " + group.take(8)) == null) click("Chat")
        openGroup()
    }

    private fun openGroup() {
        click("Conversation " + group.take(8))
        await("open group") { vm.state.value.selected == group }
    }

    private fun messages() {
        await("continuous history") {
            val rows = vm.state.value.messages
            rows.size == 2 && rows[0][2] == "Field notes · 09:30" && rows[1][2] == "See you by the river." &&
                rows.map { it[5] } == listOf("1", "2") && rows.all { it[3] == "SENT" && !it[4].isNullOrBlank() }
        }
    }

    private fun step(name: String) {
        val request = File(targetContext.filesDir, "$name.request")
        val ready = File(targetContext.filesDir, "$name.ready")
        check(!request.exists() && !ready.exists())
        val pending = File(targetContext.filesDir, "$name.pending")
        check(pending.createNewFile())
        pending.writeText(runId)
        check(pending.renameTo(request))
        await("external step $name") { ready.exists() }
        check(ready.readText() == runId)
        check(request.delete() && ready.delete())
    }

    private fun views(parent: View): List<WebView> = when (parent) {
        is WebView -> listOf(parent)
        is ViewGroup -> (0 until parent.childCount).flatMap { views(parent.getChildAt(it)) }
        else -> emptyList()
    }

    private fun verifyView() {
        val guest = vm.poll.value?.guest ?: vm.panel.value.guest
        main {
            val live = WindowInspector.getGlobalWindowViews().flatMap(::views)
            if (guest == null) {
                check(live.isEmpty())
                return@main
            }
            val view = live.single()
            check((view.rootView !== activity.window.decorView) == (vm.poll.value?.guest != null))
            check(guest.script.files.keys.all { it.startsWith("ui/") })
            check(guest.active && view.isShown && view.width > 0 && view.height > 0)
            check(view.url?.matches(Regex("https://[a-f0-9-]{36}[.]invalid/")) == true)
            val cookies = CookieManager.getInstance()
            check(!cookies.acceptThirdPartyCookies(view) && cookies.getCookie(view.url).isNullOrEmpty())
            val settings = view.settings
            check(settings.blockNetworkLoads && !settings.allowFileAccess && !settings.allowContentAccess &&
                !settings.domStorageEnabled && !settings.javaScriptCanOpenWindowsAutomatically &&
                !settings.supportMultipleWindows() && settings.javaScriptEnabled)
            observations.put(JSONObject().put("document", view.url).put("networkBlocked", settings.blockNetworkLoads)
                .put("thirdPartyCookies", cookies.acceptThirdPartyCookies(view))
                .put("file", settings.allowFileAccess).put("content", settings.allowContentAccess)
                .put("domStorage", settings.domStorageEnabled).put("csp", guest.script.csp)
                .put("files", JSONObject(guest.script.files.mapValues { hash(it.value) })))
        }
    }

    private fun hash(bytes: ByteArray) = MessageDigest.getInstance("SHA-256").digest(bytes)
        .joinToString("") { "%02x".format(it.toInt() and 255) }

    private fun capture(name: String, reason: String, revision: Long?, action: String) {
        await(name) { vm.panel.value.status == reason && (revision == null || vm.panel.value.revision == revision) }
        waitForIdleSync()
        Thread.sleep(350)
        verifyView()
        val panel = vm.panel.value
        val s = vm.state.value
        val poll = vm.poll.value
        val detail = vm.detail.value
        val data = poll?.view?.data
        val selection = data?.selection ?: panel.selection
        check(panel.status == reason && s.selected == group)
        if (fix) check(s.connection == "ready" && s.sync != "failed")
        val image = checkNotNull(uiAutomation.takeScreenshot())
        val file = File(output, "$name.png")
        try {
            file.outputStream().use { check(image.compress(Bitmap.CompressFormat.PNG, 100, it)) }
            check(vm.panel.value.status == reason)
            shots.put(JSONObject().put("path", file.name).put("sha256", hash(file.readBytes()))
                .put("width", image.width).put("height", image.height).put("actor", actor)
                .put("conversationId", s.selected).put("messages", s.messages.size)
                .put("action", action).put("connection", s.connection).put("locale", s.language)
                .put("theme", s.appearance.theme).put("fontSize", s.appearance.fontSize)
                .put("density", s.appearance.density).put("revision", data?.revision ?: panel.revision ?: JSONObject.NULL)
                .put("reason", if (poll?.loaded == true) "custom" else panel.status).put("default", panel.explicitDefault)
                .put("version", selection?.version).put("packageHash", selection?.packageHash)
                .put("slot", if (data == null) "conversation_surface" else "message_renderer")
                .put("message", detail?.message?.id).put("originalVersion", detail?.plugin?.version)
                .put("renderer", detail?.plugin?.renderer).put("history", detail?.status)
                .put("pollFailure", poll?.failure).put("awaitingVote", poll?.awaitingVote)
                .put("ownVote", data?.ownVote)
                .put("canVote", data?.canVote).put("counts", data?.counts?.let { JSONArray(it) })
                .put("voteState", poll?.view?.state).put("touches", taps.length()))
            if (fix) File(output, "frames.json").writeText(shots.toString(2) + "\n")
        } finally {
            image.recycle()
        }
    }

    private fun reportRendererFailure() {
        // Exercise the real lease failure callback. This does not crash WebView.
        main {
            val guest = checkNotNull(vm.panel.value.guest)
            vm.guestResult(guest, "renderer stopped")
            check(!guest.active && guest.release == null && vm.panel.value.guest == null)
            check(vm.panel.value.status == "renderer stopped")
        }
    }

    private fun labels(key: String) = translate(vm.state.value.language, key)

    private fun scrollForward(): Boolean {
        val moved = find(root()) {
            it.isScrollable && it.performAction(AccessibilityNodeInfo.ACTION_SCROLL_FORWARD)
        } != null
        waitForIdleSync()
        Thread.sleep(350)
        return moved
    }

    private fun reveal(label: String) {
        repeat(8) {
            if (control(label) != null) return
            if (!scrollForward()) return@repeat
        }
        check(control(label) != null) { "Control not visible: $label" }
    }

    private fun sendMessage(text: String, expected: List<String>) {
        fill(false, text)
        await("composer") { find(root()) { it.isEditable && it.text?.toString() == text } != null }
        main {
            (activity.getSystemService(Context.INPUT_METHOD_SERVICE) as InputMethodManager)
                .hideSoftInputFromWindow(activity.window.decorView.windowToken, 0)
        }
        click(labels("chat.send"))
        await("committed row ${expected.size}") {
            val rows = vm.state.value.messages
            rows.map { it[2] } == expected && rows.withIndex().all { (n, r) ->
                r[3] == "SENT" && r[4] != null && r[5] == (n + 1).toString()
            }
        }
        reveal(expected.last())
    }

    // Dispatch one touch pair to the actual, enabled Compose control, never to
    // accessible text drawn by the guest or directly to a ViewModel callback.
    private fun touch(label: String) {
        reveal(label)
        var node = checkNotNull(control(label))
        while (!node.isClickable) node = checkNotNull(node.parent)
        check(node.isEnabled && node.isVisibleToUser)
        val rect = Rect().also { node.getBoundsInScreen(it) }
        val x = rect.centerX()
        val y = rect.centerY()
        check(!rect.isEmpty)
        main {
            val view = WindowInspector.getGlobalWindowViews().flatMap(::views).single()
            check(vm.poll.value?.guest?.active == true && view.rootView !== activity.window.decorView)
            val guest = IntArray(2)
            view.getLocationOnScreen(guest)
            check(!Rect(guest[0], guest[1], guest[0]+view.width, guest[1]+view.height).contains(x, y))
        }
        val start = SystemClock.uptimeMillis()
        for (action in listOf(MotionEvent.ACTION_DOWN, MotionEvent.ACTION_UP)) {
            val event = MotionEvent.obtain(start, SystemClock.uptimeMillis(), action, x.toFloat(), y.toFloat(), 0)
            try {
                event.source = InputDevice.SOURCE_TOUCHSCREEN
                check(uiAutomation.injectInputEvent(event, true))
            } finally {
                event.recycle()
            }
            Thread.sleep(90)
        }
        waitForIdleSync()
        taps.put(JSONObject().put("control", label).put("x", x).put("y", y))
    }

    private fun openPoll(mid: String, input: JSONObject, counted: Boolean) {
        val old = checkNotNull(vm.panel.value.guest)
        val fallback = "午餐 · 米饭 / 面条"
        reveal(fallback)
        val details = labels("history.details")
        await("last message details") {
            val rect = Rect()
            val text = control(fallback)
            text?.getBoundsInScreen(rect)
            var button = if (text == null) null else find(root()) {
                val bounds = Rect()
                it.getBoundsInScreen(bounds)
                it.text?.toString() == details && bounds.centerY() > rect.bottom
            }
            if (button == null) {
                scrollForward()
                false
            } else {
                while (button != null && !button.isClickable) button = button.parent
                button != null && button.isEnabled && button.performAction(AccessibilityNodeInfo.ACTION_CLICK)
            }
        }
        await("message renderer") {
            val poll = vm.poll.value
            check(poll?.failure == null) { "Poll: ${poll?.failure}" }
            poll?.loaded == true
        }
        check(!old.active && old.release == null && vm.panel.value.guest == null)
        val detail = checkNotNull(vm.detail.value)
        check(detail.message.id == mid && detail.message.seq == 5L && detail.message.text == fallback)
        val info = input.getJSONObject("packages").getJSONObject("poll")
        val ref = checkNotNull(detail.plugin)
        check(ref.id == info.getString("pluginId") && ref.version == "1.0.0" && ref.renderer == info.getString("rendererHash"))
        val view = checkNotNull(vm.poll.value?.view)
        check(view.state == "ready" && view.choice == null && view.data.canVote != counted)
        check(view.data.options == listOf("米饭", "面条") && view.data.revision == 1L)
        check(view.data.selection.packageHash == info.getString("packageHash") && view.data.selection.purpose == "TEST")
        check(view.data.ownVote == (if (counted) "COUNTED" else "NONE"))
        check(view.data.counts == listOf(0L, if (counted) 1L else 0L))
        await("trusted status") { control(labels(if (counted) "poll.counted" else "poll.choose")) != null }
    }

    private fun runFix(input: JSONObject) {
        fun region(name: String, reason: String, rev: Long, plugin: String? = null) {
            capture(name, reason, rev, name.substringAfter('-'))
            if (plugin != null) check(vm.panel.value.selection?.packageHash ==
                input.getJSONObject("packages").getJSONObject(plugin).getString("packageHash"))
        }
        fun pollFrame(name: String) {
            check(vm.poll.value?.loaded == true && vm.poll.value?.guest?.active == true)
            capture(name, "offline", null, name.substringAfter('-'))
        }
        region("01-empty", "no selection", 0)
        step("declarative")
        region("02-declarative", "declarative", 1, "declarative")
        check(control("Field notes") != null && control("Morning walk") != null)
        step("custom")
        region("03-custom", "custom", 2, "custom")
        val original = checkNotNull(vm.panel.value.guest)
        click("Default view")
        region("04-default", "local default", 2)
        check(!original.active && original.release == null)
        click("Follow group")
        await("follow") { vm.panel.value.status == "custom" }
        val restored = checkNotNull(vm.panel.value.guest)
        step("revoke")
        region("05-revoked", "no selection", 2)
        check(!restored.active && restored.release == null)
        step("restore")
        await("restore") { vm.panel.value.status == "custom" }
        val texts = listOf("Morning walk.", "/echo Hello", "Echo: Hello", "/poll 午餐", "午餐 · 米饭 / 面条")
        sendMessage(texts[0], texts.take(1))
        region("06-restored", "custom", 2, "custom")
        step("echo")
        await("echo") { vm.panel.value.status == "custom" && vm.panel.value.revision == 3L }
        sendMessage(texts[1], texts.take(3))
        region("07-echo", "custom", 3, "echo")
        step("poll")
        sendMessage(texts[3], texts)
        region("08-fallback", "custom", 3, "echo")
        val mid = checkNotNull(vm.state.value.messages.last()[4])
        openPoll(mid, input, false)
        pollFrame("09-poll")
        touch("面条")
        await("option") { vm.poll.value?.view?.choice == 1 }
        reveal(labels("poll.confirm"))
        step("selected")
        pollFrame("10-selected")
        val selectedGuest = checkNotNull(vm.poll.value?.guest)
        val selectedDetail = checkNotNull(vm.detail.value)
        touch(labels("poll.confirm"))
        if (input.has("damageReceipt") && input.getBoolean("damageReceipt")) {
            await("incomplete vote receipt") {
                vm.poll.value?.failure == "schema" && vm.panel.value.status == "custom" &&
                    control("Vote unconfirmed") != null
            }
            val failed = checkNotNull(vm.poll.value)
            check(failed.awaitingVote && !failed.loaded && failed.guest == null && failed.view == null)
            check(!selectedGuest.active && selectedGuest.release == null && vm.detail.value == selectedDetail)
            val ref = checkNotNull(selectedDetail.plugin)
            check(control(selectedDetail.message.text) != null && control(ref.version) != null && control(ref.renderer) != null)
            check(listOf("米饭", "面条", "✓ 面条", labels("poll.confirm"), labels("poll.retry")).none { control(it) != null })
            region("10b-unconfirmed", "custom", 3, "echo")
            step("counted")
            click(labels("window.close"))
            await("dismiss unconfirmed") { vm.detail.value == null && vm.panel.value.status == "custom" }
            openPoll(mid, input, true)
        } else {
            await("counted") {
                val view = vm.poll.value?.view
                check(vm.poll.value?.failure == null) { "Vote: ${vm.poll.value?.failure}" }
                view?.data?.ownVote == "COUNTED" && view.data.counts == listOf(0L, 1L) && !view.data.canVote
            }
            step("counted")
        }
        check(control(labels("poll.confirm")) == null)
        pollFrame("11-counted")
        fun revoke(stepName: String, name: String) {
            val prior = checkNotNull(vm.poll.value?.guest)
            val detail = checkNotNull(vm.detail.value)
            step(stepName)
            await(stepName) { vm.poll.value?.failure == "poll HTTP 403" && vm.panel.value.status == "custom" }
            check(!prior.active && prior.release == null && vm.detail.value == detail)
            check(vm.poll.value?.view == null && vm.poll.value?.guest == null && control("面条") == null)
            region(name, "custom", 3, "echo")
            reveal(checkNotNull(detail.plugin).renderer)
            region(name + "-reference", "custom", 3, "echo")
            click(labels("window.close"))
            await("return to echo") { vm.detail.value == null && vm.panel.value.status == "custom" }
        }
        revoke("withdraw", "12-withdrawn")
        step("restoreVote")
        openPoll(mid, input, true)
        pollFrame("13-vote-restored")
        fun theme(value: Appearance, language: String, name: String) {
            val old = checkNotNull(vm.poll.value?.guest)
            click(labels("poll.close"))
            await("dismiss poll") { vm.panel.value.status == "custom" && !old.active && old.release == null }
            main { vm.appearance(value); vm.language(language) }
            waitForIdleSync()
            Thread.sleep(500)
            openPoll(mid, input, true)
            pollFrame(name)
        }
        theme(Appearance("cold", 14, .8f), "zh-CN", "14-cold-min")
        theme(Appearance("warm", 22, 1.2f), "ja-JP", "15-warm-max")
        theme(Appearance("warm", 16, 1f), "en", "16-warm")
        revoke("upgrade", "17-upgraded")
        check(vm.state.value.messages.map { it[2] } == texts)
        click("Back to chats")
        click("Settings")
        click("Sign out")
        await("logout") { vm.state.value.session == null && !vm.state.value.busy }
    }

    private fun exercise(input: JSONObject) {
        group = input.getString("conversationId")
        activity = startActivitySync(Intent(targetContext, MainActivity::class.java)
            .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)) as MainActivity
        // The emulator's task snapshot writer crashes on Activity teardown.
        // Only the test Activity opts out of Recents thumbnails. UI Automation
        // still captures the real workspace before the activity is finished.
        main { activity.setRecentsScreenshotEnabled(false) }
        waitForIdleSync()
        await("workspace") { main { activity.viewModelStore.keys().any { it.endsWith("WorkspaceViewModel") } } }
        vm = main { ViewModelProvider(activity)[WorkspaceViewModel::class.java] }
        login("A", input.getJSONObject("A"))
        if (fix) return runFix(input)
        messages()
        val rows = vm.state.value.messages
        capture("01-default", "no selection", 0, "A opens the group from Chat")
        click("Message details")
        await("old plugin") { vm.detail.value?.status == "plugin" }
        val ref = checkNotNull(vm.detail.value?.plugin)
        val old = context.assets.open("registry/surface-v2.1.json").bufferedReader().use {
            JSONObject(it.readText()).getJSONArray("positive").getJSONObject(1).getJSONObject("receipt")
        }
        check(ref.id == old.getString("pluginId") && ref.version == old.getString("version") &&
            ref.renderer == old.getString("rendererHash") && vm.detail.value!!.message.id == rows[0][4])
        capture("02-history", "no selection", 0, "Read original plugin reference for seq 1")
        click("Close")
        click("Back to chats")
        step("declarative")
        openGroup()
        capture("03-loading", "checking", null, "Reopen during the controlled database wait")
        capture("04-declarative", "declarative", 1, "Owner selects the signed text stack")
        check(control("Field notes") != null && control("Morning walk") != null)
        step("custom")
        capture("05-custom", "custom", 2, "Owner selects classic script and signed resources")
        val original = checkNotNull(vm.panel.value.guest)
        click("Default view")
        capture("06-local", "local default", 2, "Use the host default on this device")
        check(!original.active && original.release == null)
        val prior = checkNotNull(vm.state.value.session)
        click("Back to chats")
        click("Settings")
        click("Refresh session")
        await("same session refresh") {
            val s = vm.state.value
            !s.busy && s.connection == "ready" && s.session != null && s.session.accessToken != prior.accessToken
        }
        val renewed = checkNotNull(vm.state.value.session)
        check(renewed.userId == prior.userId && renewed.sessionId == prior.sessionId &&
            renewed.sessionEpoch == prior.sessionEpoch)
        click("Chat")
        openGroup()
        messages()
        capture("06b-refreshed", "local default", 2, "Refresh session in Settings and reopen the group")
        check(vm.panel.value.explicitDefault && vm.panel.value.guest == null && vm.panel.value.content == null)
        check(vm.state.value.messages == rows)
        click("Follow group")
        await("follow group") { vm.panel.value.status == "custom" }
        val granted = checkNotNull(vm.panel.value.guest)
        step("revoke")
        capture("07-revoked", "no selection", 2, "Remove A's Registry grant without a revision change")
        check(!granted.active && granted.release == null && vm.state.value.messages == rows)
        step("restore")
        await("restored") { vm.panel.value.status == "custom" && vm.panel.value.revision == 2L }
        val restored = checkNotNull(vm.panel.value.guest)
        main { vm.disconnect() }
        step("disconnect")
        await("offline") { vm.state.value.connection == "offline" }
        capture("08-offline", "offline", null, "Disconnect WSS and remove the owned reverse mapping")
        check(!restored.active && restored.release == null && vm.state.value.messages == rows)
        step("reconnect")
        click("Reconnect")
        capture("09-reconnected", "custom", 2, "Restore mapping and reconnect through Chat")
        reportRendererFailure()
        capture("09b-failed", "renderer stopped", 2, "Inject one renderer failure callback on the current lease")
        capture("09c-recovered", "custom", 2, "Wait for periodic recheck with no navigation or group update")
        step("reject")
        await("module denied") { vm.panel.value.revision == 3L &&
            vm.panel.value.status in setOf("script error", "guest rejected") }
        capture("10-rejected", vm.panel.value.status, 3, "Original module entry rejected by classic-script loader")
        step("customAgain")
        await("custom again") { vm.panel.value.status == "custom" && vm.panel.value.revision == 4L }
        main { vm.appearance(Appearance("cold", 14, .8f)) }
        capture("11-cold-min", "custom", 4, "Cold AI minimum size and spacing")
        main { vm.appearance(Appearance("warm", 22, 1.2f)) }
        capture("12-warm-max", "custom", 4, "Warm Creative maximum size and spacing")
        main { vm.appearance(Appearance("warm", 16, 1f)) }
        capture("13-warm", "custom", 4, "Warm Creative standard typography")
        check(vm.state.value.messages == rows)
        val previous = checkNotNull(vm.panel.value.guest)
        click("Back to chats")
        check(!previous.active && previous.release == null && vm.detail.value == null)
        openGroup()
        await("leave during failure") { vm.panel.value.status == "custom" }
        reportRendererFailure()
        click("Back to chats")
        // No panel may reopen in the conversation list, even after a full poll.
        runBlocking {
            check(withTimeoutOrNull(12000) { vm.panel.first { it.group.isNotEmpty() } } == null)
        }
        verifyView()
        openGroup()
        await("before sign out") { vm.panel.value.status == "custom" }
        click("Default view")
        await("opt out before sign out") { vm.panel.value.status == "local default" }
        click("Back to chats")
        click("Settings")
        click("Sign out")
        await("logout") { vm.state.value.session == null && !vm.state.value.busy }
        login("B", input.getJSONObject("B"))
        messages()
        capture("14-account", "no selection", 4, "B opens the same group without a Registry grant")
        check(vm.panel.value.guest == null && !vm.panel.value.explicitDefault)
        click("Message details")
        await("independent history eligibility") { vm.detail.value?.plugin == ref }
        capture("15-account-history", "no selection", 4, "B can still read the original historical reference")
        click("Close")
        main { vm.appearance(Appearance()) }
        click("Back to chats")
        click("Settings")
        click("Sign out")
        await("end") { vm.state.value.session == null && !vm.state.value.busy }
    }

    // The disposable verifier can also take fixture_tls.packages() without
    // running the independent, online Chat scenario or modifying its fixtures.
    private fun checkSamples(result: Bundle) {
        val file = File(targetContext.filesDir, "fix-samples.json")
        val inputs = JSONObject(file.readText())
        check(file.delete())
        for (name in listOf("declarative", "custom", "echo", "poll", "upgrade")) {
            val input = inputs.getJSONObject(name)
            val pkg = input.getJSONObject("package")
            val m = pkg.getJSONObject("manifest")
            val message = name == "poll" || name == "upgrade"
            val selected = Selection(m.getString("pluginId"), m.getString("version"),
                if (message) "TEST" else "PUBLIC", input.getString("packageHash"))
            val files = pkg.getJSONArray("files")
            val renderer = if (message) (0 until files.length()).map { files.getJSONObject(it) }
                .single { it.getString("role") == "RENDERER" }.getString("sha256") else null
            val checked = preflight(selected, input.getString("requestId"), input.toString().encodeToByteArray(), renderer)
            if (name == "declarative") check(checked is CheckedContent.Stack)
            else check(checked is CheckedContent.Script && checked.files.keys.all { it.startsWith("ui/") })
            result.putString(name, selected.packageHash)
        }
    }

    override fun onStart() {
        val result = Bundle()
        val input = File(targetContext.filesDir, "surface.json")
        val ca = File("/data/data/im.platform.client/files/ui-ref-ca.der")
        var created = false
        var failure: Throwable? = null
        val verifierOnly = args.getString("mode") == "verifier"
        try {
            val signature = checkSurfaces(context)
            result.putString("ed25519", signature)
            if (verifierOnly && args.getString("samples") == "fix") checkSamples(result)
            if (!verifierOnly) {
                check(signature == "verified")
                runId = checkNotNull(args.getString("runId"))
                require(runId.matches(Regex("[A-Za-z0-9-]{1,64}")))
                output = File(targetContext.getExternalFilesDir(null), "surface-runtime/$runId")
                check(output.mkdirs())
                val data = JSONObject(input.readText())
                check(input.delete())
                check(ca.createNewFile())
                created = true
                ca.writeBytes(Base64.getDecoder().decode(data.getString("caDer")))
                val trust = UiRefFixtureTrust.install(ca.path, data.getString("caSha256"))
                trust.use { exercise(data) }
                check(trust.restorationProof != null)
                val manifest = JSONObject().put("task", if (fix) "LOOP1-PLUGIN-FIX-001" else "LOOP1-PLUGIN-UI-001")
                    .put("touches", taps)
                    .put("sourceSHA", checkNotNull(args.getString("sourceSHA")))
                    .put("api", Build.VERSION.SDK_INT).put("build", Build.FINGERPRINT)
                    .put("webView", WebView.getCurrentWebViewPackage()?.versionName)
                    .put("trustRestored", true).put("screenshots", shots).put("isolatedViews", observations)
                File(output, "manifest.json").writeText(manifest.toString(2) + "\n")
            }
        } catch (e: Throwable) {
            // An instrumentation failure exits with RESULT_CANCELED, including
            // test setup, assertion or cleanup errors. Never dump login UI.
            failure = e
        } finally {
            fun cleanup(action: () -> Unit) {
                try { action() } catch (e: Throwable) {
                    val prior = failure
                    if (prior == null) failure = e else if (prior !== e) prior.addSuppressed(e)
                }
            }
            if (failure != null && fix && ::vm.isInitialized && vm.state.value.selected == group &&
                vm.state.value.session != null) cleanup {
                val image = checkNotNull(uiAutomation.takeScreenshot())
                try {
                    File(output, "diagnostic.png").outputStream().use {
                        check(image.compress(Bitmap.CompressFormat.PNG, 100, it))
                    }
                } finally {
                    image.recycle()
                }
            }
            if (::activity.isInitialized) cleanup { main { activity.finish() } }
            if (created) cleanup { check(ca.delete()) }
            if (!verifierOnly && input.exists()) cleanup { check(input.delete()) }
        }
        val error = failure
        if (error != null) {
            result.putString("result", "FAIL")
            result.putString("failure", error.stackTraceToString())
        } else result.putString("result", "PASS")
        finish(if (error == null) Activity.RESULT_OK else Activity.RESULT_CANCELED, result)
    }
}
