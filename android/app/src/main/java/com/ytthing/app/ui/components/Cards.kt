package com.ytthing.app.ui.components

import androidx.compose.foundation.clickable
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Surface
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.unit.dp
import com.ytthing.app.ui.theme.Surface1

@Composable
fun AppCard(
    modifier: Modifier = Modifier,
    containerColor: Color = Surface1,
    onClick: (() -> Unit)? = null,
    enabled: Boolean = true,
    content: @Composable () -> Unit,
) {
    val shape = RoundedCornerShape(16.dp)
    val clickMod = if (onClick != null) {
        modifier.clip(shape).clickable(enabled = enabled, onClick = onClick)
    } else {
        modifier
    }
    Surface(
        color = containerColor,
        shape = shape,
        modifier = clickMod,
        content = content,
    )
}
