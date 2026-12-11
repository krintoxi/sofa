sub init()
    m.tile = m.top.findNode("tile")
    m.mark = m.top.findNode("mark")
    m.poster = m.top.findNode("poster")
    m.label = m.top.findNode("label")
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
    m.label.translation = [0, 370]
    m.label.width = 240
    m.label.text = c.title
    if c.ShortDescriptionLine2 <> invalid and c.ShortDescriptionLine2 <> "" then
        m.bar.width = 240 * Val(c.ShortDescriptionLine2)
        m.bar.visible = true
    else
        m.bar.visible = false
    end if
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
    m.mark.visible = c.HDPosterUrl = ""
    m.bar.visible = false
    m.label.translation = [0, 190]
    m.label.width = 320
    m.label.text = c.ShortDescriptionLine2
end sub
