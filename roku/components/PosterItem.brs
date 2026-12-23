sub init()
    m.tile = m.top.findNode("tile")
    m.mark = m.top.findNode("mark")
    m.poster = m.top.findNode("poster")
    m.label = m.top.findNode("label")
    m.part = m.top.findNode("part")
    m.track = m.top.findNode("track")
    m.bar = m.top.findNode("bar")
end sub

sub onContent()
    c = m.top.itemContent
    if c = invalid then return
    if c.hasField("wide") then
        channel(c)
        return
    end if
    m.tile.width = 240
    m.tile.height = 360
    m.tile.color = "0x1B2030FF"
    m.mark.visible = false
    m.poster.width = 240
    m.poster.height = 360
    m.poster.loadDisplayMode = "scaleToZoom"
    m.poster.uri = c.HDPosterUrl
    ' An episode: its show on one line, "S1 E2" on the next. Anything else: its title, on two lines when it's long.
    m.part.text = c.ShortDescriptionLine1
    m.label.translation = [0, 368]
    m.label.width = 240
    if m.part.text = "" then m.label.maxLines = 2 else m.label.maxLines = 1
    m.label.text = c.title
    if c.ShortDescriptionLine2 <> invalid and c.ShortDescriptionLine2 <> "" then
        m.bar.width = 240 * Val(c.ShortDescriptionLine2)
        m.bar.visible = true
    else
        m.bar.visible = false
    end if
    m.track.visible = m.bar.visible
end sub

' A Live TV channel: 320 by 180, its logo fitted in, or its name on its colour.
sub channel(c as object)
    m.tile.width = 320
    m.tile.height = 180
    m.tile.color = c.ShortDescriptionLine1
    m.poster.width = 320
    m.poster.height = 180
    m.poster.loadDisplayMode = "scaleToFit"
    m.poster.uri = c.HDPosterUrl
    m.mark.text = c.title
    m.mark.color = inkOn(c.ShortDescriptionLine1)
    m.mark.visible = c.HDPosterUrl = ""
    m.bar.visible = false
    m.track.visible = false
    m.part.text = ""
    m.label.translation = [0, 188]
    m.label.width = 320
    m.label.maxLines = 1
    m.label.text = c.ShortDescriptionLine2
end sub
