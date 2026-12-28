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
    "registerNamedEventHandler",
    "deleteNamedEventHandler",
    "tempTimer",
    "killTimer",
    "getMudletHomeDir",
    "downloadFile",
    "getHTTP",
    "matches",

    -- Lua Standard & Mudlet Bundled Libraries
    "lfs",
    "yajl",
}

-- Files or directories to exclude from checks
exclude_files = {
    "build/",
    "docs/",
}