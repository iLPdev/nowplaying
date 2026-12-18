-- =============================================================================
-- NowPlaying :: Core Initialization & Settings
-- Author: iLPdev (Stack) | https://github.com/iLPdev/nowplaying
-- =============================================================================
-- Source-neutral now-playing announcements for MUDs, powered by Last.fm
-- scrobbles. Announcements are ALWAYS alias-triggered (never automatic) so
-- they never feel like spam to other players.

NP = NP or {}
NP.version = "0.1.0-alpha"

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
NP.http = NP.http or { inflight = false }
NP.current = nil          -- last resolved track: {artist, title, album, nowplaying, fetchedAt}
NP.pendingAnnounce = false -- set when an alias fetch should announce on arrival

-- =============================================================================
-- Settings (profile-local; never in the repo)
-- =============================================================================

NP.DEFAULTS = {
    apiKey = "",
    user = "",
    -- "" / "say"  -> plain say
    -- "display"   -> local echo only (test without announcing)
    -- anything else -> sent as "<channel> <line>" (e.g. "gossip", "emote")
    channel = "gossip",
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

function NP.isConfigured()
    return (NP.settings.apiKey or "") ~= "" and (NP.settings.user or "") ~= ""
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