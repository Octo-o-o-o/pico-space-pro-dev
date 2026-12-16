package org.example.lightgrove

import android.app.Application
import android.view.KeyEvent
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.focusable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.shape.RoundedCornerShape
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
import androidx.compose.ui.focus.FocusRequester
import androidx.compose.ui.focus.focusRequester
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.input.key.onPreviewKeyEvent
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.pico.spatial.core.ecs.CollisionComponent
import com.pico.spatial.core.ecs.Entity
import com.pico.spatial.core.ecs.InteractableComponent
import com.pico.spatial.core.ecs.ModelComponent
import com.pico.spatial.core.ecs.TransformComponent
import com.pico.spatial.core.ecs.resource.MeshResource
import com.pico.spatial.core.ecs.resource.PhysicallyBasedMaterial
import com.pico.spatial.core.ecs.resource.PhysicsMaterialResource
import com.pico.spatial.core.ecs.resource.ShapeResource
import com.pico.spatial.core.ecs.resource.UnlitMaterial
import com.pico.spatial.core.math.Color4
import com.pico.spatial.core.math.Vector3
import com.pico.spatial.ui.design.Button
import com.pico.spatial.ui.design.ButtonDefaults
import com.pico.spatial.ui.design.PicoTheme
import com.pico.spatial.ui.design.Text
import com.pico.spatial.ui.foundation.content.SpatialView
import com.pico.spatial.ui.foundation.dsl.DefaultWindowContainer
import com.pico.spatial.ui.foundation.dsl.SpatialAppScope
import com.pico.spatial.ui.foundation.dsl.Stage
import com.pico.spatial.ui.foundation.dsl.launch
import com.pico.spatial.ui.foundation.gesture.TargetEntity
import com.pico.spatial.ui.foundation.gesture.detectSpatialTapGesture
import com.pico.spatial.ui.platform.containers.LocalSpatialNavigator
import com.pico.spatial.ui.platform.containers.OpenStageResult
import com.pico.spatial.ui.platform.containers.StageStyle
import com.pico.spatial.ui.platform.stub.SpatialLaunchActivity
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.launch

private const val STAGE = "Grove"
private val route = intArrayOf(1, 0, 2, 0, 1, 2)
private val directions = listOf("Left", "Center", "Right")
private val ink = Color(0xFF0A3134)
private val mint = Color(0xFF79E5CD)

class Launcher : SpatialLaunchActivity()

class Grove : Application() {
    override fun onCreate() {
        super.onCreate()
        launch(::mainScene)
    }
}

// The launcher stays in Full Space. Use it as the control panel, not an overlay
// in front of the scene. Both input routes advance the same discrete round.
private class Round {
    var message by mutableStateOf<String?>(null)
    var pending by mutableStateOf(false)
    var inStage by mutableStateOf(false)
    var seated by mutableStateOf(false)
    var progress by mutableIntStateOf(0)
    var retry by mutableStateOf(false)
    val target get() = route.getOrNull(progress)

    fun choose(index: Int) {
        if (!inStage || pending || target == null) return
        retry = index != target
        if (!retry) progress++
    }

    fun reset() {
        progress = 0
        retry = false
    }
}

private fun mainScene(scope: SpatialAppScope) = with(scope) {
    val round = Round()
    DefaultWindowContainer {
        PicoTheme {
            Panel(round, Modifier.windowConstraints(minWidth = 580.dp, minHeight = 370.dp))
        }
    }
    Stage(id = STAGE) {
        DisposableEffect(round) {
            round.reset()
            round.inStage = true
            onDispose { round.inStage = false }
        }
        GroveScene(round)
    }
}

@Composable
private fun stageAction(round: Round): () -> Unit {
    val navigator = LocalSpatialNavigator.current
    val jobs = rememberCoroutineScope()
    return action@ {
        if (round.pending) return@action
        val closing = round.inStage
        round.pending = true
        round.message = null
        jobs.launch {
            try {
                if (closing) navigator.closeStage()
                else round.message = when (val result = navigator.openStage(STAGE, StageStyle.Mixed)) {
                    is OpenStageResult.Allowed -> null
                    is OpenStageResult.NotAllowed -> "Stage unavailable. Try again later."
                    is OpenStageResult.Error -> "Could not enter (code ${result.code})."
                }
            } catch (error: CancellationException) {
                throw error
            } catch (_: Exception) {
                round.message = "Stage request failed. Try again."
            } finally {
                round.pending = false
            }
        }
    }
}

private fun Modifier.roundKeys(round: Round, exit: () -> Unit): Modifier =
    onPreviewKeyEvent { event ->
        if (!round.inStage || round.pending) return@onPreviewKeyEvent false
        val key = event.nativeKeyEvent
        if (key.action != KeyEvent.ACTION_UP || key.isCanceled) return@onPreviewKeyEvent false
        when (key.keyCode) {
            in KeyEvent.KEYCODE_1..KeyEvent.KEYCODE_3 -> round.choose(key.keyCode - KeyEvent.KEYCODE_1)
            KeyEvent.KEYCODE_R -> round.reset()
            KeyEvent.KEYCODE_H -> round.seated = !round.seated
            KeyEvent.KEYCODE_X -> exit()
            else -> return@onPreviewKeyEvent false
        }
        true
    }

