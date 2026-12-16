package org.example.handsignal

import android.app.Application
import android.content.Context
import android.content.ContextWrapper
import android.content.pm.PackageManager
import android.os.SystemClock
import android.view.KeyEvent
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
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
import androidx.compose.ui.input.key.onPreviewKeyEvent
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.LifecycleEventObserver
import androidx.lifecycle.compose.LocalLifecycleOwner
import com.pico.spatial.tracking.DataProvider
import com.pico.spatial.tracking.hand.HandTrackingProvider
import com.pico.spatial.ui.design.Button
import com.pico.spatial.ui.design.PicoTheme
import com.pico.spatial.ui.design.Text
import com.pico.spatial.ui.foundation.dsl.DefaultWindowContainer
import com.pico.spatial.ui.foundation.dsl.SpatialAppScope
import com.pico.spatial.ui.foundation.dsl.Stage
import com.pico.spatial.ui.foundation.dsl.launch
import com.pico.spatial.ui.platform.containers.LocalSpatialNavigator
import com.pico.spatial.ui.platform.containers.OpenStageResult
import com.pico.spatial.ui.platform.containers.StageStyle
import com.pico.spatial.ui.platform.stub.SpatialLaunchActivity
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.coroutineScope
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch

private const val ACCESS = "com.picovr.permission.HAND_TRACKING"
private const val STAGE = "Signal"
private fun Context.allowed() = checkSelfPermission(ACCESS) == PackageManager.PERMISSION_GRANTED

class Launcher : SpatialLaunchActivity() {
    var asking by mutableStateOf(false)
        private set
    var granted by mutableStateOf(false)
        private set
    var reason by mutableStateOf("")
        private set
    private val request = registerForActivityResult(ActivityResultContracts.RequestPermission()) {
        asking = false
        granted = allowed()
        reason = if (granted) "" else "No access. Tap test still works."
    }

    override fun onResume() {
        super.onResume()
        granted = allowed()
        if (granted) reason = ""
    }

    fun ask() {
        if (asking) return
        asking = true
        try {
            request.launch(ACCESS)
        } catch (_: Exception) {
            asking = false
            reason = "Cannot request access. Tap test still works."
        }
    }
}

class HandSignal : Application() {
    override fun onCreate() {
        super.onCreate()
        launch(::scene)
    }
}

private class Monitor {
    var inStage by mutableStateOf(false)
    var switching by mutableStateOf(false)
    var reading by mutableStateOf(false)
    var status by mutableStateOf("")
    var countdown by mutableStateOf("")
    var sample by mutableStateOf("")
    fun stop() {
        reading = false
        countdown = ""
        sample = ""
    }
}

private fun scene(scope: SpatialAppScope) = with(scope) {
    val monitor = Monitor()
    DefaultWindowContainer {
        PicoTheme {
            Panel(monitor, Modifier.windowConstraints(minWidth = 700.dp, minHeight = 450.dp))
        }
    }
    Stage(id = STAGE) { Observe(monitor) }
}

