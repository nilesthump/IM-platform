package im.platform.client.plugin

import im.platform.client.send.Wire
import im.platform.client.send.WireFailure
import java.math.BigInteger
import java.nio.ByteBuffer
import java.nio.ByteOrder
import java.nio.charset.CharacterCodingException
import java.security.InvalidKeyException
import java.security.KeyFactory
import java.security.MessageDigest
import java.security.NoSuchAlgorithmException
import java.security.Signature
import java.security.SignatureException
import java.security.spec.InvalidKeySpecException
import java.security.spec.X509EncodedKeySpec
import java.util.Base64

// Only the isolated WebView adapter consumes a verified script inventory.
internal sealed interface CheckedContent {
    data class Text(val text: String, val tone: String?) : CheckedContent
    data class Stack(val direction: String, val gap: String, val children: List<Text>) : CheckedContent
    class Script(val csp: String, val files: Map<String, ByteArray>) : CheckedContent
}

internal class Rejected(val reason: String, cause: Throwable? = null) : Exception(reason, cause)

internal fun ensure(ok: Boolean, reason: String) {
    if (!ok) throw Rejected(reason)
}

internal fun fields(value: Any?, vararg keys: String): Map<*, *> {
    if (value !is Map<*, *> || value.keys != keys.toSet()) throw Rejected("schema")
    return value
}

internal fun Map<*, *>.string(key: String) = get(key) as? String ?: throw Rejected("schema")

private fun utf8(bytes: ByteArray): String = try {
    bytes.decodeToString(throwOnInvalidSequence = true)
} catch (e: CharacterCodingException) {
    throw Rejected("utf8", e)
}

internal fun json(bytes: ByteArray, history: Boolean = false, poll: Boolean = false): Any {
    ensure(bytes.size <= when { poll -> 16384; history -> 6291456; else -> 8388608 }, "body size")
    return try {
        when {
            poll -> Wire.parsePoll(utf8(bytes))
            history -> Wire.parseHistory(utf8(bytes))
            else -> Wire.parseSurface(utf8(bytes))
        }
    } catch (e: WireFailure) {
        throw Rejected("json", e)
    }
}

private fun base64(value: String, limit: Int): ByteArray {
    ensure(value.length <= limit, "size")
    val bytes = try {
        Base64.getDecoder().decode(value)
    } catch (e: IllegalArgumentException) {
        throw Rejected("base64", e)
    }
    ensure(Base64.getEncoder().encodeToString(bytes) == value, "base64")
    return bytes
}

private fun hash(bytes: ByteArray): String =
    BigInteger(1, MessageDigest.getInstance("SHA-256").digest(bytes)).toString(16).padStart(64, '0')

// Called only after schema validation. Every Registry string is restricted
// ASCII without escapes. Keep array order and sort object keys per RFC 8785.
private fun canonical(value: Map<*, *>): ByteArray = buildString {
    fun emit(v: Any?) {
        when (v) {
            is String -> append('"').append(v).append('"')
            is Map<*, *> -> {
                append('{')
                v.keys.map { it as String }.sorted().forEachIndexed { i, key ->
                    if (i > 0) append(',')
                    emit(key)
                    append(':')
                    emit(v[key])
                }
                append('}')
            }
            is List<*> -> {
                append('[')
                v.forEachIndexed { i, item ->
                    if (i > 0) append(',')
                    emit(item)
                }
                append(']')
            }
            else -> error("Unexpected value in validated package")
        }
    }
    emit(value)
}.encodeToByteArray()

private fun verifySignature(key: ByteArray, signature: ByteArray, input: ByteArray) {
    // RFC 8410 SubjectPublicKeyInfo wrapper for the raw Ed25519 public key.
    val prefix = byteArrayOf(0x30,0x2a,0x30,0x05,0x06,0x03,0x2b,0x65,0x70,0x03,0x21,0x00)
    try {
        val publicKey = KeyFactory.getInstance("Ed25519").generatePublic(X509EncodedKeySpec(prefix + key))
        val verifier = Signature.getInstance("Ed25519")
        verifier.initVerify(publicKey)
        verifier.update(input)
        ensure(verifier.verify(signature), "signature")
    } catch (e: NoSuchAlgorithmException) {
        // Some Android system providers offer neither primitive. Never skip the signature.
        throw Rejected("Ed25519 unavailable", e)
    } catch (e: InvalidKeySpecException) {
        throw Rejected("signer key", e)
    } catch (e: InvalidKeyException) {
        throw Rejected("signer key", e)
    } catch (e: SignatureException) {
        throw Rejected("signature verification failed", e)
    }
}

private fun textView(raw: Any?): CheckedContent.Text {
    val value = if (raw is Map<*, *> && raw.containsKey("tone")) {
        fields(raw, "component", "text", "tone").also {
            ensure(it["tone"] in listOf("normal", "muted", "emphasis"), "tone")
        }
    } else fields(raw, "component", "text")
    val text = value.string("text")
    ensure(value["component"] == "text" && text.codePointCount(0, text.length) in 1..4096, "text")
    return CheckedContent.Text(text, value["tone"] as String?)
}

