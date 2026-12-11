package uk.edgeventure.sofa

import android.content.Context
import android.media.MediaCodecInfo
import android.media.MediaCodecList
import android.os.Build
import androidx.annotation.OptIn
import androidx.media3.common.C
import androidx.media3.common.util.UnstableApi
import androidx.media3.exoplayer.audio.AudioCapabilities
import org.json.JSONObject
import java.net.HttpURLConnection
import java.net.URL
import java.net.URLEncoder

/** The few calls the app makes itself (the rest is Sofa's own pages). */
object Api {
    /** Sofa's /api/info at `base`, or null when it isn't Sofa (or doesn't answer). */
    fun info(base: String, wait: Int = 3000): JSONObject? = try {
        val c = URL(base.trimEnd('/') + "/api/info").openConnection() as HttpURLConnection
        c.connectTimeout = wait
        c.readTimeout = wait
        c.inputStream.use { stream ->
            val json = JSONObject(stream.bufferedReader().readText())
            if (json.optBoolean("sofa")) json else null
        }
    } catch (e: Exception) {
        null
    }

    /** A typed address ("192.168.1.20", "imac.local:8090", "http://…") -> the Sofa it points at, or null. */
    fun findSofa(typed: String): String? {
        var t = typed.trim().trimEnd('/')
        if (t.isEmpty()) return null
        if (!t.startsWith("http://") && !t.startsWith("https://")) t = "http://$t"
        val candidates = if (Regex(":\\d+$").containsMatchIn(t)) listOf(t) else listOf("$t:8090", t)
        return candidates.firstOrNull { info(it) != null }
    }

    /** Save watch progress (the player does this itself, so it's kept even if the app is closed). */
    fun progress(base: String, cookie: String, item: String, t: Double, d: Double, done: Boolean) {
        try {
            val c = URL(base.trimEnd('/') + "/api/progress/" + URLEncoder.encode(item, "UTF-8")).openConnection() as HttpURLConnection
            c.requestMethod = "POST"
            c.doOutput = true
            c.connectTimeout = 4000
            c.readTimeout = 4000
            c.setRequestProperty("Content-Type", "application/json")
            c.setRequestProperty("X-Sofa", "1")
            if (cookie.isNotEmpty()) c.setRequestProperty("Cookie", cookie)
            c.outputStream.use { it.write(JSONObject().put("t", t).put("d", d).put("done", done).toString().toByteArray()) }
            c.responseCode
            c.disconnect()
        } catch (e: Exception) {
        }
    }
}

/** What this device's own player handles, so Sofa only converts what it really has to (the rules: Rules.caps). */
object Codecs {
    @Volatile private var known: JSONObject? = null

    /** Worked out once: the page asks as it opens, and listing the decoders takes a moment on an old stick. */
    fun caps(context: Context): JSONObject {
        known?.let { return it }
        synchronized(this) {
            known?.let { return it }
            val out = JSONObject()
            for ((k, v) in Rules.caps(decoders(), passthrough(context.applicationContext))) out.put(k, v)
            known = out
            return out
        }
    }

    private fun decoders(): List<Decoder> {
        val out = ArrayList<Decoder>()
        try {
            for (info in MediaCodecList(MediaCodecList.REGULAR_CODECS).codecInfos) {
                if (info.isEncoder) continue
                val types = info.supportedTypes.toList()
                var main10 = false
                var tallest = 0
                for (type in types) {
                    if (!type.equals("video/hevc", ignoreCase = true) && !type.equals("video/avc", ignoreCase = true)) continue
                    try {
                        val caps = info.getCapabilitiesForType(type)
                        if (type.equals("video/hevc", ignoreCase = true) &&
                            caps.profileLevels.any { it.profile == MediaCodecInfo.CodecProfileLevel.HEVCProfileMain10 }) main10 = true
                        val video = caps.videoCapabilities
                        if (video != null) {
                            tallest = maxOf(tallest, Rules.HEIGHTS.firstOrNull { h -> video.isSizeSupported(Rules.widthFor(h), h) } ?: 0)
                        }
                    } catch (e: Exception) {
                    }
                }
                val software = if (Build.VERSION.SDK_INT >= 29) info.isSoftwareOnly else Rules.softwareOnly(info.name)
                out.add(Decoder(info.name, types, software, main10, tallest))
            }
        } catch (e: Exception) {
        }
        return out
    }

    /** Dolby sound passed on as it is to the TV or sound bar (HDMI), which Android's player does when they take it. */
    @OptIn(UnstableApi::class)
    private fun passthrough(context: Context): Boolean = try {
        @Suppress("DEPRECATION")
        val audio = AudioCapabilities.getCapabilities(context)
        audio.supportsEncoding(C.ENCODING_AC3) || audio.supportsEncoding(C.ENCODING_E_AC3)
    } catch (e: Exception) {
        false
    }
}
