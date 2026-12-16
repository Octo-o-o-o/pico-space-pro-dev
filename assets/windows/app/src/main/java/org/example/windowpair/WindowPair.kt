package org.example.windowpair

import android.app.Application
import android.os.Bundle
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.heightIn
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

private fun windows(scope: SpatialAppScope) = with(scope) {
    DefaultWindowContainer {
        PicoTheme {
            Panel(Modifier.windowConstraints(minWidth = 660.dp, minHeight = 320.dp))
        }
    }
    WindowContainer(id = CARD, defaultSize = WindowContainerSize(660.dp, 320.dp)) {
        val name = bundle?.getString("card") ?: "?"
        PicoTheme {
            Panel(Modifier.windowConstraints(minWidth = 600.dp, minHeight = 300.dp), name)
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
