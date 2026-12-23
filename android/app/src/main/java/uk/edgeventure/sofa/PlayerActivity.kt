package uk.edgeventure.sofa

import android.app.Activity
import android.app.ActivityManager
import android.content.Intent
import android.content.res.ColorStateList
import android.graphics.Color
import android.graphics.drawable.GradientDrawable
import android.graphics.drawable.StateListDrawable
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.os.SystemClock
import android.view.Gravity
import android.view.KeyEvent
import android.view.View
import android.view.ViewGroup
import android.widget.Button
import android.widget.FrameLayout
import android.widget.LinearLayout
import android.widget.TextView
import android.widget.Toast
import androidx.annotation.OptIn
import androidx.media3.common.C
import androidx.media3.common.MediaItem
import androidx.media3.common.MimeTypes
import androidx.media3.common.PlaybackException
import androidx.media3.common.Player
import androidx.media3.common.util.UnstableApi
import androidx.media3.datasource.DefaultHttpDataSource
import androidx.media3.datasource.ResolvingDataSource
import androidx.media3.exoplayer.DefaultLoadControl
import androidx.media3.exoplayer.ExoPlayer
import androidx.media3.exoplayer.source.DefaultMediaSourceFactory
import androidx.media3.ui.PlayerView
import org.json.JSONArray
import org.json.JSONObject
import kotlin.concurrent.thread

/**
 * Android's own player for Sofa's videos: the file as it is (MKV, HEVC, Dolby sound) when the device
 * plays it, Sofa's converted stream when it doesn't. Skip Intro, the remote's buttons, subtitles,
 * and watch progress saved to Sofa every 10 seconds.
 *
 * The payload (from Sofa's web app): {"item", "url", "title", "start", "offset", "duration", "subtitles":
 * [{"url", "lang", "label"}], "markers": [{"kind", "start", "end"}]}. Converted video starts where the person
 * left off: `offset` seconds into the episode is 0 in the stream, and `duration` is the whole episode's.
 *
 * Live TV (since 1.2): {"live": true, "url", "channels": [{"id", "name", "group", "number", "archive", "tuner", "url",
 * "alt"}], "at"}, the same as a Sofa Box's player gets. Up and down change the channel (Dial). A channel of Internet
 * Archive films comes with the film that's on: "url" from "start_at" seconds, "then" the films after it, and
 * "programs" their names. The result says which channel was on ("channel").
 *
 * When the app leaves the screen the player lets go of the network, the memory and the video chip, and takes them up
 * again when it's back: a TV app can stay behind the home screen for days.
 */
@OptIn(UnstableApi::class)
class PlayerActivity : Activity() {
    companion object {
        var current: PlayerActivity? = null
        @Volatile var status: String = "{}"
        /** What to play, from the page (MainActivity's play). */
        var payload: String? = null
        /** What the page is told when the player is closed from outside, by Sofa's icon on the home screen. */
        var last: String? = null
        /** Up and down pressed quickly: the names go by at once, and the channel stopped on is tuned. */
        private const val SETTLE = 250L
        /** Played this long, a channel that stops is a new hiccup, not the same trouble again. */
        private const val STEADY = 30_000L
    }

    private lateinit var player: ExoPlayer
    private lateinit var view: PlayerView
    private lateinit var skip: Button
    private lateinit var banner: LinearLayout
    private lateinit var bannerTop: TextView
    private lateinit var bannerSub: TextView
    private val handler = Handler(Looper.getMainLooper())
    private var base = ""
    private var cookie = ""
    private var item = ""
    private var markers = JSONArray()
    private var offset = 0.0
    private var length = 0.0
    private var lastSave = 0L
    private var saved = -1.0
    private var skipShownFor = ""
    private var finished = false
    /** A picture has shown (so a lost connection keeps the place rather than starting over in the page's player). */
    private var played = false
    /** Times the video was opened again since it last played (Rules.next). */
    private var tries = 0
    /** Keys acted on when pressed: their release is kept from the player's own controls too. */
    private val eaten = HashSet<Int>()
    /** The app left the screen, and the player let go of everything (onStop). */
    private var away = false

