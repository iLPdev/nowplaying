-- =============================================================================
-- NowPlaying :: Luacheck Configuration
-- =============================================================================

std = "lua51"

-- Ignore line length warnings
max_line_length = false

-- Global variables provided by Mudlet and NowPlaying
globals = {
    -- NowPlaying Namespace
    "NP",

    -- Mudlet Core APIs & Events used by this package
    "cecho",
    "decho",
    "echo",
    "send",
    "expandAlias",
    "registerNamedEventHandler",
    "deleteNamedEventHandler",
    "deleteAllNamedEventHandlers",
    "registerNamedTimer",
    "deleteNamedTimer",
    "tempTimer",
    "killTimer",
    "getMudletHomeDir",
    "getMudletVersion",
    "getProfileName",
    "downloadFile",
    "getHTTP",
    "installPackage",
    "uninstallPackage",
    "matches",

    -- Lua Standard & Mudlet Bundled Libraries
    "lfs",
    "yajl",
    "io.exists",
}

-- Files or directories to exclude from checks
exclude_files = {
    "build/",
    "docs/",
}