private fun view(raw: Any): CheckedContent {
    if (raw !is Map<*, *> || raw["component"] != "stack") return textView(raw)
    fields(raw, "component", "direction", "gap", "children")
    val direction = raw.string("direction")
    val gap = raw.string("gap")
    val children = raw["children"] as? List<*> ?: throw Rejected("children")
    ensure(direction in listOf("row", "column") && gap in listOf("none", "small", "medium") &&
        children.size in 1..32, "stack")
    return CheckedContent.Stack(direction, gap, children.map(::textView))
}

private fun bitmap(bytes: ByteArray) {
    ensure(bytes.size >= 54, "bitmap")
    val b = ByteBuffer.wrap(bytes).order(ByteOrder.LITTLE_ENDIAN)
    val w = b.getInt(18)
    val h = b.getInt(22)
    ensure(w in 1..1024 && h in 1..1024, "bitmap")
    val pixels = h * ((3 * w + 3) / 4) * 4
    ensure(b.getShort(0).toInt() == 0x4d42 && b.getInt(2) == bytes.size && b.getInt(6) == 0 &&
        b.getInt(10) == 54 && b.getInt(14) == 40 && b.getShort(26).toInt() == 1 &&
        b.getShort(28).toInt() == 24 && b.getInt(30) == 0 && b.getInt(34) in listOf(0, pixels) &&
        b.getInt(46) == 0 && b.getInt(50) == 0 && bytes.size == 54 + pixels, "bitmap")
}

private const val WS = "[ \\t\\r\\n]*+"
private val css = Regex(WS + "(?:\\.[a-z][a-z0-9-]{0,47}" + WS + "\\{" + WS +
    "(?:(?:background-color|color)" + WS + ":" + WS + "#[a-fA-F0-9]{6}" + WS + ";" + WS + ")++\\}" + WS + ")++")
private val asset = Regex("ui/assets/[a-z0-9-]{1,48}[.](txt|bmp)")

// Check only the signed pair's binary framing. Wasm is never mounted or executed on Android.
private fun wasm(bytes: ByteArray) {
    var at = 0
    fun read(): Int {
        ensure(at < bytes.size, "backend")
        return bytes[at++].toInt() and 255
    }
    for (byte in intArrayOf(0, 97, 115, 109, 1, 0, 0, 0)) ensure(read() == byte, "backend")
    var previous = 0
    while (at < bytes.size) {
        val section = read()
        val order = when (section) { 12 -> 10; 10, 11 -> section + 1; else -> section }
        ensure(section <= 12 && (section == 0 || order > previous), "backend")
        if (section != 0) previous = order
        var length = 0L
        var shift = 0
        while (true) {
            val next = read()
            ensure(shift < 28 || next < 16, "backend")
            length += (next.toLong() and 127) shl shift
            if (next < 128) break
            shift += 7
        }
        ensure(length <= bytes.size - at, "backend")
        at += length.toInt()
    }
}

private fun inventory(pkg: Map<*, *>, entry: String, script: Boolean, business: Boolean, renderer: String?): CheckedContent {
    val files = pkg["files"] as? List<*> ?: throw Rejected("inventory")
    val payloads = pkg["payloads"] as? List<*> ?: throw Rejected("inventory")
    ensure(files.size in 1..32 && files.size == payloads.size, "inventory")
    var paired = false
    var prior = ""
    var total = 0
    var content: CheckedContent? = null
    val resources = mutableMapOf<String, ByteArray>()
    for (i in files.indices) {
        val file = fields(files[i], "path", "role", "sha256")
        val payload = fields(payloads[i], "path", "base64")
        val path = file.string("path")
        ensure(prior < path && path == payload["path"], "inventory")
        prior = path
        val backend = business && path == "backend/plugin.wasm"
        ensure(backend || path == entry || script && path == "ui/render.css" || asset.matches(path), "path")
        val role = when { backend -> "BACKEND"; path == entry -> "RENDERER"; else -> "RESOURCE" }
        ensure(file["role"] == role, "role")
        val bytes = base64(payload.string("base64"), 1398104)
        total += bytes.size
        ensure(bytes.size <= 1048576 && total <= 4194304, "size")
        ensure(file["sha256"] == hash(bytes), "file hash")
        if (backend) {
            wasm(bytes)
            paired = true
            continue
        }
        if (path == entry && renderer != null) ensure(file["sha256"] == renderer, "renderer")
        if (path.endsWith(".bmp")) {
            bitmap(bytes)
            if (script) resources[path] = bytes
            continue
        }
        val text = utf8(bytes)
        ensure(text.none { it == '\u007f' || it < ' ' && it !in "\t\n\r" }, "text content")
        when (path) {
            "ui/render.css" -> {
                ensure(css.matches(text), "css")
                resources[path] = bytes
            }
            "ui/view.json" -> content = view(json(bytes))
            "ui/render.bundle.js" -> {
                ensure(text.any { !it.isWhitespace() && it != '\ufeff' }, "renderer")
                resources[path] = bytes
            }
        }
    }
    ensure(!business || paired, "backend")
    if (script && entry in resources) return CheckedContent.Script(CSP, resources)
    return content ?: throw Rejected("entry")
}

