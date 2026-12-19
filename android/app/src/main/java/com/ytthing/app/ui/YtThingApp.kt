package com.ytthing.app.ui

import android.Manifest
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.net.Uri
import android.os.Build
import android.os.Environment
import android.provider.Settings
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.rounded.Home
import androidx.compose.material.icons.rounded.Menu
import androidx.compose.material.icons.rounded.Refresh
import androidx.compose.material.icons.rounded.Settings
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.NavigationBar
import androidx.compose.material3.NavigationBarItem
import androidx.compose.material3.NavigationBarItemDefaults
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Snackbar
import androidx.compose.material3.SnackbarHost
import androidx.compose.material3.SnackbarHostState
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.core.content.ContextCompat
import com.chaquo.python.PyObject
import com.chaquo.python.Python
import com.ytthing.app.model.DashboardState
import com.ytthing.app.model.PlaylistItem
import com.ytthing.app.model.parseDashboard
import com.ytthing.app.ui.components.AppCard
import com.ytthing.app.ui.components.PillButton
import com.ytthing.app.ui.components.UndoIcon
import com.ytthing.app.ui.screens.PlaylistFormDialog
import com.ytthing.app.ui.screens.PlaylistsScreen
import com.ytthing.app.ui.screens.SettingsSheet
import com.ytthing.app.ui.screens.TodayScreen
import com.ytthing.app.ui.theme.Accent
import com.ytthing.app.ui.theme.Bg
import com.ytthing.app.ui.theme.Coral
import com.ytthing.app.ui.theme.SubtleDivider
import com.ytthing.app.ui.theme.Surface1
import com.ytthing.app.ui.theme.Surface2
import com.ytthing.app.ui.theme.TextMain
import com.ytthing.app.ui.theme.TextSub
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import org.json.JSONObject

private fun hasStoragePermission(context: Context): Boolean {
    return if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.R) {
        Environment.isExternalStorageManager()
    } else {
        ContextCompat.checkSelfPermission(
            context,
            Manifest.permission.WRITE_EXTERNAL_STORAGE
        ) == PackageManager.PERMISSION_GRANTED
    }
}

