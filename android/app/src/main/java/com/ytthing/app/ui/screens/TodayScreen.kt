package com.ytthing.app.ui.screens

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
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
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.rounded.Add
import androidx.compose.material.icons.rounded.Check
import androidx.compose.material.icons.rounded.Close
import androidx.compose.material.icons.rounded.PlayArrow
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.alpha
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextDecoration
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.ytthing.app.model.DashboardState
import com.ytthing.app.ui.components.AppCard
import com.ytthing.app.ui.components.OutlinePillButton
import com.ytthing.app.ui.components.PillButton
import com.ytthing.app.ui.theme.Coral
import com.ytthing.app.ui.theme.Sage
import com.ytthing.app.ui.theme.TextMain
import com.ytthing.app.ui.theme.TextSub

@Composable
fun TodayScreen(
    state: DashboardState,
    busy: Boolean,
    onWatch: (String) -> Unit,
    onDone: (Int) -> Unit,
    onSkip: (Int) -> Unit,
    onEasy: () -> Unit,
    onRegen: () -> Unit,
    onGoAdd: () -> Unit,
) {
    if (state.playlists.isEmpty()) {
        Box(modifier = Modifier.fillMaxSize().padding(24.dp), contentAlignment = Alignment.Center) {
            AppCard {
                Column(
                    modifier = Modifier.padding(24.dp),
                    horizontalAlignment = Alignment.CenterHorizontally,
                ) {
                    Text("No playlists yet", color = TextMain, fontSize = 18.sp, fontWeight = FontWeight.Medium)
                    Spacer(Modifier.height(6.dp))
                    Text(
                        "Paste a YouTube playlist link and yt-thing will pick a calm daily queue for you.",
                        color = TextSub,
                        fontSize = 13.sp,
                    )
                    Spacer(Modifier.height(18.dp))
                    PillButton(onClick = onGoAdd) {
                        Icon(Icons.Rounded.Add, contentDescription = null, modifier = Modifier.size(18.dp))
                        Spacer(Modifier.width(6.dp))
                        Text("Add Playlist", fontWeight = FontWeight.Medium)
                    }
                }
            }
        }
        return
    }

    LazyColumn(
        modifier = Modifier.fillMaxSize(),
        contentPadding = PaddingValues(horizontal = 14.dp, vertical = 10.dp),
        verticalArrangement = Arrangement.spacedBy(8.dp),
    ) {
        if (state.warnings.isNotEmpty()) {
            item {
                AppCard {
                    Column(Modifier.fillMaxWidth().padding(10.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                        state.warnings.take(4).forEach { w ->
                            Text(w, color = Coral, fontSize = 12.sp)
                        }
                    }
                }
            }
        }

        if (state.isRestDay) {
            item {
                AppCard {
                    Column(Modifier.fillMaxWidth().padding(14.dp)) {
                        Text("Rest day", color = TextMain, fontSize = 16.sp, fontWeight = FontWeight.Medium)
                        Spacer(Modifier.height(4.dp))
                        Text("Nothing scheduled today. Enjoy the break.", color = TextSub, fontSize = 13.sp)
                    }
                }
            }
        } else {
            item {
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.spacedBy(8.dp),
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    val primaryUrl = state.playAllUrl.ifBlank { state.bestUrl }
                    PillButton(
                        onClick = { onWatch(primaryUrl) },
                        enabled = primaryUrl.isNotBlank(),
                        modifier = Modifier.weight(1f).height(36.dp),
                        contentPadding = PaddingValues(horizontal = 14.dp),
                    ) {
                        Icon(Icons.Rounded.PlayArrow, contentDescription = null, modifier = Modifier.size(17.dp))
                        Spacer(Modifier.width(4.dp))
                        val label = when {
                            state.playAllCount > 0 -> "Play All (${state.playAllCount} · ${state.playAllDur})"
                            primaryUrl.isNotBlank() -> "Watch Next"
                            else -> "All caught up"
                        }
                        Text(label, fontSize = 13.sp, fontWeight = FontWeight.SemiBold, maxLines = 1, overflow = TextOverflow.Ellipsis)
                    }
                    OutlinePillButton(
                        onClick = onEasy,
                        enabled = !busy,
                        modifier = Modifier.height(36.dp),
                        contentPadding = PaddingValues(horizontal = 14.dp),
                    ) {
                        Text("Bonus", fontSize = 13.sp)
                    }
                }
            }
        }

        if (state.picks.isEmpty() && !state.isRestDay) {
            item {
                AppCard {
                    Text(
                        "Nothing left to watch today. Tap Refresh or + Bonus to grab a short video.",
                        color = TextSub,
                        fontSize = 13.sp,
                        modifier = Modifier.fillMaxWidth().padding(14.dp),
                    )
                }
            }
        }

        items(state.picks, key = { "${it.idx}_${it.url}" }) { pick ->
            val faded = pick.done || pick.skipped
            AppCard(
                onClick = { onWatch(pick.url) },
                enabled = !faded,
                modifier = Modifier.fillMaxWidth().alpha(if (faded) 0.55f else 1f),
            ) {
                Row(
                    modifier = Modifier.padding(horizontal = 12.dp, vertical = 10.dp),
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    Column(modifier = Modifier.weight(1f)) {
                        Text(
                            text = pick.title,
                            color = TextMain,
                            fontSize = 15.sp,
                            fontWeight = FontWeight.Medium,
                            maxLines = 2,
                            overflow = TextOverflow.Ellipsis,
                            textDecoration = if (pick.done || pick.skipped) TextDecoration.LineThrough else TextDecoration.None,
                        )
                        Spacer(Modifier.height(2.dp))
                        val partTxt = if (pick.isChunk && pick.parts > 1) " · Part ${pick.part}/${pick.parts}" else ""
                        Text(
                            text = "${pick.playlistTitle} · ${pick.durStr}$partTxt",
                            color = TextSub,
                            fontSize = 12.sp,
                            maxLines = 1,
                            overflow = TextOverflow.Ellipsis,
                        )
                    }
                    Spacer(Modifier.width(8.dp))
                    if (!faded) {
                        IconButton(onClick = { onWatch(pick.url) }, modifier = Modifier.size(34.dp)) {
                            Icon(Icons.Rounded.PlayArrow, contentDescription = "Watch", tint = TextMain)
                        }
                        IconButton(onClick = { onDone(pick.idx) }, enabled = !busy, modifier = Modifier.size(34.dp)) {
                            Icon(Icons.Rounded.Check, contentDescription = "Done", tint = Sage)
                        }
                        IconButton(onClick = { onSkip(pick.idx) }, enabled = !busy, modifier = Modifier.size(34.dp)) {
                            Icon(Icons.Rounded.Close, contentDescription = "Skip", tint = TextSub)
                        }
                    } else {
                        Text(
                            text = if (pick.done) "Done" else "Skipped",
                            color = if (pick.done) Sage else TextSub,
                            fontSize = 12.sp,
                            fontWeight = FontWeight.Medium,
                            modifier = Modifier.padding(horizontal = 6.dp),
                        )
                    }
                }
            }
        }

        if (!state.isRestDay) {
            item {
                Box(
                    modifier = Modifier.fillMaxWidth().padding(top = 4.dp),
                    contentAlignment = Alignment.Center,
                ) {
                    TextButton(
                        onClick = onRegen,
                        enabled = !busy,
                        colors = ButtonDefaults.textButtonColors(contentColor = TextSub),
                    ) {
                        Text("Rebuild queue", fontSize = 12.sp)
                    }
                }
            }
        }
    }
}
