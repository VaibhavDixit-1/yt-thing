package com.ytthing.app

import android.app.DatePickerDialog
import android.content.Intent
import android.net.Uri
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.rounded.Add
import androidx.compose.material.icons.rounded.Check
import androidx.compose.material.icons.rounded.Close
import androidx.compose.material.icons.rounded.DateRange
import androidx.compose.material.icons.rounded.Delete
import androidx.compose.material.icons.rounded.Edit
import androidx.compose.material.icons.rounded.Home
import androidx.compose.material.icons.rounded.List
import androidx.compose.material.icons.rounded.PlayArrow
import androidx.compose.material.icons.rounded.Refresh
import androidx.compose.material.icons.rounded.Settings
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.alpha
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.style.TextDecoration
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.lifecycle.lifecycleScope
import com.chaquo.python.PyObject
import com.chaquo.python.Python
import com.chaquo.python.android.AndroidPlatform
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import org.json.JSONArray
import org.json.JSONObject
import java.util.Calendar

private val Bg = Color(0xFF131313)
private val Surface1 = Color(0xFF1B1B1B)
private val Surface2 = Color(0xFF242424)
private val BorderCol = Color(0xFF2C2C2C)
private val TextMain = Color(0xFFEDEDED)
private val TextSub = Color(0xFF949494)
private val Accent = Color(0xFFE8E8E8)
private val Coral = Color(0xFFE06C58)
private val Sage = Color(0xFF79C285)

private val CharcoalColors = darkColorScheme(
    primary = Accent,
    onPrimary = Bg,
    secondary = Surface2,
    onSecondary = TextMain,
    background = Bg,
    onBackground = TextMain,
    surface = Surface1,
    onSurface = TextMain,
    surfaceVariant = Surface2,
    onSurfaceVariant = TextSub,
    outline = BorderCol,
)

data class PickItem(
    val idx: Int,
    val title: String,
    val durStr: String,
    val playlistTitle: String,
    val area: String,
    val url: String,
    val done: Boolean,
    val skipped: Boolean,
    val part: Int,
    val parts: Int,
    val isChunk: Boolean,
)

data class PlaylistItem(
    val key: String,
    val title: String,
    val area: String,
    val mode: String,
    val daily: Int,
    val targetMin: Int,
    val due: String,
    val days: String,
    val reverse: Boolean,
    val pause: Boolean,
    val watched: Int,
    val total: Int,
    val scheduleDesc: String,
    val eta: String,
)

data class DashboardState(
    val date: String = "",
    val isRestDay: Boolean = false,
    val needsRefresh: Boolean = false,
    val playAllUrl: String = "",
    val playAllCount: Int = 0,
    val playAllDur: String = "",
    val bestUrl: String = "",
    val canUndo: Boolean = false,
    val picks: List<PickItem> = emptyList(),
    val playlists: List<PlaylistItem> = emptyList(),
    val dailyVideos: Int = 6,
    val dailyBudgetMin: Int = 90,
    val restDay: String = "",
    val ytdlpVersion: String = "",
    val notes: List<String> = emptyList(),
)

class MainActivity : ComponentActivity() {
    private val sharedUrlState = mutableStateOf<String?>(null)

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()
        if (!Python.isStarted()) {
            Python.start(AndroidPlatform(this))
        }
        extractSharedUrl(intent)?.let { sharedUrlState.value = it }

        setContent {
            MaterialTheme(colorScheme = CharcoalColors) {
                YtThingApp(
                    sharedUrl = sharedUrlState.value,
                    onConsumeSharedUrl = { sharedUrlState.value = null },
                    onOpenUrl = { openExternalUrl(it) },
                )
            }
        }
    }

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        extractSharedUrl(intent)?.let { sharedUrlState.value = it }
    }

    private fun extractSharedUrl(intent: Intent?): String? {
        if (intent?.action != Intent.ACTION_SEND) return null
        val text = intent.getStringExtra(Intent.EXTRA_TEXT) ?: return null
        val match = Regex("""https?://\S+""").find(text)
        return match?.value ?: text.trim().takeIf { it.isNotEmpty() }
    }

    private fun openExternalUrl(url: String) {
        if (url.isBlank()) return
        val intent = Intent(Intent.ACTION_VIEW, Uri.parse(url)).apply {
            addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
        }
        runCatching { startActivity(intent) }
    }
}

