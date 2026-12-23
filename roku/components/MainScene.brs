' Sofa for Roku. One scene, a few views shown one at a time:
'   find  - which Sofa (found on the network, or a typed address)
'   pair  - a code to type on a phone that's signed in to Sofa (Sofa -> your picture -> Pair a TV)
'   home  - Continue watching, Shows, Movies, Live TV
'   show  - a show's episodes, a row per season
'   video - Roku's own player
' Sofa's address and the sign-in are kept in the registry, so next time it goes straight to Home.
' The parts that only work things out are in Logic.brs.

sub init()
    m.reg = CreateObject("roRegistrySection", "sofa")
    m.base = m.reg.Read("server")
    m.token = m.reg.Read("token")
    m.tasks = []
    m.view = ""
    m.back = "home"
    m.seq = 0                                       ' the play request that counts; a later Back or pick makes older answers stale
    m.waiting = false                               ' a play request is out (Back cancels it)
    m.launched = false
    m.polling = false                               ' "was it approved?" is out: not asked again until it's answered
    m.codes = 0                                     ' codes that ran out one after another with nobody there
    m.pairPaused = false
    m.library = invalid
    m.progress = {}
    m.byId = {}
    m.live = []
    m.liveById = {}
    m.extOf = {}
    m.hlsSession = ""
    m.pendingLink = invalid
    m.homeFocusId = ""
    m.homeFocusRow = ""
    m.status = m.top.findNode("status")
    m.findView = m.top.findNode("findView")
    m.findHint = m.top.findNode("findHint")
    m.serverList = m.top.findNode("serverList")
    m.pairView = m.top.findNode("pairView")
    m.pairCode = m.top.findNode("pairCode")
    m.pairHint = m.top.findNode("pairHint")
    m.pairQr = m.top.findNode("pairQr")
    m.homeView = m.top.findNode("homeView")
    m.rows = m.top.findNode("rows")
    m.showView = m.top.findNode("showView")
    m.showTitle = m.top.findNode("showTitle")
    m.episodes = m.top.findNode("episodes")
    m.video = m.top.findNode("video")
    m.top.findNode("brand").font.size = 56
    m.pairCode.font.size = 160
    m.top.palette = dialogColours()
    m.spinner = m.top.findNode("spinner")
    m.spinner.poster.uri = "pkg:/images/spinner.png"
    m.pollTimer = m.top.findNode("pollTimer")
    m.retryTimer = m.top.findNode("retryTimer")
    m.refreshTimer = m.top.findNode("refreshTimer")

    m.serverList.observeField("itemSelected", "onServerChosen")
    m.rows.observeField("rowItemSelected", "onHomeChosen")
    m.episodes.observeField("rowItemSelected", "onEpisodeChosen")
    m.video.observeField("state", "onVideoState")
    m.video.observeField("position", "onVideoPosition")
    m.video.notificationInterval = 1
    m.pollTimer.observeField("fire", "onPollTimer")
    m.retryTimer.observeField("fire", "loadHome")
    m.refreshTimer.observeField("fire", "onRefresh")
    m.caps = deviceCaps()

    if m.base <> "" and m.token <> "" then
        busy(true)
        say("Connecting to Sofa…")
        api("GET", "/api/session", invalid, "session")
    else if m.base <> "" then
        showPair()
    else
        showFind("")
    end if
end sub

' ---------------------------------------------------------------- talking to Sofa

sub api(method as string, path as string, body as object, tag as string)
    t = CreateObject("roSGNode", "ApiTask")
    t.observeField("response", "onApi")
    t.request = { method: method, url: m.base + path, body: body, token: m.token, tag: tag, seq: m.seq }
    t.control = "run"
    m.tasks.Push(t)
end sub

sub onApi(ev as object)
    r = ev.getData()
    done = ev.getRoSGNode()
    keep = []
    for each t in m.tasks
        if not t.isSameNode(done) then keep.Push(t)
    end for
    m.tasks = keep
    tag = r.tag
    if tag = "play" or tag = "fmt" or tag = "hls" or tag = "now" then
        if r.seq <> m.seq then return               ' (asked for something else since, or pressed Back: not this one)
    end if
    if tag = "session" then
        onSession(r)
    else if tag = "info" then
        onInfo(r)
    else if tag = "pairStart" then
        onPairStart(r)
    else if tag = "pairPoll" then
        onPairPoll(r)
    else if tag = "library" then
        onLibrary(r)
    else if tag = "progress" then
        m.progress = r.json
        if m.progress = invalid then m.progress = {}
        showHome()
        api("GET", "/api/live", invalid, "live")      ' (Live TV's row comes when it comes: Home doesn't wait for it)
    else if tag = "live" then
        onLive(r)
    else if tag = "libCheck" then
        onLibCheck(r)
    else if tag = "progressAgain" then
        if r.json <> invalid then m.progress = r.json
        if m.view = "home" then showHome()
    else if tag = "play" then
        onPlan(r)
    else if tag = "fmt" then
        onFormat(r)
    else if tag = "hls" then
        onHls(r)
    else if tag = "now" then
        onNow(r)
    end if
