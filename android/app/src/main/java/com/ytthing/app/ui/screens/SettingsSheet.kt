package com.ytthing.app.ui.screens

import android.net.Uri
import android.os.Environment
import android.provider.DocumentsContract
import androidx.activity.compose.BackHandler
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.interaction.MutableInteractionSource
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.rounded.Close
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.ytthing.app.model.DashboardState
import com.ytthing.app.ui.components.AppFilterChip
import com.ytthing.app.ui.components.OutlinePillButton
import com.ytthing.app.ui.components.PillButton
import com.ytthing.app.ui.components.appTextFieldColors
import com.ytthing.app.ui.theme.Coral
import com.ytthing.app.ui.theme.SubtleBorder
import com.ytthing.app.ui.theme.SubtleDivider
import com.ytthing.app.ui.theme.Surface1
import com.ytthing.app.ui.theme.TextMain
import com.ytthing.app.ui.theme.TextSub

private fun treeUriToPath(uri: Uri): String? {
    val docId = runCatching { DocumentsContract.getTreeDocumentId(uri) }.getOrNull() ?: return null
    val parts = docId.split(":", limit = 2)
    if (parts.isEmpty()) return null
    val volume = parts[0]
    val rel = parts.getOrElse(1) { "" }
    return if (volume.equals("primary", ignoreCase = true)) {
        val base = Environment.getExternalStorageDirectory().absolutePath
        if (rel.isBlank()) base else "$base/$rel"
    } else {
        null
    }
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
fun SettingsSheet(
    state: DashboardState,
    syncDir: String,
    defaultDir: String,
    hasStoragePerm: Boolean,
    onRequestStoragePerm: () -> Unit,
    onDismiss: () -> Unit,
    onSave: (dailyVideos: Int, dailyBudgetMin: Int, restDay: String, onComplete: String, syncDir: String) -> Unit,
    onUpdateYtdlp: () -> Unit,
) {
    var videos by remember { mutableStateOf(state.dailyVideos.toString()) }
    var budget by remember { mutableStateOf(state.dailyBudgetMin.toString()) }
    var restDay by remember { mutableStateOf(state.restDay) }
    var onComplete by remember { mutableStateOf(state.onComplete.ifBlank { "keep" }) }
    var folderPath by remember { mutableStateOf(syncDir) }
    val days = listOf("", "mon", "tue", "wed", "thu", "fri", "sat", "sun")
    val onCompleteOpts = listOf("keep", "archive", "loop")

    val folderPicker = rememberLauncherForActivityResult(
        ActivityResultContracts.OpenDocumentTree()
    ) { uri ->
        if (uri != null) {
            treeUriToPath(uri)?.let { folderPath = it }
        }
    }

    BackHandler(onBack = onDismiss)

    Box(
        modifier = Modifier
            .fillMaxSize()
            .background(Color.Black.copy(alpha = 0.55f))
            .clickable(
                indication = null,
                interactionSource = remember { MutableInteractionSource() },
                onClick = onDismiss,
            ),
        contentAlignment = Alignment.BottomCenter,
    ) {
        Surface(
            modifier = Modifier
                .fillMaxWidth()
                .heightIn(max = 580.dp)
                .clickable(
                    indication = null,
                    interactionSource = remember { MutableInteractionSource() },
                    onClick = {},
                ),
            color = Surface1,
            shape = RoundedCornerShape(topStart = 16.dp, topEnd = 16.dp),
            border = BorderStroke(0.75.dp, SubtleBorder),
        ) {
            Column(modifier = Modifier.fillMaxWidth()) {
                Row(
                    modifier = Modifier
                        .fillMaxWidth()
                        .padding(horizontal = 16.dp, vertical = 10.dp),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    Text(
                        text = "Settings",
                        color = TextMain,
                        fontSize = 17.sp,
                        fontWeight = FontWeight.SemiBold,
                    )
                    IconButton(onClick = onDismiss, modifier = Modifier.size(30.dp)) {
                        Icon(Icons.Rounded.Close, contentDescription = "Close", tint = TextSub, modifier = Modifier.size(18.dp))
                    }
                }
                HorizontalDivider(color = SubtleDivider, thickness = 0.5.dp)

                Column(
                    modifier = Modifier
                        .weight(1f, fill = false)
                        .verticalScroll(rememberScrollState())
                        .padding(horizontal = 14.dp, vertical = 12.dp),
                    verticalArrangement = Arrangement.spacedBy(12.dp),
                ) {
                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.spacedBy(8.dp),
                    ) {
                        OutlinedTextField(
                            value = videos,
                            onValueChange = { videos = it.filter(Char::isDigit) },
                            label = { Text("Max videos/day") },
                            keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Number),
                            singleLine = true,
                            shape = RoundedCornerShape(14.dp),
                            colors = appTextFieldColors(),
                            modifier = Modifier.weight(1f),
                        )
                        OutlinedTextField(
                            value = budget,
                            onValueChange = { budget = it.filter(Char::isDigit) },
                            label = { Text("Budget (min)") },
                            keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Number),
                            singleLine = true,
                            shape = RoundedCornerShape(14.dp),
                            colors = appTextFieldColors(),
                            modifier = Modifier.weight(1f),
                        )
                    }

                    Column(verticalArrangement = Arrangement.spacedBy(6.dp)) {
                        Text("Rest day", color = TextSub, fontSize = 12.sp)
                        FlowRow(
                            horizontalArrangement = Arrangement.spacedBy(5.dp),
                            verticalArrangement = Arrangement.spacedBy(5.dp),
                        ) {
                            days.forEach { d ->
                                AppFilterChip(
                                    selected = restDay == d,
                                    onClick = { restDay = d },
                                    label = if (d.isEmpty()) "None" else d.replaceFirstChar { it.uppercase() },
                                )
                            }
                        }
                    }

                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.SpaceBetween,
                        verticalAlignment = Alignment.CenterVertically,
                    ) {
                        Text("On complete", color = TextSub, fontSize = 12.sp)
                        Row(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                            onCompleteOpts.forEach { opt ->
                                AppFilterChip(
                                    selected = onComplete == opt,
                                    onClick = { onComplete = opt },
                                    label = opt,
                                )
                            }
                        }
                    }

                    HorizontalDivider(color = SubtleDivider, thickness = 0.5.dp)

                    OutlinedTextField(
                        value = folderPath,
                        onValueChange = { folderPath = it },
                        label = { Text("Sync folder (Syncthing)") },
                        placeholder = { Text("/storage/emulated/0/yt") },
                        singleLine = true,
                        shape = RoundedCornerShape(14.dp),
                        colors = appTextFieldColors(),
                        modifier = Modifier.fillMaxWidth(),
                    )
                    Row(
                        horizontalArrangement = Arrangement.spacedBy(8.dp),
                        verticalAlignment = Alignment.CenterVertically,
                    ) {
                        OutlinePillButton(
                            onClick = { folderPicker.launch(null) },
                            contentPadding = PaddingValues(horizontal = 14.dp, vertical = 6.dp),
                        ) { Text("Pick folder", fontSize = 12.sp) }
                        if (folderPath != defaultDir && !hasStoragePerm) {
                            OutlinePillButton(
                                onClick = onRequestStoragePerm,
                                borderColor = Coral.copy(alpha = 0.7f),
                                contentColor = Coral,
                                contentPadding = PaddingValues(horizontal = 14.dp, vertical = 6.dp),
                            ) { Text("Grant access", fontSize = 12.sp) }
                        } else if (folderPath != defaultDir) {
                            OutlinePillButton(
                                onClick = { folderPath = defaultDir },
                                contentColor = TextSub,
                                contentPadding = PaddingValues(horizontal = 14.dp, vertical = 6.dp),
                            ) { Text("Use local", fontSize = 12.sp) }
                        }
                    }

                    HorizontalDivider(color = SubtleDivider, thickness = 0.5.dp)

                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.SpaceBetween,
                        verticalAlignment = Alignment.CenterVertically,
                    ) {
                        Text(
                            text = "yt-dlp ${state.ytdlpVersion.ifBlank { "unknown" }}",
                            color = TextSub,
                            fontSize = 12.sp,
                        )
                        OutlinePillButton(
                            onClick = onUpdateYtdlp,
                            contentPadding = PaddingValues(horizontal = 14.dp, vertical = 6.dp),
                        ) { Text("Update", fontSize = 12.sp) }
                    }
                }

                HorizontalDivider(color = SubtleDivider, thickness = 0.5.dp)
                Row(
                    modifier = Modifier
                        .fillMaxWidth()
                        .padding(horizontal = 16.dp, vertical = 10.dp),
                    horizontalArrangement = Arrangement.End,
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    TextButton(
                        onClick = onDismiss,
                        colors = ButtonDefaults.textButtonColors(contentColor = TextSub),
                    ) { Text("Cancel") }
                    Spacer(Modifier.width(8.dp))
                    PillButton(
                        onClick = {
                            onSave(videos.toIntOrNull() ?: 6, budget.toIntOrNull() ?: 90, restDay, onComplete, folderPath)
                        },
                        contentPadding = PaddingValues(horizontal = 18.dp, vertical = 8.dp),
                    ) { Text("Save", fontWeight = FontWeight.SemiBold) }
                }
            }
        }
    }
}