@Composable
private fun YtThingApp(
    sharedUrl: String?,
    onConsumeSharedUrl: () -> Unit,
    onOpenUrl: (String) -> Unit,
) {
    val context = LocalContext.current
    val filesDir = remember { context.filesDir.absolutePath }
    val scope = rememberCoroutineScope()
    val snackbarHostState = remember { SnackbarHostState() }

    var tab by remember { mutableIntStateOf(0) }
    var state by remember { mutableStateOf(DashboardState()) }
    var busy by remember { mutableStateOf(false) }

    var showAddDialog by remember { mutableStateOf(false) }
    var initialAddUrl by remember { mutableStateOf("") }
    var editingPlaylist by remember { mutableStateOf<PlaylistItem?>(null) }
    var showSettings by remember { mutableStateOf(false) }
    var confirmDelete by remember { mutableStateOf<PlaylistItem?>(null) }

    fun runBridge(block: (PyObject) -> String) {
        scope.launch {
            busy = true
            val raw = withContext(Dispatchers.IO) {
                val py = Python.getInstance()
                val mod = py.getModule("app_bridge")
                block(mod)
            }
            busy = false
            val obj = runCatching { JSONObject(raw) }.getOrNull()
            if (obj == null) {
                snackbarHostState.showSnackbar("Unexpected error")
                return@launch
            }
            if (!obj.optBoolean("ok", false)) {
                snackbarHostState.showSnackbar(obj.optString("error", "Action failed"))
                return@launch
            }
            if (obj.has("picks")) {
                state = parseDashboard(obj)
            }
            val msg = obj.optString("message", "")
            if (msg.isNotBlank()) snackbarHostState.showSnackbar(msg)
        }
    }

    LaunchedEffect(Unit) {
        busy = true
        val raw = withContext(Dispatchers.IO) {
            Python.getInstance().getModule("app_bridge").callAttr("get_dashboard", filesDir, false).toString()
        }
        val obj = runCatching { JSONObject(raw) }.getOrNull()
        if (obj != null && obj.optBoolean("ok", false)) {
            state = parseDashboard(obj)
        }
        busy = false
        if (state.needsRefresh) {
            runBridge { it.callAttr("refresh_all", filesDir).toString() }
        }
    }

    LaunchedEffect(sharedUrl) {
        if (!sharedUrl.isNullOrBlank()) {
            initialAddUrl = sharedUrl
            showAddDialog = true
            tab = 1
            onConsumeSharedUrl()
        }
    }

    Scaffold(
        containerColor = Bg,
        snackbarHost = {
            SnackbarHost(snackbarHostState) { data ->
                Snackbar(
                    containerColor = Surface2,
                    contentColor = TextMain,
                    shape = RoundedCornerShape(12.dp),
                    snackbarData = data,
                )
            }
        },
        topBar = {
            Column(
                modifier = Modifier
                    .fillMaxWidth()
                    .background(Bg)
                    .statusBarsPadding()
            ) {
                Row(
                    modifier = Modifier
                        .fillMaxWidth()
                        .padding(horizontal = 20.dp, vertical = 14.dp),
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.SpaceBetween,
                ) {
                    Column {
                        Text(
                            text = "yt-thing",
                            color = TextMain,
                            fontSize = 20.sp,
                            fontWeight = FontWeight.SemiBold,
                            letterSpacing = (-0.3).sp,
                        )
                        if (state.date.isNotBlank()) {
                            Text(
                                text = state.date,
                                color = TextSub,
                                fontSize = 12.sp,
                            )
                        }
                    }
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        if (state.canUndo) {
                            TextButton(
                                onClick = { runBridge { it.callAttr("undo_last", filesDir).toString() } },
                                enabled = !busy,
                                colors = ButtonDefaults.textButtonColors(contentColor = TextSub),
                            ) {
                                Text("Undo", fontSize = 13.sp)
                            }
                        }
                        IconButton(
                            onClick = { runBridge { it.callAttr("refresh_all", filesDir).toString() } },
                            enabled = !busy,
                        ) {
                            Icon(Icons.Rounded.Refresh, contentDescription = "Refresh", tint = TextSub)
                        }
                        IconButton(onClick = { showSettings = true }) {
                            Icon(Icons.Rounded.Settings, contentDescription = "Settings", tint = TextSub)
                        }
                    }
                }
                if (busy) {
                    LinearProgressIndicator(
                        modifier = Modifier.fillMaxWidth().height(2.dp),
                        color = Accent,
                        trackColor = Surface2,
                    )
                } else {
                    HorizontalDivider(color = BorderCol, thickness = 0.5.dp)
                }
            }
        },
        bottomBar = {
            Column(modifier = Modifier.background(Bg).navigationBarsPadding()) {
                HorizontalDivider(color = BorderCol, thickness = 0.5.dp)
                NavigationBar(containerColor = Bg, tonalElevation = 0.dp) {
                    NavigationBarItem(
                        selected = tab == 0,
                        onClick = { tab = 0 },
                        icon = { Icon(Icons.Rounded.Home, contentDescription = "Today") },
                        label = { Text("Today", fontSize = 12.sp) },
                        colors = NavigationBarItemDefaults.colors(
                            selectedIconColor = TextMain,
                            selectedTextColor = TextMain,
                            unselectedIconColor = TextSub,
                            unselectedTextColor = TextSub,
                            indicatorColor = Surface2,
                        ),
                    )
                    NavigationBarItem(
                        selected = tab == 1,
                        onClick = { tab = 1 },
                        icon = { Icon(Icons.Rounded.List, contentDescription = "Playlists") },
                        label = { Text("Playlists", fontSize = 12.sp) },
                        colors = NavigationBarItemDefaults.colors(
                            selectedIconColor = TextMain,
                            selectedTextColor = TextMain,
                            unselectedIconColor = TextSub,
                            unselectedTextColor = TextSub,
                            indicatorColor = Surface2,
                        ),
                    )
                }
            }
        },
    ) { innerPadding ->
        Box(
            modifier = Modifier
                .fillMaxSize()
                .padding(innerPadding)
        ) {
            if (tab == 0) {
                TodayScreen(
                    state = state,
                    busy = busy,
                    onWatch = onOpenUrl,
                    onDone = { idx -> runBridge { it.callAttr("mark_done", filesDir, idx).toString() } },
                    onSkip = { idx -> runBridge { it.callAttr("mark_skip", filesDir, idx).toString() } },
                    onEasy = { runBridge { it.callAttr("add_easy", filesDir).toString() } },
                    onRegen = { runBridge { it.callAttr("regen_today", filesDir).toString() } },
                    onGoAdd = {
                        initialAddUrl = ""
                        showAddDialog = true
                    },
                )
            } else {
                PlaylistsScreen(
                    playlists = state.playlists,
                    busy = busy,
                    onAdd = {
                        initialAddUrl = ""
                        showAddDialog = true
                    },
                    onAddMore = { key -> runBridge { it.callAttr("add_more", filesDir, key).toString() } },
                    onEdit = { editingPlaylist = it },
                    onTogglePause = { key -> runBridge { it.callAttr("toggle_pause", filesDir, key).toString() } },
                    onDelete = { confirmDelete = it },
                )
            }
        }
    }

    if (showAddDialog || editingPlaylist != null) {
        val editing = editingPlaylist
        PlaylistFormDialog(
            editing = editing,
            initialUrl = initialAddUrl,
            existingAreas = state.playlists.map { it.area }.distinct().ifEmpty { listOf("Inbox") },
            onDismiss = {
                showAddDialog = false
                editingPlaylist = null
                initialAddUrl = ""
            },
            onSave = { url, area, dailyStr, targetStr, dueStr, shuffle, reverse ->
                showAddDialog = false
                editingPlaylist = null
                initialAddUrl = ""
                if (editing == null) {
                    runBridge {
                        it.callAttr(
                            "add_playlist",
                            filesDir, url, area, dailyStr, targetStr, dueStr, shuffle, reverse, ""
                        ).toString()
                    }
                } else {
                    runBridge {
                        it.callAttr(
                            "update_playlist",
                            filesDir, editing.key, dailyStr, targetStr, dueStr, shuffle, reverse, editing.pause, editing.days
                        ).toString()
                    }
                }
            },
        )
    }

    if (showSettings) {
        SettingsDialog(
            state = state,
            onDismiss = { showSettings = false },
            onSave = { videos, budgetMin, rest ->
                showSettings = false
                runBridge { it.callAttr("update_config", filesDir, videos, budgetMin, rest).toString() }
            },
            onUpdateYtdlp = {
                showSettings = false
                runBridge { it.callAttr("update_ytdlp", filesDir).toString() }
            },
        )
    }

    confirmDelete?.let { bm ->
        AlertDialog(
            onDismissRequest = { confirmDelete = null },
            containerColor = Surface1,
            titleContentColor = TextMain,
            textContentColor = TextSub,
            title = { Text("Remove playlist?") },
            text = { Text("Remove \"${bm.title}\" from yt-thing?") },
            confirmButton = {
                TextButton(
                    onClick = {
                        confirmDelete = null
                        runBridge { it.callAttr("remove_playlist", filesDir, bm.key).toString() }
                    },
                    colors = ButtonDefaults.textButtonColors(contentColor = Coral),
                ) { Text("Remove") }
            },
            dismissButton = {
                TextButton(
                    onClick = { confirmDelete = null },
                    colors = ButtonDefaults.textButtonColors(contentColor = TextSub),
                ) { Text("Cancel") }
            },
        )
    }
}

