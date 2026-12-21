package im.platform.client.plugin

import java.math.BigInteger
import java.util.UUID
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.currentCoroutineContext
import kotlinx.coroutines.ensureActive
import kotlinx.coroutines.withContext

internal data class Poll(
    val selection: Selection, val revision: Long, val question: String, val options: List<String>,
    val counts: List<Long>, val ownVote: String, val canVote: Boolean
)
internal data class PollView(val data: Poll, val state: String = "ready", val choice: Int? = null)
internal data class Ballot(val requestId: String, val choice: Int, val conflict: Boolean = false)

private fun count(value: Any?): Long {
    val n = (value as? BigInteger)?.longValueExact() ?: throw Rejected("poll count")
    ensure(n in 0..9007199254740991L, "poll count")
    return n
}

private fun literal(value: Any?, limit: Int): String {
    if (value !is String || value.codePointCount(0, value.length) !in 1..limit) throw Rejected("poll text")
    return value
}

// Only the committed, visible message determines the path. History and the group
// surface cannot grant permission to present it or authorize a vote.
internal class Polls(
    private val row: VisibleMessage,
    private val ref: PluginReference,
    private val pending: MutableMap<String, Ballot>,
    private val get: suspend (String) -> SurfaceReply,
    private val post: suspend (String, String, Int) -> SurfaceReply
) {
    init { require(uuid.matches(row.conversation) && uuid.matches(row.id)) }
    private val path = "/v1/groups/${row.conversation}/messages/${row.id}/poll"

    // Only this binding's current POST and progress check count. A retained
    // ballot from a previous attempt does not mean the new request was sent.
    var awaitingVote = false
        private set

    private suspend fun read(previous: Poll? = null): Poll {
        val request = UUID.randomUUID().toString()
        val reply = get("$path?requestId=$request")
        currentCoroutineContext().ensureActive()
        ensure(reply.status == 200, "poll HTTP ${reply.status}")
        val p = fields(json(reply.body, poll = true), "requestId", "conversationId", "messageId", "pluginId",
            "version", "rendererHash", "packageHash", "purpose", "revision", "question", "options", "counts",
            "ownVote", "canVote")
        ensure(p["requestId"] == request && p["conversationId"] == row.conversation && p["messageId"] == row.id &&
            p["pluginId"] == ref.id && p["version"] == ref.version && p["rendererHash"] == ref.renderer &&
            digest.matches(ref.renderer), "poll identity")
        val revision = count(p["revision"])
        ensure(revision > 0, "revision")
        val options = p["options"] as? List<*> ?: throw Rejected("poll options")
        val counts = p["counts"] as? List<*> ?: throw Rejected("poll counts")
        ensure(options.size == 2 && options[0] != options[1] && counts.size == 2, "poll options")
        val own = p.string("ownVote")
        val canVote = p["canVote"] as? Boolean ?: throw Rejected("poll status")
        ensure(own in listOf("NONE", "ACCEPTED", "COUNTED", "FAILED") && (!canVote || own == "NONE"), "poll status")
        val poll = Poll(selectionFor(p), revision, literal(p["question"], 256),
            options.map { literal(it, 128) }, counts.map(::count), own, canVote)
        if (previous != null) {
            ensure(poll.selection == previous.selection && poll.revision == previous.revision &&
                poll.question == previous.question && poll.options == previous.options, "authorization changed")
        }
        return poll
    }

    private fun view(data: Poll): PollView {
        if (data.ownVote != "NONE") pending.remove(path)
        val prior = pending[path] ?: return PollView(data)
        return if (prior.conflict) PollView(data, "conflict") else PollView(data, "unconfirmed", prior.choice)
    }

    suspend fun load(): Pair<PollView, CheckedContent.Script> {
        val first = read()
        val id = UUID.randomUUID().toString()
        val reply = get(first.selection.path(row.conversation, id))
        ensure(reply.status == 200, "registry HTTP ${reply.status}")
        val script = withContext(Dispatchers.Default) {
            preflight(first.selection, id, reply.body, ref.renderer) as CheckedContent.Script
        }
        return view(read(first)) to script
    }

    suspend fun refresh(previous: Poll): PollView = view(read(previous))

    // Keep the original choice even if cancellation, a lost reply or a malformed
    // receipt leaves intake uncertain. NONE does not prove the write rolled back.
    suspend fun vote(previous: Poll, choice: Int): PollView {
        awaitingVote = false
        val data = read(previous)
        if (!data.canVote) return view(data)
        val ballot = pending[path] ?: Ballot(UUID.randomUUID().toString(), choice)
        ensure(!ballot.conflict && choice in 0..1 && choice == ballot.choice, "poll choice")
        pending[path] = ballot
        awaitingVote = true
        val reply = post(path, ballot.requestId, choice)
        currentCoroutineContext().ensureActive()
        // Only explicit POST failures resolve this attempt. An empty gateway
        // error, like a lost receipt, cannot establish whether Core committed.
        if (reply.status in listOf(400, 401, 403, 409, 500)) awaitingVote = false
        if (reply.status == 409) {
            pending[path] = ballot.copy(conflict = true)
            return refresh(data)
        }
        ensure(reply.status == 200, "vote HTTP ${reply.status}")
        val receipt = fields(json(reply.body, poll = true), "requestId", "conversationId", "messageId", "status")
        ensure(receipt["requestId"] == ballot.requestId && receipt["conversationId"] == row.conversation &&
            receipt["messageId"] == row.id && receipt["status"] == "ACCEPTED", "vote receipt")
        val result = read(data)
        ensure(result.ownVote != "NONE", "vote progress")
        awaitingVote = false
        return view(result)
    }
}