    private var live = false
    private var dial = Dial(emptyList(), 0)
    /** Counts the channels tuned: what an older one was still waiting for is dropped. */
    private var tuning = 0
    /** The other lists' copies of the channel on, not tried yet, and the id being played (the channel's, or a copy's). */
    private var others = ArrayDeque<String>()
    private var trying = ""
    /** An archive channel's films, by name, in the order the player has them. */
    private var films: List<String> = emptyList()
    /** The channel can't be shown just now: its message stays up until another is picked. */
    private var saying = false
    private var playingSince = 0L
    private var askedAt = 0L
    /** From asking for the video or channel to its first picture, in milliseconds. */
    private var firstPicture = 0L

    override fun onCreate(state: Bundle?) {
        super.onCreate(state)
        val given = payload
        payload = null
        last = null
        if (given == null) {                    // (Android brought back the player of an app it had ended: nothing to play)
            finished = true
            finish()
            return
        }
        val payload = JSONObject(given)
        base = (intent.getStringExtra("base") ?: "").trimEnd('/')
        cookie = intent.getStringExtra("cookie") ?: ""
        item = if (payload.isNull("item")) "" else payload.optString("item")
        live = payload.optBoolean("live")
        markers = payload.optJSONArray("markers") ?: JSONArray()
        offset = payload.optDouble("offset", 0.0)
        length = payload.optDouble("duration", 0.0)

        val http = DefaultHttpDataSource.Factory()
            .setUserAgent("SofaApp/1")
            .setAllowCrossProtocolRedirects(true)
        // Sofa's sign-in goes with requests to Sofa only, never to another address (a video, or a page that isn't
        // Sofa's asking the app to play from its own server, would otherwise get it).
        val signedIn = ResolvingDataSource.Factory(http) { spec ->
            if (cookie.isNotEmpty() && fromSofa(spec.uri.toString())) spec.withAdditionalHeaders(mapOf("Cookie" to cookie)) else spec
        }
        val heap = (getSystemService(ACTIVITY_SERVICE) as ActivityManager).memoryClass
        player = ExoPlayer.Builder(this)
            .setMediaSourceFactory(DefaultMediaSourceFactory(signedIn))
            .setLoadControl(DefaultLoadControl.Builder().setTargetBufferBytes(Rules.bufferBytes(heap)).build())
            // (what the controls' own two buttons do and say: the same as the remote's keys, seekBy below)
            .setSeekBackIncrementMs(10_000)
            .setSeekForwardIncrementMs(30_000)
            .build()

        view = PlayerView(this)
        view.player = player
        view.controllerShowTimeoutMs = 4000
        view.setShowSubtitleButton(true)
        view.setShowBuffering(PlayerView.SHOW_BUFFERING_WHEN_PLAYING)
        if (live) {                              // (the controls on OK only: opened by themselves over a channel that
            view.controllerAutoShow = false      // stopped, they took up and down for themselves)
            view.setShowPreviousButton(false)
            view.setShowNextButton(false)
            view.setShowRewindButton(false)
            view.setShowFastForwardButton(false)
        }
        skip = Button(this).apply {
            text = "Skip Intro"
            // White with a pink line when OK would press it, as in Sofa's own player; dark with a light line when it wouldn't.
            val on = intArrayOf(android.R.attr.state_focused)
            setTextColor(ColorStateList(arrayOf(on, intArrayOf()), intArrayOf(Color.parseColor("#0D0D10"), Color.parseColor("#F6F6F8"))))
            textSize = 20f
            isAllCaps = false
            stateListAnimator = null
            fun shape(fill: String, line: String) = GradientDrawable().apply {
                setColor(Color.parseColor(fill))
                setStroke(dp(3), Color.parseColor(line))
                cornerRadius = dp(20).toFloat()
            }
            background = StateListDrawable().apply {
                addState(on, shape("#FFFFFF", "#FF2E88"))
                addState(intArrayOf(), shape("#D90D0D10", "#9C9CA8"))
            }
            setPadding(dp(24), dp(10), dp(24), dp(10))
            visibility = View.GONE
            setOnClickListener { skipPast() }
        }
        val root = FrameLayout(this)
        root.setBackgroundColor(Color.BLACK)
        root.addView(view, FrameLayout.LayoutParams(-1, -1))
        root.addView(skip, FrameLayout.LayoutParams(-2, -2, Gravity.BOTTOM or Gravity.END).apply { setMargins(0, 0, dp(40), dp(100)) })
        root.addView(makeBanner(), FrameLayout.LayoutParams(-2, -2, Gravity.BOTTOM or Gravity.START).apply { setMargins(dp(40), 0, dp(40), dp(100)) })
        setContentView(root)
        controlsForTv()

        val subs = ArrayList<MediaItem.SubtitleConfiguration>()
        val list = payload.optJSONArray("subtitles") ?: JSONArray()
        for (i in 0 until list.length()) {
            val s = list.getJSONObject(i)
            subs.add(
                MediaItem.SubtitleConfiguration.Builder(Uri.parse(absolute(s.optString("url"))))
                    .setMimeType(MimeTypes.TEXT_VTT)
                    .setLanguage(s.optString("lang").ifEmpty { null })
                    .setLabel(s.optString("label").ifEmpty { null })
                    .build()
            )
        }
        player.addListener(object : Player.Listener {
            override fun onPlaybackStateChanged(state: Int) {
                awake()
                if (state == Player.STATE_ENDED) { if (live) channelEnded() else done(true) }
            }

            override fun onPlayWhenReadyChanged(playWhenReady: Boolean, reason: Int) = awake()

            override fun onIsPlayingChanged(isPlaying: Boolean) {
                if (isPlaying) {
                    played = true
                    playingSince = SystemClock.elapsedRealtime()
                    if (!live) tries = 0
                }
            }

            override fun onRenderedFirstFrame() {
                if (askedAt > 0) { firstPicture = SystemClock.elapsedRealtime() - askedAt; askedAt = 0 }
                if (live && !saying) handler.postDelayed(hideBanner, 4000)
            }

            override fun onMediaItemTransition(mediaItem: MediaItem?, reason: Int) {
                if (live && reason == Player.MEDIA_ITEM_TRANSITION_REASON_AUTO) showChannel(brief = true)
            }

            override fun onPlayerError(error: PlaybackException) = if (live) channelTrouble(error.errorCode) else trouble(error.errorCode)
        })
        current = this
        askedAt = SystemClock.elapsedRealtime()
        player.playWhenReady = true
        if (live) startLive(payload)
        else {
            player.setMediaItem(mediaItem(absolute(payload.optString("url")), subs), (payload.optDouble("start", 0.0) * 1000).toLong())
            player.prepare()
        }
    }