end sub

sub failed(r as object)
    busy(false)
    m.waiting = false
    if r.code = 401 then
        forgetSignIn()
        showPair()
    else if r.code = 0 then
        showFind("Sofa didn't answer at " + m.base + ". Is the Sofa computer on?")
    else if r.json <> invalid and strOf(r.json.error) <> "" then
        say(r.json.error, true)
    else
        say("Sofa said no (" + r.code.ToStr() + ").", true)
    end if
end sub

' The line at the top. A problem is in the colour of titles, so it isn't taken for the usual grey hint.
sub say(text as string, problem = false as boolean)
    m.status.text = text
    if problem then m.status.color = "0xF5F1E8FF" else m.status.color = "0x9AA3B8FF"
    if text <> "" then print "[sofa] "; text
end sub

' The spinner, for every wait on Sofa (Roku wants one for anything that takes more than a moment).
sub busy(on as boolean)
    m.spinner.visible = on
    if on then m.spinner.control = "start" else m.spinner.control = "stop"
end sub

' Roku's AppLaunchComplete beacon: once, when the first screen someone can use is up (or a deep link starts playing).
sub launched()
    if m.launched then return
    m.launched = true
    m.top.signalBeacon("AppLaunchComplete")
end sub

sub showOnly(view as string)
    print "[sofa] view: "; view
    m.view = view
    m.findView.visible = view = "find"
    m.pairView.visible = view = "pair"
    m.homeView.visible = view = "home"
    m.showView.visible = view = "show"
    m.video.visible = view = "video"
    if view <> "pair" then m.pollTimer.control = "stop"
    if view = "home" then m.refreshTimer.control = "start" else m.refreshTimer.control = "stop"
    say("")
end sub

' Roku's own dialogs (the menu, the address keyboard) in the channel's colours.
function dialogColours() as object
    p = CreateObject("roSGNode", "RSGPalette")
    p.colors = {
        DialogBackgroundColor: "0x1B2030FF",
        DialogTextColor: "0xF5F1E8FF",
        DialogItemColor: "0xF5F1E8FF",
        DialogSecondaryTextColor: "0xB9BFCFFF",
        DialogSecondaryItemColor: "0xB9BFCF66",
        DialogFocusColor: "0xF4B740FF",
        DialogFocusItemColor: "0x1A1405FF",
        DialogInputFieldColor: "0x0A0E1AFF",
        DialogKeyboardColor: "0x0A0E1AFF",
        DialogFootprintColor: "0x9AA3B866"
    }
    return p
end function

' What this Roku plays itself, so Sofa only converts what it has to. A Roku that decodes H.264 at level 5.1 is a 4K one.
function deviceCaps() as string
    di = CreateObject("roDeviceInfo")
    hevc = isTrue(di.CanDecodeVideo({ Codec: "hevc" }).result)
    hevc10 = isTrue(di.CanDecodeVideo({ Codec: "hevc", Profile: "main 10" }).result)
    ac3 = isTrue(di.CanDecodeAudio({ Codec: "ac3" }).result)
    uhd = isTrue(di.CanDecodeVideo({ Codec: "h264", Profile: "high", Level: "5.1" }).result)
    return capsQuery(hevc, hevc10, ac3, uhd)
end function

function esc(text as string) as string
    return CreateObject("roUrlTransfer").Escape(text)
end function

' "/art/shows/The Sopranos/folder.jpg?v=12" -> a full address with each part escaped, at `width` pixels.
function artUrl(path as dynamic, width as integer) as string
    if strOf(path) = "" then return ""
    parts = path.Split("?")
    segments = parts[0].Split("/")
    out = []
    for each s in segments
        out.Push(esc(s))
    end for
    url = m.base + out.Join("/")
    if parts.Count() > 1 then url = url + "?" + parts[1] + "&w=" + width.ToStr() else url = url + "?w=" + width.ToStr()
    return url
end function

' ---------------------------------------------------------------- finding Sofa

sub showFind(problem as string)
    showOnly("find")
    busy(false)
    if problem <> "" then m.findHint.text = problem else m.findHint.text = "Looking for Sofa on your home network…"
    m.found = []
    fillServers()
    m.serverList.setFocus(true)
    launched()
    d = CreateObject("roSGNode", "DiscoveryTask")
    d.observeField("servers", "onServers")
    d.control = "run"
    m.discovery = d
end sub