@Composable
private fun TodayScreen(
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
            Surface(
                color = Surface1,
                shape = RoundedCornerShape(16.dp),
                border = BorderStroke(1.dp, BorderCol),
            ) {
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
                    Button(
                        onClick = onGoAdd,
                        colors = ButtonDefaults.buttonColors(containerColor = Accent, contentColor = Bg),
                        shape = RoundedCornerShape(12.dp),
                    ) {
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
        contentPadding = PaddingValues(16.dp),
        verticalArrangement = Arrangement.spacedBy(10.dp),
    ) {
        if (state.isRestDay) {
            item {
                Surface(
                    color = Surface1,
                    shape = RoundedCornerShape(14.dp),
                    border = BorderStroke(1.dp, BorderCol),
                ) {
                    Column(Modifier.fillMaxWidth().padding(18.dp)) {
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
                    Button(
                        onClick = { onWatch(primaryUrl) },
                        enabled = primaryUrl.isNotBlank(),
                        modifier = Modifier.weight(1f).height(46.dp),
                        colors = ButtonDefaults.buttonColors(
                            containerColor = Accent,
                            contentColor = Bg,
                            disabledContainerColor = Surface2,
                            disabledContentColor = TextSub,
                        ),
                        shape = RoundedCornerShape(12.dp),
                    ) {
                        Icon(Icons.Rounded.PlayArrow, contentDescription = null, modifier = Modifier.size(18.dp))
                        Spacer(Modifier.width(6.dp))
                        val label = when {
                            state.playAllCount > 0 -> "Play All (${state.playAllCount} · ${state.playAllDur})"
                            primaryUrl.isNotBlank() -> "Watch Next"
                            else -> "All caught up"
                        }
                        Text(label, fontWeight = FontWeight.SemiBold, maxLines = 1, overflow = TextOverflow.Ellipsis)
                    }
                    OutlinedButton(
                        onClick = onEasy,
                        enabled = !busy,
                        modifier = Modifier.height(46.dp),
                        border = BorderStroke(1.dp, BorderCol),
                        colors = ButtonDefaults.outlinedButtonColors(contentColor = TextMain),
                        shape = RoundedCornerShape(12.dp),
                    ) {
                        Text("+ Easy", fontSize = 13.sp)
                    }
                    OutlinedButton(
                        onClick = onRegen,
                        enabled = !busy,
                        modifier = Modifier.height(46.dp),
                        border = BorderStroke(1.dp, BorderCol),
                        colors = ButtonDefaults.outlinedButtonColors(contentColor = TextSub),
                        shape = RoundedCornerShape(12.dp),
                        contentPadding = PaddingValues(horizontal = 12.dp),
                    ) {
                        Text("Rebuild", fontSize = 12.sp)
                    }
                }
            }
        }

        if (state.picks.isEmpty() && !state.isRestDay) {
            item {
                Surface(
                    color = Surface1,
                    shape = RoundedCornerShape(14.dp),
                    border = BorderStroke(1.dp, BorderCol),
                ) {
                    Text(
                        "Nothing left to watch today. Tap Refresh or + Easy to grab a short video.",
                        color = TextSub,
                        fontSize = 13.sp,
                        modifier = Modifier.fillMaxWidth().padding(18.dp),
                    )
                }
            }
        }

        items(state.picks, key = { "${it.idx}_${it.vid}" }) { pick ->
            val faded = pick.done || pick.skipped
            Surface(
                color = Surface1,
                shape = RoundedCornerShape(14.dp),
                border = BorderStroke(1.dp, if (pick.done) Sage.copy(alpha = 0.25f) else BorderCol),
                modifier = Modifier
                    .fillMaxWidth()
                    .alpha(if (faded) 0.55f else 1f)
                    .clickable(enabled = !faded) { onWatch(pick.url) },
            ) {
                Row(
                    modifier = Modifier.padding(horizontal = 14.dp, vertical = 12.dp),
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
                        Spacer(Modifier.height(4.dp))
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
                        IconButton(onClick = { onWatch(pick.url) }, modifier = Modifier.size(36.dp)) {
                            Icon(Icons.Rounded.PlayArrow, contentDescription = "Watch", tint = TextMain)
                        }
                        IconButton(onClick = { onDone(pick.idx) }, enabled = !busy, modifier = Modifier.size(36.dp)) {
                            Icon(Icons.Rounded.Check, contentDescription = "Done", tint = Sage)
                        }
                        IconButton(onClick = { onSkip(pick.idx) }, enabled = !busy, modifier = Modifier.size(36.dp)) {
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
    }
}

@Composable
private fun PlaylistsScreen(
    playlists: List<PlaylistItem>,
    busy: Boolean,
    onAdd: () -> Unit,
    onAddMore: (String) -> Unit,
    onEdit: (PlaylistItem) -> Unit,
    onTogglePause: (String) -> Unit,
    onDelete: (PlaylistItem) -> Unit,
) {
    LazyColumn(
        modifier = Modifier.fillMaxSize(),
        contentPadding = PaddingValues(16.dp),
        verticalArrangement = Arrangement.spacedBy(10.dp),
    ) {
        item {
            Button(
                onClick = onAdd,
                enabled = !busy,
                modifier = Modifier.fillMaxWidth().height(46.dp),
                colors = ButtonDefaults.buttonColors(containerColor = Accent, contentColor = Bg),
                shape = RoundedCornerShape(12.dp),
            ) {
                Icon(Icons.Rounded.Add, contentDescription = null, modifier = Modifier.size(18.dp))
                Spacer(Modifier.width(6.dp))
                Text("Add Playlist or Video", fontWeight = FontWeight.SemiBold)
            }
        }

        items(playlists, key = { it.key }) { pl ->
            Surface(
                color = Surface1,
                shape = RoundedCornerShape(14.dp),
                border = BorderStroke(1.dp, BorderCol),
                modifier = Modifier.fillMaxWidth().alpha(if (pl.pause) 0.6f else 1f),
            ) {
                Column(modifier = Modifier.padding(14.dp)) {
                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.SpaceBetween,
                    ) {
                        Text(
                            text = pl.title,
                            color = TextMain,
                            fontSize = 15.sp,
                            fontWeight = FontWeight.Medium,
                            maxLines = 1,
                            overflow = TextOverflow.Ellipsis,
                            modifier = Modifier.weight(1f),
                        )
                        Spacer(Modifier.width(8.dp))
                        Surface(color = Surface2, shape = RoundedCornerShape(6.dp)) {
                            Text(
                                text = pl.area,
                                color = TextSub,
                                fontSize = 11.sp,
                                modifier = Modifier.padding(horizontal = 8.dp, vertical = 3.dp),
                            )
                        }
                    }

                    Spacer(Modifier.height(6.dp))
                    Text(pl.scheduleDesc, color = TextSub, fontSize = 12.sp)

                    if (pl.total > 0) {
                        Spacer(Modifier.height(8.dp))
                        val frac = (pl.watched.toFloat() / pl.total.toFloat()).coerceIn(0f, 1f)
                        LinearProgressIndicator(
                            progress = { frac },
                            modifier = Modifier.fillMaxWidth().height(3.dp),
                            color = if (pl.due.isNotBlank()) Coral else Accent,
                            trackColor = Surface2,
                        )
                        Spacer(Modifier.height(4.dp))
                        val etaPart = if (pl.eta.isNotBlank()) " · ${pl.eta} left" else ""
                        Text("${pl.watched}/${pl.total} watched$etaPart", color = TextSub, fontSize = 11.sp)
                    }

                    Spacer(Modifier.height(8.dp))
                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.SpaceBetween,
                        verticalAlignment = Alignment.CenterVertically,
                    ) {
                        Row(horizontalArrangement = Arrangement.spacedBy(4.dp)) {
                            TextButton(
                                onClick = { onAddMore(pl.key) },
                                enabled = !busy && !pl.pause,
                                colors = ButtonDefaults.textButtonColors(contentColor = TextMain),
                                contentPadding = PaddingValues(horizontal = 10.dp, vertical = 4.dp),
                            ) { Text("+1 Today", fontSize = 12.sp) }
                            TextButton(
                                onClick = { onTogglePause(pl.key) },
                                enabled = !busy,
                                colors = ButtonDefaults.textButtonColors(contentColor = TextSub),
                                contentPadding = PaddingValues(horizontal = 10.dp, vertical = 4.dp),
                            ) { Text(if (pl.pause) "Resume" else "Pause", fontSize = 12.sp) }
                        }
                        Row {
                            IconButton(onClick = { onEdit(pl) }, modifier = Modifier.size(34.dp)) {
                                Icon(Icons.Rounded.Edit, contentDescription = "Edit", tint = TextSub, modifier = Modifier.size(18.dp))
                            }
                            IconButton(onClick = { onDelete(pl) }, modifier = Modifier.size(34.dp)) {
                                Icon(Icons.Rounded.Delete, contentDescription = "Delete", tint = Coral, modifier = Modifier.size(18.dp))
                            }
                        }
                    }
                }
            }
        }
    }
}

@Composable
private fun PlaylistFormDialog(
    editing: PlaylistItem?,
    initialUrl: String,
    existingAreas: List<String>,
    onDismiss: () -> Unit,
    onSave: (
        url: String,
        area: String,
        dailyStr: String,
        targetStr: String,
        dueStr: String,
        shuffle: Boolean,
        reverse: Boolean,
    ) -> Unit,
) {
    val context = LocalContext.current
    var url by remember { mutableStateOf(initialUrl) }
    var area by remember { mutableStateOf(editing?.area ?: "Inbox") }
    var paceMode by remember {
        mutableIntStateOf(
            when {
                editing != null && editing.targetMin > 0 -> 2
                editing != null && editing.daily > 0 -> 1
                else -> 0
            }
        )
    }
    var paceVal by remember {
        mutableStateOf(
            when {
                editing != null && editing.targetMin > 0 -> editing.targetMin.toString()
                editing != null && editing.daily > 0 -> editing.daily.toString()
                else -> "2"
            }
        )
    }
    var dueStr by remember { mutableStateOf(editing?.due ?: "") }
    var shuffle by remember { mutableStateOf(editing?.mode == "shuffle") }
    var reverse by remember { mutableStateOf(editing?.reverse ?: false) }

    fun openDatePicker() {
        val cal = Calendar.getInstance()
        val parts = dueStr.split("-")
        if (parts.size == 3) {
            parts[0].toIntOrNull()?.let { cal.set(Calendar.YEAR, it) }
            parts[1].toIntOrNull()?.let { cal.set(Calendar.MONTH, it - 1) }
            parts[2].toIntOrNull()?.let { cal.set(Calendar.DAY_OF_MONTH, it) }
        }
        DatePickerDialog(
            context,
            { _, y, m, d -> dueStr = "%04d-%02d-%02d".format(y, m + 1, d) },
            cal.get(Calendar.YEAR),
            cal.get(Calendar.MONTH),
            cal.get(Calendar.DAY_OF_MONTH),
        ).show()
    }

    AlertDialog(
        onDismissRequest = onDismiss,
        containerColor = Surface1,
        titleContentColor = TextMain,
        title = { Text(if (editing == null) "Add Playlist" else editing.title, maxLines = 1, overflow = TextOverflow.Ellipsis) },
        text = {
            Column(
                modifier = Modifier.verticalScroll(rememberScrollState()),
                verticalArrangement = Arrangement.spacedBy(12.dp),
            ) {
                if (editing == null) {
                    OutlinedTextField(
                        value = url,
                        onValueChange = { url = it },
                        label = { Text("YouTube URL") },
                        placeholder = { Text("https://youtube.com/playlist?list=...") },
                        singleLine = true,
                        modifier = Modifier.fillMaxWidth(),
                    )
                    OutlinedTextField(
                        value = area,
                        onValueChange = { area = it },
                        label = { Text("Category") },
                        singleLine = true,
                        modifier = Modifier.fillMaxWidth(),
                    )
                    if (existingAreas.size > 1) {
                        LazyRow(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                            items(existingAreas) { a ->
                                FilterChip(
                                    selected = area == a,
                                    onClick = { area = a },
                                    label = { Text(a, fontSize = 12.sp) },
                                )
                            }
                        }
                    }
                }

                Text("Daily Pace", color = TextSub, fontSize = 12.sp)
                Row(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                    listOf("Auto (1/day)", "Videos/day", "Min/day").forEachIndexed { i, lbl ->
                        FilterChip(
                            selected = paceMode == i,
                            onClick = {
                                paceMode = i
                                if (i == 1 && (paceVal.toIntOrNull() ?: 0) <= 0) paceVal = "2"
                                if (i == 2 && (paceVal.toIntOrNull() ?: 0) <= 0) paceVal = "30"
                            },
                            label = { Text(lbl, fontSize = 11.sp) },
                        )
                    }
                }
                if (paceMode > 0) {
                    OutlinedTextField(
                        value = paceVal,
                        onValueChange = { paceVal = it.filter(Char::isDigit) },
                        label = { Text(if (paceMode == 1) "Videos per day" else "Minutes per day") },
                        keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Number),
                        singleLine = true,
                        modifier = Modifier.fillMaxWidth(),
                    )
                }

                Text("Due Date (optional)", color = TextSub, fontSize = 12.sp)
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(6.dp),
                ) {
                    OutlinedTextField(
                        value = dueStr,
                        onValueChange = { dueStr = it },
                        placeholder = { Text("YYYY-MM-DD") },
                        singleLine = true,
                        modifier = Modifier.weight(1f),
                    )
                    IconButton(onClick = { openDatePicker() }) {
                        Icon(Icons.Rounded.DateRange, contentDescription = "Pick due date", tint = TextMain)
                    }
                    if (dueStr.isNotBlank()) {
                        IconButton(onClick = { dueStr = "" }) {
                            Icon(Icons.Rounded.Close, contentDescription = "Clear due date", tint = TextSub)
                        }
                    }
                }

                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    Text("Shuffle order", color = TextMain, fontSize = 14.sp)
                    Switch(checked = shuffle, onCheckedChange = { shuffle = it })
                }
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    Text("Newest first (reverse)", color = TextMain, fontSize = 14.sp)
                    Switch(checked = reverse, onCheckedChange = { reverse = it })
                }
            }
        },
        confirmButton = {
            TextButton(
                enabled = editing != null || url.isNotBlank(),
                onClick = {
                    val daily = if (paceMode == 1) paceVal else ""
                    val target = if (paceMode == 2) paceVal else ""
                    onSave(url.trim(), area.trim(), daily, target, dueStr.trim(), shuffle, reverse)
                },
                colors = ButtonDefaults.textButtonColors(contentColor = TextMain),
            ) { Text("Save", fontWeight = FontWeight.SemiBold) }
        },
        dismissButton = {
            TextButton(
                onClick = onDismiss,
                colors = ButtonDefaults.textButtonColors(contentColor = TextSub),
            ) { Text("Cancel") }
        },
    )
}

