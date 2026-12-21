package im.platform.client.plugin

import im.platform.client.send.Wire
import java.math.BigInteger
import java.util.UUID
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext

internal data class Selection(val pluginId: String, val version: String, val purpose: String, val packageHash: String)
internal data class SurfaceReply(val status: Int, val body: ByteArray)
internal data class SurfaceState(
    val revision: Long?, val reason: String, val selection: Selection? = null,
    val content: CheckedContent? = null, val rejection: Rejected? = null
)

internal val uuid = Regex("[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")
private val version = Regex("[0-9]+[.][0-9]+[.][0-9]+(?:-[a-z0-9-]+)?")
internal val digest = Regex("[0-9a-f]{64}")

private fun selection(value: Any?): Selection? {
    if (value === Wire.JsonNull) return null
    val p = fields(value, "pluginId", "version", "purpose", "packageHash", "permissions")
    ensure(p["permissions"] == listOf("ui.conversation_surface"), "grant")
    return selectionFor(p)
}

internal fun selectionFor(p: Map<*, *>): Selection {
    val s = Selection(p.string("pluginId"), p.string("version"), p.string("purpose"), p.string("packageHash"))
    ensure(uuid.matches(s.pluginId) && s.version.length <= 64 && version.matches(s.version) &&
        digest.matches(s.packageHash) && s.purpose in listOf("PREVIEW", "TEST", "PUBLIC"), "selection")
    return s
}

internal fun Selection.path(group: String, id: String) =
    "/v1/conversations/$group/registry/$pluginId/$version?requestId=$id&purpose=$purpose&expectedHash=$packageHash"

// One per authenticated account and group. The trusted GET adapter must use
// the given account's live session, HTTPS and no cache. Retire on logout/exit.
internal class GroupSurface(
    private val account: String,
    private val group: String,
    private val get: suspend (account: String, path: String) -> SurfaceReply
) {
    init { require(uuid.matches(account) && uuid.matches(group)) }

    @Volatile var state = SurfaceState(null, "initial")
        private set
    private var generation = 0L
    private var retired = false
    var localDefault = false
        private set

    @Synchronized fun retire() {
        retired = true
        generation++
        state = SurfaceState(state.revision, "retired")
    }

    @Synchronized fun chooseDefault(enabled: Boolean) {
        if (retired) return
        localDefault = enabled
        generation++
        state = SurfaceState(state.revision, if (enabled) "local default" else "refresh required")
    }

    private suspend fun read(ticket: Long, path: String, operation: String): ByteArray {
        ensure(synchronized(this) { generation == ticket }, "superseded")
        val reply = get(account, path)
        ensure(synchronized(this) { generation == ticket }, "superseded")
        ensure(reply.status == 200, operation + " HTTP " + reply.status)
        return reply.body
    }

    private suspend fun snapshot(ticket: Long, keep: SurfaceState? = null): SurfaceState {
        val id = UUID.randomUUID().toString()
        val body = read(ticket, "/v1/groups/$group/presentation?requestId=$id", "snapshot")
        ensure(body.size <= 16384, "snapshot size")
        val p = fields(json(body), "requestId", "conversationId", "revision", "presentation")
        ensure(p["requestId"] == id && p["conversationId"] == group, "snapshot identity")
        val revision = (p["revision"] as? BigInteger)?.longValueExact() ?: throw Rejected("revision")
        ensure(revision in 0..9007199254740991L, "revision")
        val chosen = selection(p["presentation"])
        ensure(revision != 0L || chosen == null, "revision")
        synchronized(this) {
            ensure(ticket == generation, "superseded")
            ensure(revision >= (state.revision ?: 0), "stale revision")
            if (keep != null && revision == keep.revision && chosen == keep.selection) return keep
            state = when {
                localDefault -> SurfaceState(revision, "local default")
                chosen == null -> SurfaceState(revision, "no selection")
                else -> SurfaceState(revision, "checking", chosen)
            }
            return state
        }
    }

    // A poll renews an unchanged projection without executing the bundle again.
    suspend fun revalidate(): Boolean {
        val (ticket, prior) = synchronized(this) { generation to state }
        return prior.content != null && snapshot(ticket, prior) === prior
    }

    @Synchronized fun pause() {
        generation++
        state = SurfaceState(state.revision, "paused")
    }

    // Even equal revisions need fresh member eligibility. Registry access alone
    // cannot confirm the installed instance grant after the download.
    suspend fun refresh() {
        val ticket = synchronized(this) {
            if (retired) return
            state = SurfaceState(state.revision, "refreshing")
            ++generation
        }
        try {
            val first = snapshot(ticket)
            val s = first.selection ?: return
            val id = UUID.randomUUID().toString()
            val body = read(ticket, s.path(group, id), "registry")
            val checked = withContext(Dispatchers.Default) { preflight(s, id, body) }
            val latest = snapshot(ticket)
            ensure(first == latest, "selection changed")
            synchronized(this) {
                if (ticket == generation) state = first.copy(reason = "checked", content = checked)
            }
        } catch (failure: Rejected) {
            // Known malformed/denied replies or unavailable verification keep
            // the host default. Transport and internal failures propagate.
            synchronized(this) {
                if (ticket == generation) state = state.copy(reason = failure.reason, rejection = failure)
            }
        }
    }
}