sub onServers(ev as object)
    m.found = ev.getData()
    print "[sofa] found "; m.found.Count(); " Sofa"
    if m.view <> "find" then return
    if m.found.Count() = 0 then
        m.findHint.text = "No Sofa found. Is the Sofa computer on, and on the same network? You can type its address."
    else
        m.findHint.text = "Pick your Sofa."
    end if
    fillServers()
end sub

sub fillServers()
    c = CreateObject("roSGNode", "ContentNode")
    for each s in m.found
        it = c.CreateChild("ContentNode")
        it.title = s.name + "   " + s.url
    end for
    c.CreateChild("ContentNode").title = "Look again"
    c.CreateChild("ContentNode").title = "Type the address…"
    m.serverList.content = c
end sub

sub onServerChosen()
    i = m.serverList.itemSelected
    if i < m.found.Count() then
        useServer(m.found[i].url)
    else if i = m.found.Count() then
        showFind("")
    else
        k = CreateObject("roSGNode", "StandardKeyboardDialog")
        k.title = "The Sofa computer's address"
        k.message = ["Like 192.168.1.20 (Sofa's Server page shows it under Addresses)."]
        k.buttons = ["OK", "Cancel"]
        k.observeField("buttonSelected", "onAddressTyped")
        m.top.dialog = k
    end if
end sub

sub onAddressTyped()
    k = m.top.dialog
    typed = k.text.Trim()
    k.close = true
    m.serverList.setFocus(true)
    if k.buttonSelected <> 0 or typed = "" then return
    if Left(typed, 4) <> "http" then typed = "http://" + typed
    if typed.Right(1) = "/" then typed = typed.Left(typed.Len() - 1)
    m.tries = [typed]
    if CreateObject("roRegex", ":\d+$", "").IsMatch(typed) = false then m.tries = [typed + ":8090", typed]
    say("Looking at " + typed + "…")
    busy(true)
    tryNext()
end sub

sub tryNext()
    if m.tries.Count() = 0 then
        m.findHint.text = "There's no Sofa at that address. Check it on Sofa's Server page (Addresses)."
        busy(false)
        say("")
        return
    end if
    m.base = m.tries.Shift()
    api("GET", "/api/info", invalid, "info")
end sub

sub onInfo(r as object)
    if r.json <> invalid and isTrue(r.json.sofa) then
        useServer(m.base)
    else
        tryNext()
    end if
end sub

' This Sofa from now on. The one it's signed in to already: back in without a new code. Another: a code to approve.
sub useServer(url as string)
    m.base = url
    if url = m.reg.Read("server") and m.token <> "" then
        showOnly("")
        m.top.setFocus(true)
        busy(true)
        say("Connecting to Sofa…")
        api("GET", "/api/session", invalid, "session")
        return
    end if
    m.reg.Write("server", url)
    m.reg.Flush()
    forgetSignIn()                                  ' (a sign-in belongs to the Sofa that gave it)
    showPair()
end sub

' ---------------------------------------------------------------- signing in with a phone

sub showPair()
    showOnly("pair")
    busy(false)
    m.pairCode.text = "……"
    m.pairHint.text = "Getting a code from Sofa…"
    m.pairHint.width = 1500
    m.pairQr.visible = false
    m.pairQr.uri = ""
    m.pairPaused = false
    m.top.setFocus(true)
    model = CreateObject("roDeviceInfo").GetModelDisplayName()
    if Left(model, 4) <> "Roku" then model = "Roku " + model
    api("POST", "/api/pair/start", { name: model }, "pairStart")
end sub

sub onPairStart(r as object)
    launched()
    if r.json = invalid or strOf(r.json.code) = "" then
        if r.code = 0 then
            showFind("Sofa didn't answer at " + m.base + ". Is the Sofa computer on?")
        else if r.json <> invalid and strOf(r.json.error) <> "" then
            m.pairHint.text = r.json.error + " Press * to use a different Sofa."
        else
            m.pairHint.text = "Sofa didn't give a code (" + r.code.ToStr() + "). Press * to use a different Sofa."
        end if
        return
    end if
    code = r.json.code
    m.pairCode.text = code.Left(3) + " " + code.Mid(3)
    print "[sofa] pairing code "; code
    qr = pairQrUrl(m.base, r.json.qr)
    if qr <> "" then
        m.pairQr.uri = qr
        m.pairQr.visible = true
        m.pairHint.width = 1180
        m.pairHint.text = "Point your phone's camera at the square, or open Sofa on your phone, press your picture at the top, then Pair a TV, and type this code. Press * to use a different Sofa."
    else
        m.pairHint.text = "On your phone, open Sofa, press your picture at the top, then Pair a TV, and type this code. Or open " + strOf(r.json.url) + " on your phone. Press * to use a different Sofa."
    end if
    m.poll = r.json.poll
    m.pollTimer.control = "start"
