-- =============================================================================
-- NowPlaying :: ListenBrainz Source (free & open — MetaBrainz)
-- Author: iLPdev (Stack) | https://github.com/iLPdev/nowplaying
-- =============================================================================
-- Reads the configured user's public listening activity:
--   GET /1/user/<name>/playing-now     -> the track playing right now
--   GET /1/user/<name>/listens?count=1 -> most recent listen (fallback)
-- Public reads need NO API key or token. MetaBrainz REQUIRES a valid
-- User-Agent header and rate-limits anonymous clients to ~1 req/s — the
-- alias-triggered, cached design stays far under that.
--
-- Same HTTP contract as NP.lastfm (see 01_lastfm.lua), including defensive
-- event-arg parsing. Requests are routed by NP.http.owner so the source
-- modules never cross-talk on shared sysGetHttp* events.
-- Note: the downloadFile fallback cannot set custom headers; it only
-- matters on Mudlet builds without getHTTP (pre-4.x) and may be rejected
-- by MetaBrainz's UA policy.

NP = NP or {}
NP.listenbrainz = NP.listenbrainz or {}
NP.listenbrainz.base = "https://api.listenbrainz.org/1/user/"
NP.listenbrainz.timeout = 15        -- seconds before a request is abandoned
NP.listenbrainz.freshSeconds = 120  -- how long a cached result stays "fresh"
NP.listenbrainz.label = "ListenBrainz"

function NP.listenbrainz.userAgent()
    return "NowPlaying/" .. tostring(NP.version or "0")
        .. " (https://github.com/iLPdev/nowplaying)"
end

--- Build a source URL.
-- @param what "playing-now" or "listens"
function NP.listenbrainz.url(what)
    local u = NP.listenbrainz.base .. NP.urlEncode(NP.settings.user) .. "/" .. what
    if what == "listens" then
        u = u .. "?count=1"
    end
    return u
end

--- Dispatch one GET (shared by the playing-now and fallback legs).
function NP.listenbrainz.dispatch(url)
    NP.http.inflight = true
    NP.http.startedAt = os.time()
    NP.http.owner = "listenbrainz"
    NP.http.url = url
    NP.http.label = NP.listenbrainz.label

    local headers = { ["User-Agent"] = NP.listenbrainz.userAgent() }

    if type(getHTTP) == "function" then
        NP.http.mode = "getHTTP"
        NP.listenbrainz.armWatchdog()
        local ok, err = pcall(getHTTP, url, headers)
        if not ok then
            NP.http.inflight = false
            NP.err("getHTTP failed: " .. tostring(err))
            NP.listenbrainz.resolveFailure("dispatch error")
            return false
        end
    else
        -- Fallback: download the JSON to a temp file and read it back.
        NP.http.mode = "downloadFile"
        NP.http.dest = getMudletHomeDir() .. "/nowplaying_listenbrainz.json"
        NP.listenbrainz.armWatchdog()
        local ok, err = pcall(downloadFile, NP.http.dest, url)
        if not ok then
            NP.http.inflight = false
            NP.err("downloadFile failed: " .. tostring(err))
            NP.listenbrainz.resolveFailure("dispatch error")
            return false
        end
    end
    return true
end

--- Leg 1: ask what is playing right now.
function NP.listenbrainz.fetch()
    if NP.http.inflight then
        NP.echo("Already waiting on a ListenBrainz response...")
        return false
    end
    NP.listenbrainz.phase = "playing-now"
    return NP.listenbrainz.dispatch(NP.listenbrainz.url("playing-now"))
end

--- Leg 2 (fallback): nothing playing — use the most recent listen.
function NP.listenbrainz.fetchFallback()
    if NP.http.inflight then
        return false
    end
    NP.listenbrainz.phase = "fallback"
    return NP.listenbrainz.dispatch(NP.listenbrainz.url("listens"))
end

function NP.listenbrainz.armWatchdog()
    NP.listenbrainz.disarmWatchdog()
    NP.http.timerId = tempTimer(NP.listenbrainz.timeout, function()
        if not NP.http.inflight or NP.http.owner ~= "listenbrainz" then
            return
        end
        NP.http.inflight = false
        NP.err("ListenBrainz request timed out after "
            .. NP.listenbrainz.timeout .. "s.")
        NP.listenbrainz.resolveFailure("timeout")
    end)
end

