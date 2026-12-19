package im.platform.client.plugin

import java.math.BigInteger
import java.util.UUID

internal data class VisibleMessage(val conversation: String, val id: String, val seq: Long, val text: String)
internal data class PluginReference(val id: String, val version: String, val renderer: String)
internal data class Detail(val message: VisibleMessage, val status: String, val plugin: PluginReference? = null)

// Only the current committed TEXT projection may be inspected. Opaque legacy
// values are never used for a Registry request, URL or renderer selection.
internal suspend fun readHistory(
    row: VisibleMessage, get: suspend (String) -> SurfaceReply
): PluginReference? {
    require(uuid.matches(row.conversation) && uuid.matches(row.id) && row.seq > 0)
    val request = UUID.randomUUID().toString()
    val reply = get("/v1/conversations/${row.conversation}/messages/${row.id}/plugin-history?requestId=$request")
    ensure(reply.status == 200, "history HTTP ${reply.status}")
    val body = fields(json(reply.body, history = true), "requestId", "conversationId", "messageId", "seq", "plugin")
    ensure(body["requestId"] == request && body["conversationId"] == row.conversation &&
        body["messageId"] == row.id && body["seq"] == BigInteger.valueOf(row.seq), "history identity")
    if (body["plugin"] === im.platform.client.send.Wire.JsonNull) return null
    val p = fields(body["plugin"], "pluginId", "pluginVersion", "rendererRef", "fallbackText")
    val ref = PluginReference(p.string("pluginId"), p.string("pluginVersion"), p.string("rendererRef"))
    ensure(ref.id.isNotEmpty() && ref.version.isNotEmpty() && ref.renderer.isNotEmpty() &&
        p["fallbackText"] == row.text && row.text.codePointCount(0, row.text.length) in 1..4096, "history reference")
    return ref
}