private val slots = setOf("page", "modal", "panel", "menu", "form", "toolbar", "message_renderer", "conversation_surface")
private const val CSP = "default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self'; connect-src 'none'; base-uri 'none'; form-action 'none'"

private fun Map<*, *>.names(key: String, max: Int): Set<String> {
    val list = this[key] as? List<*> ?: throw Rejected(key)
    ensure(list.size in 1..max, key)
    val names = list.filterIsInstance<String>().toSet()
    ensure(names.size == list.size, key)
    return names
}

private val requiredPoll = setOf("ui.message_renderer", "event.message.created", "event.poll.vote",
    "action.send_plugin_message", "action.record_vote")

private fun manifest(m: Map<*, *>, selection: Selection, message: Boolean): Boolean {
    val keys = mutableSetOf("type", "apiVersion", "executionType", "pluginId", "version", "signerKey", "platforms",
        "minimumHostApi", "slots", "permissions", "capabilities", "rendererEntry")
    val business = m["executionType"] == "BUSINESS"
    val script = when (m["executionType"]) {
        "CUSTOM_UI", "BUSINESS" -> true
        "DECLARATIVE_UI" -> false
        else -> throw Rejected("execution type")
    }
    if (script) keys.add("csp")
    if (business) {
        ensure(m.containsKey("backendEntry"), "execution type")
        keys.add("backendEntry")
        ensure(m["backendEntry"] == "backend/plugin.wasm", "entry")
    }
    ensure(m.keys == keys && m["type"] == "manifest", "manifest")
    ensure(m["pluginId"] == selection.pluginId && m["version"] == selection.version, "identity")
    val poll = business && m["apiVersion"] == "2.2"
    ensure(if (poll) m["minimumHostApi"] == "1.2" else
        m["apiVersion"] == "2.1" && m["minimumHostApi"] == "1.1", "api")
    val platforms = m.names("platforms", 3)
    ensure("MOBILE" in platforms && setOf("WEB", "DESKTOP", "MOBILE").containsAll(platforms), "platform")
    val declared = m.names("slots", 8)
    val slot = if (message) "message_renderer" else "conversation_surface"
    ensure((!message || poll) && slot in declared && slots.containsAll(declared), "slots")
    val permissions = m.names("permissions", 24)
    val expected = declared.map { "ui." + it }.toSet()
    ensure(permissions.containsAll(expected), "permissions")
    if (poll) {
        ensure(permissions.containsAll(requiredPoll) &&
            (requiredPoll + "ui.conversation_surface").containsAll(permissions), "permissions")
    }
    val used = mutableSetOf("ui")
    for (permission in permissions - expected) {
        when (permission) {
            "query.conversation", "query.members", "query.messages", "query.friendship" -> used.add("queries")
            "action.send_message", "action.ui" -> used.add("actions")
            "event.message.created", "event.member.joined", "event.plugin.lifecycle", "action.plugin_state" -> {
                ensure(business, "permissions")
                used.add(if (permission == "action.plugin_state") "actions" else "events")
            }
            "event.poll.vote", "action.send_plugin_message", "action.record_vote" -> {
                ensure(poll, "permissions")
                used.add(if (permission == "event.poll.vote") "events" else "actions")
            }
            else -> throw Rejected("permissions")
        }
    }
    ensure(m.names("capabilities", 4) == used, "capabilities")
    if (script) ensure(m["csp"] == CSP, "csp")
    ensure(m["rendererEntry"] == (if (script) "ui/render.bundle.js" else "ui/view.json"), "entry")
    return script
}

internal fun preflight(selection: Selection, requestId: String, response: ByteArray, renderer: String? = null): CheckedContent {
    val fetched = fields(json(response), "requestId", "packageHash", "package")
    ensure(fetched["requestId"] == requestId, "request")
    ensure(fetched["packageHash"] == selection.packageHash, "package hash")
    val pkg = fields(fetched["package"], "manifest", "files", "payloads", "signature")
    val m = pkg["manifest"] as? Map<*, *> ?: throw Rejected("manifest")
    val script = manifest(m, selection, renderer != null)
    val content = inventory(pkg, m.string("rendererEntry"), script, m["executionType"] == "BUSINESS", renderer)
    val key = base64(m.string("signerKey"), 44)
    val signature = base64(pkg.string("signature"), 88)
    ensure(key.size == 32 && signature.size == 64, "signature format")
    verifySignature(key, signature, canonical(mapOf("files" to pkg["files"], "manifest" to m)))
    ensure(hash(canonical(pkg)) == selection.packageHash, "package hash")
    return content
}
