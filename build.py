#!/usr/bin/env python3
"""
NowPlaying :: Package Builder
Author: iLPdev (Stack) | https://github.com/iLPdev/nowplaying
Builds a standard Mudlet .mpackage from the src/ directory tree.
Fully compatible with Demonnic's Muddler specification.
"""

import os
import json
import zipfile
import datetime
import xml.etree.ElementTree as ET

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
SRC_DIR = os.path.join(BASE_DIR, "src")
BUILD_DIR = os.path.join(BASE_DIR, "build")
MFILE_PATH = os.path.join(BASE_DIR, "mfile")

def load_json(path):
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    return []

def lua_long_string(value):
    """Embed a value in a Lua [[...]] long string, rejecting bracket delimiters.

    A `]]` (or `[[`) inside the value would silently terminate/reopen the
    long string and corrupt config.lua, and a trailing `]` makes the
    appended `]]` close one bracket early, leaving a stray `]` outside the
    string (invalid Lua) — Greptile P2, PR #40. Fail loudly instead.
    """
    if "[[" in value or "]]" in value or value.endswith("]"):
        raise ValueError(
            f"mfile field contains Lua long-bracket delimiters or a trailing "
            f"']': {value!r}"
        )
    return f"[[{value}]]"

def main():
    os.makedirs(BUILD_DIR, exist_ok=True)

    with open(MFILE_PATH, "r", encoding="utf-8") as f:
        mfile = json.load(f)

    pkg_name = mfile.get("package", "nowplaying")
    version = mfile.get("version", "0.1.0")
    author = mfile.get("author", "iLPdev (Stack)")
    title = mfile.get("title", "NowPlaying")
    description = mfile.get("description", "")
    icon = mfile.get("icon", "")
    help_url = mfile.get("helpURL", "")
    now_iso = datetime.datetime.now(datetime.timezone.utc).isoformat()

    # 1. Build config.lua
    config_lua = (
        f'mpackage = {lua_long_string(pkg_name)}\n'
        f'author = {lua_long_string(author)}\n'
        f'title = {lua_long_string(title)}\n'
        f'description = {lua_long_string(description)}\n'
        f'version = {lua_long_string(version)}\n'
        f'icon = {lua_long_string(icon)}\n'
        f'created = [[{now_iso}]]\n'
    )

    # 2. Build Mudlet XML
    root = ET.Element("MudletPackage", version="1.001")
    ET.SubElement(root, "TriggerPackage")
    ET.SubElement(root, "TimerPackage")

    # Aliases
    alias_pkg = ET.SubElement(root, "AliasPackage")
    alias_group = ET.SubElement(alias_pkg, "AliasGroup", isActive="yes", isFolder="yes")
    ET.SubElement(alias_group, "name").text = pkg_name.upper()
    ET.SubElement(alias_group, "script").text = ""
    ET.SubElement(alias_group, "command").text = ""
    ET.SubElement(alias_group, "packageName").text = pkg_name
    ET.SubElement(alias_group, "regex").text = ""

    aliases_json_path = os.path.join(SRC_DIR, "aliases", "aliases.json")
    alias_items = load_json(aliases_json_path)
    for a in alias_items:
        a_name = a.get("name")
        a_regex = a.get("regex") or a.get("regexCode", "")
        a_path = os.path.join(SRC_DIR, "aliases", f"{a_name}.lua")
        a_code = ""
        if os.path.exists(a_path):
            with open(a_path, "r", encoding="utf-8") as af:
                a_code = af.read()
        a_elem = ET.SubElement(alias_group, "Alias", isActive="yes", isFolder="no")
        ET.SubElement(a_elem, "name").text = a_name
        ET.SubElement(a_elem, "script").text = a_code
        ET.SubElement(a_elem, "command").text = ""
        ET.SubElement(a_elem, "packageName").text = ""
        ET.SubElement(a_elem, "regex").text = a_regex

    ET.SubElement(root, "ActionPackage")

    # Scripts
    script_pkg = ET.SubElement(root, "ScriptPackage")
    group = ET.SubElement(script_pkg, "ScriptGroup", isActive="yes", isFolder="yes")
    ET.SubElement(group, "name").text = pkg_name.upper()
    ET.SubElement(group, "packageName").text = pkg_name
    ET.SubElement(group, "script").text = ""

    scripts_json_path = os.path.join(SRC_DIR, "scripts", "scripts.json")
    script_items = load_json(scripts_json_path)

    for item in script_items:
        s_name = item.get("name")
        s_path = os.path.join(SRC_DIR, "scripts", f"{s_name}.lua")
        if os.path.exists(s_path):
            with open(s_path, "r", encoding="utf-8") as sf:
                s_code = sf.read()
            s_elem = ET.SubElement(group, "Script", isActive="yes", isFolder="no")
            ET.SubElement(s_elem, "name").text = s_name
            ET.SubElement(s_elem, "packageName").text = ""
            ET.SubElement(s_elem, "script").text = s_code

    ET.SubElement(root, "KeyPackage")
    help_pkg = ET.SubElement(root, "HelpPackage")
    ET.SubElement(help_pkg, "helpURL").text = help_url

    xml_bytes = ET.tostring(root, encoding="utf-8", xml_declaration=True)

    # 3. Create .mpackage zip
    mpkg_filename = f"{pkg_name}.mpackage"
    mpkg_path = os.path.join(BUILD_DIR, mpkg_filename)

    with zipfile.ZipFile(mpkg_path, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("config.lua", config_lua)
        zf.writestr(f"{pkg_name}.xml", xml_bytes)

        # Bundle resources under .mudlet/Icon/ — the layout Mudlet's own
        # packages and the mudlet-package-repository reindexer read icons
        # from (config.lua carries the bare filename; the reindexer opens
        # ".mudlet/Icon/<icon>" inside the archive). Never loose in the
        # profile root.
        res_dir = os.path.join(SRC_DIR, "resources")
        if os.path.exists(res_dir):
            for fname in os.listdir(res_dir):
                fpath = os.path.join(res_dir, fname)
                if os.path.isfile(fpath):
                    zf.write(fpath, arcname=f".mudlet/Icon/{fname}")

    print(f"Successfully built: {mpkg_path} ({os.path.getsize(mpkg_path):,} bytes)")

if __name__ == "__main__":
    main()