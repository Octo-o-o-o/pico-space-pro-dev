package org.example.windowpair

import android.app.Application
import android.os.Bundle
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.pico.spatial.ui.design.Button
import com.pico.spatial.ui.design.PicoTheme
import com.pico.spatial.ui.design.Text
import com.pico.spatial.ui.foundation.content.Model
import com.pico.spatial.ui.foundation.content.ModelLoadingState
import com.pico.spatial.ui.foundation.content.Resizability
import com.pico.spatial.ui.foundation.content.Source
import com.pico.spatial.ui.foundation.content.SpatialModelView
import com.pico.spatial.ui.foundation.dsl.DefaultWindowContainer
import com.pico.spatial.ui.foundation.dsl.SpatialAppScope
import com.pico.spatial.ui.foundation.dsl.WindowContainer
import com.pico.spatial.ui.foundation.dsl.WindowContainerSize
import com.pico.spatial.ui.foundation.dsl.launch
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

@Composable
private fun PreviewModel() {
    SpatialModelView(
        source = Source.assets("models/card.glb"),
        resizability = Resizability.FitInside,
        modifier = Modifier.size(250.dp)
    ) { state ->
        when (state) {
            is ModelLoadingState.Loading -> Text("Loading model", fontSize = 20.sp)
            is ModelLoadingState.Error -> Text("Model unavailable", fontSize = 20.sp)
            is ModelLoadingState.Success -> Model(model = state.model)
        }
    }
}

private fun windows(scope: SpatialAppScope) = with(scope) {
    DefaultWindowContainer {
        PicoTheme {
            Panel(Modifier.windowConstraints(minWidth = 660.dp, minHeight = 320.dp))
        }
    }
    val cardHeight = if (BuildConfig.HAS_MODEL) 520.dp else 320.dp
    WindowContainer(id = CARD, defaultSize = WindowContainerSize(660.dp, cardHeight)) {
        val name = bundle?.getString("card") ?: "?"
        PicoTheme {
            Panel(Modifier.windowConstraints(minWidth = 600.dp, minHeight = cardHeight), name)
        }
    }
}

@Composable
private fun Panel(modifier: Modifier, card: String? = null) {
    val nav = LocalSpatialNavigator.current
    var count by rememberSaveable { mutableIntStateOf(0) }
    val button = Modifier.width(164.dp).heightIn(min = 56.dp)
    Column(
        modifier.fillMaxSize(),
        horizontalAlignment = Alignment.CenterHorizontally,
        verticalArrangement = Arrangement.spacedBy(26.dp, Alignment.CenterVertically)
    ) {
        Text(if (card == null) "Window Pair" else "Card $card   ·   $count", fontSize = 36.sp)
        if (card == "B" && BuildConfig.HAS_MODEL) PreviewModel()
        Row(horizontalArrangement = Arrangement.spacedBy(16.dp)) {
            if (card == null) {
                for (key in listOf("A", "B")) {
                    Button(onClick = {
                        nav.openWindowContainer(CARD, key, Bundle().apply { putString("card", key) })
                    }, modifier = button) { Text("Open $key", fontSize = 20.sp) }
                }
                Button(onClick = { nav.closeWindowContainer(CARD, "A") }, modifier = button) {
                    Text("Close A", fontSize = 20.sp)
                }
            } else {
                Button(onClick = { count++ }, modifier = button) { Text("Add one", fontSize = 20.sp) }
                Button(onClick = { nav.closeWindowContainer() }, modifier = button) {
                    Text("Close $card", fontSize = 20.sp)
                }
            }
        }
    }
}
