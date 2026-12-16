package org.example.windowpair

import android.app.Application
import android.os.Bundle
import androidx.compose.foundation.Image
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.pico.spatial.ui.design.Button
import com.pico.spatial.ui.design.ButtonDefaults
import com.pico.spatial.ui.design.PicoTheme
import com.pico.spatial.ui.design.Text
import com.pico.spatial.ui.foundation.content.Model
import com.pico.spatial.ui.foundation.content.ModelLoadingState
import com.pico.spatial.ui.foundation.content.Resizability
import com.pico.spatial.ui.foundation.content.Source
import com.pico.spatial.ui.foundation.content.SpatialModelView
import com.pico.spatial.ui.foundation.dsl.DefaultWindowContainer
import com.pico.spatial.ui.foundation.dsl.Placement
import com.pico.spatial.ui.foundation.dsl.SpatialAppScope
import com.pico.spatial.ui.foundation.dsl.WindowContainer
import com.pico.spatial.ui.foundation.dsl.WindowContainerSize
import com.pico.spatial.ui.foundation.dsl.launch
import com.pico.spatial.ui.foundation.effect3d.rotate3D
import com.pico.spatial.ui.foundation.geometry.RotationAxis3D
import com.pico.spatial.ui.foundation.layout.requiredDepth
import com.pico.spatial.ui.platform.containers.LocalSpatialNavigator
import com.pico.spatial.ui.platform.stub.SpatialLaunchActivity

class Launcher : SpatialLaunchActivity()

class WindowPair : Application() {
    override fun onCreate() {
        super.onCreate()
        launch(::windows)
    }
}

private const val CARD = "Card"

private fun windows(scope: SpatialAppScope) = with(scope) {
    DefaultWindowContainer {
        PicoTheme {
            Panel(Modifier.windowConstraints(minWidth = 548.dp, minHeight = 332.dp))
        }
    }
    val cardHeight = if (BuildConfig.HAS_MODEL) 516.dp else 348.dp
    // Placement sees existing containers. On the second open we learn the left tag.
    var leftTag: String? = null
    WindowContainer(
        id = CARD,
        defaultSize = WindowContainerSize(424.dp, cardHeight),
        placement = {
            val anchor = containers.firstOrNull { it.id != CARD }
            val peer = containers.firstOrNull { it.id == CARD }
            if (peer == null) {
                leftTag = null
            } else if (leftTag == null) {
                leftTag = peer.tag
            }
            when {
                anchor == null -> Placement.none()
                peer == null || peer.tag != leftTag -> Placement.left(anchor, 32.dp)
                else -> Placement.right(anchor, 32.dp)
            }
        }
    ) {
        val name = bundle?.getString("card") ?: "?"
        PicoTheme {
            Panel(Modifier.windowConstraints(minWidth = 404.dp, minHeight = cardHeight), name)
        }
    }
}

private val Teal = Color(0xFF006860)
private val Rust = Color(0xFF9D431E)

@Composable
private fun Action(
    label: String, accent: Color? = null, enabled: Boolean = true, click: () -> Unit
) {
    Button(
        modifier = Modifier.width(152.dp).heightIn(min = 60.dp),
        colors = if (accent == null) ButtonDefaults.buttonColors()
            else ButtonDefaults.buttonColors(containerColor = accent, contentColor = Color.White),
        enabled = enabled,
        onClick = click
    ) { Text(label, fontSize = 22.sp) }
}

@Composable
private fun Panel(modifier: Modifier, card: String? = null) {
    Column(
        modifier.fillMaxSize(),
        horizontalAlignment = Alignment.CenterHorizontally,
        verticalArrangement = Arrangement.spacedBy(22.dp, Alignment.CenterVertically)
    ) {
        when {
            card == null -> Controls()
            card == "B" && BuildConfig.HAS_MODEL -> PreviewModel()
            else -> Counter(card)
        }
    }
}

@Composable
private fun Controls() {
    val nav = LocalSpatialNavigator.current
    Image(painterResource(R.drawable.ic_window_pair), null, Modifier.size(80.dp))
    Text(
        if (BuildConfig.HAS_MODEL) "GLB Preview" else "Window Pair",
        fontSize = 42.sp, fontWeight = FontWeight.SemiBold
    )
    Row(horizontalArrangement = Arrangement.spacedBy(14.dp)) {
        for (key in listOf("A", "B")) {
            Action("Open $key", if (key == "A") Teal else Rust) {
                nav.openWindowContainer(CARD, key, Bundle().apply { putString("card", key) })
            }
        }
        Action("Close A") { nav.closeWindowContainer(CARD, "A") }
    }
}

@Composable
private fun Counter(card: String) {
    val nav = LocalSpatialNavigator.current
    var count by rememberSaveable { mutableIntStateOf(0) }
    Text("Card $card", fontSize = 32.sp, fontWeight = FontWeight.Medium)
    Text(count.toString(), fontSize = 80.sp, fontWeight = FontWeight.SemiBold)
    Row(horizontalArrangement = Arrangement.spacedBy(16.dp)) {
        Action("Add one", if (card == "A") Teal else Rust) { count++ }
        Action("Close $card") { nav.closeWindowContainer() }
    }
}

@Composable
private fun PreviewModel() {
    val nav = LocalSpatialNavigator.current
    val source = remember { Source.assets("models/card.glb") }
    var degrees by rememberSaveable { mutableIntStateOf(0) }
    var ready by remember { mutableStateOf(false) }
    Text("Card B   ·   $degrees°", fontSize = 32.sp, fontWeight = FontWeight.Medium)
    SpatialModelView(
        source = source,
        resizability = Resizability.FitInside,
        // Rotate the whole view before sizing so its culling volume rotates with it.
        modifier = Modifier
            .rotate3D(degree = if (ready) degrees.toFloat() else 0f, axis = RotationAxis3D.Y)
            .size(268.dp)
            .requiredDepth(268.dp)
    ) { state ->
        LaunchedEffect(state) { ready = state is ModelLoadingState.Success }
        when (state) {
            is ModelLoadingState.Loading -> Text("Loading model", fontSize = 20.sp)
            is ModelLoadingState.Error -> Text("Model unavailable", fontSize = 20.sp)
            is ModelLoadingState.Success -> Model(model = state.model)
        }
    }
    Row(horizontalArrangement = Arrangement.spacedBy(16.dp)) {
        Action("Turn 30°", Rust, enabled = ready) { degrees = (degrees + 30) % 360 }
        Action("Close B") { nav.closeWindowContainer() }
    }
}
