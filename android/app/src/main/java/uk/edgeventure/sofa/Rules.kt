package uk.edgeventure.sofa

/**
 * The app's decisions, kept apart from Android so the tests (app/src/test) can check them on any computer: what this
 * device plays itself, what to do when Android's player stops with an error, and which Sofa to reconnect to.
 */

/** One of the device's decoders, as Android lists it (Codecs reads them). */
data class Decoder(
    val name: String,
    val types: List<String>,
    /** Android 10 and newer say so themselves; older ones are judged by the decoder's name (softwareOnly). */
    val softwareOnly: Boolean,
    /** For HEVC: it decodes 10-bit (Main 10). */
    val main10: Boolean = false,
    /** For H.264 and HEVC: the tallest 16:9 picture it decodes (2160, 1440, 1080, 720), 0 when unknown. */
    val tallest: Int = 0,
)

object Rules {
    /**
     * A decoder that runs on the processor rather than the video chip, by its name (Android before 10 doesn't say).
     * The same rule Android's own player uses: Google's and FFmpeg's decoders, Samsung's ".sw." ones, and anything
     * not named as a chip's ("OMX." or "c2.") are software. On a 2014 Fire TV stick, Android's software HEVC decoder
     * is listed, but a 1080p HEVC film on it stutters: only the video chip's decoders count.
     */
    fun softwareOnly(name: String): Boolean {
        val n = name.lowercase()
        if (n.startsWith("arc.")) return false                       // (Chromebooks' own: on the chip)
        return n.startsWith("omx.google.") || n.startsWith("omx.ffmpeg.") ||
            (n.startsWith("omx.sec.") && n.contains(".sw.")) || n == "omx.qcom.video.decoder.hevcswvdec" ||
            n.startsWith("c2.android.") || n.startsWith("c2.google.") ||
            (!n.startsWith("omx.") && !n.startsWith("c2."))
    }

    /**
     * What to tell Sofa this device plays itself (GET /api/play's query: docs/api.md): only what its video chip
     * decodes, so Sofa converts what would stutter. `ac3`: Dolby sound, decoded here (passing it on to the TV over
     * HDMI isn't counted: when Android is wrong about that, a film plays with no sound and no error to fall back on).
     * `maxh` (only when known): the tallest picture the chip's H.264 decoder takes, so a 4K film on a 1080p stick is
     * converted down instead of failing.
     */
    fun caps(decoders: List<Decoder>): Map<String, Any> {
        val chip = decoders.filter { !it.softwareOnly }
        fun has(type: String, list: List<Decoder>) = list.any { d -> d.types.any { it.equals(type, ignoreCase = true) } }
        val out = LinkedHashMap<String, Any>()
        out["mkv"] = true
        out["hevc"] = has("video/hevc", chip)
        out["hevc10"] = chip.any { d -> d.main10 && d.types.any { it.equals("video/hevc", ignoreCase = true) } }
        // sound decoders are fine on the processor (and on a Fire TV, Dolby's are)
        out["ac3"] = has("audio/ac3", decoders) || has("audio/eac3", decoders)
        out["vp9"] = has("video/x-vnd.on2.vp9", chip)
        val tallest = chip.filter { d -> d.types.any { it.equals("video/avc", ignoreCase = true) } }.maxOfOrNull { it.tallest } ?: 0
        if (tallest >= 720) out["maxh"] = tallest
        return out
    }

    /** The heights tried when asking a decoder how tall a picture it takes, tallest first. */
    val HEIGHTS = intArrayOf(2160, 1440, 1080, 720)

    /** A 16:9 picture's width for a height (3840 for 2160). */
    fun widthFor(height: Int): Int = height * 16 / 9

    /**
     * A size rounded up to what a decoder works in (`alignment`: 2, or 16 on some chips). A decoder asked about
     * 1920x1080 exactly says no when it works in blocks of 16 lines, though it plays 1080p (as 1088 lines, cropped):
     * Android's own player asks about the rounded size, and so does this app.
     */
    fun align(size: Int, alignment: Int): Int = if (alignment <= 1) size else (size + alignment - 1) / alignment * alignment

    /** What the player does after an error. */
    enum class Next {
        /** Wait a moment and open the same video again, from where it was (Sofa restarting, Wi-Fi dropping). */
        RETRY,
        /** Sofa's converted video moved on past where the player was: go to where it is now. */
        CATCH_UP,
        /** Give it to the page's own player (Sofa converts it for that): `failed` in the result. */
        FALL_BACK,
        /** Stop, keeping the place: it played, and Sofa stopped answering. Resume starts there. */
        STOP,
    }

    const val TRIES = 3

    // Android's player's error codes (androidx.media3.common.PlaybackException), as numbers: the same in every version.
    private const val BEHIND_LIVE_WINDOW = 1002
    private const val IO_UNSPECIFIED = 2000
    private const val IO_NETWORK_CONNECTION_FAILED = 2001
    private const val IO_NETWORK_CONNECTION_TIMEOUT = 2002

