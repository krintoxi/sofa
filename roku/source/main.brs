' Sofa for Roku: the channel's start. Everything happens in components/MainScene.
' A deep link (Roku's search, or ECP: /launch/dev?contentId=<Sofa id>&mediaType=movie) goes to the scene, at launch
' or while it runs (roInput).
sub Main(args as dynamic)
    screen = CreateObject("roSGScreen")
    port = CreateObject("roMessagePort")
    screen.setMessagePort(port)
    scene = screen.CreateScene("MainScene")
    screen.show()
    link = deepLinkOf(args)
    if link <> invalid then scene.deepLink = link
    input = CreateObject("roInput")
    input.setMessagePort(port)
    while true
        msg = wait(0, port)
        kind = type(msg)
        if kind = "roSGScreenEvent" and msg.isScreenClosed() then return
        if kind = "roInputEvent" and msg.isInput() then
            link = deepLinkOf(msg.getInfo())
            if link <> invalid then scene.deepLink = link
        end if
    end while
end sub

' Roku's {contentId, mediaType} as Sofa's {id, kind}, or invalid. (The same as components/Logic.brs: a channel's
' source/ and its components don't share functions.)
function deepLinkOf(args as dynamic) as dynamic
    if type(args) <> "roAssociativeArray" then return invalid
    id = args.contentId
    if id = invalid or GetInterface(id, "ifString") = invalid or id = "" then return invalid
    kind = args.mediaType
    if kind = invalid or GetInterface(kind, "ifString") = invalid then kind = ""
    return { id: id, kind: LCase(kind) }
end function
