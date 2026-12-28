-- =============================================================================
-- NowPlaying :: Last.fm Source (user.getRecentTracks)
-- Author: iLPdev (Stack) | https://github.com/iLPdev/nowplaying
-- =============================================================================
-- Fetches the configured user's most recent scrobble and detects the
-- currently-playing track via the "@attr"/nowplaying flag. On-demand only:
-- this module never sends anything to the MUD and never polls on a timer.
--
-- HTTP contract (live-verified on Mudlet 5.1.2):
--   getHTTP(url, headers)  -> raises sysGetHttpDone / sysGetHttpError
--                             (no callback form exists on 5.x)
--   downloadFile(dest, url) -> raises sysDownloadDone / sysDownloadError
--                             (fallback for older Mudlet)
-- Event argument positions are version-dependent, so handlers parse their
-- arguments defensively (scan string args, pick the JSON body).

NP = NP or {}
NP.lastfm = NP.lastfm or {}

NP.lastfm.base = "https://ws.audioscrobbler.com/2.0/"
NP.lastfm.timeout = 15        -- seconds before a request is abandoned
NP.lastfm.freshSeconds = 120  -- how long a cached result stays "fresh"
NP.lastfm.label = "Last.fm"

function NP.lastfm.url()
    return NP.lastfm.base
        .. "?method=user.getrecenttracks"
        .. "&user=" .. NP.urlEncode(NP.settings.user)
        .. "&api_key=" .. NP.urlEncode(NP.settings.apiKey)
        .. "&format=json&limit=1"
end

function NP.lastfm.fetch()
    if NP.http.inflight then
        NP.echo("Already waiting on a Last.fm response...")
        return false
    end
    NP.http.inflight = true
    NP.http.owner = "lastfm"
    NP.http.url = NP.lastfm.url()
    NP.http.startedAt = os.time()

    if type(getHTTP) == "function" then
        NP.http.mode = "getHTTP"
        NP.lastfm.armWatchdog()
        local ok, err = pcall(getHTTP, NP.lastfm.url(), {})
        if not ok then
            NP.http.inflight = false
            NP.err("getHTTP failed: " .. tostring(err))
            NP.lastfm.resolveFailure("dispatch error")
            return false
        end
    else
        -- Fallback: download the JSON to a temp file and read it back.
        NP.http.mode = "downloadFile"
        NP.http.dest = getMudletHomeDir() .. "/nowplaying_lastfm.json"
        NP.lastfm.armWatchdog()
        local ok, err = pcall(downloadFile, NP.http.dest, NP.lastfm.url())
        if not ok then
            NP.http.inflight = false
            NP.err("downloadFile failed: " .. tostring(err))
            NP.lastfm.resolveFailure("dispatch error")
            return false
        end
    end
    return true
end

function NP.lastfm.armWatchdog()
    NP.lastfm.disarmWatchdog()
    NP.http.timerId = tempTimer(NP.lastfm.timeout, function()
        if not NP.http.inflight then
            return
        end
        NP.http.inflight = false
        NP.err("Last.fm request timed out after " .. NP.lastfm.timeout .. "s.")
        NP.lastfm.resolveFailure("timeout")
    end)
end

function NP.lastfm.disarmWatchdog()
    if NP.http.timerId then
        killTimer(NP.http.timerId)
        NP.http.timerId = nil
    end
end

--- Finalize a fetch attempt.
-- @param body raw JSON response text, or nil on failure
function NP.lastfm.resolve(body)
    NP.lastfm.disarmWatchdog()
    NP.http.inflight = false

    if NP.http.mode == "downloadFile" and NP.http.dest then
        pcall(os.remove, NP.http.dest)
        NP.http.dest = nil
    end

    if not body then
        NP.lastfm.resolveFailure("no response body")
        return
    end

    local ok, data = pcall(yajl.to_value, body)
    if not ok or type(data) ~= "table" then
        NP.err("Could not parse the Last.fm response.")
        NP.lastfm.resolveFailure("parse error")
        return
    end

    if data.error then
        -- Last.fm signals failures as {"error": code, "message": "..."}
        -- (live-verified 2026-12-19: an invalid API key is HTTP 403 with
        -- {"error":10,...}). NOTE: on Mudlet 5.x the 4xx body is NOT
        -- delivered -- getHTTP/downloadFile raise the error event without
        -- it -- so onHttpError covers the bodyless case; this branch fires
        -- only when a body does arrive. Since 2026-12-01 all read methods
        -- (incl. user.getRecentTracks) require Pro on the key's account;
        -- blocked calls arrive as {"error": 33, "message": "Pro Required"}
        -- — credentials are fine.
        if tostring(data.error) == "33" then
            NP.err("Last.fm error: " .. tostring(data.message or "Pro Required"))
            NP.echo("Last.fm now requires a Pro subscription for API read")
            NP.echo("access; this key's account needs one. See the README.")
        else
            NP.err("Last.fm error: " .. tostring(data.message or data.error))
            NP.echo("Hint: check your credentials with '!npconfig show'.")
        end
        NP.lastfm.resolveFailure("api error")
        return
    end

    local track = NP.lastfm.parse(data)
    if track then
        track.fetchedAt = os.time()
    end
    NP.current = track

    if NP.pendingAnnounce then
        NP.pendingAnnounce = false
        NP.announceCurrent()
    end