end sub

sub onPollTimer()
    if m.view <> "pair" or m.poll = invalid or m.polling then return   ' (a Sofa that's off: one request waiting, not fifteen)
    m.polling = true
    api("GET", "/api/pair/poll?poll=" + esc(m.poll), invalid, "pairPoll")
end sub

sub onPairPoll(r as object)
    m.polling = false
    if m.view <> "pair" or r.json = invalid then return
    if r.json.state = "approved" then
        m.pollTimer.control = "stop"
        m.codes = 0
        m.token = r.json.token
        m.reg.Write("token", m.token)
        m.reg.Flush()
        loadHome()
    else if r.json.state = "expired" then
        m.pollTimer.control = "stop"
        m.codes = m.codes + 1
        if m.codes < 3 then showPair() else pausePairing()
    end if
end sub

' Half an hour of codes and nobody: a TV left on this screen doesn't ask Sofa every two seconds for weeks.
sub pausePairing()
    print "[sofa] pairing paused"
    m.pairPaused = true
    m.poll = invalid
    m.pairCode.text = ""
    m.pairQr.visible = false
    m.pairQr.uri = ""
    m.pairHint.width = 1500
    m.pairHint.text = "Press OK for a new code. Press * to use a different Sofa."
end sub

sub onSession(r as object)
    if r.json <> invalid and r.json.user <> invalid then
        loadHome()
    else if r.code = 200 or r.code = 401 then       ' Sofa answered, but this TV's sign-in is gone (signed out, or it ran out)
        forgetSignIn()
        showPair()
    else
        failed(r)
    end if
end sub

sub forgetSignIn()
    m.token = ""
    m.reg.Delete("token")
    m.reg.Flush()
end sub

' ---------------------------------------------------------------- Home

sub loadHome()
    busy(true)
    say("Loading your library…")
    api("GET", "/api/library", invalid, "library")
end sub

sub onLibrary(r as object)
    j = r.json
    if j = invalid or j.shows = invalid or j.movies = invalid then
        failed(r)
        return
    end if
    ' Sofa just started and hasn't read its library yet: ask again in a moment, rather than say it's empty.
    if isTrue(j.reading) and j.shows.Count() = 0 and j.movies.Count() = 0 then
        say("Sofa is still reading its library…")
        m.retryTimer.control = "start"
        return
    end if
    m.library = j
    m.byId = indexLibrary(j)
    api("GET", "/api/progress", invalid, "progress")
end sub

' Once a minute on Home: anything new in the library? (A few bytes when nothing is.)
sub onRefresh()
    if m.view <> "home" or m.library = invalid or m.token = "" then return
    since = ""
    if m.library.generated <> invalid then since = m.library.generated.ToStr()
    api("GET", "/api/library?since=" + since, invalid, "libCheck")
end sub

sub onLibCheck(r as object)
    j = r.json
    if j = invalid or isTrue(j.same) or j.shows = invalid or j.movies = invalid then return
    m.library = j
    m.byId = indexLibrary(j)
    api("GET", "/api/progress", invalid, "progressAgain")
end sub

' Live TV's channels for its row. None (a Kids profile, no lists, an older Sofa): no row, and Home is as it was.
sub onLive(r as object)
    chans = []
    if r.code = 200 and r.json <> invalid then chans = liveRowChannels(r.json.channels, 150)
    if chans.Count() = 0 and m.live.Count() = 0 then return
    m.live = chans
    m.liveById = {}
    for each c in chans
        m.liveById[c.id] = c
    end for
    if m.view = "home" then showHome()
    if m.pendingLink <> invalid and m.pendingLink.kind = "live" then followLink()
end sub

' The item that has focus on Home, to come back to it (Back, a new row, a refresh: never back to the top).
sub rememberFocus()
    if m.rows.content = invalid then return
    at = m.rows.rowItemFocused
    if at = invalid or at.Count() < 2 or at[0] < 0 then return
    row = m.rows.content.getChild(at[0])
    if row = invalid then return
    m.homeFocusRow = row.title
    it = row.getChild(at[1])
    if it <> invalid then m.homeFocusId = it.sofaId
end sub