@Composable
fun YtThingApp(
    sharedUrl: String?,
    onConsumeSharedUrl: () -> Unit,
    onOpenUrl: (String) -> Unit,
) {
    val context = LocalContext.current
    val appFilesDir = remember { context.filesDir.absolutePath }
    val prefs = remember { context.getSharedPreferences("yt_prefs", Context.MODE_PRIVATE) }
    var filesDir by remember {
        mutableStateOf(prefs.getString("sync_dir", appFilesDir) ?: appFilesDir)
    }
    var storageGranted by remember { mutableStateOf(hasStoragePermission(context)) }
    val scope = rememberCoroutineScope()
    val snackbarHostState = remember { SnackbarHostState() }

    val legacyPermLauncher = rememberLauncherForActivityResult(
        ActivityResultContracts.RequestMultiplePermissions()
    ) {
        storageGranted = hasStoragePermission(context)
    }

    fun requestFolderPermission() {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.R) {
            val intent = Intent(
                Settings.ACTION_MANAGE_APP_ALL_FILES_ACCESS_PERMISSION,
                Uri.parse("package:${context.packageName}")
            )
            runCatching { context.startActivity(intent) }.onFailure {
                runCatching {
                    context.startActivity(Intent(Settings.ACTION_MANAGE_ALL_FILES_ACCESS_PERMISSION))
                }
            }
        } else {
            legacyPermLauncher.launch(
                arrayOf(
                    Manifest.permission.READ_EXTERNAL_STORAGE,
                    Manifest.permission.WRITE_EXTERNAL_STORAGE,
                )
            )
        }
    }

    val needsExternalPerm = filesDir != appFilesDir && !storageGranted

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
            storageGranted = hasStoragePermission(context)
            if (filesDir != appFilesDir && !storageGranted) {
                snackbarHostState.showSnackbar("Grant folder access in Settings first")
                return@launch
            }
            busy = true
            val raw = withContext(Dispatchers.IO) {
                runCatching {
                    val py = Python.getInstance()
                    val mod = py.getModule("app_bridge")
                    block(mod)
                }.getOrElse { e ->
                    JSONObject().put("ok", false).put("error", e.message ?: "Error").toString()
                }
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

    LaunchedEffect(filesDir, storageGranted) {
        storageGranted = hasStoragePermission(context)
        if (filesDir != appFilesDir && !storageGranted) return@LaunchedEffect
        busy = true
        val raw = withContext(Dispatchers.IO) {
            runCatching {
                Python.getInstance().getModule("app_bridge").callAttr("get_dashboard", filesDir, false).toString()
            }.getOrElse { e ->
                JSONObject().put("ok", false).put("error", e.message ?: "Load failed").toString()
            }
        }
        val obj = runCatching { JSONObject(raw) }.getOrNull()
        if (obj != null && obj.optBoolean("ok", false)) {
            state = parseDashboard(obj)
        } else if (obj != null) {
            snackbarHostState.showSnackbar(obj.optString("error", "Failed to load folder"))
        }
        busy = false
        if (obj != null && obj.optBoolean("ok", false) && state.needsRefresh) {
            runBridge { it.callAttr("refresh_all", filesDir).toString() }
        }
    }

    val lifecycleOwner = androidx.compose.ui.platform.LocalLifecycleOwner.current
    DisposableEffect(lifecycleOwner) {
        val observer = androidx.lifecycle.LifecycleEventObserver { _, event ->
            if (event == androidx.lifecycle.Lifecycle.Event.ON_RESUME) {
                storageGranted = hasStoragePermission(context)
            }
        }
        lifecycleOwner.lifecycle.addObserver(observer)
        onDispose { lifecycleOwner.lifecycle.removeObserver(observer) }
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
                    shape = RoundedCornerShape(14.dp),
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
                        .padding(horizontal = 18.dp, vertical = 10.dp),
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
                            IconButton(
                                onClick = { runBridge { it.callAttr("undo_last", filesDir).toString() } },
                                enabled = !busy,
                                modifier = Modifier.size(38.dp),
                            ) {
                                Icon(UndoIcon, contentDescription = "Undo", tint = TextSub, modifier = Modifier.size(20.dp))
                            }
                        }
                        IconButton(
                            onClick = { runBridge { it.callAttr("refresh_all", filesDir).toString() } },
                            enabled = !busy,
                            modifier = Modifier.size(38.dp),
                        ) {
                            Icon(Icons.Rounded.Refresh, contentDescription = "Refresh", tint = TextSub, modifier = Modifier.size(20.dp))
                        }
                        IconButton(
                            onClick = { showSettings = true },
                            modifier = Modifier.size(38.dp),
                        ) {
                            Icon(Icons.Rounded.Settings, contentDescription = "Settings", tint = TextSub, modifier = Modifier.size(20.dp))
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
                    HorizontalDivider(color = SubtleDivider, thickness = 0.5.dp)
                }
            }
        },
        bottomBar = {
            Column(modifier = Modifier.background(Bg).navigationBarsPadding()) {
                HorizontalDivider(color = SubtleDivider, thickness = 0.5.dp)
                NavigationBar(
                    containerColor = Bg,
                    tonalElevation = 0.dp,
                    modifier = Modifier.height(62.dp),
                ) {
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
                            indicatorColor = Color.Transparent,
                        ),
                    )
                    NavigationBarItem(
                        selected = tab == 1,
                        onClick = { tab = 1 },
                        icon = { Icon(Icons.Rounded.Menu, contentDescription = "Playlists") },
                        label = { Text("Playlists", fontSize = 12.sp) },
                        colors = NavigationBarItemDefaults.colors(
                            selectedIconColor = TextMain,
                            selectedTextColor = TextMain,
                            unselectedIconColor = TextSub,
                            unselectedTextColor = TextSub,
                            indicatorColor = Color.Transparent,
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
            if (needsExternalPerm) {
                Column(
                    modifier = Modifier.fillMaxSize().padding(24.dp),
                    verticalArrangement = Arrangement.Center,
                    horizontalAlignment = Alignment.CenterHorizontally,
                ) {
                    AppCard {
                        Column(
                            modifier = Modifier.padding(24.dp),
                            horizontalAlignment = Alignment.CenterHorizontally,
                        ) {
                            Text("Folder access needed", color = TextMain, fontSize = 18.sp, fontWeight = FontWeight.Medium)
                            Spacer(Modifier.height(6.dp))
                            Text(
                                "Allow file access so yt-thing can read and write your synced folder:\n$filesDir",
                                color = TextSub,
                                fontSize = 13.sp,
                            )
                            Spacer(Modifier.height(16.dp))
                            PillButton(onClick = { requestFolderPermission() }) {
                                Text("Grant Folder Access", fontWeight = FontWeight.Medium)
                            }
                        }
                    }
                }
            } else if (tab == 0) {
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
                    onSnooze = { key, days -> runBridge { it.callAttr("snooze_playlist", filesDir, key, days).toString() } },
                    onUnsnooze = { key -> runBridge { it.callAttr("unsnooze_playlist", filesDir, key).toString() } },
                    onReset = { key -> runBridge { it.callAttr("reset_playlist", filesDir, key).toString() } },
                    onDelete = { confirmDelete = it },
                )
            }

            if (showSettings) {
                SettingsSheet(
                    state = state,
                    syncDir = filesDir,
                    defaultDir = appFilesDir,
                    hasStoragePerm = storageGranted,
                    onRequestStoragePerm = { requestFolderPermission() },
                    onDismiss = { showSettings = false },
                    onSave = { videos, budgetMin, rest, onComplete, newDir ->
                        showSettings = false
                        val cleanDir = newDir.trim().ifBlank { appFilesDir }
                        if (cleanDir != filesDir) {
                            prefs.edit().putString("sync_dir", cleanDir).apply()
                            filesDir = cleanDir
                        } else {
                            runBridge { it.callAttr("update_config", filesDir, videos, budgetMin, rest, onComplete).toString() }
                        }
                    },
                    onUpdateYtdlp = {
                        showSettings = false
                        runBridge { it.callAttr("update_ytdlp", appFilesDir).toString() }
                    },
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
            onSave = { url, area, dailyStr, targetStr, dueStr, daysStr, shuffle, reverse ->
                showAddDialog = false
                editingPlaylist = null
                initialAddUrl = ""
                if (editing == null) {
                    runBridge {
                        it.callAttr(
                            "add_playlist",
                            filesDir, url, area, dailyStr, targetStr, dueStr, shuffle, reverse, daysStr
                        ).toString()
                    }
                } else {
                    runBridge {
                        it.callAttr(
                            "update_playlist",
                            filesDir, editing.key, dailyStr, targetStr, dueStr, shuffle, reverse, editing.pause, daysStr
                        ).toString()
                    }
                }
            },
        )
    }

    confirmDelete?.let { bm ->
        AlertDialog(
            onDismissRequest = { confirmDelete = null },
            containerColor = Surface1,
            titleContentColor = TextMain,
            textContentColor = TextSub,
            shape = RoundedCornerShape(16.dp),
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
