package uk.edgeventure.sofa

import androidx.media3.common.PlaybackException
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class RulesTest {
    private fun chip(name: String, vararg types: String, main10: Boolean = false, tallest: Int = 0) =
        Decoder(name, types.toList(), Rules.softwareOnly(name), main10, tallest)

    // ---- what the device plays itself ----

    @Test
    fun aDecoderOnTheProcessorIsKnownByItsName() {
        for (sw in listOf("OMX.google.hevc.decoder", "c2.android.hevc.decoder", "c2.google.vp9.decoder", "OMX.ffmpeg.hevc.decoder",
                          "OMX.SEC.hevc.sw.dec", "OMX.qcom.video.decoder.hevcswvdec", "something.else")) {
            assertTrue(sw, Rules.softwareOnly(sw))
        }
        for (hw in listOf("OMX.amlogic.hevc.decoder.awesome", "OMX.MTK.VIDEO.DECODER.HEVC", "c2.mtk.hevc.decoder",
                          "OMX.qcom.video.decoder.hevc", "c2.amlogic.avc.decoder", "arc.video.decoder")) {
            assertFalse(hw, Rules.softwareOnly(hw))
        }
    }

    @Test
    fun anOldStickWithOnlyAndroidsSoftwareHevcDoesNotSayItPlaysHevc() {
        // a 2014 Fire TV stick: H.264 on the chip, HEVC only in Android's software decoder
        val caps = Rules.caps(listOf(
            chip("OMX.qcom.video.decoder.avc", "video/avc", tallest = 1080),
            chip("OMX.google.hevc.decoder", "video/hevc", main10 = true, tallest = 2160),
            chip("OMX.google.vp9.decoder", "video/x-vnd.on2.vp9"),
            chip("OMX.google.aac.decoder", "audio/mp4a-latm"),
        ))
        assertEquals(false, caps["hevc"])
        assertEquals(false, caps["hevc10"])
        assertEquals(false, caps["vp9"])
        assertEquals(false, caps["ac3"])
        assertEquals(true, caps["mkv"])
        assertEquals(1080, caps["maxh"])
    }

    @Test
    fun aNewerStickSaysWhatItsChipDecodes() {
        val caps = Rules.caps(listOf(
            chip("OMX.MTK.VIDEO.DECODER.AVC", "video/avc", tallest = 2160),
            chip("OMX.MTK.VIDEO.DECODER.HEVC", "video/hevc", main10 = true, tallest = 2160),
            chip("OMX.MTK.VIDEO.DECODER.VP9", "video/x-vnd.on2.vp9"),
            chip("OMX.dolby.ac3.decoder", "audio/ac3"),
        ))
        assertEquals(true, caps["hevc"])
        assertEquals(true, caps["hevc10"])
        assertEquals(true, caps["vp9"])
        assertEquals(true, caps["ac3"])      // (a sound decoder counts on the processor too)
        assertEquals(2160, caps["maxh"])
    }

    @Test
    fun dolbySoundCountsOnlyWithADecoder() {
        // (passing it on over HDMI isn't counted: Android can be wrong about it, and then there's no sound and no error)
        val caps = Rules.caps(listOf(chip("c2.amlogic.avc.decoder", "video/avc", tallest = 1080)))
        assertEquals(false, caps["ac3"])
        assertEquals(true, Rules.caps(listOf(chip("c2.android.eac3.decoder", "audio/eac3")))["ac3"])
    }

    @Test
    fun aSizeIsRoundedUpToTheDecodersAlignment() {
        assertEquals(1088, Rules.align(1080, 16))       // (1080p on a chip that works in blocks of 16 lines)
        assertEquals(1920, Rules.align(1920, 16))
        assertEquals(1080, Rules.align(1080, 2))
        assertEquals(1080, Rules.align(1080, 1))
        assertEquals(720, Rules.align(720, 16))
        assertEquals(2160, Rules.align(2160, 16))
    }

    @Test
    fun hevcWithoutMain10IsEightBitOnly() {
        val caps = Rules.caps(listOf(chip("OMX.amlogic.hevc.decoder.awesome", "video/hevc", tallest = 1080)))
        assertEquals(true, caps["hevc"])
        assertEquals(false, caps["hevc10"])
    }

    @Test
    fun maxhIsLeftOutWhenNoChipSaysHowTall() {
        // a device whose decoders are all software: Sofa decides as it always has
        val caps = Rules.caps(listOf(chip("c2.android.avc.decoder", "video/avc", tallest = 2160)))
        assertFalse(caps.containsKey("maxh"))
        val unknown = Rules.caps(listOf(chip("OMX.qcom.video.decoder.avc", "video/avc", tallest = 0)))
        assertFalse(unknown.containsKey("maxh"))
    }

    @Test
    fun theHeightsAskedAreSixteenByNine() {
        assertEquals(3840, Rules.widthFor(2160))
        assertEquals(1920, Rules.widthFor(1080))
        assertEquals(1280, Rules.widthFor(720))
        assertEquals(listOf(2160, 1440, 1080, 720), Rules.HEIGHTS.toList())
    }

    // ---- when Android's player stops ----

    @Test
    fun aDecoderThatCantTakeTheFileHandsItToThePage() {
        for (code in listOf(PlaybackException.ERROR_CODE_DECODER_INIT_FAILED, PlaybackException.ERROR_CODE_DECODING_FAILED,
                            PlaybackException.ERROR_CODE_DECODING_FORMAT_EXCEEDS_CAPABILITIES,
                            PlaybackException.ERROR_CODE_DECODING_FORMAT_UNSUPPORTED,
                            PlaybackException.ERROR_CODE_PARSING_CONTAINER_UNSUPPORTED,
                            PlaybackException.ERROR_CODE_PARSING_CONTAINER_MALFORMED,
                            PlaybackException.ERROR_CODE_AUDIO_TRACK_INIT_FAILED)) {
            assertEquals("code $code", Rules.Next.FALL_BACK, Rules.next(code, 0, played = false))
            assertEquals("code $code", Rules.Next.FALL_BACK, Rules.next(code, 0, played = true))
        }
    }

    @Test
    fun sofaRefusingTheFileHandsItToThePageUnlessItWasPlaying() {
        for (code in listOf(PlaybackException.ERROR_CODE_IO_BAD_HTTP_STATUS, PlaybackException.ERROR_CODE_IO_FILE_NOT_FOUND,
                            PlaybackException.ERROR_CODE_IO_INVALID_HTTP_CONTENT_TYPE)) {
            assertEquals("code $code", Rules.Next.FALL_BACK, Rules.next(code, 0, played = false))
            // (Sofa restarted and its conversion with it: the place is kept, and Resume starts there)
            assertEquals("code $code", Rules.Next.STOP, Rules.next(code, 0, played = true))
        }
    }

    @Test
    fun aLostConnectionIsTriedAgainThenStopsWhereItWas() {
        val lost = PlaybackException.ERROR_CODE_IO_NETWORK_CONNECTION_FAILED
        for (tries in 0 until Rules.TRIES) assertEquals(Rules.Next.RETRY, Rules.next(lost, tries, played = true))
        assertEquals(Rules.Next.STOP, Rules.next(lost, Rules.TRIES, played = true))
        // never started at all: the page's player tries (Sofa may answer it; it says so if not)
        assertEquals(Rules.Next.FALL_BACK, Rules.next(lost, Rules.TRIES, played = false))
        assertEquals(Rules.Next.RETRY, Rules.next(PlaybackException.ERROR_CODE_IO_NETWORK_CONNECTION_TIMEOUT, 0, true))
        assertEquals(Rules.Next.RETRY, Rules.next(PlaybackException.ERROR_CODE_IO_UNSPECIFIED, 0, true))
    }

    @Test
    fun convertedVideoThatMovedOnIsCaughtUpWith() {
        val behind = PlaybackException.ERROR_CODE_BEHIND_LIVE_WINDOW
        assertEquals(Rules.Next.CATCH_UP, Rules.next(behind, 0, true))
        assertEquals(Rules.Next.FALL_BACK, Rules.next(behind, Rules.TRIES, true))
    }

    @Test
    fun theErrorInAFewWords() {
        assertEquals("this device can't decode it", Rules.words(PlaybackException.ERROR_CODE_DECODING_FORMAT_UNSUPPORTED))
        assertEquals("the file couldn't be read", Rules.words(PlaybackException.ERROR_CODE_PARSING_CONTAINER_UNSUPPORTED))
        assertEquals("Sofa didn't send the file", Rules.words(PlaybackException.ERROR_CODE_IO_BAD_HTTP_STATUS))
        assertEquals("Sofa stopped answering", Rules.words(PlaybackException.ERROR_CODE_IO_NETWORK_CONNECTION_FAILED))
        assertEquals("the TV's sound wouldn't take it", Rules.words(PlaybackException.ERROR_CODE_AUDIO_TRACK_INIT_FAILED))
        assertEquals("Android's player stopped", Rules.words(PlaybackException.ERROR_CODE_UNSPECIFIED))
        for (code in listOf(PlaybackException.ERROR_CODE_UNSPECIFIED, PlaybackException.ERROR_CODE_DECODING_FAILED)) {
            assertFalse(Rules.words(code).contains("ERROR"))       // (words for people, not Android's code names)
        }
    }

    @Test
    fun aFilmAheadInMemoryLeavesRoomForTheApp() {
        val mb = 1024 * 1024
        assertEquals(64 * mb, Rules.bufferBytes(192))      // (a 1 GB stick)
        assertEquals(85 * mb, Rules.bufferBytes(256))
        assertEquals(16 * mb, Rules.bufferBytes(32))
        assertEquals(128 * mb, Rules.bufferBytes(512))
    }

    @Test
    fun aPausedVideoIsNotSavedAgainAndAgain() {
        assertTrue(Rules.worthSaving(12.0, -1.0))
        assertFalse(Rules.worthSaving(12.4, 12.0))
        assertTrue(Rules.worthSaving(22.0, 12.0))
        assertTrue(Rules.worthSaving(2.0, 12.0))           // (skipped back)
    }

    @Test
    fun theTimeInWords() {
        assertEquals("0:00", Rules.clock(-3.0))
        assertEquals("1:15", Rules.clock(75.9))
        assertEquals("1:01:15", Rules.clock(3675.0))
    }

    // ---- Live TV ----

    @Test
    fun aChannelThatWasPlayingIsOpenedAgainTwice() {
        val gone = PlaybackException.ERROR_CODE_IO_BAD_HTTP_STATUS
        assertEquals(Rules.Live.RETRY, Rules.live(gone, 0, played = true, others = 1))
        assertEquals(Rules.Live.RETRY, Rules.live(gone, 1, played = true, others = 1))
        assertEquals(Rules.Live.OTHER_LIST, Rules.live(gone, 2, played = true, others = 1))
        assertEquals(Rules.Live.SAY, Rules.live(gone, 2, played = true, others = 0))
        assertEquals(Rules.Live.CATCH_UP, Rules.live(PlaybackException.ERROR_CODE_BEHIND_LIVE_WINDOW, 0, true, 1))
    }

    @Test
    fun aChannelThatNeverAnsweredGoesStraightToTheOtherList() {
        val gone = PlaybackException.ERROR_CODE_IO_BAD_HTTP_STATUS
        assertEquals(Rules.Live.OTHER_LIST, Rules.live(gone, 0, played = false, others = 2))
        assertEquals(Rules.Live.SAY, Rules.live(gone, 0, played = false, others = 0))
        // Sofa itself not answering (restarting): asked again first
        assertEquals(Rules.Live.RETRY, Rules.live(PlaybackException.ERROR_CODE_IO_NETWORK_CONNECTION_FAILED, 0, false, 2))
    }

    @Test
    fun aStreamThePlayerCantReadGoesToThePageAfterTheOtherLists() {
        for (code in listOf(PlaybackException.ERROR_CODE_DECODER_INIT_FAILED, PlaybackException.ERROR_CODE_PARSING_CONTAINER_UNSUPPORTED,
                            PlaybackException.ERROR_CODE_AUDIO_TRACK_INIT_FAILED)) {
            assertEquals(Rules.Live.OTHER_LIST, Rules.live(code, 0, played = true, others = 1))
            assertEquals(Rules.Live.FALL_BACK, Rules.live(code, 0, played = false, others = 0))
        }
    }

    private fun home(id: String, archive: Boolean = false, tuner: Boolean = false) =
        Channel(id, "Channel $id", archive = archive, tuner = tuner, url = "http://sofa:8090/live/$id/index.m3u8")

    @Test
    fun upAndDownGoRoundTheEnds() {
        val dial = Dial(listOf(home("a"), home("b"), home("c")), 0)
        assertTrue(dial.step(-1)); assertEquals("c", dial.current?.id)
        assertTrue(dial.step(1)); assertEquals("a", dial.current?.id)
        assertTrue(dial.step(1)); assertEquals("b", dial.current?.id)
        assertFalse(Dial(listOf(home("a")), 0).step(1))
        assertFalse(Dial(emptyList(), 3).step(1))
        assertNull(Dial(emptyList(), 3).current)
        assertEquals("c", Dial(listOf(home("a"), home("b"), home("c")), 99).current?.id)
    }

    @Test
    fun onlyChannelsSofaRelaysAreFetchedAhead() {
        assertEquals(listOf("b", "d"), Dial(listOf(home("a"), home("b"), home("c"), home("d")), 0).near())
        assertEquals(listOf("b"), Dial(listOf(home("a"), home("b")), 0).near())            // (once, not twice)
        assertEquals(emptyList<String>(), Dial(listOf(home("a")), 0).near())
        // a tuner's channel would take the tuner; an archive one has no playlist; away from home Sofa has no part in it
        val away = Channel("z", "Z", url = "https://station.example/z.m3u8")
        assertEquals(emptyList<String>(), Dial(listOf(home("a"), home("b", tuner = true), away), 0).near())
        assertEquals(emptyList<String>(), Dial(listOf(home("a"), home("ia-x", archive = true)), 0).near())
    }

    // ---- finding Sofa again ----

    @Test
    fun theSavedSofaAnsweringAgainOpens() {
        assertEquals("http://192.168.1.20:8090", Rules.reconnect("http://192.168.1.20:8090", "abc", true, emptyList()))
    }

    @Test
    fun theSameSofaAtANewAddressOpens() {
        val found = listOf("http://192.168.1.31:8090" to "other", "http://192.168.1.44:8090" to "abc")
        assertEquals("http://192.168.1.44:8090", Rules.reconnect("http://192.168.1.20:8090", "abc", false, found))
    }

    @Test
    fun anotherSofaOnTheNetworkIsNotTakenForIt() {
        val found = listOf("http://192.168.1.31:8090" to "other", "http://192.168.1.32:8090" to null)
        assertNull(Rules.reconnect("http://192.168.1.20:8090", "abc", false, found))
        // an app that kept no id (before 1.1) only waits for the saved address
        assertNull(Rules.reconnect("http://192.168.1.20:8090", null, false, listOf("http://192.168.1.44:8090" to "abc")))
        assertNull(Rules.reconnect("http://192.168.1.20:8090", "", false, listOf("http://192.168.1.44:8090" to "")))
    }
}
