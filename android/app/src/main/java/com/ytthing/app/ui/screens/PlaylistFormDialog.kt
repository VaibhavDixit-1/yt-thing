package com.ytthing.app.ui.screens

import android.app.DatePickerDialog
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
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
import androidx.compose.material3.Switch
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.ui.window.Dialog
import androidx.compose.ui.window.DialogProperties
import com.ytthing.app.model.PlaylistItem
import com.ytthing.app.ui.components.AppFilterChip
import com.ytthing.app.ui.components.OutlinePillButton
import com.ytthing.app.ui.components.PillButton
import com.ytthing.app.ui.components.appSwitchColors
import com.ytthing.app.ui.components.appTextFieldColors
import com.ytthing.app.ui.theme.SubtleBorder
import com.ytthing.app.ui.theme.SubtleDivider
import com.ytthing.app.ui.theme.Surface1
import com.ytthing.app.ui.theme.TextMain
import com.ytthing.app.ui.theme.TextSub
import java.util.Calendar

@OptIn(ExperimentalLayoutApi::class)
@Composable
fun PlaylistFormDialog(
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
        daysStr: String,
        shuffle: Boolean,
        reverse: Boolean,
    ) -> Unit,
) {
    val context = LocalContext.current
    var url by remember { mutableStateOf(initialUrl) }
    var area by remember { mutableStateOf(editing?.area ?: "Inbox") }
    var paceMode by remember {
        mutableIntStateOf(
            if (editing != null && editing.targetMin > 0) 1 else 0
        )
    }
    var paceVal by remember {
        mutableStateOf(
            when {
                editing != null && editing.targetMin > 0 -> editing.targetMin.toString()
                editing != null && editing.daily > 0 -> editing.daily.toString()
                else -> "1"
            }
        )
    }
    var dueStr by remember { mutableStateOf(editing?.due ?: "") }
    var selectedDays by remember {
        mutableStateOf(
            (editing?.days ?: "").split(",").map { it.trim().lowercase() }.filter { it.isNotEmpty() }.toSet()
        )
    }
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

    Dialog(
        onDismissRequest = onDismiss,
        properties = DialogProperties(usePlatformDefaultWidth = false),
    ) {
        Surface(
            modifier = Modifier
                .fillMaxWidth()
                .padding(horizontal = 16.dp)
                .heightIn(max = 620.dp),
            color = Surface1,
            shape = RoundedCornerShape(16.dp),
            border = BorderStroke(0.75.dp, SubtleBorder),
        ) {
            Column(modifier = Modifier.fillMaxWidth()) {
                Text(
                    text = if (editing == null) "Add Playlist" else editing.title,
                    color = TextMain,
                    fontSize = 18.sp,
                    fontWeight = FontWeight.SemiBold,
                    maxLines = 1,
                    overflow = TextOverflow.Ellipsis,
                    modifier = Modifier.padding(horizontal = 16.dp, vertical = 14.dp),
                )
                HorizontalDivider(color = SubtleDivider, thickness = 0.5.dp)

                Column(
                    modifier = Modifier
                        .weight(1f, fill = false)
                        .verticalScroll(rememberScrollState())
                        .padding(horizontal = 16.dp, vertical = 12.dp),
                    verticalArrangement = Arrangement.spacedBy(10.dp),
                ) {
                    if (editing == null) {
                        OutlinedTextField(
                            value = url,
                            onValueChange = { url = it },
                            label = { Text("YouTube URL") },
                            placeholder = { Text("https://youtube.com/playlist?list=...") },
                            singleLine = true,
                            shape = RoundedCornerShape(14.dp),
                            colors = appTextFieldColors(),
                            modifier = Modifier.fillMaxWidth(),
                        )
                        OutlinedTextField(
                            value = area,
                            onValueChange = { area = it },
                            label = { Text("Category") },
                            singleLine = true,
                            shape = RoundedCornerShape(14.dp),
                            colors = appTextFieldColors(),
                            modifier = Modifier.fillMaxWidth(),
                        )
                        if (existingAreas.size > 1) {
                            FlowRow(
                                horizontalArrangement = Arrangement.spacedBy(6.dp),
                                verticalArrangement = Arrangement.spacedBy(6.dp),
                            ) {
                                existingAreas.forEach { a ->
                                    AppFilterChip(
                                        selected = area == a,
                                        onClick = { area = a },
                                        label = a,
                                    )
                                }
                            }
                        }
                    }

                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.SpaceBetween,
                        verticalAlignment = Alignment.CenterVertically,
                    ) {
                        Text("Daily pace", color = TextSub, fontSize = 12.sp)
                        Row(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                            listOf("Videos/day", "Min/day").forEachIndexed { i, lbl ->
                                AppFilterChip(
                                    selected = paceMode == i,
                                    onClick = {
                                        paceMode = i
                                        if (i == 0 && (paceVal.toIntOrNull() ?: 0) <= 0) paceVal = "1"
                                        if (i == 1 && (paceVal.toIntOrNull() ?: 0) <= 0) paceVal = "30"
                                    },
                                    label = lbl,
                                )
                            }
                        }
                    }
                    OutlinedTextField(
                        value = paceVal,
                        onValueChange = { paceVal = it.filter(Char::isDigit) },
                        label = { Text(if (paceMode == 0) "Videos per day" else "Minutes per day") },
                        keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Number),
                        singleLine = true,
                        shape = RoundedCornerShape(14.dp),
                        colors = appTextFieldColors(),
                        modifier = Modifier.fillMaxWidth(),
                    )

                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.spacedBy(8.dp),
                    ) {
                        OutlinedTextField(
                            value = dueStr,
                            onValueChange = { dueStr = it },
                            label = { Text("Due date (optional)") },
                            placeholder = { Text("YYYY-MM-DD") },
                            singleLine = true,
                            shape = RoundedCornerShape(14.dp),
                            colors = appTextFieldColors(),
                            modifier = Modifier.weight(1f),
                        )
                        OutlinePillButton(
                            onClick = { openDatePicker() },
                            contentPadding = PaddingValues(horizontal = 14.dp, vertical = 10.dp),
                        ) {
                            Text("Pick", fontSize = 12.sp)
                        }
                        if (dueStr.isNotBlank()) {
                            IconButton(onClick = { dueStr = "" }, modifier = Modifier.size(32.dp)) {
                                Icon(Icons.Rounded.Close, contentDescription = "Clear due date", tint = TextSub)
                            }
                        }
                    }

                    Text("Days (optional)", color = TextSub, fontSize = 12.sp)
                    val allDays = listOf("mon", "tue", "wed", "thu", "fri", "sat", "sun")
                    FlowRow(
                        horizontalArrangement = Arrangement.spacedBy(6.dp),
                        verticalArrangement = Arrangement.spacedBy(6.dp),
                    ) {
                        allDays.forEach { d ->
                            AppFilterChip(
                                selected = d in selectedDays,
                                onClick = {
                                    selectedDays = if (d in selectedDays) selectedDays - d else selectedDays + d
                                },
                                label = d.replaceFirstChar { it.uppercase() },
                            )
                        }
                    }

                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.SpaceBetween,
                        verticalAlignment = Alignment.CenterVertically,
                    ) {
                        Text("Shuffle order", color = TextMain, fontSize = 14.sp)
                        Switch(checked = shuffle, onCheckedChange = { shuffle = it }, colors = appSwitchColors())
                    }

                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.SpaceBetween,
                        verticalAlignment = Alignment.CenterVertically,
                    ) {
                        Text("Newest first (reverse)", color = TextMain, fontSize = 14.sp)
                        Switch(checked = reverse, onCheckedChange = { reverse = it }, colors = appSwitchColors())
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
                        enabled = editing != null || url.isNotBlank(),
                        onClick = {
                            val daily = if (paceMode == 0) paceVal.ifBlank { "1" } else ""
                            val target = if (paceMode == 1) paceVal else ""
                            val daysOrdered = listOf("mon", "tue", "wed", "thu", "fri", "sat", "sun")
                                .filter { it in selectedDays }
                                .joinToString(",")
                            onSave(url.trim(), area.trim(), daily, target, dueStr.trim(), daysOrdered, shuffle, reverse)
                        },
                        contentPadding = PaddingValues(horizontal = 18.dp, vertical = 8.dp),
                    ) { Text("Save", fontWeight = FontWeight.SemiBold) }
                }
            }
        }
    }
}
