#!/usr/bin/env python3
"""
NowPlaying Package Hot-Reload Automation Bridge
Builds the package, serves it over Tailscale, and instructs Mudlet via MCP to reinstall live.
"""

import http.server
import ipaddress
import os
import socket
import socketserver
import subprocess
import sys
import threading
import time
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
BUILD_DIR = PROJECT_ROOT / "build"
PACKAGE_FILE = BUILD_DIR / "nowplaying.mpackage"
PORT = 8890


CGNAT_RANGE = ipaddress.ip_network("100.64.0.0/10")  # Tailscale's IPv4 range


def _warn_if_non_tailscale(ip):
    """Warn when the bind address is outside Tailscale CGNAT / loopback.

    The NP_HOTRELOAD_IP override can name any bindable address and the build
    server has no HTTP auth (CodeRabbit architecture finding, PR #40):
    serving the build directory on a non-Tailscale interface must be a
    deliberate, visible choice, not an accident.
    """
    try:
        addr = ipaddress.ip_address(ip)
    except ValueError:
        print(f"Warning: NP_HOTRELOAD_IP={ip!r} is not a valid IP address; "
              f"the build server may fail to bind.", file=sys.stderr)
        return
    if not (addr in CGNAT_RANGE or addr.is_loopback):
        print(f"Warning: NP_HOTRELOAD_IP={ip} is outside the Tailscale "
              f"CGNAT range (100.64.0.0/10) — the unauthenticated build "
              f"server will be reachable by anything that can route to "
              f"that interface.", file=sys.stderr)


def resolve_tailscale_ip():
    """Resolve the bind IP at runtime — never hardcode it.

    Order: NP_HOTRELOAD_IP env override (stripped BEFORE the check, so a
    whitespace-only override falls through instead of yielding an empty
    address — Greptile P2 + CodeRabbit, PR #40), then `tailscale ip -4`.
    Fail loudly if neither works: a stale hardcoded IP would silently
    serve nothing.
    """
    ip = os.environ.get("NP_HOTRELOAD_IP", "").strip()
    if ip:
        _warn_if_non_tailscale(ip)
        return ip
    try:
        out = subprocess.run(["tailscale", "ip", "-4"], capture_output=True, text=True, timeout=10)
        if out.returncode == 0 and out.stdout.strip():
            return out.stdout.strip().splitlines()[0].strip()
    except (OSError, subprocess.TimeoutExpired):
        pass
    print("Error: could not resolve Tailscale IP. Set NP_HOTRELOAD_IP or ensure "
          "`tailscale ip -4` works (tailscaled running).", file=sys.stderr)
    sys.exit(1)


class DualStackServer(socketserver.TCPServer):
    allow_reuse_address = True


def start_server(ip):
    class Handler(http.server.SimpleHTTPRequestHandler):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, directory=str(BUILD_DIR), **kwargs)

        def log_message(self, format, *args):
            pass  # Quiet logging

    httpd = DualStackServer((ip, PORT), Handler)
    return httpd


def main():
    print("==> [NP HOT-RELOAD] Step 1: Building package via verify.sh...")
    build_proc = subprocess.run([str(PROJECT_ROOT / "scripts" / "verify.sh")], capture_output=True, text=True)
    if build_proc.returncode != 0:
        print("Build failed:\n" + build_proc.stderr, file=sys.stderr)
        sys.exit(1)

    if not PACKAGE_FILE.is_file():
        print(f"Error: Package artifact not found at {PACKAGE_FILE}", file=sys.stderr)
        sys.exit(1)

    # Resolve at run time, not import time: importing this module must never
    # sys.exit on a machine without Tailscale (CI runners, test discovery).
    tailscale_ip = resolve_tailscale_ip()

    print("==> [NP HOT-RELOAD] Step 2: Starting temporary Tailscale HTTP server...")
    httpd = start_server(tailscale_ip)
    server_thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    server_thread.start()

    print("==> [NP HOT-RELOAD] Step 3: Triggering remote download & reinstall via Mudlet MCP...")
    lua_code = f"""
local url = "http://{tailscale_ip}:{PORT}/nowplaying.mpackage"
local dest = getMudletHomeDir() .. "/nowplaying_hotreload.mpackage"
local bak = getMudletHomeDir() .. "/np_settings_backup.json"

-- uninstallPackage wipes the package home dir (incl. nowplaying/settings.json,
-- live-verified 5.1.2), so stash the user's settings OUTSIDE it and restore
-- them after the fresh install.
local f = io.open(getMudletHomeDir() .. "/nowplaying/settings.json", "r")
if f then
    local data = f:read("*a")
    f:close()
    local g = io.open(bak, "w")
    if g then g:write(data) g:close() end
end

downloadFile(dest, url)

local handlerId = "NP_fresh_reload_" .. os.time()
registerNamedEventHandler("nowplaying", handlerId, "sysDownloadDone", function(_, path)
    if path ~= dest then return end
    deleteNamedEventHandler("nowplaying", handlerId)
    cecho("<gold>[Hot-Reload]<reset> Uninstalling existing nowplaying package...\\n")
    pcall(uninstallPackage, "nowplaying")
    tempTimer(0.5, function()
        cecho("<gold>[Hot-Reload]<reset> Installing fresh package from " .. dest .. "...\\n")
        installPackage(dest)
        tempTimer(1.0, function()
            -- Restore stashed settings (uninstall deleted the package dir)
            pcall(function()
                local g = io.open(bak, "r")
                if g then
                    local data = g:read("*a")
                    g:close()
                    NP.ensureSettingsDir()
                    local h = io.open(NP.settingsFile, "w")
                    if h then h:write(data) h:close() end
                    NP.loadSettings()
                    pcall(os.remove, bak)
                end
            end)
            cecho("<green>[Hot-Reload]<reset> nowplaying v" .. (NP and NP.version or "?") .. " installed!\\n")
            pcall(os.remove, dest)
        end)
    end)
end)
return "HOT_RELOAD_INITIATED"
"""

    exec_proc = subprocess.run(
        [sys.executable, str(PROJECT_ROOT / "scripts" / "mudlet_exec.py"), lua_code.strip()],
        capture_output=True,
        text=True,
    )

    if exec_proc.returncode != 0:
        print(f"MCP Dispatch Failed:\n{exec_proc.stderr}", file=sys.stderr)
        httpd.shutdown()
        sys.exit(1)

    print(f"Mudlet response: {exec_proc.stdout.strip()}")
    print("==> [NP HOT-RELOAD] Waiting for Mudlet download completion...")
    time.sleep(3)

    httpd.shutdown()

    print("==> [NP HOT-RELOAD] Verifying live load via MCP...")
    check = subprocess.run(
        [sys.executable, str(PROJECT_ROOT / "scripts" / "mudlet_exec.py"),
         "return (NP and NP.version) or 'NOT_LOADED'"],
        capture_output=True,
        text=True,
    )
    print(f"Live NP.version: {check.stdout.strip()}")
    print("==> [NP HOT-RELOAD] Server stopped. Hot-reload dispatched!")


if __name__ == "__main__":
    main()