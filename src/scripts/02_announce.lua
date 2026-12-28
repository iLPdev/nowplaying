-- =============================================================================
-- NowPlaying :: Announcements & Config CLI
-- Author: iLPdev (Stack) | https://github.com/iLPdev/nowplaying
-- =============================================================================
-- Announcements are alias-triggered ONLY. Nothing in this package ever sends
-- to the MUD on its own — no track-change auto-announce, no timer traffic.

NP = NP or {}

--- Mask a secret for safe display (keep last 4 chars).
function NP.maskSecret(s)
    s = tostring(s or "")
    if s == "" then
        return "(not set)"
    end
    if #s <= 4 then
        return "****"
    end
    return "****" .. s:sub(-4)
end

--- Render a track through the configured template ({artist} {title} {album}).
function NP.formatTrack(track)
    if not track then
        return ""
    end
    local s = tostring(NP.settings.template or "{artist} - {title}")
    local fields = {
        artist = track.artist,
        title = track.title,
        album = track.album,
    }
    for key, value in pairs(fields) do
        s = s:gsub("{" .. key .. "}", function()
            return tostring(value or "?")
        end)
    end
    return s
end

--- Deliver one announcement line on the configured channel.
function NP.dispatch(line)
    local ch = tostring(NP.settings.channel or "")
    if ch == "" then
        ch = "say"
    end
    if ch == "display" or ch == "local" then
        NP.echo(line)
        return
    end
    -- Always "<channel> <line>": MUDs parse bare input as a command
    -- (live-verified 2026-12-25 on Procedural Realms — the bare track line came back
    -- as "Unknown command"), so even "say" must go through the say command.
    -- showOnScreen=false is explicit: Mudlet 5.x throws when send()'s second
    -- argument is omitted, and the package never wraps the global send
    -- (Greptile F2, PR #1026 — a profile-wide shim would change unrelated
    -- scripts and survive package removal).
    send(ch .. " " .. line, false)
end

--- Announce whatever NP.current holds (called after a fetch, or from cache).
function NP.announceCurrent()
    local track = NP.current
    if not track then
        NP.echo("No recent scrobbles found for '"
            .. tostring(NP.settings.user) .. "'.")
        return
    end
    if track.nowplaying then
        NP.dispatch("[Now Playing] " .. NP.formatTrack(track))
    else
        -- Nothing flagged as scrobbling right now; fall back to the most
        -- recent scrobbled track so the alias always gives a useful answer.
        NP.dispatch("[Last Played] " .. NP.formatTrack(track))
    end
end

--- Full command reference: '!np help' (or any announce alias + 'help'/'?').
function NP.showHelp()
    NP.echo("NowPlaying commands:")
    NP.echo("  !np / !song / !nowplaying     announce the current track")
    NP.echo("  !np refresh                   force a fresh fetch, then announce")
    NP.echo("  !np help                      show this help")
    NP.echo("  !npconfig show                show settings (API key masked)")
    NP.echo("  !npconfig set <key> <value>   set user, source, key, channel, template")
    NP.echo("  !npconfig unset <key>         clear a setting back to default")
    NP.echo("  !npconfig reset               reset all settings to defaults")
    NP.echo("  !npconfig help                config-specific help")
    NP.echo("First time?  !npconfig set user <your-username>")
end

--- Alias entry point: '!np' / '!song' / '!nowplaying' [refresh|help]
function NP.announceNow(arg)
    arg = tostring(arg or ""):gsub("^%s+", ""):gsub("%s+$", ""):lower()

    -- Help is always available, even before the package is configured.
    if arg == "help" or arg == "?" then
        NP.showHelp()
        return
    end

    if not NP.isConfigured() then
        NP.echo("Not configured yet. Run:")
        NP.echo("  !npconfig set user <username>")
        if NP.activeSource() == NP.lastfm then
            NP.echo("  !npconfig set key ***")
            NP.echo("(Last.fm reads need an API key — and a Pro subscription.)")
            NP.echo("Free alternative (no key, no Pro):")
            NP.echo("  !npconfig set source listenbrainz")
        end
        return
    end

    local source = NP.activeSource()

    if NP.http.inflight then
        NP.echo("Already fetching from " .. tostring(source.label or "the source")
            .. "...")
        return
    end

    local fresh = NP.current
        and NP.current.fetchedAt
        and (os.time() - NP.current.fetchedAt) <= (source.freshSeconds or 120)

    if arg == "refresh" or arg == "force" or not fresh then
        NP.pendingAnnounce = true
        NP.echo("Checking " .. tostring(source.label or "source") .. "...")
        source.fetch()
    else
        NP.announceCurrent()
    end
