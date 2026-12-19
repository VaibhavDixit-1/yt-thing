package com.ytthing.app.ui.components

import androidx.compose.material3.OutlinedTextFieldDefaults
import androidx.compose.material3.SwitchDefaults
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Color
import com.ytthing.app.ui.theme.Accent
import com.ytthing.app.ui.theme.Bg
import com.ytthing.app.ui.theme.SubtleBorder
import com.ytthing.app.ui.theme.Surface2
import com.ytthing.app.ui.theme.TextMain
import com.ytthing.app.ui.theme.TextSub

@Composable
fun appTextFieldColors() = OutlinedTextFieldDefaults.colors(
    focusedBorderColor = Accent.copy(alpha = 0.55f),
    unfocusedBorderColor = Color.Transparent,
    focusedTextColor = TextMain,
    unfocusedTextColor = TextMain,
    focusedLabelColor = TextSub,
    unfocusedLabelColor = TextSub,
    cursorColor = Accent,
    focusedPlaceholderColor = TextSub.copy(alpha = 0.6f),
    unfocusedPlaceholderColor = TextSub.copy(alpha = 0.6f),
    focusedContainerColor = Surface2,
    unfocusedContainerColor = Surface2.copy(alpha = 0.7f),
)

@Composable
fun appSwitchColors() = SwitchDefaults.colors(
    checkedThumbColor = Bg,
    checkedTrackColor = Accent,
    checkedBorderColor = Accent,
    uncheckedThumbColor = TextSub,
    uncheckedTrackColor = Surface2,
    uncheckedBorderColor = SubtleBorder,
)