    private fun mediaItem(url: String, subs: List<MediaItem.SubtitleConfiguration> = emptyList(), hls: Boolean = url.contains(".m3u8")): MediaItem =
        MediaItem.Builder()
            .setUri(url)
            .setSubtitleConfigurations(subs)
            .apply { if (hls) setMimeType(MimeTypes.APPLICATION_M3U8) }
            // A playlist that grows (Sofa's converted video, a live channel): never speed up to catch the "live" edge.
            .setLiveConfiguration(MediaItem.LiveConfiguration.Builder().setMinPlaybackSpeed(1f).setMaxPlaybackSpeed(1f).build())
            .build()

    /** The TV may dim or show its screen saver over a video that's paused or has stopped, not over one that plays. */
    private fun awake() {
        view.keepScreenOn = player.playWhenReady && (player.playbackState == Player.STATE_READY || player.playbackState == Player.STATE_BUFFERING)
    }

    // ---- Live TV ----

    private fun startLive(p: JSONObject) {
        val list = ArrayList<Channel>()
        val given = p.optJSONArray("channels") ?: JSONArray()
        for (i in 0 until given.length()) {
            val c = given.optJSONObject(i) ?: continue
            fun text(k: String) = if (c.isNull(k)) "" else c.optString(k)
            val alt = c.optJSONArray("alt") ?: JSONArray()
            list.add(Channel(text("id"), text("name"), text("group"), text("number"), c.optBoolean("archive"), c.optBoolean("tuner"),
                             text("url"), (0 until alt.length()).map { alt.optString(it) }.filter { it.isNotEmpty() }))
        }
        dial = Dial(list, p.optInt("at"))
        val then = p.optJSONArray("then") ?: JSONArray()
        if (dial.current?.archive == true && p.optString("url").isNotEmpty()) {
            val names = p.optJSONArray("programs") ?: JSONArray()
            playFilms(listOf(p.optString("url")) + (0 until then.length()).map { then.optString(it) },
                      (0 until names.length()).map { filmName(names.optJSONObject(it)) }, p.optDouble("start_at", 0.0))
        } else tune()
    }