@Composable
private fun Panel(round: Round, modifier: Modifier) {
    val switchStage = stageAction(round)
    val pending = round.pending
    val message = round.message
    Column(
        modifier.fillMaxSize().roundKeys(round, switchStage),
        horizontalAlignment = Alignment.CenterHorizontally,
        verticalArrangement = Arrangement.spacedBy(18.dp, Alignment.CenterVertically)
    ) {
        if (!round.inStage) {
            Image(painterResource(R.drawable.ic_grove), null, Modifier.size(84.dp))
            Text("Light Grove", fontSize = 40.sp, fontWeight = FontWeight.SemiBold)
            Text(message ?: "Find six lights in mixed reality. Stay in place.", fontSize = 22.sp)
            Action("Enter grove", !pending, true, switchStage)
        } else {
            val target = round.target
            val done = target == null
            Text(if (done) "Grove complete" else "Light Grove   ·   ${round.progress} / ${route.size}",
                fontSize = 34.sp, fontWeight = FontWeight.SemiBold)
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                repeat(route.size) { index ->
                    Box(Modifier.size(74.dp, 8.dp).background(
                        if (index < round.progress) Color(0xFF087260) else Color(0x330A3134),
                        RoundedCornerShape(4.dp)
                    ))
                }
            }
            val hint = when {
                target == null -> "All six found. Play another round?"
                round.retry -> "Try again. The ring is at ${directions[target].lowercase()}."
                round.seated -> "Gold ring · ${directions[target]}   /   Move panel if needed."
                else -> "Tap the large orb or press 1, 2, 3."
            }
            Text(message ?: hint, fontSize = 22.sp)
            if (!done) {
                Row(horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                    directions.forEachIndexed { index, label ->
                        Action(label, !pending, true) { round.choose(index) }
                    }
                }
            }
            Row(horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                Action(if (done) "Play again" else "Reset", !pending, done) { round.reset() }
                Action(if (round.seated) "Standing" else "Seated", !pending) { round.seated = !round.seated }
                Action("Exit", !pending, false, switchStage)
            }
        }
    }
}

@Composable
private fun Action(label: String, enabled: Boolean, accent: Boolean = false, onClick: () -> Unit) {
    Button(
        modifier = Modifier.width(164.dp).heightIn(min = 64.dp),
        colors = if (accent) ButtonDefaults.buttonColors(containerColor = mint, contentColor = ink)
            else ButtonDefaults.buttonColors(),
        enabled = enabled,
        onClick = onClick
    ) { Text(label, fontSize = 22.sp, fontWeight = FontWeight.Medium) }
}

private fun Entity.place(x: Float, y: Float, z: Float, scale: Float = 1f) {
    components.get<TransformComponent>()?.apply {
        position = Vector3(x, y, z)
        scaleVector = Vector3(scale, scale, scale)
    }
}

private class GroveEntities {
    val orbs = mutableListOf<Entity>()
    var ring: Entity? = null

    fun release() {
        ring?.let { if (it.valid) it.destroy() }
        ring = null
        orbs.forEach { if (it.valid) it.destroy() }
        orbs.clear()
    }
}

@Composable
private fun GroveScene(round: Round) {
    val context = LocalContext.current
    val focus = remember { FocusRequester() }
    val switchStage = stageAction(round)
    val scene = remember { GroveEntities() }
    DisposableEffect(scene) { onDispose { scene.release() } }
    LaunchedEffect(focus) { focus.requestFocus() }
    SpatialView(
        modifier = Modifier.fillMaxSize()
            .roundKeys(round, switchStage)
            .focusRequester(focus)
            .focusable()
            .pointerInput(context) {
                detectSpatialTapGesture(context, TargetEntity.any()) { event ->
                    val index = scene.orbs.indexOf(event.targetEntity)
                    if (index >= 0) round.choose(index)
                }
            },
        initial = { content, _ ->
            repeat(3) {
                val orb = Entity().also { scene.orbs.add(it) }
                val material = PhysicallyBasedMaterial.create().apply {
                    setBaseColor(Color4(0.06f, 0.65f, 0.52f, 1f))
                    setEmissiveColor(Color4(0.01f, 0.13f, 0.10f, 1f))
                    setRoughness(0.28f)
                }
                orb.components.set(ModelComponent(MeshResource.createSphere(0.106f), material))
                orb.components.set(InteractableComponent())
                orb.components.set(CollisionComponent(
                    collisionShape = listOf(ShapeResource.createSphere(0.106f)),
                    physicsMaterial = PhysicsMaterialResource()
                ))
                content.addEntity(orb)
            }
            val ring = Entity().also { scene.ring = it }
            ring.components.set(ModelComponent(
                MeshResource.createTorus(0.134f, 0.115f),
                UnlitMaterial.create().apply { setBaseColor(Color4(1f, 0.54f, 0.10f, 1f)) }
            ))
            content.addEntity(ring)
        },
        update = { _, _ ->
            // Stage units are metres. +Y points up, -Z looks forward at entry.
            val target = round.target
            val height = if (round.seated) 1.66f else 2.12f
            scene.orbs.forEachIndexed { i, orb ->
                val size = when {
                    target == null -> 0.85f
                    i == target -> 1f
                    else -> 0.52f
                }
                orb.place((i - 1) * 0.36f, height, -1.55f, size)
            }
            scene.ring?.apply {
                enabled = target != null
                if (target != null) place((target - 1) * 0.36f, height - 0.15f, -1.55f)
            }
        }
    )
}
