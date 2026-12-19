-- =============================================================================
-- NowPlaying :: First-Run Onboarding
-- Author: iLPdev (Stack) | https://github.com/iLPdev/nowplaying
-- =============================================================================
-- Prints the two-step getting-started guide once per install (re)load, and
-- while the package sits unconfigured prints a one-line local hint on every
-- script load so a fresh install is never silent. Display-only by design: it
-- never fetches a track, never announces, and never emits MUD traffic —
-- announcements stay strictly alias-triggered (repo invariant).

NP = NP or {}

--- sysInstallPackage passes the installed package's name, but argument
--- positions vary across Mudlet versions, so scan every argument defensively
--- and only react to installs of THIS package.
local function isNowPlayingInstall(...)
    for i = 1, select("#", ...) do
        local a = select(i, ...)
        if type(a) == "string" and a:lower():find("nowplaying", 1, true) then
            return true
        end
    end
    return false
end

-- Per-load guard. The NP table survives uninstall/reinstall inside one Mudlet
-- runtime, so a table-resident flag would suppress the banner on every later
-- install; a file local resets on each script load = exactly once per install.
local _onboarded = false

function NP.onboard(...)
    if not isNowPlayingInstall(...) then
        return
    end
    if _onboarded then
        return
    end
    _onboarded = true
    NP.echo("Thanks for installing NowPlaying " .. tostring(NP.version) .. "!")
    NP.echo("Two steps to your first announcement:")
    NP.echo("  1. !npconfig set user <your-username>  (ListenBrainz or Last.fm)")
    NP.echo("  2. !np                                 (announce the current track)")
    NP.echo("Announcements stay local-only until you pick a channel:")
    NP.echo("  !npconfig set channel say|gossip|emote   (display = local, the default)")
    NP.echo("All commands: !np help   |   settings: !npconfig show")
end

-- Register (delete-first so hot-reloads never stack duplicate handlers)
pcall(deleteNamedEventHandler, "nowplaying", "NP.onboard")
registerNamedEventHandler("nowplaying", "NP.onboard", "sysInstallPackage", NP.onboard)

-- Load-time configuration hint: while unconfigured, every script load prints
-- one local line pointing at the first step — closes the "installed but
-- forgot" gap. No MUD traffic, no background path (alias-triggered invariant
-- holds); silent once the package is configured.
if NP and NP.isConfigured and not NP.isConfigured() then
    NP.echo("[NowPlaying] Not configured yet — start with: !npconfig set user <username>")
end