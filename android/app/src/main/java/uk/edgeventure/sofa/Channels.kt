package uk.edgeventure.sofa

/** One Live TV channel, as Sofa's page hands it over. */
data class Channel(
    val id: String,
    /** What to call it on screen ("Channel 9001" for one from the Adult page: the page never sends that one's name). */
    val name: String,
    val group: String = "",
    val number: String = "",
    /** One of Sofa's own channels of Internet Archive films: `url` answers what's on now (docs/api.md, Live TV). */
    val archive: Boolean = false,
    /** A tuner's channel: asking for it takes the tuner, so it's never asked for ahead. */
    val tuner: Boolean = false,
    val url: String = "",
    /** The same channel from other lists, by id: tried in turn when this one doesn't play. */
    val alt: List<String> = emptyList(),
)

/** The channels up and down go through, and where the TV is among them. */
class Dial(val channels: List<Channel>, at: Int) {
    var at = if (channels.isEmpty()) 0 else at.coerceIn(0, channels.size - 1)
        private set

    val current: Channel? get() = channels.getOrNull(at)

    /** The next one down the list (1) or up it (-1), round the ends. False: there's nowhere to go. */
    fun step(by: Int): Boolean {
        if (channels.size < 2) return false
        at = Math.floorMod(at + by, channels.size)
        return true
    }

    /** The channels one press away that Sofa can fetch ahead (their short playlists, no video). A channel played
     *  straight from where it's streamed (away from home), an archive one and a tuner's are not asked for. */
    fun near(): List<String> {
        if (channels.size < 2) return emptyList()
        return listOf(1, -1).map { channels[Math.floorMod(at + it, channels.size)] }
            .filter { it.id != current?.id && !it.archive && !it.tuner && it.url.contains("/live/${it.id}/") }
            .map { it.id }.distinct()
    }
}