    private fun network(code: Int) = code == IO_UNSPECIFIED || code == IO_NETWORK_CONNECTION_FAILED ||
        code == IO_NETWORK_CONNECTION_TIMEOUT

    /**
     * After the player stops with `code`: `tries` is how many times it has opened the video again since it last
     * played; `played` is whether any picture has shown. The connection: tried again a few times (Sofa restarting for
     * an update takes some seconds). Anything about the file itself (Sofa refused it, its container, a decoder that
     * can't take it, the TV's sound refusing it): the page's player, for which Sofa converts. When Sofa stops answering
     * or sending after something has played (gone, or restarted and its conversion with it), it stops where it was:
     * the page would start it again from where it was when the video began.
     */
    fun next(code: Int, tries: Int, played: Boolean): Next = when {
        code == BEHIND_LIVE_WINDOW && tries < TRIES -> Next.CATCH_UP
        network(code) && tries < TRIES -> Next.RETRY
        played && (network(code) || refused(code)) -> Next.STOP
        else -> Next.FALL_BACK
    }

    private fun refused(code: Int) = code in 2003..2008

    /** What Live TV does when a channel stops with an error. */
    enum class Live {
        /** The channel moved on past where the player was (paused, or a slow moment): go to where it is now. */
        CATCH_UP,
        /** Open the same channel again in a moment. */
        RETRY,
        /** The same channel from another of the household's lists. */
        OTHER_LIST,
        /** Give it to the page's own player: this device's player can't take the stream itself. */
        FALL_BACK,
        /** Say so on the screen; up and down still change the channel. */
        SAY,
    }

    /**
     * After a channel stops with `code`. `tries`: times it was opened again since it last played for a while;
     * `played`: it showed a picture; `others`: how many of the other lists' copies of it are left. A channel that was
     * playing is opened again twice (a hiccup at the station). One that never answered isn't: Sofa has already asked,
     * so the next list's copy is tried straight away. A stream the player can't read or decode goes to the page's
     * player when there's no other copy.
     */
    fun live(code: Int, tries: Int, played: Boolean, others: Int): Live = when {
        code == BEHIND_LIVE_WINDOW && tries < TRIES -> Live.CATCH_UP
        (played || network(code)) && tries < LIVE_TRIES && !unplayable(code) -> Live.RETRY
        others > 0 -> Live.OTHER_LIST
        unplayable(code) -> Live.FALL_BACK
        else -> Live.SAY
    }

    const val LIVE_TRIES = 2

    private fun unplayable(code: Int) = code in 3000..5999

    /**
     * The most video kept in memory ahead of the picture, in bytes, for an app whose memory Android limits to `heapMb`:
     * a third of it, between 16 MB and the player's own 128 MB. Left alone the player keeps up to 50 seconds or 144 MB,
     * whichever comes first: with a 4K film at 25 Mbit/s or more that's most of what a TV stick gives an app.
     */
    fun bufferBytes(heapMb: Int): Int = (heapMb / 3).coerceIn(16, 128) * 1024 * 1024

    /** Whether to send Sofa the place again: when it moved since the last time (a paused video stays where it is). */
    fun worthSaving(at: Double, saved: Double): Boolean = Math.abs(at - saved) >= 1.0

    /** 75 -> "1:15", 3675 -> "1:01:15". */
    fun clock(seconds: Double): String {
        val s = seconds.toLong().coerceAtLeast(0)
        val (h, m, r) = Triple(s / 3600, s / 60 % 60, s % 60)
        return if (h > 0) "%d:%02d:%02d".format(java.util.Locale.ROOT, h, m, r) else "%d:%02d".format(java.util.Locale.ROOT, m, r)
    }

    /** The error in a few words, for the page's message ("couldn't start (…), so it plays here instead"). */
    fun words(code: Int): String = when {
        network(code) -> "Sofa stopped answering"
        code == BEHIND_LIVE_WINDOW -> "the converted video moved on"
        refused(code) -> "Sofa didn't send the file"
        code in 3000..3999 -> "the file couldn't be read"
        code in 4000..4999 -> "this device can't decode it"
        code in 5000..5999 -> "the TV's sound wouldn't take it"
        else -> "Android's player stopped"
    }

    /**
     * Which address to open when the saved Sofa didn't answer: the saved one when it answers again (the Sofa computer
     * was off, or restarting), or the same Sofa found on the network at a new address (the router gave the computer
     * another one: same `id`, from /api/info). Null: keep waiting.
     */
    fun reconnect(saved: String, savedId: String?, savedAnswers: Boolean, found: List<Pair<String, String?>>): String? {
        if (savedAnswers) return saved
        if (savedId.isNullOrEmpty()) return null
        return found.firstOrNull { (url, id) -> id == savedId && url.trimEnd('/') != saved.trimEnd('/') }?.first
    }
}