sub showHome()
    if m.library = invalid then
        loadHome()
        return
    end if
    if m.view = "home" then rememberFocus()
    showOnly("home")
    busy(false)
    root = CreateObject("roSGNode", "ContentNode")
    sizes = []
    heights = []
    going = continueIds(m.byId, m.progress, 20)
    if going.Count() > 0 then
        row = root.CreateChild("ContentNode")
        row.title = "Continue watching"
        for each id in going
            addPoster(row, m.byId[id])
        end for
        sizes.Push([240, 442])
        heights.Push(500)
    end if
    shows = m.library.shows
    shows.SortBy("name", "i")
    if shows.Count() > 0 then
        row = root.CreateChild("ContentNode")
        row.title = "Shows"
        for each s in shows
            addPoster(row, s)
        end for
        sizes.Push([240, 442])
        heights.Push(500)
    end if
    movies = m.library.movies
    movies.SortBy("title", "i")
    if movies.Count() > 0 then
        row = root.CreateChild("ContentNode")
        row.title = "Movies"
        for each mv in movies
            addPoster(row, mv)
        end for
        sizes.Push([240, 442])
        heights.Push(500)
    end if
    if m.live.Count() > 0 then
        row = root.CreateChild("ContentNode")
        row.title = "Live TV"
        for each c in m.live
            addChannel(row, c)
        end for
        sizes.Push([320, 232])
        heights.Push(290)
    end if
    if sizes.Count() > 0 then
        m.rows.rowItemSize = sizes
        m.rows.rowHeights = heights
    end if
    m.rows.content = root
    jump = focusAt(root)
    if jump <> invalid then m.rows.jumpToRowItem = jump
    if root.getChildCount() = 0 then say("Nothing in the library yet. Add videos on the Sofa computer.") else say("Press * to change the Sofa computer or sign out.")
    m.rows.setFocus(true)
    launched()
    if m.pendingLink <> invalid then followLink()
end sub

' Where Home's focus goes back to: the same title, else the same row, else nowhere in particular (invalid).
function focusAt(root as object) as dynamic
    if m.homeFocusId = "" and m.homeFocusRow = "" then return invalid
    sameRow = invalid
    for r = 0 to root.getChildCount() - 1
        row = root.getChild(r)
        for i = 0 to row.getChildCount() - 1
            if row.getChild(i).sofaId = m.homeFocusId then return [r, i]
        end for
        if row.title = m.homeFocusRow then sameRow = [r, 0]
    end for
    return sameRow
end function

sub addPoster(row as object, x as object)
    it = row.CreateChild("ContentNode")
    it.addFields({ sofaId: x.id })
    if x.kind = "episode" then
        s = m.byId[x.showId]
        it.title = s.name
        it.ShortDescriptionLine1 = "S" + x.s.ToStr() + " E" + x.e.ToStr()   ' (a line of its own: a long name would push it off)
        it.HDPosterUrl = artUrl(s.poster, 360)
    else if x.seasons <> invalid then
        it.title = x.name
        it.HDPosterUrl = artUrl(x.poster, 360)
    else
        it.title = x.title
        it.HDPosterUrl = artUrl(x.poster, 360)
    end if
    it.ShortDescriptionLine2 = partOf(m.progress, x.id)
end sub

' A Live TV channel's tile (PosterItem draws `wide` ones 16:9): its logo, or its name on its colour.
sub addChannel(row as object, c as object)
    it = row.CreateChild("ContentNode")
    it.addFields({ sofaId: "live:" + c.id, wide: true })
    it.title = strOf(c.name)
    it.HDPosterUrl = logoUrl(m.base, c.logo)
    it.ShortDescriptionLine1 = colorOf(c.color, "0x1B2030FF")
    under = strOf(c.name)
    if it.HDPosterUrl = "" then                      ' (the name is on the tile already: what's on, or its group, under it)
        under = strOf(c.now)
        if under = "" then under = strOf(c.group)
    end if
    it.ShortDescriptionLine2 = under
end sub

sub onHomeChosen()
    pick = m.rows.rowItemSelected
    it = m.rows.content.getChild(pick[0]).getChild(pick[1])
    rememberFocus()
    id = it.sofaId
    if Left(id, 5) = "live:" then
        c = m.liveById[Mid(id, 6)]
        if c <> invalid then playLive(c)
        return
    end if
    x = m.byId[id]
    if x = invalid then return
    if x.seasons <> invalid then
        showShow(x)
    else
        m.back = "home"
        play(x)
    end if
end sub

' ---------------------------------------------------------------- a show

sub showShow(s as object)
    showOnly("show")
    busy(false)
    m.show = s
    m.showTitle.text = s.name
    root = CreateObject("roSGNode", "ContentNode")
    for each season in s.seasons
        row = root.CreateChild("ContentNode")
        if season.n = 0 then row.title = "Specials" else row.title = "Season " + season.n.ToStr()
        for each e in season.episodes
            it = row.CreateChild("ContentNode")
            it.addFields({ sofaId: e.id })
            name = "Episode " + e.e.ToStr()
            if strOf(e.title) <> "" then name = e.title
            it.title = "E" + e.e.ToStr() + " · " + name
            if strOf(e.thumb) <> "" then it.HDPosterUrl = artUrl(e.thumb, 400) else it.HDPosterUrl = artUrl(s.poster, 400)
            it.ShortDescriptionLine2 = partOf(m.progress, e.id)
        end for
    end for
    m.episodes.content = root
    m.episodes.jumpToRowItem = showFocus(s.seasons, m.progress)
    m.episodes.setFocus(true)
