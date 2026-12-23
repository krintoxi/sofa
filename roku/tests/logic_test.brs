' Checks of components/Logic.brs, off a Roku: roku/tests/run.sh runs them in brs-node (npx brs-cli).
' Prints "PASS <n>" at the end, or "FAIL ..." for each check that didn't hold.

sub Main()
    m.passed = 0
    m.failed = 0

    ' Sofa leaves false and empty fields out: a missing one must never stop the channel
    check("isTrue(invalid)", isTrue(invalid), false)
    check("isTrue(true)", isTrue(true), true)
    check("isTrue(1)", isTrue(1), false)
    check("isTrue(""true"")", isTrue("true"), false)
    check("num(invalid)", num(invalid, 7), 7)
    check("num(12)", num(12, 0), 12)
    check("num(""12"")", num("12", 3), 3)
    check("strOf(invalid)", strOf(invalid), "")
    check("strOf(5)", strOf(5), "")

    ' what this Roku plays itself
    check("caps, HD Roku", capsQuery(false, false, true, false), "mkv=1&hevc=0&hevc10=0&ac3=1&vp9=0&maxh=1080")
    check("caps, 4K Roku", capsQuery(true, true, true, true), "mkv=1&hevc=1&hevc10=1&ac3=1&vp9=0&maxh=2160")

    ' the file's kind: the library has none for most profiles any more (an admin's has `file`)
    check("ext, none", extOf({ id: "m:heat:1995" }), "")
    check("ext, ext", extOf({ ext: "MKV" }), "mkv")
    check("ext, file", extOf({ file: "Heat (1995).Remux.mkv" }), "mkv")
    check("ext, file without one", extOf({ file: "Heat" }), "")
    check("format mkv", formatFor("mkv"), "mkv")
    check("format MOV", formatFor("MOV"), "mov")
    check("format avi", formatFor("avi"), "mp4")
    check("format unknown", formatFor(""), "mp4")

    ' progress
    progress = {
        "e:show:1:1": { t: 1300, d: 1300, done: true, at: 1765000000000& },
        "e:show:1:2": { t: 600, d: 1200, done: false, at: 1765000100000& },
        "m:heat:1995": { t: 20, d: 6000, done: false, at: 1765000200000& },
        "m:other:2001": { t: 4000, d: 6000, done: false, at: 1765000300000& }
    }
    check("part, done", partOf(progress, "e:show:1:1"), "1")
    check("part, half", partOf(progress, "e:show:1:2"), "0.5")
    check("part, none", partOf(progress, "e:show:1:3"), "")
    check("part, no progress", partOf(invalid, "e:show:1:3"), "")
    check("resume, middle", resumeAt(progress["e:show:1:2"], 1200), 600)
    check("resume, first half-minute", resumeAt(progress["m:heat:1995"], 6000), 0)
    check("resume, last half-minute", resumeAt({ t: 5980, d: 6000 }, 6000), 0)
    check("resume, done", resumeAt(progress["e:show:1:1"], 1300), 0)
    check("resume, nothing", resumeAt(invalid, 100), 0)
    check("resume, no duration", resumeAt({ t: 300 }, invalid), 300)

    ' a converted stream starts on the keyframe Sofa says
    check("start from Sofa", streamStart({ url: "/x", start: 118.5 }, 120), 118.5)
    check("start, older Sofa", streamStart({ url: "/x" }, 120), 120)
    check("start, no answer", streamStart(invalid, 120), 120)

    ' the library, as /api/library sends it (episodes without their show's id, or their file's kind)
    library = {
        generated: 1765000000,
        shows: [{
            id: "s:show", name: "Show", poster: "/art/shows/Show/folder.jpg?v=2",
            seasons: [
                { n: 1, episodes: [{ id: "e:show:1:1", kind: "episode", s: 1, e: 1 }, { id: "e:show:1:2", kind: "episode", s: 1, e: 2 }, { id: "e:show:1:3", kind: "episode", s: 1, e: 3 }] },
                { n: 2, episodes: [{ id: "e:show:2:1", kind: "episode", s: 2, e: 1 }] }
            ]
        }],
        movies: [{ id: "m:heat:1995", kind: "movie", title: "Heat" }, { id: "m:other:2001", kind: "movie", title: "Other" }]
    }
    byId = indexLibrary(library)
    check("index: episode knows its show", byId["e:show:2:1"].showId, "s:show")
    check("index: movie", byId["m:heat:1995"].title, "Heat")
    check("index: nothing", indexLibrary(invalid).Count(), 0)
    check("next episode", nextEpisodeIn(byId, byId["e:show:1:3"]).id, "e:show:2:1")
    check("next after last", nextEpisodeIn(byId, byId["e:show:2:1"]) = invalid, true)
    check("next of a movie", nextEpisodeIn(byId, byId["m:heat:1995"]) = invalid, true)

    ' Continue watching: one per show, latest first; a barely started movie isn't in it
    going = continueIds(byId, progress, 20)
    check("continue: count", going.Count(), 2)
    check("continue: latest first", going[0], "m:other:2001")
    check("continue: the show's started episode", going[1], "e:show:1:2")
    check("continue: at most", continueIds(byId, progress, 1).Count(), 1)
    finished = { "e:show:1:3": { t: 10, d: 10, done: true, at: 1765000000000& } }
    check("continue: the next one after a finished one", continueIds(byId, finished, 20)[0], "e:show:2:1")
    check("continue: no progress", continueIds(byId, invalid, 20).Count(), 0)

    ' a show opens on the episode to watch
    seasons = library.shows[0].seasons
    check("focus: the started one", showFocus(seasons, progress), [0, 1])
    check("focus: after the finished one", showFocus(seasons, { "e:show:1:1": { done: true } }), [0, 1])
    check("focus: the first", showFocus(seasons, {}), [0, 0])
    check("focus: next season", showFocus(seasons, { "e:show:1:1": { done: true }, "e:show:1:2": { done: true }, "e:show:1:3": { done: true } }), [1, 0])

    ' Live TV
    chans = [{ id: "a1", name: "A" }, { id: "b2", name: "B", fav: true }, { id: "c3", name: "C", down: true }, { id: "d4", name: "D" }, { name: "no id" }]
    row = liveRowChannels(chans, 10)
    check("live: favourites first, none down", ids(row), "b2,a1,d4")
    check("live: at most", ids(liveRowChannels(chans, 2)), "b2,a1")
    check("live: none", liveRowChannels(invalid, 10).Count(), 0)
    base = "http://192.168.1.20:8090"
    s = liveSource(base, { id: "0123456789ab" })
    check("live: through Sofa", s.url + " " + s.sofa.ToStr(), base + "/live/0123456789ab/index.m3u8 true")
    s = liveSource(base, { id: "0123456789ab", src: "https://example.com/a.m3u8" })
    check("live: straight from the channel, without Sofa's sign-in", s.url + " " + s.sofa.ToStr(), "https://example.com/a.m3u8 false")
    check("live: Sofa's own channel", liveSource(base, { id: "ia-retro", archive: true }).kind, "archive")
    check("logo: png", logoUrl(base, "https://example.com/logo.png"), "https://example.com/logo.png")
    check("logo: on Sofa", logoUrl(base, "/art/x.png"), base + "/art/x.png")
    check("logo: svg", logoUrl(base, "https://example.com/logo.svg?x=1"), "")
    check("logo: made in place", logoUrl(base, "data:image/svg+xml;base64,AAA"), "")
    check("logo: none", logoUrl(base, invalid), "")
    check("pair QR: Sofa's", pairQrUrl(base, "/api/pair/qr.png?code=482917"), base + "/api/pair/qr.png?code=482917")
    check("pair QR: an older Sofa", pairQrUrl(base, invalid), "")
    side = "/media/e:show:1:1/subs/0.vtt"
    check("side file, older Sofa", sideUrl(base, side, 0, invalid), base + side)
    check("side file, converted, older Sofa", sideUrl(base, side, 118.5, invalid), base + side + "?offset=118.5")
    check("side file, with its key", sideUrl(base, side, 0, "Ab-_9"), base + side + "?k=Ab-_9")
    check("side file, converted, with its key", sideUrl(base, side, 118.5, "Ab-_9"), base + side + "?offset=118.5&k=Ab-_9")
    check("seek bar pictures", bifUrl(base, "m%3Aheat", { scrub: true, key: "K" }, 0), base + "/media/m%3Aheat/trick.bif?k=K")
    check("seek bar pictures, converted", bifUrl(base, "m%3Aheat", { scrub: true, key: "K" }, 600), base + "/media/m%3Aheat/trick.bif?offset=600&k=K")
    check("seek bar pictures, not made yet", bifUrl(base, "m%3Aheat", { scrub: false, key: "K" }, 0), "")
    check("seek bar pictures, older Sofa", bifUrl(base, "m%3Aheat", { mode: "direct" }, 0), "")
    check("pair QR: anything else", pairQrUrl(base, "https://example.com/qr.png"), "")
    check("colour", colorOf("#3355aa", "0x000000FF"), "0x3355AAFF")
    check("colour, none", colorOf(invalid, "0x000000FF"), "0x000000FF")

    ' deep links
    link = deepLinkOf({ contentId: "e:show:1:2", mediaType: "Episode" })
    check("deep link", link.id + " " + link.kind, "e:show:1:2 episode")
    check("deep link, no id", deepLinkOf({ mediaType: "movie" }) = invalid, true)
    check("deep link, nothing", deepLinkOf(invalid) = invalid, true)

    ' words on a Live TV channel's own colour
    check("ink on yellow", inkOn("0xFDD835FF"), "0x0A0E1AFF")
    check("ink on orange", inkOn("0xE2862FFF"), "0x0A0E1AFF")
    check("ink on blue", inkOn("0x3949ABFF"), "0xF5F1E8FF")
    check("ink on a tile without a colour", inkOn("0x1B2030FF"), "0xF5F1E8FF")

    if m.failed = 0 then print "PASS "; m.passed else print "FAILED "; m.failed; " of "; m.passed + m.failed
end sub

function ids(list as object) as string
    out = []
    for each c in list
        out.Push(c.id)
    end for
    return out.Join(",")
end function

sub check(name as string, got as dynamic, want as dynamic)
    if same(got, want) then
        m.passed = m.passed + 1
    else
        m.failed = m.failed + 1
        print "FAIL "; name; ": got "; FormatJson(got); ", wanted "; FormatJson(want)
    end if
end sub

function same(a as dynamic, b as dynamic) as boolean
    if type(a) = "roArray" and type(b) = "roArray" then return FormatJson(a) = FormatJson(b)
    if a = invalid or b = invalid then return a = invalid and b = invalid
    if GetInterface(a, "ifString") <> invalid and GetInterface(b, "ifString") <> invalid then return a = b
    if GetInterface(a, "ifBoolean") <> invalid and GetInterface(b, "ifBoolean") <> invalid then return a = b
    if GetInterface(a, "ifString") <> invalid or GetInterface(b, "ifString") <> invalid then return false
    if GetInterface(a, "ifBoolean") <> invalid or GetInterface(b, "ifBoolean") <> invalid then return false
    return Abs(a - b) < 0.0001
end function