function NP.listenbrainz.disarmWatchdog()
    if NP.http.timerId then
        killTimer(NP.http.timerId)
        NP.http.timerId = nil
    end
end

--- Finalize a fetch attempt.
-- @param body raw JSON response text, or nil on failure
function NP.listenbrainz.resolve(body)
    NP.listenbrainz.disarmWatchdog()
    NP.http.inflight = false

    if NP.http.mode == "downloadFile" and NP.http.dest then
        pcall(os.remove, NP.http.dest)
        NP.http.dest = nil
    end

    if not body then
        NP.listenbrainz.resolveFailure("no response body")
        return
    end

    local ok, data = pcall(yajl.to_value, body)
    if not ok or type(data) ~= "table" then
        NP.err("Could not parse the ListenBrainz response.")
        NP.listenbrainz.resolveFailure("parse error")
        return
    end

    -- Errors arrive as {"code": n, "error": "message"} (e.g. a 404 for an
    -- unknown user); surface the message, never a raw stack.
    if data.code or data.error then
        NP.err("ListenBrainz error: "
            .. tostring(data.message or data.error or data.code or "unknown"))
        if tostring(data.code) == "404" then
            NP.echo("No ListenBrainz user '" .. tostring(NP.settings.user)
                .. "' — check '!npconfig set user <name>'.")
        end
        NP.listenbrainz.resolveFailure("api error")
        return
    end

    local payload = data.payload
    local listens = type(payload) == "table" and payload.listens or nil
    local listen = type(listens) == "table" and listens[1] or nil

    if listen and type(listen) == "table" then
        local track = NP.listenbrainz.parse(listen)
        if track then
            track.fetchedAt = os.time()
            NP.current = track
            if NP.pendingAnnounce then
                NP.pendingAnnounce = false
                NP.announceCurrent()
            end
            return
        end
    end

    -- Empty playing-now list: fall back to the most recent listen once.
    if NP.listenbrainz.phase == "playing-now" then
        NP.listenbrainz.fetchFallback()
        return
    end

    NP.current = nil
    if NP.pendingAnnounce then
        NP.pendingAnnounce = false
        NP.echo("No recent listens found for '" .. NP.settings.user
            .. "' on ListenBrainz — is your scrobbler pointing at it?")
    end
end

function NP.listenbrainz.resolveFailure(_reason)
    if NP.pendingAnnounce then
        NP.pendingAnnounce = false
        NP.echo("Announcement cancelled (fetch failed).")
    end
end

