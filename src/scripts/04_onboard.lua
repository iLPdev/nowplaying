-- =============================================================================
-- NowPlaying :: First-Run Onboarding
-- Author: iLPdev (Stack) | https://github.com/iLPdev/nowplaying
-- =============================================================================
-- Prints the two-step getting-started guide exactly once when the package
-- is installed. Display-only by design: it never fetches a track, never
-- announces, and never emits MUD traffic — announcements stay strictly
-- alias-triggered (repo invariant).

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

function NP.onboard(...)
    if not isNowPlayingInstall(...) then
        return
    end
    if NP._onboarded then
        return
    end
    NP._onboarded = true
    NP.echo("Thanks for installing NowPlaying " .. tostring(NP.version) .. "!")
    NP.echo("Two steps to your first announcement:")
    NP.echo("  1. !npconfig set user <your-username>  (ListenBrainz or Last.fm)")
    NP.echo("  2. !np                                 (announce the current track)")
    NP.echo("All commands: !np help   |   settings: !npconfig show")
end

-- Register (delete-first so hot-reloads never stack duplicate handlers)
pcall(deleteNamedEventHandler, "nowplaying", "NP.onboard")
registerNamedEventHandler("nowplaying", "NP.onboard", "sysInstallPackage", NP.onboard)