package im.platform.client.plugin

import android.app.Activity
import android.app.Instrumentation
import android.content.Context
import android.os.Build
import android.os.Bundle
import im.platform.client.send.Wire
import im.platform.client.send.WireFailure
import im.platform.client.ui.ApiFailure
import im.platform.client.ui.GuestLease
import im.platform.client.ui.components.pollFailureLabel
import im.platform.client.ui.i18n.translate
import im.platform.client.ui.components.LocalResources
import kotlinx.coroutines.runBlocking
import org.json.JSONObject
import java.security.KeyFactory
import java.security.MessageDigest
import java.security.NoSuchAlgorithmException
import java.security.Signature
import java.math.BigInteger
import java.util.Base64

class SurfaceChecks : Instrumentation() {
    override fun onCreate(arguments: Bundle?) {
        super.onCreate(arguments)
        start()
    }

    override fun onStart() {
        val result = Bundle()
        result.putString("ed25519", checkSurfaces(context))
        result.putString("result", "PASS")
        result.putInt("sdkInt", Build.VERSION.SDK_INT)
        finish(Activity.RESULT_OK, result)
    }
}

internal fun checkSurfaces(context: Context): String = runBlocking {
    fun fixture(path: String) = JSONObject(context.assets.open(path).bufferedReader().use { it.readText() })
    val packages = fixture("registry/surface-v2.1.json").getJSONArray("positive")
    val group = fixture("group/presentation.json")
    val conversation = group.getString("conversationId")
    val account = "10000000-0000-4000-8000-000000000001"
    val member = group.getJSONArray("reads").getJSONObject(1)
    val selected = member.getJSONObject("projection")
    val declarative = packages.getJSONObject(0).getJSONObject("request")
    val custom = packages.getJSONObject(1).getJSONObject("request")
    val supported = try {
        KeyFactory.getInstance("Ed25519")
        Signature.getInstance("Ed25519")
        true
    } catch (_: NoSuchAlgorithmException) {
        // Verify actual rejection on devices without the platform primitives.
        false
    }
    val wssRejectedNull = try {
        Wire.parse("null")
        false
    } catch (_: WireFailure) {
        true
    }
    check(wssRejectedNull)
    try {
        Wire.parseSurface(Long.MAX_VALUE.toString())
        error("Snapshot accepted an oversized revision")
    } catch (_: WireFailure) {
        // Only history admits sequences up to Long.MAX_VALUE.
    }
    val row = VisibleMessage(conversation, "50000000-0000-4000-8000-000000000001", Long.MAX_VALUE, "fallback")
    suspend fun history(change: (JSONObject) -> Unit) = readHistory(row) { path ->
        check(path.startsWith("/v1/conversations/$conversation/messages/${row.id}/plugin-history?requestId="))
        val data = JSONObject().put("conversationId", conversation).put("messageId", row.id)
            .put("requestId", path.substringAfter("?requestId=")).put("seq", row.seq)
            .put("plugin", JSONObject().put("pluginId", "legacy").put("pluginVersion", "v0")
                .put("rendererRef", "opaque value").put("fallbackText", row.text))
        change(data)
        SurfaceReply(200, data.toString().encodeToByteArray())
    }
    check(history {} == PluginReference("legacy", "v0", "opaque value"))
    check(history { it.put("plugin", JSONObject.NULL) } == null)
    suspend fun mismatch(reason: String, change: (JSONObject) -> Unit) {
        try {
            history(change)
            error("Accepted an unrelated history response")
        } catch (e: Rejected) { check(e.reason == reason) }
    }
    for (field in listOf("requestId", "conversationId", "messageId")) {
        mismatch("history identity") { it.put(field, account) }
    }
    mismatch("history identity") { it.put("seq", Long.MAX_VALUE - 1) }
    mismatch("history reference") { it.getJSONObject("plugin").put("fallbackText", "other") }
    mismatch("history reference") { it.getJSONObject("plugin").put("rendererRef", "") }
    var projection: Any = JSONObject.NULL
    var revision = 0L
    var artifact = declarative
    var downloads = 0
    var transformSnapshot: (String) -> String = { it }
    var status = 200
    var mutate: (String) -> String = { it }
    val surface = GroupSurface(account, conversation) { actor, path ->
        check(actor == account)
        val id = path.substringAfter("?requestId=").substringBefore('&')
        if (path == "/v1/groups/$conversation/presentation?requestId=$id") {
            val response = JSONObject().put("requestId", id).put("conversationId", conversation)
                .put("revision", revision).put("presentation", projection)
            SurfaceReply(200, transformSnapshot(response.toString()).encodeToByteArray())
        } else {
            val p = projection as JSONObject
            check(path == "/v1/conversations/$conversation/registry/${p.getString("pluginId")}/${p.getString("version")}" +
                "?requestId=$id&purpose=${p.getString("purpose")}&expectedHash=${p.getString("packageHash")}")
            downloads++
            val raw = JSONObject(artifact.toString()).put("requestId", id).toString()
            SurfaceReply(status, mutate(raw).encodeToByteArray())
        }
    }
    suspend fun expect(reason: String) {
        surface.refresh()
        val state = surface.state
        check(state.reason == reason && (state.content != null) == (reason == "checked")) {
            "Wanted $reason, got ${state.reason}"
        }
    }
    expect("no selection")
    check(downloads == 0 && surface.state.revision == 0L)
    revision = member.getLong("revision")
    projection = selected
    surface.chooseDefault(true)
    expect("local default")
    check(downloads == 0 && surface.state.revision == revision)
    surface.chooseDefault(false)
    transformSnapshot = { it.replace(conversation, account) }
    expect("snapshot identity")
    transformSnapshot = { it.replace("ui.conversation_surface", "ui.panel") }
    expect("grant")
    transformSnapshot = { " ".repeat(16385) }
    expect("snapshot size")
    transformSnapshot = { it }
    check(downloads == 0)
    val outcome = if (supported) "checked" else "Ed25519 unavailable"
    expect(outcome)
    if (supported) {
        val text = CheckedContent.Text("消息", "emphasis")
        check(surface.state.content == CheckedContent.Stack("column", "small", listOf(text)))
    }
    projection = group.getJSONArray("reads").getJSONObject(2).get("projection")
    expect("no selection")
    check(downloads == 1 && surface.state.revision == revision)
    projection = selected
    revision--
    expect("stale revision")
    check(downloads == 1)
    revision++
    status = 403
    expect("registry HTTP 403")
    status = 200

    suspend fun reject(reason: String, mutation: (JSONObject) -> Unit) {
        mutate = { raw ->
            val response = JSONObject(raw)
            mutation(response.getJSONObject("package"))
            response.toString()
        }
        expect(reason)
    }
    reject("api") { it.getJSONObject("manifest").put("minimumHostApi", "1.0") }
    reject("platform") { it.getJSONObject("manifest").getJSONArray("platforms").remove(2) }
    reject("permissions") { it.getJSONObject("manifest").getJSONArray("permissions").remove(1) }
    reject("entry") { it.getJSONObject("manifest").put("rendererEntry", "../view.json") }
    reject("file hash") { it.getJSONArray("payloads").getJSONObject(0).put("base64", "YQ==") }
    reject("size") { it.getJSONArray("payloads").getJSONObject(0).put("base64", "A".repeat(1398104)) }
    reject("inventory") { it.getJSONArray("files").remove(1) }
    reject("signature format") { it.put("signature", "") }
    reject(if (supported) "signature" else outcome) { it.put("signature", "A".repeat(86) + "==") }
    mutate = { raw -> raw.replaceFirst("{", "{\"request\\u0049d\":null,") }
    expect("json")
    mutate = { raw -> raw.replaceFirst(selected.getString("packageHash"), "0".repeat(64)) }
    expect("package hash")
    projection = JSONObject(selected.toString()).put("packageHash", "0".repeat(64))
    expect(if (supported) "package hash" else outcome)
    projection = selected

    // Re-hash mutated bytes so resource checks must reject them independently.
    suspend fun badResource(reason: String, index: Int, text: String) = reject(reason) {
        val bytes = text.encodeToByteArray()
        val hash = BigInteger(1, MessageDigest.getInstance("SHA-256").digest(bytes)).toString(16).padStart(64, '0')
        it.getJSONArray("files").getJSONObject(index).put("sha256", hash)
        it.getJSONArray("payloads").getJSONObject(index).put("base64", Base64.getEncoder().encodeToString(bytes))
    }
    badResource("bitmap", 0, "BM")
    badResource("text", 2, """{"component":"text","text":""}""")
    badResource("json", 2, """{"component":"text","text":"x","text":"y"}""")
    badResource("json", 2, """{"component":"text","text":"\ud800"}""")
    if (supported) {
        mutate = { raw -> projection = JSONObject.NULL; raw }
        expect("selection changed")
        check(surface.state.revision == revision)
    }
    artifact = custom
    revision++
    projection = JSONObject(selected.toString()).put("pluginId", custom.getJSONObject("package")
        .getJSONObject("manifest").getString("pluginId")).put("packageHash", custom.getString("packageHash"))
    reject("csp") { it.getJSONObject("manifest").put("csp", "default-src *") }
    reject("execution type") { it.getJSONObject("manifest").put("executionType", "BUSINESS") }
    badResource("css", 3, "@import 'unsafe';")
    badResource("renderer", 2, "   ")
    mutate = { it }
    expect(outcome)
    if (supported) {
        val script = surface.state.content as CheckedContent.Script
        check(script.files.keys == setOf("ui/render.bundle.js", "ui/render.css", "ui/assets/icon.bmp"))
        val lease = GuestLease(script)
        val resources = LocalResources(lease)
        val origin = resources.origin
        val entry = "$origin/ui/render.bundle.js"
        val icon = "$origin/favicon.ico"
        check(resources.read("GET", "$icon?q", false).statusCode == 403)
        check(resources.read("GET", "https://other.invalid/favicon.ico", false).statusCode == 403)
        check(resources.read("GET", icon, true).statusCode == 403)
        check(resources.read("POST", icon, false).statusCode == 403)
        val absent = resources.read("GET", icon, false)
        check(absent.statusCode == 204 && absent.data.use { it.read() } == -1)
        check(resources.read("GET", icon, false).statusCode == 403)
        check(resources.read("GET", "$origin/", true).responseHeaders["Content-Security-Policy"] == script.csp)
        check(resources.read("GET", "https://other.invalid/ui/render.bundle.js", false).statusCode == 403)
        check(resources.read("GET", entry, true).statusCode == 403)
        check(resources.read("POST", entry, false).statusCode == 403)
        check(resources.read("GET", "$entry?extra=1", false).statusCode == 403)
        check(resources.read("GET", "$origin/ui/assets/title.txt", false).statusCode == 403)
        check(resources.read("GET", entry, false).statusCode == 200)
        check(resources.read("GET", entry, false).statusCode == 403)
        lease.revoke()
        check(resources.read("GET", "$origin/ui/render.css", false).statusCode == 403)
        val payloads = custom.getJSONObject("package").getJSONArray("payloads")
        for (i in 0 until payloads.length()) {
            val file = payloads.getJSONObject(i)
            val path = file.getString("path")
            if (path in script.files) check(script.files.getValue(path).contentEquals(Base64.getDecoder().decode(file.getString("base64"))))
        }
        check(surface.revalidate())
        val selection = projection
        projection = JSONObject.NULL
        check(!surface.revalidate() && surface.state.content == null && surface.state.revision == revision)
        projection = selection
    }
    val defect = IllegalStateException("test transport defect")
    mutate = { throw defect }
    try {
        surface.refresh()
        error("Unexpected transport success")
    } catch (e: IllegalStateException) {
        check(e === defect && surface.state.content == null)
    }
    mutate = { raw -> surface.chooseDefault(true); raw }
    expect("local default")
    surface.chooseDefault(false)
    mutate = { raw -> surface.retire(); raw }
    expect("retired")
    val count = downloads
    expect("retired")
    check(downloads == count)
    checkPolls(row, packages.getJSONObject(2).getJSONObject("request"), fixture("registry/poll-v2.2.json"), supported)
    if (supported) "verified" else "unavailable"
}

