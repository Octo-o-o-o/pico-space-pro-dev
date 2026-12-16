package org.example.handsignal

// Retain only readiness bits and a local monotonic receipt time. Never retain poses.
internal class Signal {
    private var last: Long? = null
    private var flags = 0

    fun receive(now: Long, leftAim: Boolean, leftPinch: Boolean, rightAim: Boolean, rightPinch: Boolean) {
        last = now
        flags = (if (leftAim) 1 else 0) or (if (leftPinch) 2 else 0) or
            (if (rightAim) 4 else 0) or (if (rightPinch) 8 else 0)
    }

    fun display(now: Long, available: Boolean): String {
        if (!available) {
            last = null
            flags = 0
        }
        val stamp = last ?: return "Waiting for a fresh hand sample"
        if (now - stamp !in 0L..500L) return "Hand samples interrupted"
        fun bit(mask: Int) = if ((flags and mask) != 0) "ready" else "—"
        return "Aim     L ${bit(1)}    R ${bit(4)}\nPinch   L ${bit(2)}    R ${bit(8)}"
    }
}
