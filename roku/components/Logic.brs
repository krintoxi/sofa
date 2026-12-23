' Sofa for Roku: the parts that only work things out (no screen, no network), so they can be checked off a Roku:
' roku/tests runs them in brs-node. MainScene includes this file.

' True only for a real true (Sofa leaves false fields out: a missing one is invalid, and invalid = true can stop a channel).
function isTrue(v as dynamic) as boolean
    if v = invalid then return false
    if GetInterface(v, "ifBoolean") = invalid then return false
    return v
end function

' A number from JSON (integer or float), or `fallback` when it's missing or not a number.
function num(v as dynamic, fallback as float) as float
    if v = invalid then return fallback
    if GetInterface(v, "ifInt") <> invalid or GetInterface(v, "ifFloat") <> invalid or GetInterface(v, "ifDouble") <> invalid then return v
    if GetInterface(v, "ifLongInt") <> invalid then return v
    return fallback
end function

function strOf(v as dynamic) as string
    if v = invalid then return ""
    if GetInterface(v, "ifString") <> invalid then return v
    return ""
end function

' What a Roku says it plays itself, for /api/play and /api/hls. maxh: the tallest picture it decodes (a 4K Roku: 2160).
function capsQuery(hevc as boolean, hevc10 as boolean, ac3 as boolean, uhd as boolean) as string
    q = "mkv=1&hevc=" + flag(hevc) + "&hevc10=" + flag(hevc10) + "&ac3=" + flag(ac3) + "&vp9=0"
    if uhd then return q + "&maxh=2160"
    return q + "&maxh=1080"
end function

function flag(on as boolean) as string
    if on then return "1"
    return "0"
end function

' A file's kind ("mkv", "mp4"…) from an item: `ext`, or the end of `file` (an admin's library has the file's name).
function extOf(x as object) as string
    if x = invalid then return ""
    ext = LCase(strOf(x.ext))
    if ext = "" and strOf(x.file) <> "" then
        bits = LCase(x.file).Split(".")
        if bits.Count() > 1 then ext = bits.Peek()
    end if
    return ext
end function

' Roku's streamFormat for a file Sofa sends as it is.
function formatFor(ext as string) as string
    ext = LCase(ext)
    if ext = "mkv" or ext = "mov" or ext = "m4v" then return ext
    return "mp4"
end function

' How much of it has been watched, "0".."1" ("" when not started), from /api/progress.
function partOf(progress as dynamic, id as string) as string
    if progress = invalid or not progress.DoesExist(id) then return ""
    p = progress[id]
    if isTrue(p.done) then return "1"
    d = num(p.d, 0)
    if d <= 0 then return ""
    return Str(num(p.t, 0) / d).Trim()
end function

' Where to start: where they stopped, unless that's the first or last half-minute, or it's finished.
function resumeAt(entry as dynamic, duration as dynamic) as float
    if entry = invalid or isTrue(entry.done) then return 0
    t = num(entry.t, 0)
    if t <= 30 then return 0
    d = num(duration, 0)
    if d > 0 and t >= d - 30 then return 0
    return t
end function

