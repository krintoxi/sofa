sub init()
    m.top.functionName = "go"
end sub

sub go()
    req = m.top.request
    t = CreateObject("roUrlTransfer")
    t.SetUrl(req.url)
    t.EnableEncodings(true)
    t.RetainBodyOnError(true)                       ' (Sofa says why in the body of a 403 or 503: "busy converting…")
    if LCase(Left(req.url, 6)) = "https:" then      ' a Sofa reached over HTTPS: Roku's own list of certificate authorities
        t.SetCertificatesFile("common:/certs/ca-bundle.crt")
        t.InitClientCertificates()
    end if
    t.AddHeader("X-Sofa", "1")
    if req.token <> invalid and req.token <> "" then t.AddHeader("Authorization", "Bearer " + req.token)
    port = CreateObject("roMessagePort")
    t.SetMessagePort(port)
    if req.method = "POST" then
        t.AddHeader("Content-Type", "application/json")
        body = "{}"
        if req.body <> invalid then body = FormatJson(req.body)
        t.AsyncPostFromString(body)
    else
        t.AsyncGetToString()
    end if
    msg = wait(30000, port)
    result = { code: 0, json: invalid, tag: req.tag, seq: req.seq }   ' (seq: which request, so a late answer can be told apart)
    if type(msg) = "roUrlEvent" then
        result.code = msg.GetResponseCode()
        text = msg.GetString()
        if text <> invalid and text <> "" then result.json = ParseJson(text)
    else
        t.AsyncCancel()
    end if
    m.top.response = result
end sub