--- Normalize one ListenBrainz listen into a track record, or nil.
-- playing-now entries have no "listened_at" key; that absence marks
-- them as currently playing (same semantics as Last.fm's @attr).
function NP.listenbrainz.parse(listen)
    local tm = listen.track_metadata
    if type(tm) ~= "table" then
        return nil
    end
    local artist = tostring(tm.artist_name or "")
    local title = tostring(tm.track_name or "")
    if artist == "" and title == "" then
        return nil
    end
    return {
        artist = (artist ~= "") and artist or "?",
        title = (title ~= "") and title or "?",
        album = tostring(tm.release_name or ""),
        nowplaying = listen.listened_at == nil,
    }
end

-- =============================================================================
-- Event handlers (defensive: exact arg positions vary across Mudlet versions;
-- the owner gate ensures only the module that dispatched a request acts)
-- =============================================================================

local function stringsOnly(...)
    local out = {}
    for i = 1, select("#", ...) do
        local v = select(i, ...)
        if type(v) == "string" then
            out[#out + 1] = v
        end
    end
    return out
end

local function pickBody(args)
    -- LB bodies are JSON objects; prefer strings starting with '{',
    -- else the longest string arg (mirrors the Last.fm module).
    local best
    for _, s in ipairs(args) do
        if s:match("^%s*{") then
            if not best or #s > #best then
                best = s
            end
        end
    end
    return best or args[#args]
end

--- Match an event against THIS module's recorded request URL. Mudlet's
--- sysGetHttpDone/sysGetHttpError argument positions vary by version, so
--- scan the string args: an arg equal to (or containing) the recorded URL
--- proves the event belongs to this request. Events carrying no URL-like
--- arg at all are accepted -- some builds raise the body without it, and
--- the owner gate already filters cross-source traffic. A URL-bearing
--- event that is not ours (another package's response landing mid-flight)
--- is rejected so it can neither consume nor cancel this fetch.
local function matchesRequestUrl(args)
    local url = NP.http.url
    if not url or url == "" then
        return true
    end
    local sawUrl = false
    for _, s in ipairs(args) do
        if s:find("https://", 1, true) or s:find("http://", 1, true) then
            sawUrl = true
            if s == url or s:find(url, 1, true) then
                return true
            end
        end
    end
    if not sawUrl then
        return true
    end
    return false
end

function NP.listenbrainz.onHttpDone(...)
    if not NP.http.inflight or NP.http.owner ~= "listenbrainz" then
        return
    end
    local args = stringsOnly(...)
    if not matchesRequestUrl(args) then
        return
    end
    NP.listenbrainz.resolve(pickBody(args))
end

function NP.listenbrainz.onHttpError(...)
    if not NP.http.inflight or NP.http.owner ~= "listenbrainz" then
        return
    end
    local args = stringsOnly(...)
    if not matchesRequestUrl(args) then
        return
    end
    -- Live-verified on Mudlet 5.1.2 (same contract as 01_lastfm.lua): the
    -- event name arrives as a handler argument and the transfer-error string
    -- embeds the request URL. 4xx bodies are NOT delivered on 5.x, so the
    -- status code is the only signal — surface it, never the event name
    -- (it did, live: "ListenBrainz request failed: sysGetHttpError").
    local msg, status
    for _, s in ipairs(args) do
        if s ~= "sysGetHttpError" and s ~= "sysDownloadError"
            and not s:match("^https?://") then
            status = tonumber(s:match("status code (%d+)"))
            msg = s:gsub("https?://[^%s]+", "<url>")
            break
        end
    end
    if status == 404 then
        -- Unknown user: the bodyless 404 is the walk's actionable case.
        NP.err("No ListenBrainz user '" .. tostring(NP.settings.user)
            .. "' found.")
        NP.echo("Check the username: !npconfig set user <name>")
    elseif msg then
        NP.err("ListenBrainz request failed: " .. msg)
    else
        NP.err("ListenBrainz request failed.")
    end
    NP.listenbrainz.resolve(nil)
end

function NP.listenbrainz.onDownloadDone(...)
    if not NP.http.inflight or NP.http.owner ~= "listenbrainz"
        or NP.http.mode ~= "downloadFile" then
        return
    end
    local matched = false
    for _, s in ipairs(stringsOnly(...)) do
        if s == NP.http.dest then
            matched = true
            break
        end
    end
    if not matched then
        return
    end
    local f = io.open(NP.http.dest, "r")
    if not f then
        NP.err("Could not read the downloaded ListenBrainz response.")
        NP.listenbrainz.resolve(nil)
        return
    end
    local body = f:read("*a")
    f:close()
    NP.listenbrainz.resolve(body)
end

--- Destination-gated (Greptile F1, PR #1026): sysDownloadError is a shared
--- event — on builds using downloadFile, ANOTHER package's failed download
--- can land mid-flight. Scan the event's string args for our recorded
--- destination before resolving; a foreign failure must not cancel the
--- pending announcement. Builds that raise the event without a destination
--- arg are left to the watchdog (same exposure as onDownloadDone).
function NP.listenbrainz.onDownloadError(...)
    if not NP.http.inflight or NP.http.owner ~= "listenbrainz"
        or NP.http.mode ~= "downloadFile" then
        return
    end
    local matched = false
    for _, s in ipairs(stringsOnly(...)) do
        if s == NP.http.dest then
            matched = true
            break
        end
    end
    if not matched then
        return
    end
    NP.err("ListenBrainz download failed.")
    NP.listenbrainz.resolve(nil)
end

-- Register (delete-first so hot-reloads never stack duplicate handlers;
-- names are per-module so both sources coexist without clobbering)
do
    local handlers = {
        { "NP.lb.httpDone", "sysGetHttpDone", NP.listenbrainz.onHttpDone },
        { "NP.lb.httpError", "sysGetHttpError", NP.listenbrainz.onHttpError },
        { "NP.lb.dlDone", "sysDownloadDone", NP.listenbrainz.onDownloadDone },
        { "NP.lb.dlError", "sysDownloadError", NP.listenbrainz.onDownloadError },
    }
    for _, h in ipairs(handlers) do
        pcall(deleteNamedEventHandler, "nowplaying", h[1])
        registerNamedEventHandler("nowplaying", h[1], h[2], h[3])
    end
end