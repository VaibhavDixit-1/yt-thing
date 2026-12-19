package com.ytthing.app.ui.screens

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.rounded.Add
import androidx.compose.material.icons.rounded.Delete
import androidx.compose.material.icons.rounded.Edit
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.alpha
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.ytthing.app.model.PlaylistItem
import com.ytthing.app.ui.components.AppCard
import com.ytthing.app.ui.components.AppPill
import com.ytthing.app.ui.components.PillButton
import com.ytthing.app.ui.components.ResetIcon
import com.ytthing.app.ui.theme.Accent
import com.ytthing.app.ui.theme.Coral
import com.ytthing.app.ui.theme.Lavender
import com.ytthing.app.ui.theme.Orange
import com.ytthing.app.ui.theme.SubtleBorder
import com.ytthing.app.ui.theme.Surface2
import com.ytthing.app.ui.theme.TextMain
import com.ytthing.app.ui.theme.TextSub

@Composable
fun PlaylistsScreen(
    playlists: List<PlaylistItem>,
    busy: Boolean,
    onAdd: () -> Unit,
    onAddMore: (String) -> Unit,
    onEdit: (PlaylistItem) -> Unit,
    onTogglePause: (String) -> Unit,
    onSnooze: (String, Int) -> Unit,
    onUnsnooze: (String) -> Unit,
    onReset: (String) -> Unit,
    onDelete: (PlaylistItem) -> Unit,
) {
    LazyColumn(
        modifier = Modifier.fillMaxSize(),
        contentPadding = PaddingValues(horizontal = 14.dp, vertical = 10.dp),
        verticalArrangement = Arrangement.spacedBy(8.dp),
    ) {
        item {
            PillButton(
                onClick = onAdd,
                enabled = !busy,
                modifier = Modifier.fillMaxWidth().height(36.dp),
            ) {
                Icon(Icons.Rounded.Add, contentDescription = null, modifier = Modifier.size(18.dp))
                Spacer(Modifier.width(6.dp))
                Text("Add Playlist or Video", fontSize = 13.sp, fontWeight = FontWeight.SemiBold)
            }
        }

        items(playlists, key = { it.key }) { pl ->
            PlaylistCard(
                pl = pl,
                busy = busy,
                onAddMore = onAddMore,
                onEdit = onEdit,
                onTogglePause = onTogglePause,
                onSnooze = onSnooze,
                onUnsnooze = onUnsnooze,
                onReset = onReset,
                onDelete = onDelete,
            )
        }
    }
}

@Composable
private fun PlaylistCard(
    pl: PlaylistItem,
    busy: Boolean,
    onAddMore: (String) -> Unit,
    onEdit: (PlaylistItem) -> Unit,
    onTogglePause: (String) -> Unit,
    onSnooze: (String, Int) -> Unit,
    onUnsnooze: (String) -> Unit,
    onReset: (String) -> Unit,
    onDelete: (PlaylistItem) -> Unit,
) {
    AppCard(
        modifier = Modifier.fillMaxWidth().alpha(if (pl.pause) 0.65f else 1f),
    ) {
        Column(modifier = Modifier.padding(12.dp)) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.SpaceBetween,
            ) {
                Text(
                    text = pl.title,
                    color = TextMain,
                    fontSize = 15.sp,
                    fontWeight = FontWeight.SemiBold,
                    maxLines = 1,
                    overflow = TextOverflow.Ellipsis,
                    modifier = Modifier.weight(1f),
                )
                Spacer(Modifier.width(8.dp))
                Row(
                    horizontalArrangement = Arrangement.spacedBy(6.dp),
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    if (pl.pause) {
                        AppPill(
                            text = "paused",
                            filled = true,
                            containerColor = Orange.copy(alpha = 0.16f),
                            contentColor = Orange,
                        )
                    }
                    Text(
                        text = pl.area,
                        color = TextSub,
                        fontSize = 11.sp,
                        maxLines = 1,
                        overflow = TextOverflow.Ellipsis,
                    )
                }
            }

            Spacer(Modifier.height(6.dp))

            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically,
            ) {
                val segments = playlistInfoSegments(pl)
                if (segments.isNotEmpty()) {
                    SegmentedInfoPills(
                        segments = segments,
                        modifier = Modifier.weight(1f, fill = false),
                    )
                } else {
                    Spacer(Modifier.width(1.dp))
                }
                if (pl.total > 0) {
                    Spacer(Modifier.width(8.dp))
                    Text(
                        text = "${pl.watched}/${pl.total}",
                        color = TextSub,
                        fontSize = 11.sp,
                        fontWeight = FontWeight.Medium,
                    )
                }
            }

            if (pl.snoozedUntil.isNotBlank()) {
                Spacer(Modifier.height(4.dp))
                Text("Snoozed until ${pl.snoozedUntil}", color = Coral, fontSize = 11.sp)
            } else if (pl.why.isNotBlank()) {
                Spacer(Modifier.height(4.dp))
                Text(pl.why, color = TextSub, fontSize = 11.sp)
            }

            if (pl.total > 0) {
                Spacer(Modifier.height(7.dp))
                val frac = (pl.watched.toFloat() / pl.total.toFloat()).coerceIn(0f, 1f)
                LinearProgressIndicator(
                    progress = { frac },
                    modifier = Modifier
                        .fillMaxWidth()
                        .height(4.dp)
                        .clip(RoundedCornerShape(50)),
                    color = if (pl.due.isNotBlank()) Coral else Accent,
                    trackColor = Surface2,
                )
            }

            Spacer(Modifier.height(8.dp))

            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically,
            ) {
                Row(
                    horizontalArrangement = Arrangement.spacedBy(5.dp),
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    AppPill(
                        text = "One more",
                        filled = true,
                        enabled = !busy && !pl.pause,
                        fontWeight = FontWeight.Medium,
                        onClick = { onAddMore(pl.key) },
                    )
                    AppPill(
                        text = if (pl.pause) "Resume" else "Pause",
                        filled = false,
                        enabled = !busy,
                        contentColor = if (pl.pause) Orange else TextSub,
                        borderColor = if (pl.pause) Orange.copy(alpha = 0.45f) else SubtleBorder,
                        onClick = { onTogglePause(pl.key) },
                    )
                    AppPill(
                        text = if (pl.snoozedUntil.isNotBlank()) "Unsnooze" else "Snooze",
                        filled = false,
                        enabled = !busy,
                        contentColor = if (pl.snoozedUntil.isNotBlank()) Coral else TextSub,
                        borderColor = if (pl.snoozedUntil.isNotBlank()) Coral.copy(alpha = 0.45f) else SubtleBorder,
                        onClick = {
                            if (pl.snoozedUntil.isNotBlank()) onUnsnooze(pl.key) else onSnooze(pl.key, 1)
                        },
                    )
                }

                Row(verticalAlignment = Alignment.CenterVertically) {
                    if (pl.watched > 0) {
                        IconButton(
                            onClick = { onReset(pl.key) },
                            enabled = !busy,
                            modifier = Modifier.size(30.dp),
                        ) {
                            Icon(ResetIcon, contentDescription = "Reset", tint = TextSub, modifier = Modifier.size(16.dp))
                        }
                    }
                    IconButton(onClick = { onEdit(pl) }, modifier = Modifier.size(30.dp)) {
                        Icon(Icons.Rounded.Edit, contentDescription = "Edit", tint = TextSub, modifier = Modifier.size(16.dp))
                    }
                    IconButton(onClick = { onDelete(pl) }, modifier = Modifier.size(30.dp)) {
                        Icon(Icons.Rounded.Delete, contentDescription = "Delete", tint = Coral.copy(alpha = 0.85f), modifier = Modifier.size(16.dp))
                    }
                }
            }
        }
    }
}