    private fun filmName(f: JSONObject?): String {
        if (f == null || f.optBoolean("ad")) return ""
        val year = if (f.isNull("year")) "" else f.optString("year")
        return f.optString("title") + if (year.isEmpty()) "" else " ($year)"
    }

    /** Up (-1) or down (1). The name shows at once; the channel is tuned when the presses stop. */
    private fun zap(step: Int) {
        if (!dial.step(step)) return
        tuning++
        askedAt = SystemClock.elapsedRealtime()
        firstPicture = 0
        films = emptyList()
        showChannel()
        handler.removeCallbacks(tuneNow)
        handler.postDelayed(tuneNow, SETTLE)
    }

    private val tuneNow = Runnable { tune() }

    /** The channel the dial is on, from its start: its own list's stream first. */
    private fun tune() {
        val ch = dial.current ?: return done(false)
        tries = 0
        played = false
        others = ArrayDeque(ch.alt)
        if (askedAt == 0L) askedAt = SystemClock.elapsedRealtime()
        if (ch.archive) return askWhatsOn(ch)
        playChannel(ch, ch.id, ch.url)
        val near = dial.near()
        if (near.isNotEmpty() && fromSofa(absolute(ch.url))) {
            val (b, c) = base to cookie
            thread { Api.post(b, "/api/live/warm", c, JSONObject().put("ids", JSONArray(near))) }
        }
    }

    private fun playChannel(ch: Channel, id: String, url: String) {
        tuning++
        trying = id
        films = emptyList()
        showChannel()
        player.setMediaItem(mediaItem(absolute(url), hls = true))
        player.prepare()
        player.play()
    }

    /** An archive channel: Sofa says which film is on, from where, and the ones after it. */
    private fun askWhatsOn(ch: Channel) {
        val mine = ++tuning
        showChannel()
        player.stop()
        thread {
            val on = Api.get(absolute(ch.url), if (fromSofa(absolute(ch.url))) cookie else "")
            handler.post {
                if (finished || away || mine != tuning) return@post
                val film = on?.optJSONObject("film")
                if (film == null) return@post say()
                val next = on.optJSONArray("next") ?: JSONArray()
                val all = listOf(film) + (0 until next.length()).mapNotNull { next.optJSONObject(it) }
                playFilms(all.map { it.optString("url") }, all.map { filmName(it) }, on.optDouble("offset", 0.0))
            }
        }
    }

    private fun playFilms(urls: List<String>, names: List<String>, from: Double) {
        tuning++
        trying = dial.current?.id ?: ""
        films = names
        player.setMediaItems(urls.map { mediaItem(it) }, 0, (from * 1000).toLong())
        player.prepare()
        player.play()
        showChannel()
    }