end sub

sub onEpisodeChosen()
    pick = m.episodes.rowItemSelected
    it = m.episodes.content.getChild(pick[0]).getChild(pick[1])
    m.back = "show"
    play(m.byId[it.sofaId])
end sub

' ---------------------------------------------------------------- deep links (Roku's search, or ECP)

sub onDeepLink()
    m.pendingLink = m.top.deepLink
    print "[sofa] deep link "; m.pendingLink.id; " ("; m.pendingLink.kind; ")"
    if m.library <> invalid and (m.view = "home" or m.view = "show" or m.view = "video") then followLink()
end sub

sub followLink()
    link = m.pendingLink
    if link = invalid then return
    if link.kind = "live" then
        c = m.liveById[link.id]
        if c = invalid then return                  ' (Live TV's list isn't here yet: onLive comes back to it)
        m.pendingLink = invalid
        if m.view = "video" then stopPlaying()
        playLive(c)
        return
    end if
    m.pendingLink = invalid
    x = m.byId[link.id]
    if x = invalid then
        say("That isn't in this Sofa's library.", true)
        return
    end if
    if m.view = "video" then stopPlaying()
    if x.seasons <> invalid then
        showShow(x)
    else
        m.back = "home"
        play(x)
    end if
end sub

' ---------------------------------------------------------------- playing

sub play(x as object)
    if x = invalid then return
    m.item = x
    m.channel = invalid
    m.converting = false
    m.seq = m.seq + 1
    m.waiting = true
    busy(true)
    say("Getting it ready…")
    api("GET", "/api/play/" + esc(x.id) + "?keys=1&" + m.caps, invalid, "play")
end sub

sub onPlan(r as object)
    p = r.json
    if p = invalid or strOf(p.mode) = "" then
        failed(r)
        return
    end if
    if p.mode = "unsupported" then
        busy(false)
        m.waiting = false
        say(strOf(p.message), true)
        return
    end if
    m.plan = p
    if m.plan.subtitles = invalid then m.plan.subtitles = []
    m.resume = resumeAt(m.progress[m.item.id], p.duration)
    if p.mode = "direct" then
        stopHls()                                   ' (the episode before was converted: that's done with)
        if isTrue(p.ahead) then                     ' a copy Sofa made ahead for TVs like this one: always MP4
            startVideo(m.base + p.url, "mp4", m.resume, 0)
            return
        end if
        ext = extOf(m.item)
        if ext = "" and m.extOf.DoesExist(m.item.id) then ext = m.extOf[m.item.id]
        if ext = "" then                            ' (the library doesn't say the file's kind any more: Sofa's details do)
            api("GET", "/api/details/" + esc(m.item.id) + "?" + m.caps, invalid, "fmt")
            return
        end if
        startVideo(m.base + p.url, formatFor(ext), m.resume, 0)
    else
        say("Converting it for this Roku…")
        askHls(p.mode, m.resume)
    end if
end sub