end

--- Config CLI: '!npconfig show|set <k> <v>|unset <k>|reset|help'
function NP.configCli(input)
    input = tostring(input or ""):gsub("^%s+", ""):gsub("%s+$", "")
    local cmd, rest = input:match("^(%S+)%s*(.*)$")
    if not cmd then
        cmd, rest = "show", ""
    end
    cmd = cmd:lower()

    local KEYMAP = {
        key = "apiKey", apikey = "apiKey", api_key = "apiKey", api = "apiKey",
        user = "user", username = "user", user_name = "user",
        source = "source", backend = "source",
        channel = "channel", chan = "channel",
        template = "template", format = "template",
    }

    if cmd == "show" or cmd == "status" then
        NP.echo("User         : "
            .. ((NP.settings.user ~= "" and NP.settings.user) or "(not set)"))
        NP.echo("Source       : "
            .. tostring(NP.settings.source or "listenbrainz"))
        NP.echo("API key      : " .. NP.maskSecret(NP.settings.apiKey)
            .. "  (Last.fm only)")
        NP.echo("Channel      : "
            .. ((NP.settings.channel ~= "" and NP.settings.channel) or "say"))
        NP.echo("Template     : " .. tostring(NP.settings.template))
        return
    end

    if cmd == "set" then
        local k, v = rest:match("^(%S+)%s*(.*)$")
        if not k or v == "" then
            NP.err("Usage: !npconfig set <key> <value>"
                .. "  (keys: key, user, source, channel, template)")
            return
        end
        local field = KEYMAP[k:lower()]
        if not field then
            NP.err("Unknown key '" .. k
                .. "'. Keys: key, user, source, channel, template.")
            return
        end
        if field == "source" then
            v = v:lower()
            if v ~= "listenbrainz" and v ~= "lastfm" then
                NP.err("Source must be 'listenbrainz' (free) or 'lastfm'.")
                return
            end
        end
        NP.settings[field] = v
        NP.saveSettings()
        if field == "user" or field == "source" then
            -- Identity changed: drop the cached track and any in-flight
            -- fetch so the previous account's song can't be announced.
            NP.invalidateIdentityCache()
        end
        if field == "apiKey" then
            NP.echo("API key saved (" .. NP.maskSecret(v) .. ").")
        else
            NP.echo(field .. " = " .. v)
        end
        return
    end

    if cmd == "unset" then
        local field = KEYMAP[rest:lower()]
        if not field then
            NP.err("Unknown key. Try '!npconfig help'.")
            return
        end
        NP.settings[field] = NP.DEFAULTS[field]
        NP.saveSettings()
        if field == "user" or field == "source" then
            NP.invalidateIdentityCache()
        end
        NP.echo(field .. " cleared.")
        return
    end

    if cmd == "reset" then
        for k, v in pairs(NP.DEFAULTS) do
            NP.settings[k] = v
        end
        NP.saveSettings()
        NP.invalidateIdentityCache()
        NP.echo("Settings reset to defaults.")
        return
    end

    if cmd == "help" then
        NP.echo("Usage: !npconfig show | set <key> <value> | unset <key> | reset")
        NP.echo("Keys: user (username — ListenBrainz or Last.fm),")
        NP.echo("      source (listenbrainz [free, default] | lastfm),")
        NP.echo("      key (Last.fm API key — reads need Last.fm Pro),")
        NP.echo("      channel (say/gossip/emote/... or 'display' for local-only),")
        NP.echo("      template (placeholders: {artist} {title} {album})")
        return
    end

    NP.err("Unknown command. Try '!npconfig help'.")
end