    /** The films ran out, or the station ended its stream. */
    private fun channelEnded() {
        if (dial.current?.archive == true) tune() else channelTrouble(PlaybackException.ERROR_CODE_IO_UNSPECIFIED)
    }

    /** A channel stopped with an error (Rules.live says what then). */
    private fun channelTrouble(code: Int) {
        if (finished || away) return
        val ch = dial.current ?: return done(false)
        if (played && playingSince > 0 && SystemClock.elapsedRealtime() - playingSince > STEADY) tries = 0
        playingSince = 0
        if (ch.archive) {                       // a film the archive can't send: the next one, a few times
            if (tries++ < Rules.TRIES && player.hasNextMediaItem()) {
                player.seekToNextMediaItem()
                player.prepare()
                showChannel(brief = true)
            } else say()
            return
        }
        when (Rules.live(code, tries, played, others.size)) {
            Rules.Live.CATCH_UP -> {
                tries++
                player.seekToDefaultPosition()
                player.prepare()
            }
            Rules.Live.RETRY -> {
                tries++
                val mine = tuning
                handler.postDelayed({
                    if (!finished && !away && mine == tuning) { player.seekToDefaultPosition(); player.prepare() }
                }, 1000L * tries)
            }
            Rules.Live.OTHER_LIST -> {
                tellFailed()
                tries = 0
                played = false
                val id = others.removeFirst()
                playChannel(ch, id, "/live/$id/index.m3u8")
            }
            Rules.Live.FALL_BACK -> done(false, Rules.words(code))
            Rules.Live.SAY -> { tellFailed(); say() }
        }
    }

    /** Sofa looks at the channel itself, and leaves it out of Live TV until it answers. */
    private fun tellFailed() {
        val (b, c, id) = Triple(base, cookie, trying)
        if (fromSofa(absolute("/live/"))) thread { Api.post(b, "/api/live/failed/" + Uri.encode(id), c, JSONObject()) }
    }

    /** The channel isn't there: say so, and stay for up and down (or OK, to try it again). */
    private fun say() {
        saying = true
        view.hideController()
        player.stop()
        handler.removeCallbacks(hideBanner)
        bannerSub.text = if (dial.channels.size > 1) "This channel isn't available right now. Up and down change the channel." else "This channel isn't available right now."
        bannerSub.visibility = View.VISIBLE
        banner.visibility = View.VISIBLE
    }

    // ---- the line of words over the picture: the channel, or where a skip went ----

    /** White outside and pink inside: Sofa's pink alone is too faint over a bright film (1.6 to 1; white is 5.7). */
    private val rings by lazy {
        listOf("#FFFFFF" to 2, "#FF2E88" to 3).map { (color, wide) ->
            GradientDrawable().apply { setColor(Color.TRANSPARENT); setStroke(dp(wide), Color.parseColor(color)) }
        }
    }

    /** The player's controls, seen from across a room: a ring round the one OK would press (Android's own is a thin
     *  line), and nothing at the very edge, which some TVs cut off. */
    private fun controlsForTv() {
        fun plain(v: View) {
            if (Build.VERSION.SDK_INT >= 26) v.defaultFocusHighlightEnabled = false
            if (v is ViewGroup) for (i in 0 until v.childCount) plain(v.getChildAt(i))
        }
        plain(view)
        view.viewTreeObserver.addOnGlobalFocusChangeListener { from, to ->
            rings.forEach { from?.overlay?.remove(it) }
            if (to != null && to !== view && to !== skip) to.post {        // (after it has its size)
                if (!to.isFocused) return@post
                rings.forEachIndexed { i, ring ->
                    val inside = dp(2) * i
                    ring.setBounds(inside, inside, to.width - inside, to.height - inside)
                    ring.cornerRadius = to.height / 2f - inside
                    to.overlay.add(ring)
                }
            }
        }
        view.findViewById<View>(androidx.media3.ui.R.id.exo_bottom_bar)?.setPadding(dp(32), 0, dp(32), 0)
        (view.findViewById<View>(androidx.media3.ui.R.id.exo_progress)?.layoutParams as? ViewGroup.MarginLayoutParams)
            ?.apply { leftMargin = dp(32); rightMargin = dp(32) }
    }

