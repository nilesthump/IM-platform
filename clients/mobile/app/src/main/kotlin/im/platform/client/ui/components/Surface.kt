package im.platform.client.ui.components

import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.*
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.key
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import im.platform.client.plugin.CheckedContent
import im.platform.client.plugin.Detail
import im.platform.client.ui.ChatPanel
import im.platform.client.ui.WorkspaceState
import im.platform.client.ui.WorkspaceViewModel
import im.platform.client.ui.i18n.useText

@Composable
internal fun GroupPanel(state: WorkspaceState, vm: WorkspaceViewModel) {
    val value by vm.panel.collectAsStateWithLifecycle()
    val panel = if (value.group == state.selected) value else ChatPanel()
    val t = useText()
    val label = when (panel.status) {
        "checking", "loading", "offline", "declarative", "custom" -> "surface." + panel.status
        "no selection" -> "surface.empty"
        "local default" -> "surface.default"
        else -> "surface.failed"
    }
    val spacing = (12 * state.appearance.density).dp
    Surface(shape = RoundedCornerShape(16.dp), tonalElevation = 1.dp, modifier = Modifier.fillMaxWidth()) {
        Column(Modifier.padding(horizontal = spacing, vertical = 4.dp)) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Column(Modifier.weight(1f)) {
                    Text(t("surface.title"), fontWeight = FontWeight.SemiBold)
                    val revision = panel.revision?.let { "  ·  " + t("surface.revision") + " " + it }.orEmpty()
                    Text(t(label) + revision, style = MaterialTheme.typography.bodySmall,
                        color = if (label == "surface.failed") MaterialTheme.colorScheme.error else MaterialTheme.colorScheme.onSurfaceVariant)
                }
                TextButton(enabled = panel.group.isNotEmpty(),
                    onClick = { vm.chooseDefault(state.selected, !panel.explicitDefault) }) {
                    Text(t(if (panel.explicitDefault) "surface.follow" else "surface.default"))
                }
            }
            val guest = panel.guest
            if (guest != null) key(guest) { SurfaceWebView(guest, vm::guestResult) }
            else panel.content?.let { DeclarativeView(it) }
        }
    }
}

@Composable
private fun DeclarativeView(value: CheckedContent) {
    @Composable fun item(literal: CheckedContent.Text) {
        Text(literal.text, color = if (literal.tone == "muted") MaterialTheme.colorScheme.onSurfaceVariant
            else MaterialTheme.colorScheme.onSurface,
            fontWeight = if (literal.tone == "emphasis") FontWeight.SemiBold else FontWeight.Normal)
    }
    val bounds = Modifier.fillMaxWidth().heightIn(max = 96.dp).verticalScroll(rememberScrollState()).padding(bottom = 8.dp)
    when (value) {
        is CheckedContent.Text -> Column(bounds) { item(value) }
        is CheckedContent.Stack -> {
            val gap = when (value.gap) { "small" -> 4.dp; "medium" -> 12.dp; else -> 0.dp }
            if (value.direction == "row") {
                Row(bounds.horizontalScroll(rememberScrollState()), horizontalArrangement = Arrangement.spacedBy(gap)) {
                    value.children.forEach { item(it) }
                }
            } else {
                Column(bounds, verticalArrangement = Arrangement.spacedBy(gap)) {
                    value.children.forEach { item(it) }
                }
            }
        }
        is CheckedContent.Script -> error("Missing isolated view")
    }
}

@Composable
internal fun HistoryDialog(detail: Detail, vm: WorkspaceViewModel) {
    val t = useText()
    val poll by vm.poll.collectAsStateWithLifecycle()
    val active = poll?.loaded == true
    AlertDialog(onDismissRequest = vm::dismissDetail,
        title = { Text(t(if (active) "poll.title" else "history.details")) },
        text = {
            Column(Modifier.verticalScroll(rememberScrollState()), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                Text(detail.message.text, fontWeight = FontWeight.Medium)
                when (detail.status) {
                    "loading" -> Text(t("surface.loading"))
                    "text" -> Text(t("history.text"))
                    "plugin" -> {
                        poll?.let { MessagePoll(it, vm) }
                        val ref = checkNotNull(detail.plugin)
                        for ((label, value) in listOf("history.plugin" to ref.id, "history.version" to ref.version, "history.renderer" to ref.renderer)) {
                            Text(t(label), style = MaterialTheme.typography.labelLarge, color = MaterialTheme.colorScheme.primary)
                            Text(value, style = MaterialTheme.typography.bodySmall)
                        }
                    }
                    else -> Text(t("history.failed"), color = MaterialTheme.colorScheme.error)
                }
            }
        },
        confirmButton = {
            TextButton(onClick = vm::dismissDetail) { Text(t(if (active) "poll.close" else "window.close")) }
        })
}
