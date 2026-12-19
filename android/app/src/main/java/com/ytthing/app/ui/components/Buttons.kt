package com.ytthing.app.ui.components

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.RowScope
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.alpha
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.ytthing.app.ui.theme.Accent
import com.ytthing.app.ui.theme.Bg
import com.ytthing.app.ui.theme.BorderCol
import com.ytthing.app.ui.theme.SubtleBorder
import com.ytthing.app.ui.theme.Surface2
import com.ytthing.app.ui.theme.TextMain
import com.ytthing.app.ui.theme.TextSub

private val PillShape = RoundedCornerShape(50)

@Composable
fun PillButton(
    onClick: () -> Unit,
    modifier: Modifier = Modifier,
    enabled: Boolean = true,
    containerColor: Color = Accent,
    contentColor: Color = Bg,
    contentPadding: PaddingValues = PaddingValues(horizontal = 16.dp, vertical = 5.dp),
    content: @Composable RowScope.() -> Unit,
) {
    Button(
        onClick = onClick,
        enabled = enabled,
        modifier = modifier,
        shape = PillShape,
        colors = ButtonDefaults.buttonColors(
            containerColor = containerColor,
            contentColor = contentColor,
            disabledContainerColor = Surface2,
            disabledContentColor = TextSub,
        ),
        contentPadding = contentPadding,
        content = content,
    )
}

@Composable
fun SecondaryPillButton(
    onClick: () -> Unit,
    modifier: Modifier = Modifier,
    enabled: Boolean = true,
    contentPadding: PaddingValues = PaddingValues(horizontal = 14.dp, vertical = 5.dp),
    content: @Composable RowScope.() -> Unit,
) {
    PillButton(
        onClick = onClick,
        modifier = modifier,
        enabled = enabled,
        containerColor = Surface2,
        contentColor = TextMain,
        contentPadding = contentPadding,
        content = content,
    )
}

@Composable
fun OutlinePillButton(
    onClick: () -> Unit,
    modifier: Modifier = Modifier,
    enabled: Boolean = true,
    borderColor: Color = SubtleBorder,
    contentColor: Color = TextMain,
    contentPadding: PaddingValues = PaddingValues(horizontal = 14.dp, vertical = 5.dp),
    content: @Composable RowScope.() -> Unit,
) {
    OutlinedButton(
        onClick = onClick,
        enabled = enabled,
        modifier = modifier,
        shape = PillShape,
        border = BorderStroke(0.75.dp, borderColor),
        colors = ButtonDefaults.outlinedButtonColors(contentColor = contentColor),
        contentPadding = contentPadding,
        content = content,
    )
}

@Composable
fun AppPill(
    text: String,
    modifier: Modifier = Modifier,
    filled: Boolean = true,
    enabled: Boolean = true,
    shape: RoundedCornerShape = PillShape,
    containerColor: Color = if (filled) Surface2 else Color.Transparent,
    contentColor: Color = if (filled) TextMain else TextSub,
    borderColor: Color = SubtleBorder,
    fontWeight: FontWeight = FontWeight.Normal,
    onClick: (() -> Unit)? = null,
) {
    val baseMod = modifier
        .alpha(if (enabled) 1f else 0.45f)
        .clip(shape)
    val clickMod = if (onClick != null) {
        baseMod.clickable(enabled = enabled, onClick = onClick)
    } else {
        baseMod
    }
    Surface(
        color = containerColor,
        shape = shape,
        border = if (filled) null else BorderStroke(0.75.dp, borderColor),
        modifier = clickMod,
    ) {
        Text(
            text = text,
            color = contentColor,
            fontSize = 11.sp,
            lineHeight = 14.sp,
            fontWeight = fontWeight,
            maxLines = 1,
            overflow = TextOverflow.Ellipsis,
            modifier = Modifier.padding(horizontal = 9.dp, vertical = 2.dp),
        )
    }
}

@Composable
fun AppFilterChip(
    selected: Boolean,
    onClick: () -> Unit,
    label: String,
    modifier: Modifier = Modifier,
) {
    AppPill(
        text = label,
        modifier = modifier,
        filled = selected,
        containerColor = if (selected) Surface2 else Color.Transparent,
        contentColor = if (selected) TextMain else TextSub,
        borderColor = SubtleBorder,
        fontWeight = if (selected) FontWeight.Medium else FontWeight.Normal,
        onClick = onClick,
    )
}