    /** Sizes in Android's own units, the same share of the screen on a TV of 720 lines and one of 2160. */
    private fun dp(n: Int) = (n * resources.displayMetrics.density + 0.5f).toInt()

    private fun makeBanner(): LinearLayout {
        fun line(size: Float, color: String) = TextView(this).apply { textSize = size; setTextColor(Color.parseColor(color)); maxLines = 2 }
        bannerTop = line(26f, "#F6F6F8")
        bannerSub = line(17f, "#D5D5DC")
        banner = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            background = GradientDrawable().apply { setColor(Color.parseColor("#D90D0D10")); cornerRadius = dp(14).toFloat() }
            setPadding(dp(24), dp(14), dp(24), dp(14))
            accessibilityLiveRegion = View.ACCESSIBILITY_LIVE_REGION_POLITE    // (read out by a TV that reads its screen)
            visibility = View.GONE
            addView(bannerTop)
            addView(bannerSub)
        }
        return banner
    }

    private val hideBanner = Runnable { if (!saying) banner.visibility = View.GONE }

    private fun showBanner(top: String, sub: String, forMs: Long) {
        bannerTop.text = top
        bannerSub.text = sub
        bannerSub.visibility = if (sub.isEmpty()) View.GONE else View.VISIBLE
        banner.visibility = View.VISIBLE
        handler.removeCallbacks(hideBanner)
        if (forMs > 0) handler.postDelayed(hideBanner, forMs)
    }

    /** The channel's number and name, and the film that's on or its group. `brief`: over a picture already showing. */
    private fun showChannel(brief: Boolean = false) {
        saying = false
        val ch = dial.current ?: return
        val film = films.getOrNull(player.currentMediaItemIndex).orEmpty()
        showBanner(listOf(ch.number, ch.name).filter { it.isNotEmpty() }.joinToString("  "), film.ifEmpty { ch.group }, if (brief) 4000 else 0)
    }

    /**
     * Android's player stopped with an error (Rules.next says what then). The connection: opened again where it was,
     * a few times. The file: the page's own player plays it instead, which Sofa converts for (until this, the app said
     * "can't play here" and nothing played).
     */
    private fun trouble(code: Int) {
        if (finished) return
        when (Rules.next(code, tries, played)) {
            Rules.Next.RETRY -> {
                tries++
                if (tries == 1) Toast.makeText(this, "Reaching Sofa again…", Toast.LENGTH_SHORT).show()
                handler.postDelayed({ if (!finished) player.prepare() }, 2000L * tries)
            }
            Rules.Next.CATCH_UP -> {
                tries++
                player.seekToDefaultPosition()
                player.prepare()
            }
            Rules.Next.STOP -> {
                Toast.makeText(this, "Sofa stopped sending the video. Resume starts from here.", Toast.LENGTH_LONG).show()
                done(false)
            }
            Rules.Next.FALL_BACK -> done(false, Rules.words(code))
        }
    }

    private fun absolute(u: String): String = if (u.startsWith("http")) u else base + u

    private fun fromSofa(u: String): Boolean = base.isNotEmpty() && (u == base || u.startsWith("$base/"))

    /** Where we are in the whole video, and how long it is (seconds). */
    private fun position(): Double = offset + player.currentPosition / 1000.0
    private fun total(): Double = if (length > 0) length else if (player.duration > 0) offset + player.duration / 1000.0 else 0.0

    private fun seekToAbsolute(t: Double) {
        player.seekTo(((t - offset) * 1000).toLong().coerceAtLeast(0))
    }

    private val ticker = object : Runnable {
        override fun run() {
            if (finished) return
            if (live) {
                // (the page tells the phone remote; the channel's name stays out of it, one from the Adult page is private)
                status = JSONObject().put("live", true).put("channel", dial.current?.id ?: "").put("paused", !player.isPlaying)
                    .put("t", (player.currentPosition / 1000).toInt()).put("ms", firstPicture).put("saying", saying).toString()
                handler.postDelayed(this, 1000)
                return
            }
            val t = position()
            val d = total()
            status = JSONObject().put("item", item).put("t", t.toInt()).put("d", d.toInt()).put("paused", !player.isPlaying)
                .put("text", player.currentTracks.groups.count { it.type == C.TRACK_TYPE_TEXT }).put("ms", firstPicture).toString()
            val intro = activeMarker(t)
            if (intro != null) {
                if (skip.visibility != View.VISIBLE) {
                    skip.text = if (intro.optString("kind") == "recap") "Skip Recap" else "Skip Intro"
                    skip.visibility = View.VISIBLE
                    val key = intro.optString("kind") + intro.optDouble("start")
                    if (skipShownFor != key) { skipShownFor = key; skip.requestFocus() }
                }
            } else if (skip.visibility == View.VISIBLE) {
                skip.visibility = View.GONE
            }
            if (d > 0 && System.currentTimeMillis() - lastSave > 10_000 && Rules.worthSaving(t, saved)) {
                lastSave = System.currentTimeMillis()
                save(t, d, false)
            }
            handler.postDelayed(this, 1000)
        }
    }

    private fun activeMarker(t: Double): JSONObject? {
        for (i in 0 until markers.length()) {
            val m = markers.getJSONObject(i)
            val kind = m.optString("kind")
            if ((kind == "intro" || kind == "recap") && t >= m.optDouble("start") && t < m.optDouble("end") - 1) return m
        }
        return null
    }

    private fun skipPast() {
        val m = activeMarker(position()) ?: return
        seekToAbsolute(m.optDouble("end"))
        skip.visibility = View.GONE
    }

    private fun save(t: Double, d: Double, done: Boolean) {
        if (live || item.isEmpty()) return
        saved = t
        val (b, c, i) = Triple(base, cookie, item)
        thread { Api.progress(b, c, i, t, d, done) }
    }

    private fun seekBy(seconds: Int) {
        if (live) return
        player.seekTo((player.currentPosition + seconds * 1000L).coerceAtLeast(0))
        val d = total()
        if (!view.isControllerFullyVisible) showBanner(Rules.clock(position()) + if (d > 0) " / " + Rules.clock(d) else "", "", 1500)
    }

    /** From Sofa's web app (the phone remote). */
    fun control(c: JSONObject) {
        when (c.optString("cmd")) {
            "toggle" -> player.playWhenReady = !player.playWhenReady
            "pause" -> player.pause()
            "resume" -> player.play()
            "seek" -> if (!live) seekToAbsolute(c.optDouble("t", 0.0))
            "skip" -> seekBy(c.optInt("by", 0))
            "next" -> if (live) zap(1) else done(true)
            "stop" -> done(false)
        }
    }

    /** The remote's keys the app acts on itself. The rest are the player's own controls' (play, the subtitles button...). */
    private fun pressed(key: Int): Boolean {
        val controls = view.isControllerFullyVisible
        when (key) {
            KeyEvent.KEYCODE_BACK -> { if (controls) view.hideController() else done(false); return true }
            KeyEvent.KEYCODE_MEDIA_FAST_FORWARD -> { seekBy(30); return true }
            KeyEvent.KEYCODE_MEDIA_REWIND -> { seekBy(-10); return true }
        }
        if (live) {
            when (key) {
                KeyEvent.KEYCODE_CHANNEL_UP, KeyEvent.KEYCODE_PAGE_UP, KeyEvent.KEYCODE_MEDIA_PREVIOUS -> { zap(-1); return true }
                KeyEvent.KEYCODE_CHANNEL_DOWN, KeyEvent.KEYCODE_PAGE_DOWN, KeyEvent.KEYCODE_MEDIA_NEXT -> { zap(1); return true }
            }
            if (controls && !saying) return false
            when (key) {
                KeyEvent.KEYCODE_DPAD_UP -> { zap(-1); return true }
                KeyEvent.KEYCODE_DPAD_DOWN -> { zap(1); return true }
                KeyEvent.KEYCODE_DPAD_LEFT, KeyEvent.KEYCODE_DPAD_RIGHT -> { if (!saying) showChannel(brief = true); return true }
                KeyEvent.KEYCODE_DPAD_CENTER, KeyEvent.KEYCODE_ENTER -> if (saying) { tune(); return true }
            }
            return false
        }
        if (controls) return false
        when (key) {
            KeyEvent.KEYCODE_DPAD_CENTER, KeyEvent.KEYCODE_ENTER -> if (skip.isFocused && skip.visibility == View.VISIBLE) { skipPast(); return true }
            KeyEvent.KEYCODE_DPAD_RIGHT -> { seekBy(30); return true }
            KeyEvent.KEYCODE_DPAD_LEFT -> { seekBy(-10); return true }
        }
        return false
    }

    override fun dispatchKeyEvent(event: KeyEvent): Boolean {
        if (finished) return true
        // (the player's controls open on a key's release as well as its press: before 1.2 the first skip to the right
        // opened them, and the next press moved the highlight in them instead of skipping again)
        if (event.action == KeyEvent.ACTION_UP && eaten.remove(event.keyCode)) return true
        if (event.action == KeyEvent.ACTION_DOWN && pressed(event.keyCode)) {
            eaten.add(event.keyCode)
            return true
        }
        return view.dispatchKeyEvent(event) || super.dispatchKeyEvent(event)
    }

    /** Closing: the place saved to Sofa, and the page told (window.sofaNativeDone). `failed`: why it couldn't play,
     *  and the page's own player takes it over. */
    private fun done(ended: Boolean, failed: String? = null) {
        if (finished) return
        finished = true
        handler.removeCallbacksAndMessages(null)
        status = "{}"
        val answer = result(ended, failed)
        last = null
        setResult(RESULT_OK, Intent().putExtra("result", answer))
        finish()
    }

    private fun result(ended: Boolean, failed: String?): String {
        val out = JSONObject().put("item", item)
        if (live) {
            out.put("live", true).put("channel", dial.current?.id ?: "").put("t", 0).put("d", 0).put("ended", false).put("done", false)
        } else {
            val t = position()
            val d = total()
            val watched = ended || (d > 0 && t > d * 0.95)
            if (d > 0 && (failed == null || played)) save(if (watched) d else t, d, watched)
            out.put("t", t).put("d", d).put("ended", ended).put("done", watched)
        }
        if (failed != null) out.put("failed", true).put("error", failed)
        return out.toString()
    }

    override fun onPause() {
        super.onPause()
        if (!finished && !live) player.pause()
    }

    /** Off the screen (Home was pressed): nothing goes on behind it, and the video chip is free for other apps. */
    override fun onStop() {
        super.onStop()
        if (finished) return
        away = true
        handler.removeCallbacksAndMessages(null)
        tuning++
        val (t, d) = position() to total()
        if (d > 0 && Rules.worthSaving(t, saved)) save(t, d, false)
        player.stop()                           // (it keeps its place)
    }

    override fun onStart() {
        super.onStart()
        if (finished) return
        if (away) {
            away = false
            if (live) tune()                    // (what's on now, not what was)
            else {
                player.prepare()
                view.showController()           // (paused where it was: OK plays)
            }
        }
        handler.removeCallbacks(ticker)
        handler.post(ticker)
    }

    override fun onDestroy() {
        handler.removeCallbacksAndMessages(null)
        if (!finished) {
            last = result(false, null)
            finished = true
        }
        if (current === this) {
            current = null
            status = "{}"
        }
        if (this::player.isInitialized) player.release()
        super.onDestroy()
    }
}
