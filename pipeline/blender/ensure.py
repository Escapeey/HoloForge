"""Find Blender, or install a checksum-verified official portable copy under ``tools/``."""
from __future__ import annotations

import hashlib
import platform
import re
import shutil
import subprocess
import tarfile
import urllib.request
import zipfile
from pathlib import Path

BASE = "https://download.blender.org/release/Blender4.5/"
USER_AGENT = "HoloForge/1.0"


def find_blender(project, override=None):
    """First existing executable among: the override, ``blender`` on PATH, ``<project>/tools/blender*``, /Applications."""
    candidates = []
    if override:
        candidates.append(Path(override))
    system = shutil.which("blender")
    if system:
        candidates.append(Path(system))
    tools = Path(project) / "tools"
    candidates += sorted(tools.glob("blender*/blender.exe"))
    candidates += sorted(tools.glob("blender*/blender"))
    candidates += sorted(tools.glob("blender*/Blender.app/Contents/MacOS/Blender"))
    if platform.system() == "Darwin":
        candidates.append(Path("/Applications/Blender.app/Contents/MacOS/Blender"))
    return next((p.resolve() for p in candidates if p.is_file()), None)


def fetch(url, target):
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=90) as response, target.open("wb") as out:
        shutil.copyfileobj(response, out)


def _package_name():
    system, machine = platform.system(), platform.machine().lower()
    if system == "Windows":
        suffix = "windows-arm64.zip" if "arm" in machine else "windows-x64.zip"
    elif system == "Linux":
        if machine not in ("x86_64", "amd64"):
            raise RuntimeError("Select a supported official Linux build for " + machine)
        suffix = "linux-x64.tar.xz"
    elif system == "Darwin":
        suffix = "macos-arm64.dmg" if "arm" in machine else "macos-x64.dmg"
    else:
        raise RuntimeError("Unsupported platform: " + system)
    listing = urllib.request.urlopen(BASE, timeout=30).read().decode("utf8")
    found = set(re.findall(r"blender-(4\.5\.\d+)-" + re.escape(suffix), listing))
    if not found:
        raise RuntimeError("No matching official Blender package for " + suffix)
    version = max(found, key=lambda v: tuple(map(int, v.split("."))))
    return "blender-" + version + "-" + suffix, "blender-" + version + ".sha256", system


def _digest(path):
    h = hashlib.sha256()
    with path.open("rb") as data:
        for part in iter(lambda: data.read(1024 * 1024), b""):
            h.update(part)
    return h.hexdigest()


def _expected_hash(checksum, name):
    entries = [line.split() for line in checksum.read_text().splitlines()]
    hashes = [row[0].lower() for row in entries if len(row) > 1 and row[-1].lstrip("*") == name]
    if len(hashes) != 1:
        raise RuntimeError("Official checksum entry missing or ambiguous")
    return hashes[0]


def _extract(package, name, tools):
    if name.endswith(".zip"):
        with zipfile.ZipFile(package) as archive:
            for entry in archive.infolist():
                if not (tools / entry.filename).resolve().is_relative_to(tools):
                    raise RuntimeError("Unsafe archive path")
                if (entry.external_attr >> 16) & 0o170000 == 0o120000:
                    raise RuntimeError("Unexpected ZIP symlink")
            archive.extractall(tools)
    elif name.endswith(".tar.xz"):
        with tarfile.open(package) as archive:
            if hasattr(tarfile, "data_filter"):
                archive.extractall(tools, filter="data")
            else:
                for member in archive.getmembers():
                    if member.issym() or member.islnk() or not (tools / member.name).resolve().is_relative_to(tools):
                        raise RuntimeError("Unsafe archive member")
                archive.extractall(tools)
    else:  # macOS disk image
        import plistlib

        mount = plistlib.loads(subprocess.check_output(["hdiutil", "attach", "-nobrowse", "-readonly", "-plist", str(package)]))
        points = [e["mount-point"] for e in mount["system-entities"] if "mount-point" in e]
        if len(points) != 1:
            raise RuntimeError("Could not select mounted Blender disk")
        try:
            apps = list(Path(points[0]).glob("*.app"))
            if len(apps) != 1:
                raise RuntimeError("Could not select Blender app bundle")
            shutil.copytree(apps[0], tools / "Blender.app", symlinks=True, dirs_exist_ok=True)
        finally:
            subprocess.run(["hdiutil", "detach", points[0]], check=True)


def ensure_blender(project, override=None, download=False, log=None):
    """A Blender executable, or None when there is none and downloading was not allowed.

    With ``download=True`` the newest official 4.5.x package is fetched into ``<project>/tools`` and installed
    only after its SHA-256 matches the official checksum file.
    """
    say = log or print
    project = Path(project).resolve()
    existing = find_blender(project, override)
    if existing:
        return existing
    if override:
        raise FileNotFoundError("Specified Blender executable does not exist: " + str(override))
    if not download:
        return None

    name, checksum_name, system = _package_name()
    tools = project / "tools"
    tools.mkdir(parents=True, exist_ok=True)
    package = tools / name
    checksum = tools / checksum_name
    fetch(BASE + checksum_name, checksum)
    expected = _expected_hash(checksum, name)
    if not package.exists() or _digest(package) != expected:
        partial = package.with_suffix(package.suffix + ".part")
        say(f"Downloading {BASE + name}")
        fetch(BASE + name, partial)
        if _digest(partial) != expected:
            raise RuntimeError("Official Blender SHA-256 mismatch; package not executed")
        partial.replace(package)
    _extract(package, name, tools)
    exe = find_blender(project)
    if not exe:
        raise RuntimeError("Installation extracted but Blender executable not found")
    config = (tools / "Blender.app/Contents/Resources/portable/config") if system == "Darwin" else (exe.parent / "portable/config")
    config.mkdir(parents=True, exist_ok=True)
    say("Official SHA-256 verified; Blender installed: " + str(exe))
    return exe