' The file's kind, from /api/details (an older Sofa has none: MP4, and if that's wrong Sofa converts it after all).
sub onFormat(r as object)
    ext = ""
    if r.json <> invalid and r.json.file <> invalid then ext = LCase(strOf(r.json.file.ext))
    if ext <> "" then m.extOf[m.item.id] = ext
    startVideo(m.base + m.plan.url, formatFor(ext), m.resume, 0)
end sub

' A converted stream from `at` seconds. One this Roku had going is replaced, not left running beside it.
sub askHls(mode as string, at as float)
    q = "?mode=" + mode + "&t=" + Str(at).Trim() + "&" + m.caps
    h = num(m.plan.max_height, 0)
    if h > 0 then q = q + "&h=" + Str(h).Trim()
    if m.hlsSession <> "" then q = q + "&replace=" + esc(m.hlsSession)
    api("GET", "/api/hls/" + esc(m.item.id) + q, invalid, "hls")
end sub

' Sofa thought this Roku plays the file as it is, and it doesn't (a sound or picture format it can't do after all):
' Sofa converts it, from where it was.
sub convertInstead()
    m.converting = true
    at = m.resume
    if m.started then at = m.offset + m.video.position
    m.resume = at
    m.plan.mode = "transcode"
    m.video.control = "stop"
    m.seq = m.seq + 1
    m.waiting = true
    busy(true)
    say("This Roku can't play this file as it is. Converting it…")
    askHls("transcode", at)
end sub

sub onHls(r as object)
    if r.json = invalid or strOf(r.json.url) = "" then
        if m.view = "video" then leaveVideo()       ' (converting instead didn't start: back, and say why)
        failed(r)
        return
    end if
    m.hlsSession = strOf(r.json.session)
    startVideo(m.base + r.json.url, "hls", 0, streamStart(r.json, m.resume))
end sub

' Converted video starts where they left off: 0 in the stream is `offset` seconds into the video.
sub startVideo(url as string, fmt as string, start as float, offset as float)
    c = CreateObject("roSGNode", "ContentNode")
    c.url = url
    c.streamFormat = fmt
    name = "Sofa"
    if m.item.kind = "episode" then
        name = m.byId[m.item.showId].name + "  S" + m.item.s.ToStr() + " E" + m.item.e.ToStr()
    else if m.item.title <> invalid then
        name = m.item.title
    end if
    c.title = name
    c.HttpHeaders = ["Authorization: Bearer " + m.token, "X-Sofa: 1"]
    if start > 0 then c.PlayStart = start
    subs = []
    for each s in m.plan.subtitles
        u = sideUrl(m.base, s.url, offset, m.plan.key)
        subs.Push({ Language: strOf(s.lang), TrackName: u, Description: strOf(s.label) })
    end for
    c.SubtitleTracks = subs
    bif = bifUrl(m.base, esc(m.item.id), m.plan, offset)
    if bif <> "" then                               ' (320 pixels wide: the same file for every kind of screen)
        c.SDBifUrl = bif
        c.HDBifUrl = bif
        c.FHDBifUrl = bif
    end if
    m.offset = offset
    m.duration = num(m.plan.duration, 0)
    begin(c)
end sub

sub begin(c as object)
    m.lastSave = 0
    m.started = false
    m.waiting = false
    busy(false)                                     ' (the player shows its own while it loads)
    showOnly("video")
    m.video.content = c
    m.video.setFocus(true)
    m.video.control = "play"
end sub

' ---------------------------------------------------------------- Live TV

' A channel: through this Sofa at home (/live/<id>/index.m3u8, signed in), straight from where it's streamed away
' (`src`, never with Sofa's sign-in), or one of Sofa's own channels of old films (what's on now, from archive.org).
sub playLive(c as object)
    m.item = invalid
    m.channel = c
    m.seq = m.seq + 1
    m.waiting = true
    src = liveSource(m.base, c)
    if src.kind = "archive" then
        busy(true)
        say("Tuning in to " + strOf(c.name) + "…")
        api("GET", "/api/live/archive/" + esc(c.id) + "/now", invalid, "now")
        return
    end if
    startLive(src.url, src.sofa, strOf(c.name), 0, "hls", true)
end sub

' What's on one of Sofa's own channels: the film and where in it the channel's clock is. When it ends, the next.
sub onNow(r as object)
    j = r.json
    if j = invalid or j.film = invalid or strOf(j.film.url) = "" then
        if m.view = "video" then leaveVideo()
        if r.code = 0 or r.code = 401 then
            failed(r)
        else
            busy(false)
            m.waiting = false
            say(strOf(m.channel.name) + " isn't on just now.", true)
        end if
        return
    end if
    name = strOf(m.channel.name)
    if strOf(j.film.title) <> "" then name = name + "  ·  " + j.film.title
    startLive(j.film.url, false, name, num(j.offset, 0), "mp4", false)
end sub

sub startLive(url as string, sofa as boolean, title as string, start as float, fmt as string, isLive as boolean)
    c = CreateObject("roSGNode", "ContentNode")
    c.url = url
    c.streamFormat = fmt
    c.title = title
    c.live = isLive
    if sofa then c.HttpHeaders = ["Authorization: Bearer " + m.token, "X-Sofa: 1"]
    if start > 0 then c.PlayStart = start
    m.plan = { mode: "live", subtitles: [] }
    m.offset = 0
    m.duration = 0
    begin(c)
end sub

' Up and down in the player: the next channel in the row.
sub changeChannel(by as integer)
    n = m.live.Count()
    if n < 2 or m.channel = invalid then return
    at = 0
    for i = 0 to n - 1
        if m.live[i].id = m.channel.id then at = i
    end for
    m.video.control = "stop"
    playLive(m.live[(at + by + n) mod n])
end sub

' ---------------------------------------------------------------- the player