@Composable
private fun Panel(m: Monitor, modifier: Modifier) {
    val context = LocalContext.current
    val launcher = remember(context) {
        generateSequence(context) { parent -> (parent as? ContextWrapper)?.baseContext?.takeIf { it !== parent } }
            .filterIsInstance<Launcher>().firstOrNull()
    }
    val nav = LocalSpatialNavigator.current
    val jobs = rememberCoroutineScope()
    var taps by remember { mutableIntStateOf(0) }
    fun switchStage() {
        if (m.switching) return
        val exiting = m.inStage
        m.stop()
        m.switching = true
        m.status = ""
        jobs.launch {
            try {
                if (exiting) nav.closeStage()
                else when (nav.openStage(STAGE, StageStyle.Mixed)) {
                    is OpenStageResult.Allowed -> Unit
                    else -> m.status = "Full Space unavailable. Tap test still works."
                }
            } catch (cancel: CancellationException) {
                throw cancel
            } catch (_: Exception) {
                m.status = "Stage request failed. Please retry."
            } finally {
                m.switching = false
            }
        }
    }

    Column(
        modifier.fillMaxSize().onPreviewKeyEvent { event ->
            val key = event.nativeKeyEvent
            if (key.keyCode == KeyEvent.KEYCODE_T && key.action == KeyEvent.ACTION_UP && !key.isCanceled) {
                taps++
                true
            } else false
        },
        horizontalAlignment = Alignment.CenterHorizontally,
        verticalArrangement = Arrangement.spacedBy(18.dp, Alignment.CenterVertically)
    ) {
        Text("Hand Signal", fontSize = 34.sp)
        Text("Check aim and pinch readiness for 10 seconds.", fontSize = 22.sp)
        Text("Optional. No hand data is saved or sent.", fontSize = 20.sp)
        val fallback = when {
            m.inStage -> "Start a check or leave Full Space."
            launcher == null -> "No permission host. Tap test still works."
            launcher.reason.isNotEmpty() -> launcher.reason
            launcher.granted -> "Access granted. Enter Full Space to continue."
            else -> "Tap test works without hand access."
        }
        Text(m.countdown.ifEmpty { m.status.ifEmpty { fallback } }, fontSize = 20.sp)
        if (m.sample.isNotEmpty()) Text(m.sample, fontSize = 20.sp)
        Row(horizontalArrangement = Arrangement.spacedBy(16.dp)) {
            Button(onClick = { taps++ }) { Text("Tap test (T) · $taps") }
            if (m.inStage) {
                Button(enabled = !m.switching, onClick = {
                    if (m.reading) m.stop() else { m.status = ""; m.reading = true }
                }) { Text(if (m.reading) "Stop" else "Check for 10s") }
                Button(enabled = !m.switching, onClick = ::switchStage) { Text("Exit") }
            } else if (launcher != null) {
                Button(enabled = !launcher.asking && !m.switching, onClick = {
                    if (launcher.granted && context.allowed()) switchStage()
                    else { m.status = ""; launcher.ask() }
                }) { Text(if (launcher.granted) "Enter Full Space" else "Allow hand access") }
            }
        }
    }
}

@Composable
private fun Observe(m: Monitor) {
    val owner = LocalLifecycleOwner.current
    val context = LocalContext.current
    DisposableEffect(owner) {
        m.inStage = true
        val observer = LifecycleEventObserver { _, event ->
            if (event == Lifecycle.Event.ON_PAUSE || event == Lifecycle.Event.ON_STOP) m.stop()
        }
        owner.lifecycle.addObserver(observer)
        onDispose {
            owner.lifecycle.removeObserver(observer)
            m.stop()
            m.inStage = false
            m.status = ""
        }
    }

    LaunchedEffect(owner, m.reading) {
        if (!m.reading) return@LaunchedEffect
        try {
            if (!context.allowed()) m.status = "No access. Exit to request permission."
            else if (!owner.lifecycle.currentState.isAtLeast(Lifecycle.State.STARTED))
                m.status = "Wait for Full Space, then retry."
            else monitor(context, m)
        } catch (cancel: CancellationException) {
            throw cancel
        } catch (_: Exception) {
            m.status = "Tracking failed. Tap test still works."
        } finally {
            m.stop()
        }
    }
}

private suspend fun monitor(context: Context, m: Monitor) = coroutineScope {
    val provider = HandTrackingProvider()
    val signal = Signal()
    val end = SystemClock.elapsedRealtime() + 10_000L
    try {
        // PENDING is a live provider. Do not call start() again while waiting.
        provider.start()
        val stream = launch {
            provider.dataFlow.collect { hands ->
                signal.receive(SystemClock.elapsedRealtime(),
                    hands.leftAim?.isReady == true, hands.leftPinch?.isReady == true,
                    hands.rightAim?.isReady == true, hands.rightPinch?.isReady == true)
            }
        }
        try {
            while (m.reading) {
                val now = SystemClock.elapsedRealtime()
                if (now >= end) break
                val state = provider.state
                val support = provider.supportState
                if (!context.allowed() || support == DataProvider.SupportState.WITHOUT_PERMISSION) {
                    m.status = "Access lost. Exit to request permission."
                    return@coroutineScope
                }
                m.countdown = "$state · $support · ${(end - now + 999) / 1000}s"
                m.sample = signal.display(now, state == DataProvider.State.STARTED &&
                    support == DataProvider.SupportState.SUPPORTED)
                delay(minOf(200L, end - now))
            }
        } finally {
            stream.cancel()
        }
    } finally {
        provider.stop()
    }
    m.status = "Check complete. Tap test remains available."
}
