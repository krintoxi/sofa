package uk.edgeventure.sofa

import android.app.Activity
import android.app.Application
import android.os.Bundle
import android.os.Handler
import android.os.Looper

/**
 * Knows whether the app is on the screen at all: its page or its player. A TV app is left with Home and stays in memory
 * for days, so what it does while nobody sees it (looking for Sofa on the network, the page's timers) stops then, and
 * goes on when it's back (MainActivity.away and back; the player sees to itself in onStop and onStart).
 */
class SofaTv : Application(), Application.ActivityLifecycleCallbacks {
    companion object {
        /** What to do when the app leaves the screen (false) or is back on it (true). */
        var onScreen: ((Boolean) -> Unit)? = null
        private var started = 0
        val inFront: Boolean get() = started > 0
    }

    private val handler = Handler(Looper.getMainLooper())
    private var told = false

    override fun onCreate() {
        super.onCreate()
        registerActivityLifecycleCallbacks(this)
    }

    // (a moment later: between the page and the player, one stops just after the other starts)
    private val tell = Runnable {
        if (told != inFront) {
            told = inFront
            onScreen?.invoke(told)
        }
    }

    override fun onActivityStarted(activity: Activity) {
        started++
        handler.post(tell)
    }

    override fun onActivityStopped(activity: Activity) {
        started--
        handler.post(tell)
    }

    override fun onActivityCreated(activity: Activity, state: Bundle?) {}
    override fun onActivityResumed(activity: Activity) {}
    override fun onActivityPaused(activity: Activity) {}
    override fun onActivitySaveInstanceState(activity: Activity, state: Bundle) {}
    override fun onActivityDestroyed(activity: Activity) {}
}