sub onVideoState()
    state = m.video.state
    if state = "playing" and not m.started then
        m.started = true
        launched()
        ' A converted video's playlist grows as Sofa converts; Roku may start at its end. Start at the start.
        if m.item <> invalid and (m.offset > 0 or m.plan.mode <> "direct") then
            if m.video.position > 15 then m.video.seek = 0
        end if
    else if state = "finished" then
        if m.channel <> invalid then
            if isTrue(m.channel.archive) then playLive(m.channel) else leaveVideo()   ' (the next film on the channel's clock)
            return
        end if
        save(true)
        nxt = nextEpisodeIn(m.byId, m.item)
        if nxt <> invalid then
            play(nxt)
        else
            leaveVideo()
        end if
    else if state = "error" then
        if m.channel <> invalid then
            leaveVideo(strOf(m.channel.name) + " stopped: " + m.video.errorMsg)
        else if m.plan.mode = "direct" and not m.converting then
            convertInstead()
        else
            leaveVideo("This video stopped: " + m.video.errorMsg)
        end if
    end if
end sub

sub onVideoPosition()
    if m.item = invalid then return
    if m.video.position - m.lastSave >= 10 or m.lastSave - m.video.position > 10 then
        m.lastSave = m.video.position
        save(false)
    end if
end sub

sub save(done as boolean)
    if m.item = invalid then return
    if not m.started and not done then return        ' Back before it began: keep where they were
    t = m.offset + m.video.position
    d = m.duration
    if d <= 0 then d = m.offset + m.video.duration
    if d <= 0 then return
    if done or t > d * 0.95 then
        done = true
        t = d
    end if
    m.progress[m.item.id] = { t: t, d: d, done: done, at: CreateObject("roDateTime").AsSeconds() * 1000& }
    api("POST", "/api/progress/" + esc(m.item.id), { t: t, d: d, done: done }, "saved")
end sub

' Sofa stops converting for this Roku (it would go on for a minute and a half, and hold a place someone else could use).
sub stopHls()
    if m.hlsSession = "" then return
    api("POST", "/api/hls/stop", {}, "stopped")
    m.hlsSession = ""
end sub

' The player stops, keeping their place; nothing it asked for is waited on any more.
sub stopPlaying()
    save(false)
    m.seq = m.seq + 1
    m.waiting = false
    m.video.control = "stop"
    m.video.content = invalid
    stopHls()
end sub

sub leaveVideo(message = "" as string)
    m.seq = m.seq + 1
    m.waiting = false
    m.video.control = "stop"
    m.video.content = invalid
    stopHls()
    m.item = invalid
    m.channel = invalid
    if m.back = "show" then showShow(m.show) else showHome()
    if message <> "" then say(message, true)         ' (after: going back clears the line)
end sub

' ---------------------------------------------------------------- the remote

function onKeyEvent(key as string, press as boolean) as boolean
    if not press then return false
    if key = "back" then
        if m.waiting then                           ' Back while Sofa gets something ready: not that, then
            m.seq = m.seq + 1
            m.waiting = false
            busy(false)
            if m.view = "video" then
                leaveVideo()
            else
                say("")
            end if
            return true
        else if m.view = "video" then
            save(false)
            m.back = backTo()
            leaveVideo()
            return true
        else if m.view = "show" then
            showHome()
            return true
        else if m.view = "pair" then
            showFind("")
            return true
        end if
    else if (key = "up" or key = "down") and m.view = "video" and m.channel <> invalid then
        if key = "up" then changeChannel(1) else changeChannel(-1)
        return true
    else if key = "OK" and m.view = "pair" and m.pairPaused then
        m.codes = 0
        showPair()
        return true
    else if key = "options" then
        if m.view = "home" or m.view = "pair" then
            d = CreateObject("roSGNode", "StandardMessageDialog")
            d.title = "Sofa"
            d.message = ["Connected to " + m.base]
            d.buttons = ["Use a different Sofa", "Sign out", "Cancel"]
            d.observeField("buttonSelected", "onMenu")
            m.top.dialog = d
            return true
        end if
    end if
    return false
end function

' Where Back from the player goes: the show it came from, or Home (a channel, a movie, a deep link).
function backTo() as string
    if m.back = "show" and m.show <> invalid and m.item <> invalid and m.item.kind = "episode" then return "show"
    return "home"
end function

sub onMenu()
    d = m.top.dialog
    choice = d.buttonSelected
    d.close = true
    if m.view = "home" then m.rows.setFocus(true) else m.top.setFocus(true)
    if choice = 0 then
        m.token = ""
        m.reg.Delete("token")
        m.reg.Delete("server")
        m.reg.Flush()
        forgetLibrary()
        showFind("")
    else if choice = 1 then
        m.token = ""
        m.reg.Delete("token")
        m.reg.Flush()
        forgetLibrary()
        showPair()
    end if
end sub

' Signed out, or another Sofa: nothing of the last one's library stays.
sub forgetLibrary()
    m.library = invalid
    m.byId = {}
    m.progress = {}
    m.live = []
    m.liveById = {}
    m.extOf = {}
    m.homeFocusId = ""
    m.homeFocusRow = ""
end sub