@Composable
private fun SettingsDialog(
    state: DashboardState,
    onDismiss: () -> Unit,
    onSave: (dailyVideos: Int, dailyBudgetMin: Int, restDay: String) -> Unit,
    onUpdateYtdlp: () -> Unit,
) {
    var videos by remember { mutableStateOf(state.dailyVideos.toString()) }
    var budget by remember { mutableStateOf(state.dailyBudgetMin.toString()) }
    var restDay by remember { mutableStateOf(state.restDay) }
    val days = listOf("", "mon", "tue", "wed", "thu", "fri", "sat", "sun")

    AlertDialog(
        onDismissRequest = onDismiss,
        containerColor = Surface1,
        titleContentColor = TextMain,
        title = { Text("Settings") },
        text = {
            Column(
                modifier = Modifier.verticalScroll(rememberScrollState()),
                verticalArrangement = Arrangement.spacedBy(12.dp),
            ) {
                OutlinedTextField(
                    value = videos,
                    onValueChange = { videos = it.filter(Char::isDigit) },
                    label = { Text("Max videos per day") },
                    keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Number),
                    singleLine = true,
                    modifier = Modifier.fillMaxWidth(),
                )
                OutlinedTextField(
                    value = budget,
                    onValueChange = { budget = it.filter(Char::isDigit) },
                    label = { Text("Daily watch budget (minutes)") },
                    keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Number),
                    singleLine = true,
                    modifier = Modifier.fillMaxWidth(),
                )
                Text("Rest day", color = TextSub, fontSize = 12.sp)
                LazyRow(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                    items(days) { d ->
                        FilterChip(
                            selected = restDay == d,
                            onClick = { restDay = d },
                            label = { Text(if (d.isEmpty()) "None" else d.replaceFirstChar(Char::uppercase), fontSize = 11.sp) },
                        )
                    }
                }
                HorizontalDivider(color = BorderCol)
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    Column(Modifier.weight(1f)) {
                        Text("YouTube fetcher", color = TextMain, fontSize = 13.sp)
                        Text("yt-dlp ${state.ytdlpVersion}", color = TextSub, fontSize = 11.sp)
                    }
                    OutlinedButton(
                        onClick = onUpdateYtdlp,
                        border = BorderStroke(1.dp, BorderCol),
                        colors = ButtonDefaults.outlinedButtonColors(contentColor = TextMain),
                    ) { Text("Update", fontSize = 12.sp) }
                }
            }
        },
        confirmButton = {
            TextButton(
                onClick = {
                    onSave(videos.toIntOrNull() ?: 6, budget.toIntOrNull() ?: 90, restDay)
                },
                colors = ButtonDefaults.textButtonColors(contentColor = TextMain),
            ) { Text("Save", fontWeight = FontWeight.SemiBold) }
        },
        dismissButton = {
            TextButton(
                onClick = onDismiss,
                colors = ButtonDefaults.textButtonColors(contentColor = TextSub),
            ) { Text("Cancel") }
        },
    )
}