end

function NP.lastfm.resolveFailure(_reason)
    if NP.pendingAnnounce then
        NP.pendingAnnounce = false
        NP.echo("Announcement cancelled (fetch failed).")
    end
end

--- Normalize a recenttracks payload into a track record, or nil.
-- With limit=1 the "track" field may be a single object instead of an array.
function NP.lastfm.parse(data)
    local rt = data.recenttracks
    if type(rt) ~= "table" then
        return nil
    end
    local tracks = rt.track
    if type(tracks) ~= "table" then
        return nil
    end
    if tracks.name then
        tracks = { tracks }
    end

    local nowplaying, latest
    for _, t in ipairs(tracks) do
        if type(t) == "table" and t.name then
            latest = latest or t
            local attr = t["@attr"]
            if type(attr) == "table" and tostring(attr.nowplaying) == "true" then
                nowplaying = t
                break
            end
        end
    end

    local pick = nowplaying or latest
    if not pick then
        return nil
    end

    return {
        artist = NP.lastfm._text(pick.artist),
        title = tostring(pick.name or "?"),
        album = NP.lastfm._text(pick.album),
        nowplaying = nowplaying ~= nil,
    }
end

function NP.lastfm._text(field)
    if type(field) == "table" then
        return tostring(field["#text"] or "")
    end
    return tostring(field or "")
end

-- =============================================================================
-- Event handlers (defensive: exact arg positions vary across Mudlet versions)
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
    local best
    for _, s in ipairs(args) do
        if s:find("recenttracks", 1, true) or s:match("^%s*{") then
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

function NP.lastfm.onHttpDone(...)
    if not NP.http.inflight or NP.http.owner ~= "lastfm" then
        return
    end
    local args = stringsOnly(...)
    if not matchesRequestUrl(args) then
        return
    end
    NP.lastfm.resolve(pickBody(args))
end

function NP.lastfm.onHttpError(...)
    if not NP.http.inflight or NP.http.owner ~= "lastfm" then
        return
    end
    local args = stringsOnly(...)
    if not matchesRequestUrl(args) then
        return
    end
    -- Live-verified on Mudlet 5.1.2: the event name itself arrives as an
    -- argument, and the transfer-error string embeds the request URL --
    -- which contains the API key. Skip event names and whole-string URLs,
    -- and redact any embedded URL before echoing. 4xx bodies are NOT
    -- delivered on 5.x (getHTTP AND downloadFile both drop them), so
    -- surface the status code instead of the unreachable JSON error body.
    local msg, status
    for _, s in ipairs(args) do
        if s ~= "sysGetHttpError" and s ~= "sysDownloadError"
            and not s:match("^https?://") then
            status = tonumber(s:match("status code (%d+)"))
            msg = s:gsub("https?://[^%s]+", "<url>")
            break
        end
    end
    if status == 401 or status == 403 then
        NP.err("Last.fm rejected the request (HTTP " .. status .. "): the API")
        NP.err("key is invalid, or read access needs a Pro subscription.")
        NP.echo("Check credentials with '!npconfig show' -- or switch to the")
        NP.echo("free ListenBrainz source: !npconfig set source listenbrainz")
    elseif msg then
        NP.err("Last.fm request failed: " .. msg)
    else
        NP.err("Last.fm request failed.")
    end
    NP.lastfm.resolve(nil)
end

function NP.lastfm.onDownloadDone(...)
    if not NP.http.inflight or NP.http.owner ~= "lastfm"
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
        NP.err("Could not read the downloaded Last.fm response.")
        NP.lastfm.resolve(nil)
        return
    end
    local body = f:read("*a")
    f:close()
    NP.lastfm.resolve(body)
end

--- Destination-gated (Greptile F1, PR #1026): sysDownloadError is a shared
--- event — on builds using downloadFile, ANOTHER package's failed download
--- can land mid-flight. Scan the event's string args for our recorded
--- destination before resolving; a foreign failure must not cancel the
--- pending announcement. Builds that raise the event without a destination
--- arg are left to the watchdog (same exposure as onDownloadDone).
function NP.lastfm.onDownloadError(...)
    if not NP.http.inflight or NP.http.owner ~= "lastfm"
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
    NP.err("Last.fm download failed.")
    NP.lastfm.resolve(nil)
end

-- Register (delete-first so hot-reloads never stack duplicate handlers)
do
    local handlers = {
        { "NP.httpDone", "sysGetHttpDone", NP.lastfm.onHttpDone },
        { "NP.httpError", "sysGetHttpError", NP.lastfm.onHttpError },
        { "NP.dlDone", "sysDownloadDone", NP.lastfm.onDownloadDone },
        { "NP.dlError", "sysDownloadError", NP.lastfm.onDownloadError },
    }
    for _, h in ipairs(handlers) do
        pcall(deleteNamedEventHandler, "nowplaying", h[1])
        registerNamedEventHandler("nowplaying", h[1], h[2], h[3])
    end
end