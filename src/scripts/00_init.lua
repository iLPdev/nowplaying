-- =============================================================================
-- NowPlaying :: Core Initialization & Settings
-- Author: iLPdev (Stack) | https://github.com/iLPdev/nowplaying
-- =============================================================================
-- Source-neutral now-playing announcements for MUDs, powered by
-- ListenBrainz (free, default) or Last.fm (Pro reads). Announcements are
-- ALWAYS alias-triggered (never automatic) so they never feel like spam
-- to other players.

NP = NP or {}
NP.version   = "0.3.3-alpha"

-- =============================================================================
-- Mudlet 5.x Compatibility: One-Argument send() Regression
-- =============================================================================
-- Mudlet 5.x's send(command, showOnScreen) binding throws
-- "bad argument #2 type (showOnScreen as boolean is optional, got nil!)"
-- when the optional second argument is omitted. The shim wraps the global
-- send once at boot: a missing second argument defaults to false (send
-- without local echo, matching pre-5.x behavior). No-op on Mudlet < 5.
-- Guarded by NP._sendCompat so hot-reloads never stack wrappers.

do
    local mv = getMudletVersion and getMudletVersion() or nil
    local major
    if type(mv) == "table" then
        major = tonumber(mv.major)
    elseif type(mv) == "string" then
        major = tonumber(mv:match("^(%d+)"))
    end
    if major and major >= 5 and type(send) == "function" and not NP._sendCompat then
        local origSend = send
        NP._sendCompat = true
        send = function(cmd, showOnScreen)
            if showOnScreen == nil then
                showOnScreen = false
            end
            return origSend(cmd, showOnScreen)
        end
    end
end

-- Sub-namespaces
NP.lastfm = NP.lastfm or {}
NP.listenbrainz = NP.listenbrainz or {}
NP.http = NP.http or { inflight = false }
NP.current = nil          -- last resolved track: {artist, title, album, nowplaying, fetchedAt}
NP.pendingAnnounce = false -- set when an alias fetch should announce on arrival

--- Drop cached state and any in-flight fetch when the listening identity
--- (user/source) changes: a stale track must never be announced for the
--- previous account (the fresh-cache window in NP.announce would otherwise
--- serve it), and a pending response must not repopulate the cache.
function NP.invalidateIdentityCache()
    NP.current = nil
    NP.pendingAnnounce = false
    if NP.http.inflight then
        NP.http.inflight = false
        NP.http.owner = nil
        NP.http.url = nil
        if NP.http.timerId then
            killTimer(NP.http.timerId)
            NP.http.timerId = nil
        end
    end
end

-- =============================================================================
-- Settings (profile-local; never in the repo)
-- =============================================================================

NP.DEFAULTS = {
    apiKey = "",
    user = "",
    -- Detection backend: "listenbrainz" (free, default) or "lastfm"
    -- (API key required; reads need a Last.fm Pro subscription).
    source = "listenbrainz",
    -- "" / "say"  -> the MUD's say command ("say <line>")
    -- "display"   -> local echo only (the default: a fresh install never
    --                broadcasts unbidden — spam-protection invariant)
    -- anything else -> sent as "<channel> <line>" (e.g. "gossip", "emote")
    channel = "display",
    template = "{artist} - {title}",
}

NP.settings = NP.settings or {}

NP.settingsDir = getMudletHomeDir() .. "/nowplaying"
NP.settingsFile = NP.settingsDir .. "/settings.json"

function NP.ensureSettingsDir()
    pcall(function()
        if lfs and not lfs.attributes(NP.settingsDir, "mode") then
            lfs.mkdir(NP.settingsDir)
        end
    end)
end

function NP.loadSettings()
    NP.settings = {}
    for k, v in pairs(NP.DEFAULTS) do
        NP.settings[k] = v
    end
    local f = io.open(NP.settingsFile, "r")
    if f then
        local raw = f:read("*a")
        f:close()
        local ok, data = pcall(yajl.to_value, raw)
        if ok and type(data) == "table" then
            for k, v in pairs(data) do
                NP.settings[k] = v
            end
        end
    end
end

function NP.saveSettings()
    NP.ensureSettingsDir()
    local f = io.open(NP.settingsFile, "w")
    if not f then
        NP.err("Could not write settings file: " .. NP.settingsFile)
        return false
    end
    f:write(yajl.to_string(NP.settings))
    f:close()
    return true
end

--- True when the active source has everything it needs. ListenBrainz reads
--- are public (username only); Last.fm additionally requires an API key.
function NP.isConfigured()
    if (NP.settings.user or "") == "" then
        return false
    end
    if NP.activeSource() == NP.lastfm then
        return (NP.settings.apiKey or "") ~= ""
    end
    return true
end

--- Detection source router: settings.source "lastfm" selects NP.lastfm,
--- anything else (the default) selects NP.listenbrainz. Falls back to
--- Last.fm if the ListenBrainz module failed to load.
function NP.activeSource()
    if NP.settings.source == "lastfm" and NP.lastfm then
        return NP.lastfm
    end
    if NP.listenbrainz then
        return NP.listenbrainz
    end
    return NP.lastfm
end

-- =============================================================================
-- Output helpers
-- =============================================================================

function NP.echo(msg)
    if cecho then
        cecho("<dim_gray>[NowPlaying]<reset> " .. tostring(msg) .. "\n")
    elseif echo then
        echo("[NowPlaying] " .. tostring(msg) .. "\n")
    end
end

function NP.err(msg)
    if decho then
        decho("<red>[NowPlaying]<reset> " .. tostring(msg) .. "\n")
    elseif echo then
        echo("[NowPlaying] ERROR: " .. tostring(msg) .. "\n")
    end
end

function NP.urlEncode(s)
    s = tostring(s or "")
    return (string.gsub(s, "([^%w%-%.%_%~])", function(c)
        return string.format("%%%02X", string.byte(c))
    end))
end

-- Boot: load persisted settings (alias-triggered behavior only; no timers,
-- no background traffic).
NP.loadSettings()