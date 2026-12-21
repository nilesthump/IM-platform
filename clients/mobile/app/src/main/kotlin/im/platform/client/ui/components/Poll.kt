package im.platform.client.ui.components

import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.*
import androidx.compose.runtime.Composable
import androidx.compose.runtime.key
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.semantics.selected
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import im.platform.client.plugin.PollView
import im.platform.client.ui.PollPanel
import im.platform.client.ui.WorkspaceViewModel
import im.platform.client.ui.i18n.useText

private fun status(view: PollView) = when {
    view.state != "ready" -> "poll." + view.state
    view.data.ownVote != "NONE" -> "poll." + view.data.ownVote.lowercase()
    !view.data.canVote -> "poll.readOnly"
    view.choice == null -> "poll.choose"
    else -> "poll.selected"
}

internal fun pollFailureLabel(reason: String, awaitingVote: Boolean) = when {
    reason in listOf("poll HTTP 403", "registry HTTP 403", "vote HTTP 403", "authorization changed",
        "group unavailable") -> "poll.unavailable"
    !awaitingVote -> "poll.loadFailed"
    reason.startsWith("vote HTTP ") || reason.startsWith("poll HTTP ") ||
        reason in listOf("timeout", "connection_unavailable", "invalid_server_response", "schema", "json",
            "utf8", "body size", "vote receipt", "vote progress", "poll identity", "selection", "revision",
            "poll options", "poll counts", "poll status", "poll text", "poll count") -> "poll.unconfirmed"
    else -> "poll.loadFailed"
}

@Composable
internal fun MessagePoll(panel: PollPanel, vm: WorkspaceViewModel) {
    val t = useText()
    if (panel.failure != null) {
        val label = pollFailureLabel(panel.failure, panel.awaitingVote)
        Text(t(label), color = MaterialTheme.colorScheme.error)
        return
    }
    val guest = panel.guest
    if (guest != null) {
        Text(t("poll.preview"), style = MaterialTheme.typography.labelMedium)
        key(guest) { SurfaceWebView(guest, vm::pollGuestResult) }
    }
    if (!panel.loaded) {
        Text(t("surface.loading"))
        return
    }
    val view = checkNotNull(panel.view)
    val data = view.data
    val selectable = data.canVote && view.state == "ready"
    HorizontalDivider()
    Text(data.question, style = MaterialTheme.typography.titleMedium)
    Text(t(status(view)), color = MaterialTheme.colorScheme.primary)
    data.options.forEachIndexed { index, option ->
        val chosen = view.choice == index
        val count = data.counts[index]
        OutlinedButton(enabled = selectable, onClick = { vm.chooseVote(view, index) },
            shape = RoundedCornerShape(12.dp), contentPadding = PaddingValues(horizontal = 12.dp, vertical = 8.dp),
            modifier = Modifier.fillMaxWidth().heightIn(min = 48.dp).semantics { selected = chosen },
            colors = ButtonDefaults.outlinedButtonColors(
                containerColor = if (chosen) MaterialTheme.colorScheme.secondaryContainer else androidx.compose.ui.graphics.Color.Transparent,
                disabledContentColor = MaterialTheme.colorScheme.onSurfaceVariant
            )) {
            Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                Text(if (chosen) "✓ $option" else option, Modifier.weight(1f), fontWeight = FontWeight.Medium)
                Text(if (count == 1L) t("poll.one") else t("poll.count", "count" to count),
                    style = MaterialTheme.typography.bodySmall)
            }
        }
    }
    if (view.choice != null && data.canVote && (selectable || view.state == "unconfirmed")) {
        Button(onClick = { vm.confirmVote(view) }, modifier = Modifier.fillMaxWidth().heightIn(min = 48.dp)) {
            Text(t(if (selectable) "poll.confirm" else "poll.retry"))
        }
    }
    HorizontalDivider()
}