// Signed inputs exercise Android's real verifier. Poll responses here are
// strictly controlled protocol tests, not delivery or user interaction evidence.
private suspend fun checkPolls(row: VisibleMessage, business: JSONObject, fixture: JSONObject, supported: Boolean) {
    val request = fixture.getJSONObject("request")
    val receipt = fixture.getJSONObject("receipt")
    val ref = PluginReference(receipt.getString("pluginId"), receipt.getString("version"), receipt.getString("rendererHash"))
    fun checkPair(input: JSONObject, renderer: String? = null): CheckedContent.Script {
        val m = input.getJSONObject("package").getJSONObject("manifest")
        val selected = Selection(m.getString("pluginId"), m.getString("version"), "TEST", input.getString("packageHash"))
        return preflight(selected, input.getString("requestId"), input.toString().encodeToByteArray(), renderer) as CheckedContent.Script
    }
    suspend fun reject(reason: String, operation: suspend () -> Unit) {
        try {
            operation()
            error("Expected $reason")
        } catch (error: Rejected) {
            check(error.reason == reason) { "Wanted $reason, got ${error.reason}" }
        }
    }
    reject("slots") { checkPair(request) }
    reject("slots") { checkPair(business, ref.renderer) }
    reject("renderer") { checkPair(request, "0".repeat(64)) }
    fun changed(edit: (JSONObject) -> Unit) = JSONObject(request.toString()).also { edit(it.getJSONObject("package")) }
    reject("backend") { checkPair(changed { it.getJSONArray("files").remove(0); it.getJSONArray("payloads").remove(0) }, ref.renderer) }
    reject("role") { checkPair(changed { it.getJSONArray("files").getJSONObject(0).put("role", "RESOURCE") }, ref.renderer) }
    reject("permissions") {
        checkPair(changed { it.getJSONObject("manifest").getJSONArray("permissions").remove(4) }, ref.renderer)
    }
    reject("backend") {
        checkPair(changed {
            val bytes = byteArrayOf(0, 97, 115, 109, 1, 0, 0, 0, 1, 2, 0)
            val hash = BigInteger(1, MessageDigest.getInstance("SHA-256").digest(bytes)).toString(16).padStart(64, '0')
            it.getJSONArray("files").getJSONObject(0).put("sha256", hash)
            it.getJSONArray("payloads").getJSONObject(0).put("base64", Base64.getEncoder().encodeToString(bytes))
        }, ref.renderer)
    }
    if (!supported) {
        reject("Ed25519 unavailable") { checkPair(request, ref.renderer) }
        return
    }
    for (script in listOf(checkPair(business), checkPair(fixture.getJSONObject("withSurface")), checkPair(request, ref.renderer))) {
        check(script.files.keys.all { it.startsWith("ui/") } && "ui/render.bundle.js" in script.files)
        val guest = GuestLease(script)
        val resources = LocalResources(guest)
        check(resources.read("GET", resources.origin + "/backend/plugin.wasm", false).statusCode == 403)
        guest.revoke()
        check(resources.read("GET", resources.origin + "/ui/render.bundle.js", false).statusCode == 403)
    }

    val path = "/v1/groups/${row.conversation}/messages/${row.id}/poll"
    val snapshot = JSONObject().put("conversationId", row.conversation).put("messageId", row.id)
        .put("pluginId", ref.id).put("version", ref.version).put("rendererHash", ref.renderer)
        .put("packageHash", request.getString("packageHash")).put("purpose", "TEST")
        .put("revision", 1).put("question", "Lunch?").put("options", org.json.JSONArray(listOf("Rice", "Noodles")))
        .put("counts", org.json.JSONArray(listOf(0, 0))).put("ownVote", "NONE").put("canVote", true)
    val pending = mutableMapOf<String, Ballot>()
    val sent = mutableListOf<Ballot>()
    var getStatus = 200
    var postStatus = 503
    var progressStatus = 200
    var badCount = false
    var corrupt = false
    var transport: Exception? = null
    var emptyReceipt = false
    var noProgress = false
    lateinit var polls: Polls
    fun failureText(reason: String) = translate("zh-CN", pollFailureLabel(reason, polls.awaitingVote))
    polls = Polls(row, ref, pending, { url ->
        val id = url.substringAfter("?requestId=").substringBefore('&')
        check(uuid.matches(id))
        val data = if (url == "$path?requestId=$id") snapshot else {
            check(url == "/v1/conversations/${row.conversation}/registry/${ref.id}/${ref.version}" +
                "?requestId=$id&purpose=TEST&expectedHash=" + request.getString("packageHash"))
            request
        }
        SurfaceReply(getStatus, data.put("requestId", id).toString().encodeToByteArray())
    }, { url, id, choice ->
        check(url == path && uuid.matches(id))
        sent.add(Ballot(id, choice))
        check(failureText("timeout") == "投票结果未确认")
        transport?.let { throw it }
        if (postStatus == 502) return@Polls SurfaceReply(502, byteArrayOf())
        if (emptyReceipt) return@Polls SurfaceReply(200, "{}".encodeToByteArray())
        val reply = JSONObject().put("conversationId", row.conversation).put("messageId", row.id)
            .put("requestId", if (corrupt) row.id else id).put("status", "ACCEPTED")
        if (postStatus == 200 && !corrupt && !noProgress) snapshot.put("canVote", false).put("ownVote", "ACCEPTED")
        getStatus = progressStatus
        if (badCount) snapshot.put("counts", org.json.JSONArray(listOf(0L, 9007199254740992L)))
        SurfaceReply(postStatus, reply.toString().encodeToByteArray())
    })
    check(failureText("timeout") == "互动视图加载失败")
    val original = polls.load().first.data
    check(sent.isEmpty() && original.canVote && original.counts == listOf(0L, 0L))
    snapshot.put("messageId", row.conversation)
    reject("poll identity") { polls.refresh(original) }
    snapshot.put("messageId", row.id).put("revision", 2)
    reject("authorization changed") { polls.refresh(original) }
    snapshot.put("revision", 1).put("canVote", false)
    check(!polls.vote(original, 1).data.canVote && sent.isEmpty())
    snapshot.put("canVote", true)
    reject("vote HTTP 503") { polls.vote(original, 1) }
    check(failureText("vote HTTP 503") == "投票结果未确认")
    check(polls.load().first == PollView(original, "unconfirmed", 1))
    getStatus = 403
    reject("poll HTTP 403") { polls.vote(original, 1) }
    check(sent.size == 1 && failureText("timeout") == "互动视图加载失败")
    check(failureText("poll HTTP 403") == "互动视图不可用，已保留原文。")
    getStatus = 502
    reject("poll HTTP 502") { polls.vote(original, 1) }
    check(sent.size == 1 && failureText("poll HTTP 502") == "互动视图加载失败")
    getStatus = 200
    for (status in listOf(502, 504, 204, 302, -1)) {
        postStatus = status
        reject("vote HTTP $status") { polls.vote(original, 1) }
        check(failureText("vote HTTP $status") == "投票结果未确认")
        check(polls.load().first == PollView(original, "unconfirmed", 1))
    }
    reject("poll choice") { polls.vote(original, 0) }
    val lost = java.io.IOException("dropped response")
    transport = lost
    try {
        polls.vote(original, 1)
        error("Lost response treated as success")
    } catch (error: java.io.IOException) { check(error === lost) }
    check(polls.refresh(original) == PollView(original, "unconfirmed", 1))
    val network = ApiFailure("connection_unavailable").also { it.initCause(lost) }
    transport = network
    try {
        polls.vote(original, 1)
        error("Missing connection failure")
    } catch (error: ApiFailure) {
        check(error === network && error.cause === lost && failureText(error.kind) == "投票结果未确认")
    }
    val bug = IllegalStateException("Unexpected vote failure")
    transport = bug
    try {
        polls.vote(original, 1)
        error("Missing programming error")
    } catch (error: IllegalStateException) { check(error === bug) }
    transport = null
    postStatus = 403
    reject("vote HTTP 403") { polls.vote(original, 1) }
    check(!polls.awaitingVote && failureText("vote HTTP 403") == "互动视图不可用，已保留原文。")
    postStatus = 400
    reject("vote HTTP 400") { polls.vote(original, 1) }
    check(!polls.awaitingVote && failureText("vote HTTP 400") == "互动视图加载失败")
    postStatus = 500
    reject("vote HTTP 500") { polls.vote(original, 1) }
    check(!polls.awaitingVote && failureText("vote HTTP 500") == "互动视图加载失败")
    postStatus = 200
    emptyReceipt = true
    reject("schema") { polls.vote(original, 1) }
    check(failureText("schema") == "投票结果未确认")
    emptyReceipt = false
    noProgress = true
    reject("vote progress") { polls.vote(original, 1) }
    check(failureText("vote progress") == "投票结果未确认")
    progressStatus = 502
    reject("poll HTTP 502") { polls.vote(original, 1) }
    check(failureText("poll HTTP 502") == "投票结果未确认")
    getStatus = 200
    progressStatus = 200
    badCount = true
    reject("poll count") { polls.vote(original, 1) }
    check(failureText("poll count") == "投票结果未确认")
    badCount = false
    snapshot.put("counts", org.json.JSONArray(listOf(0, 0)))
    noProgress = false
    corrupt = true
    reject("vote receipt") { polls.vote(original, 1) }
    check(failureText("vote receipt") == "投票结果未确认")
    check(polls.refresh(original).state == "unconfirmed")
    corrupt = false
    check(polls.vote(original, 1).data.ownVote == "ACCEPTED")
    check(sent.size == 18 && sent.distinct().size == 1 && pending.isEmpty())
    check(failureText("timeout") == "互动视图加载失败")
    snapshot.put("ownVote", "COUNTED").put("counts", org.json.JSONArray(listOf(0, 1)))
    check(polls.refresh(original).data.counts == listOf(0L, 1L))
    getStatus = 403
    reject("poll HTTP 403") { polls.refresh(original) }
    getStatus = 200
    snapshot.put("ownVote", "NONE").put("canVote", true)
    postStatus = 409
    check(polls.vote(original, 0).state == "conflict")
    check(polls.refresh(original).state == "conflict")
    reject("poll choice") { polls.vote(original, 1) }
    check(sent.size == 19 && !polls.awaitingVote)

    // A counted vote on reopen clears the uncertain request without resending.
    snapshot.put("ownVote", "COUNTED").put("canVote", false)
    check(polls.load().first.data.ownVote == "COUNTED" && pending.isEmpty())
    snapshot.put("ownVote", "NONE").put("canVote", true).put("counts", org.json.JSONArray(listOf(0, 0)))
    postStatus = 502
    reject("vote HTTP 502") { polls.vote(original, 1) }
    check(pending[path] == sent.last() && failureText("vote HTTP 502") == "投票结果未确认")
    snapshot.put("ownVote", "COUNTED").put("canVote", false).put("counts", org.json.JSONArray(listOf(0, 1)))
    val counted = polls.load().first.data
    check(counted.ownVote == "COUNTED" && counted.counts == listOf(0L, 1L))
    check(sent.size == 20 && pending.isEmpty())
}
