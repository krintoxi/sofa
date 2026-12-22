package uk.edgeventure.sofa

import android.app.Activity
import android.content.Intent
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.view.KeyEvent
import android.view.ViewGroup
import android.webkit.CookieManager
import android.webkit.JavascriptInterface
import android.webkit.RenderProcessGoneDetail
import android.webkit.WebChromeClient
import android.webkit.WebResourceError
import android.webkit.WebResourceRequest
import android.webkit.WebView
import android.webkit.WebViewClient
import org.json.JSONArray
import org.json.JSONObject
import kotlin.concurrent.thread

/**
 * Sofa for Fire TV, and for Android TV and Google TV (one app, two builds: app/build.gradle.kts): Sofa's own TV
 * pages in a full-screen web view (so it looks and works like Sofa, remote and all), with videos handed to
 * Android's own player (PlayerActivity), which plays MKV, HEVC and Dolby sound as they are: the Sofa computer
 * hardly ever has to convert anything.
 *
 * The first time, it finds Sofa on the network by itself (Discovery) or takes a typed address.
 */
class MainActivity : Activity() {
    private lateinit var web: WebView
    private lateinit var discovery: Discovery
    private val prefs by lazy { getSharedPreferences("sofa", MODE_PRIVATE) }

    override fun onCreate(state: Bundle?) {
        super.onCreate(state)
        discovery = Discovery(this)
        // Codecs.caps lists the device's decoders once, here, rather than while the page waits for its answer
        thread { Codecs.caps() }
        SofaTv.onScreen = onScreen
        build()
        begin()
    }

    /** The web view: made as the app opens, and again if Android ended the one before (onRenderProcessGone). */
    private fun build() {
        gone = false
        web = WebView(this)
        setContentView(web)
        with(web.settings) {
            javaScriptEnabled = true
            domStorageEnabled = true
            mediaPlaybackRequiresUserGesture = false
            loadWithOverviewMode = true
            useWideViewPort = true
            userAgentString = "$userAgentString SofaApp/1 (${BuildConfig.DEVICE})"
        }
        // A debug build's pages can be looked at from a computer (chrome://inspect, and the emulator check GitHub
        // runs: android/tv_check.py). Never a release.
        if (BuildConfig.DEBUG) WebView.setWebContentsDebuggingEnabled(true)
        CookieManager.getInstance().setAcceptCookie(true)
        web.webChromeClient = WebChromeClient()
        web.webViewClient = object : WebViewClient() {
            override fun shouldOverrideUrlLoading(view: WebView, request: WebResourceRequest): Boolean {
                if (!request.isForMainFrame) return !isWeb(request.url)
                return leaving(view, request.url, Build.VERSION.SDK_INT >= 24 && request.isRedirect)
            }

            @Deprecated("Fire OS 5 (Android 5.1) asks this one instead")
            override fun shouldOverrideUrlLoading(view: WebView, url: String): Boolean =
                leaving(view, Uri.parse(url), opening)

            override fun onPageFinished(view: WebView, url: String) {
                opening = false
                // Sofa's page, opened by the app: what came before (the start page, a page that didn't load) isn't
                // somewhere Back should go.
                if (fresh && sameSite(Uri.parse(url), server())) {
                    fresh = false
                    view.clearHistory()
                }
            }

            override fun onReceivedError(view: WebView, request: WebResourceRequest, error: WebResourceError) {
                if (request.isForMainFrame) unreachable(request.url.toString())
            }

            @Deprecated("Fire OS 5 (Android 5.1) reports a page that didn't load this way only")
            override fun onReceivedError(view: WebView, errorCode: Int, description: String?, failingUrl: String?) {
                if (Build.VERSION.SDK_INT < 23) unreachable(failingUrl ?: "")
            }

            /**
             * Android ended the process that draws the pages: a TV stick has 1 to 2 GB for everything, and a film in
             * front of the page makes the page the first to go. Unanswered, Android ends the whole app with it, the
             * film too. Answered: the film goes on, and the page is opened again when it's next on the screen.
             */
            override fun onRenderProcessGone(view: WebView, detail: RenderProcessGoneDetail): Boolean {
                if (view === web) {
                    gone = true
                    (view.parent as? ViewGroup)?.removeView(view)
                    view.destroy()
                    if (visible) { build(); begin() }
                }
                return true
            }
        }
        web.addJavascriptInterface(Bridge(), "SofaNative")
        web.isFocusable = true
        web.isFocusableInTouchMode = true
    }

    private val onScreen: (Boolean) -> Unit = { if (it) back() else away() }

    /** The web view's process has ended: there's no page until build() makes another. */
    private var gone = false

    /** The first page: Sofa's, or the app's own to find it. */
    private fun begin() {
        val saved = server()
        if (saved != null) {
            open(saved)
            if (prefs.getString("server_id", null) == null) thread {      // (1.0 kept no id: learnt now)
                val info = Api.info(saved) ?: return@thread
                runOnUiThread { if (server() == saved) remember(saved, info) }
            }
        } else {
            showStart(null)
        }
    }