private val MONTHS_SHORT = arrayOf("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")

private fun formatDueShort(dueIso: String): String {
    val parts = dueIso.trim().split("-")
    if (parts.size != 3) return ""
    val m = parts[1].toIntOrNull() ?: return ""
    val d = parts[2].toIntOrNull() ?: return ""
    if (m !in 1..12) return ""
    return "${MONTHS_SHORT[m - 1]} $d"
}

@Composable
private fun SegmentedInfoPills(
    segments: List<Pair<String, Color>>,
    modifier: Modifier = Modifier,
) {
    Row(
        modifier = modifier,
        horizontalArrangement = Arrangement.spacedBy(2.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        segments.forEachIndexed { idx, (label, color) ->
            val shape = when {
                segments.size == 1 -> RoundedCornerShape(50)
                idx == 0 -> RoundedCornerShape(
                    topStart = 50.dp,
                    bottomStart = 50.dp,
                    topEnd = 4.dp,
                    bottomEnd = 4.dp,
                )
                idx == segments.lastIndex -> RoundedCornerShape(
                    topStart = 4.dp,
                    bottomStart = 4.dp,
                    topEnd = 50.dp,
                    bottomEnd = 50.dp,
                )
                else -> RoundedCornerShape(4.dp)
            }
            Surface(
                color = Surface2.copy(alpha = 0.55f),
                shape = shape,
            ) {
                Text(
                    text = label,
                    color = color,
                    fontSize = 10.5.sp,
                    lineHeight = 13.sp,
                    maxLines = 1,
                    overflow = TextOverflow.Ellipsis,
                    modifier = Modifier.padding(horizontal = 8.dp, vertical = 2.dp),
                )
            }
        }
    }
}

private fun playlistInfoSegments(pl: PlaylistItem): List<Pair<String, Color>> {
    val pace = when {
        pl.targetMin > 0 -> "${pl.targetMin}m/day"
        pl.daily > 0 -> "${pl.daily}/day"
        else -> {
            val match = Regex("""~?(?:\d+h\d+m|\d+[hm])/day""").find(pl.scheduleDesc)
            match?.value ?: ""
        }
    }

    val remDays = Regex("""(\d+d left)""").find(pl.scheduleDesc)?.groupValues?.getOrNull(1)
        ?: if (pl.eta.isNotBlank()) "${pl.eta} left" else ""

    val dueShort = if (pl.due.isNotBlank()) formatDueShort(pl.due) else ""

    return buildList {
        if (pace.isNotEmpty()) add(pace to TextSub)
        if (remDays.isNotEmpty()) add(remDays to TextSub)
        if (dueShort.isNotEmpty()) add(dueShort to Lavender)
    }
}
