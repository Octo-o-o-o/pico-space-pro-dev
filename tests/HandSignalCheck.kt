package org.example.handsignal

// Standalone Kotlin/JVM test. No Android, provider, camera or real poses.
fun main() {
    val signal = Signal()
    val waiting = signal.display(0, true)
    check(waiting.startsWith("Waiting"))
    signal.receive(1000, true, false, false, true)
    val fresh = signal.display(1500, true)
    check(fresh == "Aim     L ready    R —\nPinch   L —    R ready")
    check(signal.display(1501, true).contains("interrupted"))
    signal.receive(1600, false, true, true, false)
    check(signal.display(1600, true) == "Aim     L —    R ready\nPinch   L ready    R —")
    check(signal.display(1610, false) == waiting)
    check(signal.display(1620, true) == waiting)
    signal.receive(1650, false, false, false, false)
    check("ready" !in signal.display(1660, true))
    check(signal.display(1500, true).contains("interrupted"))
    println("Hand Signal readiness, loss, recovery and stale data checks passed")
}