    private fun server(): String? = prefs.getString("server", null)

    /** Keeps a Sofa as the app's, with its id (`info`: its /api/info, asked off the main thread): the same Sofa is
     *  then known at a new address. */
    private fun remember(base: String, info: JSONObject?) {
        val edit = prefs.edit().putString("server", base)
        val id = info?.optString("id").orEmpty()
        if (id.isNotEmpty()) edit.putString("server_id", id) else if (info != null) edit.remove("server_id")
        edit.apply()
    }

    /** The page the app opened (Sofa's) is loading: once it has, Back doesn't go to what was before it. */
    private var fresh = false

    /** Counts the waits for Sofa (a newer one ends the older one's loop). */
    @Volatile private var waitingFor = 0

    /** The app is in front (it doesn't look for Sofa from behind another app). */
    @Volatile private var visible = false

    /** A page of Sofa's didn't load: the start page says so and waits for that Sofa, wherever it answers. */
    private fun unreachable(url: String) {
        if (url.startsWith("file:")) return
        val saved = server()
        if (saved == null) {
            showStart("Sofa didn't answer at that address. Is the Sofa computer on?")
            return
        }
        showStart("Sofa didn't answer at ${saved.removePrefix("http://")}. Is the Sofa computer on? This connects by itself as soon as it answers.")
        waitForSofa(saved)
    }

    /**
     * Every few seconds while the start page shows: the saved Sofa asked again (the computer was off, or restarting
     * for an update), and the Sofas found on the network asked for their id (the router gave the computer a new
     * address). The first that is the app's Sofa opens (Rules.reconnect).
     */
    private fun waitForSofa(saved: String) {
        val mine = ++waitingFor
        val savedId = prefs.getString("server_id", null)
        thread(isDaemon = true) {
            while (waitingFor == mine) {
                Thread.sleep(4000)
                if (waitingFor != mine) break
                if (!visible) continue
                val found = discovery.found().values.distinct().map { it to Api.info(it, 1500)?.optString("id") }
                val to = Rules.reconnect(saved, savedId, Api.info(saved, 1500) != null, found) ?: continue
                val info = if (to != saved) Api.info(to, 1500) else null
                runOnUiThread {
                    if (waitingFor == mine && server() == saved) {
                        if (to != saved) remember(to, info)
                        open(to)
                    }
                }
                break
            }
        }
    }

    /** A page the app itself asked for is loading (its redirects, Sofa sending a visitor on to HTTPS, are followed). */
    private var opening = false

    private fun open(base: String) {
        if (gone) return
        discovery.stop()
        waitingFor++
        fresh = true
        opening = true
        web.loadUrl(base.trimEnd('/') + "/?tv=1")
        web.requestFocus()
    }

    private fun isWeb(url: Uri): Boolean = url.scheme == "http" || url.scheme == "https"

    private fun portOf(url: Uri): Int = if (url.port != -1) url.port else if (url.scheme == "https") 443 else 80

    private fun sameSite(url: Uri, other: String?): Boolean {
        if (other.isNullOrEmpty()) return false
        val o = Uri.parse(other)
        return url.scheme == o.scheme && url.host.equals(o.host, ignoreCase = true) && portOf(url) == portOf(o)
    }

    /**
     * True when the web view mustn't go to `url` itself. Sofa's own pages: it goes. Another Sofa (picked in Servers):
     * it goes, and that Sofa becomes the app's. Any other site (a link, or a page sending itself elsewhere): it
     * doesn't, since the app has no browser to come back from. Sofa shows that address as a QR code to open on a
     * phone instead (window.sofaExternal). A link that isn't to the web (intent:, market:) goes nowhere.
     */
    private fun leaving(view: WebView, url: Uri, redirect: Boolean): Boolean {
        if (url.scheme == "file") return !(view.url ?: "").startsWith("file:")
        if (!isWeb(url)) return true
        if (redirect || sameSite(url, view.url) || sameSite(url, server())) return false
        val target = url.toString()
        val origin = url.scheme + "://" + (url.encodedAuthority ?: "").substringAfterLast('@')
        thread {
            val sofa = Api.info(origin)
            runOnUiThread {
                if (sofa != null) {
                    remember(origin, sofa)
                    opening = true
                    web.loadUrl(target)
                } else {
                    web.evaluateJavascript("window.sofaExternal && window.sofaExternal(${JSONObject.quote(target)})", null)
                }
            }
        }
        return true
    }

    private fun showStart(problem: String?) {
        if (gone) return
        web.loadUrl("file:///android_asset/start.html" + if (problem != null) "#" + Uri.encode(problem) else "")
        web.requestFocus()
        discovery.start()
    }

    override fun onKeyDown(keyCode: Int, event: KeyEvent): Boolean {
        if (keyCode == KeyEvent.KEYCODE_BACK) {
            // (on the start page, Back leaves: behind it is only a page that didn't load)
            if (web.canGoBack() && !(web.url ?: "").startsWith("file:")) web.goBack() else moveTaskToBack(true)
            return true
        }
        return super.onKeyDown(keyCode, event)
    }

    override fun onStart() {
        super.onStart()
        visible = true
        if (gone) { build(); begin() }
    }

    /** The app left the screen (Home was pressed), its player too. The page's timers stop and so does the search for
     *  Sofa: a TV app stays in memory for days. Music goes on playing, and needs the page's timers for what's next. */
    private fun away() {
        discovery.stop()
        if (gone) return
        web.evaluateJavascript("(() => { const a = document.getElementById('music'); return !!a && !a.paused; })()") { playing ->
            if (!SofaTv.inFront && !gone && playing != "true") {
                web.onPause()
                web.pauseTimers()
            }
        }
    }

    /** Back on the screen. */
    private fun back() {
        if (gone) return
        web.resumeTimers()
        web.onResume()
        if ((web.url ?: "").startsWith("file:")) discovery.start()      // (the start page looks for Sofa)
    }

    override fun onStop() {
        visible = false
        super.onStop()
    }

    override fun onDestroy() {
        waitingFor++
        discovery.stop()
        if (SofaTv.onScreen === onScreen) SofaTv.onScreen = null
        if (!gone) {                    // (left alone, the page would live on in the app's process, still asking Sofa)
            gone = true
            web.resumeTimers()          // (they're the whole app's, not this page's)
            (web.parent as? ViewGroup)?.removeView(web)
            web.destroy()
        }
        super.onDestroy()
    }

    @Deprecated("Activity results: the player says where it stopped")
    override fun onActivityResult(requestCode: Int, resultCode: Int, data: Intent?) {
        super.onActivityResult(requestCode, resultCode, data)
        // (no answer: Sofa's icon was pressed on the TV's home screen with the player open, which closes the player)
        val result = data?.getStringExtra("result") ?: PlayerActivity.last ?: return
        PlayerActivity.last = null
        if (gone) return
        web.evaluateJavascript("window.sofaNativeDone && window.sofaNativeDone($result)", null)
    }

    /** What Sofa's web app can ask of the app (window.SofaNative). Called off the main thread. */
    inner class Bridge {
        @JavascriptInterface
        fun version(): String = "1"

        /** This app's build (GitHub's run number; Sofa offers "Update" when it has a newer one). */
        @JavascriptInterface
        fun appVersion(): String {
            val info = packageManager.getPackageInfo(packageName, 0)
            @Suppress("DEPRECATION")
            return (if (Build.VERSION.SDK_INT >= 28) info.longVersionCode else info.versionCode.toLong()).toString()
        }

        /** What this build is for, in words for the start page: "Fire TV", "Google TV". */
        @JavascriptInterface
        fun device(): String = BuildConfig.DEVICE_NAME

        @JavascriptInterface
        fun caps(): String = Codecs.caps().toString()

        /** The app's player takes Live TV's channels ("live": true in what play() is given). Not there before 1.2, and
         *  the page then plays them itself. */
        @JavascriptInterface
        fun live(): Boolean = true

        @JavascriptInterface
        fun play(json: String) {
            runOnUiThread {
                val base = server() ?: return@runOnUiThread
                if (gone) return@runOnUiThread
                val page = web.url ?: ""
                // only Sofa's own pages play (a link that led elsewhere in the app mustn't use its sign-in)
                if (page != base.trimEnd('/') && !page.startsWith(base.trimEnd('/') + "/")) return@runOnUiThread
                // (kept here, not in the Intent: Live TV's list of channels can be more than Android lets one carry)
                PlayerActivity.payload = json
                val intent = Intent(this@MainActivity, PlayerActivity::class.java)
                    .putExtra("base", base)
                    .putExtra("cookie", CookieManager.getInstance().getCookie(base) ?: "")
                @Suppress("DEPRECATION")
                startActivityForResult(intent, 1)
            }
        }

        @JavascriptInterface
        fun control(json: String) {
            runOnUiThread { PlayerActivity.current?.control(JSONObject(json)) }
        }

        @JavascriptInterface
        fun status(): String = PlayerActivity.status

        @JavascriptInterface
        fun servers(): String {
            val out = JSONArray()
            for ((name, url) in discovery.found()) out.put(JSONObject().put("name", name).put("url", url))
            return out.toString()
        }

        @JavascriptInterface
        fun choose(address: String) {
            thread {
                val base = Api.findSofa(address)
                val info = base?.let { Api.info(it) }
                runOnUiThread {
                    if (base != null) {
                        remember(base, info)
                        open(base)
                    } else {
                        web.evaluateJavascript("window.chooseFailed && window.chooseFailed()", null)
                    }
                }
            }
        }

        @JavascriptInterface
        fun forget() {
            runOnUiThread {
                waitingFor++
                prefs.edit().remove("server").remove("server_id").apply()
                showStart(null)
            }
        }
    }
}