private fun parseDashboard(obj: JSONObject): DashboardState {
    val picksArr = obj.optJSONArray("picks") ?: JSONArray()
    val picks = (0 until picksArr.length()).map { i ->
        val p = picksArr.getJSONObject(i)
        PickItem(
            idx = p.optInt("idx"),
            title = p.optString("title"),
            durStr = p.optString("dur_str"),
            playlistTitle = p.optString("playlist_title"),
            area = p.optString("area"),
            url = p.optString("url"),
            done = p.optBoolean("done"),
            skipped = p.optBoolean("skipped"),
            part = p.optInt("part", 1),
            parts = p.optInt("parts", 1),
            isChunk = p.optBoolean("is_chunk"),
        )
    }
    val plArr = obj.optJSONArray("playlists") ?: JSONArray()
    val playlists = (0 until plArr.length()).map { i ->
        val pl = plArr.getJSONObject(i)
        PlaylistItem(
            key = pl.optString("key"),
            title = pl.optString("title"),
            area = pl.optString("area"),
            mode = pl.optString("mode"),
            daily = pl.optInt("daily"),
            targetMin = pl.optInt("target_min"),
            due = pl.optString("due"),
            days = pl.optString("days"),
            reverse = pl.optBoolean("reverse"),
            pause = pl.optBoolean("pause"),
            watched = pl.optInt("watched"),
            total = pl.optInt("total"),
            scheduleDesc = pl.optString("schedule_desc"),
            eta = pl.optString("eta"),
        )
    }
    val cfg = obj.optJSONObject("config") ?: JSONObject()
    val notesArr = obj.optJSONArray("notes") ?: JSONArray()
    val notes = (0 until notesArr.length()).map { notesArr.optString(it) }
    return DashboardState(
        date = obj.optString("date"),
        isRestDay = obj.optBoolean("is_rest_day"),
        needsRefresh = obj.optBoolean("needs_refresh"),
        playAllUrl = obj.optString("play_all_url"),
        playAllCount = obj.optInt("play_all_count"),
        playAllDur = obj.optString("play_all_dur"),
        bestUrl = obj.optString("best_url"),
        canUndo = obj.optBoolean("can_undo"),
        picks = picks,
        playlists = playlists,
        dailyVideos = cfg.optInt("daily_videos", 6),
        dailyBudgetMin = cfg.optInt("daily_budget_min", 90),
        restDay = cfg.optString("rest_day"),
        ytdlpVersion = obj.optString("ytdlp_version"),
        notes = notes,
    )
}
