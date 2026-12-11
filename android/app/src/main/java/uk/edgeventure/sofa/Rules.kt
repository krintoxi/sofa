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
