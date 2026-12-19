package com.ytthing.app.ui.theme

import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.darkColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Color

val Bg = Color(0xFF0A0A0A)
val Surface1 = Color(0xFF151515)
val Surface2 = Color(0xFF212121)
val BorderCol = Color(0xFF2E2E2E)
val SubtleBorder = Color(0xFF252525)
val SubtleDivider = Color(0xFF202020)
val TextMain = Color(0xFFEDEDED)
val TextSub = Color(0xFF8E8E8E)
val Accent = Color(0xFFE8E8E8)
val Coral = Color(0xFFE06C58)
val Orange = Color(0xFFE59852)
val Sage = Color(0xFF79C285)
val Lavender = Color(0xFFA78BFA)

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

@Composable
fun YtThingTheme(content: @Composable () -> Unit) {
    MaterialTheme(
        colorScheme = CharcoalColors,
        content = content,
    )
}