' Where a converted stream's first picture is in the video: Sofa says (`start`, the keyframe before the place asked
' for), else the place asked for.
function streamStart(answer as dynamic, asked as float) as float
    if answer = invalid then return asked
    return num(answer.start, asked)
end function

' Every show, episode and movie by id; each episode knows its show (showId).
function indexLibrary(library as object) as object
    byId = {}
    if library = invalid then return byId
    if library.shows <> invalid then
        for each s in library.shows
            if s.seasons <> invalid then
                for each season in s.seasons
                    if season.episodes <> invalid then
                        for each e in season.episodes
                            e.showId = s.id
                            if e.kind = invalid then e.kind = "episode"
                            byId[e.id] = e
                        end for
                    end if
                end for
            end if
            byId[s.id] = s
        end for
    end if
    if library.movies <> invalid then
        for each mv in library.movies
            byId[mv.id] = mv
        end for
    end if
    return byId
end function

' The episode after this one, or invalid.
function nextEpisodeIn(byId as object, x as object) as object
    if x = invalid or x.kind <> "episode" or not byId.DoesExist(strOf(x.showId)) then return invalid
    s = byId[x.showId]
    take = false
    for each season in s.seasons
        for each e in season.episodes
            if take then return e
            if e.id = x.id then take = true
        end for
    end for
    return invalid
end function

' Continue watching: the ids to show, the latest first, one per show (a finished episode: the next one, if it's not
' started), at most `most`.
function continueIds(byId as object, progress as dynamic, most as integer) as object
    latest = {}
    if progress = invalid then return []
    for each id in progress
        p = progress[id]
        if byId.DoesExist(id) then
            x = byId[id]
            pick = invalid
            if not isTrue(p.done) and num(p.t, 0) > 30 then
                pick = x
            else if isTrue(p.done) and x.kind = "episode" then
                nxt = nextEpisodeIn(byId, x)
                if nxt <> invalid and not progress.DoesExist(nxt.id) then pick = nxt
            end if
            if pick <> invalid then
                at = p.at                               ' (milliseconds: kept as they came, a float would round them)
                if at = invalid then at = 0
                key = pick.id
                if pick.kind = "episode" then key = pick.showId
                if not latest.DoesExist(key) or latest[key].at < at then latest[key] = { id: pick.id, at: at }
            end if
        end if
    end for
    going = []
    for each key in latest
        going.Push(latest[key])
    end for
    going.SortBy("at", "r")
    out = []
    for each g in going
        if out.Count() >= most then exit for
        out.Push(g.id)
    end for
    return out
end function

' Which episode a show opens on: [row, item]. One that's started; else the first not started after one that's
' finished; else the first.
function showFocus(seasons as object, progress as dynamic) as object
    focus = [0, 0]
    started = false
    afterDone = false
    r = 0
    for each season in seasons
        i = 0
        for each e in season.episodes
            p = partOf(progress, e.id)
            if p <> "" and p <> "1" then
                focus = [r, i]
                started = true
            else if p = "1" then
                afterDone = true
            else if afterDone and not started then
                focus = [r, i]
                afterDone = false                   ' bs:disable-line: LINT1005 (read again on the next episode)
            end if
            i = i + 1
        end for
        r = r + 1
    end for
    return focus
end function

' The Live TV row: favourites first, then the rest in Sofa's order, none that's down, at most `most`.
function liveRowChannels(channels as dynamic, most as integer) as object
    favs = []
    rest = []
    if channels = invalid then return []
    for each c in channels
        if not isTrue(c.down) and strOf(c.id) <> "" then
            if isTrue(c.fav) then favs.Push(c) else rest.Push(c)
        end if
    end for
    out = []
    for each c in favs
        if out.Count() >= most then return out
        out.Push(c)
    end for
    for each c in rest
        if out.Count() >= most then return out
        out.Push(c)
    end for
    return out
end function

' How a Live TV channel plays: {kind: "archive"} (ask Sofa what's on), or {kind: "stream", url, sofa}. `sofa`: through
' this Sofa (send it the sign-in); false: straight from where it's streamed (never send them Sofa's sign-in).
function liveSource(base as string, c as object) as object
    if isTrue(c.archive) then return { kind: "archive", url: base + "/api/live/archive/" + c.id + "/now", sofa: true }
    if strOf(c.src) <> "" then return { kind: "stream", url: c.src, sofa: false }
    return { kind: "stream", url: base + "/live/" + c.id + "/index.m3u8", sofa: true }
end function

' A file beside the video that Roku's player fetches by itself (subtitles, the seek bar's pictures): `path` on Sofa, with
' where the stream starts in the video and the key /api/play gave. Sofa may not get the channel's sign-in with these.
function sideUrl(base as string, path as string, offset as float, key as dynamic) as string
    q = []
    if offset > 0 then q.Push("offset=" + Str(offset).Trim())
    if strOf(key) <> "" then q.Push("k=" + key)
    if q.Count() = 0 then return base + path
    return base + path + "?" + q.Join("&")
end function

' The seek bar's pictures, when Sofa has them for this video (`scrub`, Sofa 1.5.64 and newer): else "".
function bifUrl(base as string, itemPath as string, plan as dynamic, offset as float) as string
    if plan = invalid or not isTrue(plan.scrub) or strOf(plan.key) = "" then return ""
    return sideUrl(base, "/media/" + itemPath + "/trick.bif", offset, plan.key)
end function

' The pairing screen's QR code: Sofa draws it (/api/pair/qr.png, Sofa 1.5.55 and newer). An older Sofa sends none.
function pairQrUrl(base as string, qr as dynamic) as string
    s = strOf(qr)
    if Left(s, 17) <> "/api/pair/qr.png?" then return ""
    return base + s
end function

' A channel logo a Roku can draw: a PNG or JPEG address (not an SVG, not one made in place), or "".
function logoUrl(base as string, logo as dynamic) as string
    s = strOf(logo)
    if s = "" or LCase(Left(s, 5)) = "data:" then return ""
    plain = LCase(s.Split("?")[0])
    if Right(plain, 4) = ".svg" then return ""
    if Left(s, 1) = "/" then return base + s
    if LCase(Left(s, 4)) = "http" then return s
    return ""
end function

' "#3355AA" -> 0x3355AAFF for a Rectangle's colour (Sofa's own channels have one), or `fallback`.
function colorOf(hex as dynamic, fallback as string) as string
    s = strOf(hex)
    if Len(s) = 7 and Left(s, 1) = "#" then return "0x" + UCase(Mid(s, 2)) + "FF"
    return fallback
end function

' The colour of words on `colour` ("0x3355AAFF"): the light or the dark one, whichever reads better.
function inkOn(colour as string) as string
    light = 0.2126 * lit(Val(Mid(colour, 3, 2), 16)) + 0.7152 * lit(Val(Mid(colour, 5, 2), 16)) + 0.0722 * lit(Val(Mid(colour, 7, 2), 16))
    if light > 0.175 then return "0x0A0E1AFF"       ' (where the two are equally readable)
    return "0xF5F1E8FF"
end function

function lit(part as integer) as float
    v = part / 255
    if v <= 0.03928 then return v / 12.92
    return ((v + 0.055) / 1.055) ^ 2.4
end function

' The deep link Roku hands a channel ({contentId, mediaType}), as Sofa's: {id, kind}, or invalid.
function deepLinkOf(args as dynamic) as dynamic
    if type(args) <> "roAssociativeArray" then return invalid
    id = strOf(args.contentId)
    if id = "" then return invalid
    return { id: id, kind: LCase(strOf(args.mediaType)) }
end function
