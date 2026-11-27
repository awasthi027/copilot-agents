#!/usr/bin/env python3
"""Find and (optionally) clean regenerable Developer data and System Data on macOS.

Usage:
  disk-cleanup.py scan [--min-mb N] [--json]
  disk-cleanup.py clean <id> [<id> ...] [--dry-run] [--allow-running]

`scan` is read-only. `clean` only accepts ids produced by `scan`; every id maps
to a fixed allowlisted location or command, so arbitrary paths can never be
deleted. Personal folders (Documents, Downloads, Desktop, Pictures, iCloud
Drive, Mail, Messages, Photos, device backups, Xcode Archives) are always
refused. Items under /Library or /private need an admin password; they run in
ONE macOS password dialog, never with sudo.
"""
import argparse
import datetime as dt
import glob
import json
import os
import shlex
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

HOME = os.path.expanduser("~")
LIB = os.path.join(HOME, "Library")
DEV = os.path.join(LIB, "Developer")
XC = os.path.join(DEV, "Xcode")
CACHES = os.path.join(LIB, "Caches")
CONTAINERS = os.path.join(LIB, "Containers")
APP_SUPPORT = os.path.join(LIB, "Application Support")
STALE_SIM_DAYS = 90

PROTECTED = [os.path.join(HOME, d) for d in (
    "Documents", "Downloads", "Desktop", "Pictures", "Movies", "Music",
    "Public", "Library/Mobile Documents", "Library/CloudStorage",
    "Library/Keychains", "Library/Mail", "Library/Messages", "Library/Photos",
    "Library/Group Containers", "Library/Application Support/MobileSync",
    "Library/Developer/Xcode/Archives",
)]

DEV_S, SYS_S, MAC_S = "Developer", "System Data", "macOS"
CORE_DEVICE_CACHE = (f"{CONTAINERS}/com.apple.CoreDevice.CoreDeviceService"
                     "/Data/Library/Caches")
MAIL_DOWNLOADS = f"{CONTAINERS}/com.apple.mail/Data/Library/Mail Downloads"
APP_SUPPORT_CACHE_NAMES = {"Cache", "Code Cache", "GPUCache", "CachedData",
                           "CacheStorage", "ScriptCache", "ShaderCache",
                           "CachedExtensionVSIXs", "DawnCache",
                           "DawnGraphiteCache", "DawnWebGPUCache"}
FOLDER_HOWS = ("delete folder", "delete folder contents")

# id, section, category, title, path, risk, app-to-quit, note
# risk: safe   -> regenerated automatically, no data loss
#       review -> regenerable but costs time/bandwidth or may still be wanted
#       manual -> reported only; the developer acts (script never deletes)
FOLDERS = [
    ("xcode-derived-data", DEV_S, "Xcode", "DerivedData (build cache)",
     f"{XC}/DerivedData", "safe", "Xcode",
     "Rebuilt on next build; first build is slower."),
    ("xcode-cache", DEV_S, "Xcode", "Xcode app cache",
     f"{CACHES}/com.apple.dt.Xcode", "safe", "Xcode", "Recreated by Xcode."),
    ("xcode-previews", DEV_S, "Xcode", "SwiftUI Previews data",
     f"{XC}/UserData/Previews", "safe", "Xcode", "Recreated on next preview."),
    ("xcode-doc-cache", DEV_S, "Xcode", "Documentation cache",
     f"{XC}/DocumentationCache", "safe", "Xcode", "Re-downloaded on demand."),
    ("xcode-device-logs", DEV_S, "Xcode", "Logs copied from devices",
     f"{XC}/DeviceLogs", "review", "Xcode",
     "Keep if you are investigating a device crash."),
    ("xcode-products", DEV_S, "Xcode", "Xcode Cloud / downloaded products",
     f"{XC}/Products", "review", "Xcode", "Re-downloadable from Xcode Cloud."),
    ("dvt-downloads", DEV_S, "Xcode", "Xcode component downloads",
     f"{DEV}/DVTDownloads", "safe", "Xcode", "Leftover component installers."),
    ("coredevice-cache", DEV_S, "Xcode",
     "CoreDevice symbol cache (iOS 17+ device support)", CORE_DEVICE_CACHE,
     "safe", "Xcode", "Re-copied from the device on next connect."),
    ("simulator-caches", DEV_S, "Simulator", "CoreSimulator caches",
     f"{DEV}/CoreSimulator/Caches", "safe", "Simulator", "Recreated on boot."),
    ("simulator-logs", DEV_S, "Simulator", "Simulator logs",
     f"{LIB}/Logs/CoreSimulator", "safe", "Simulator", "Log files only."),
    ("xctest-devices", DEV_S, "Simulator", "XCTest clone simulators",
     f"{DEV}/XCTestDevices", "safe", "Xcode",
     "Parallel-testing clones; recreated when tests run."),
    ("playground-devices", DEV_S, "Simulator", "Playground simulators",
     f"{DEV}/XCPGDevices", "safe", "Xcode", "Recreated by Playgrounds."),
    ("spm-cache", DEV_S, "Packages", "Swift Package Manager cache",
     f"{CACHES}/org.swift.swiftpm", "safe", None, "Re-fetched on resolve."),
    ("cocoapods-cache", DEV_S, "Packages", "CocoaPods cache",
     f"{CACHES}/CocoaPods", "safe", None, "Re-downloaded on pod install."),
    ("carthage-cache", DEV_S, "Packages", "Carthage cache",
     f"{CACHES}/org.carthage.CarthageKit", "safe", None, "Re-downloaded."),
    ("homebrew-cache", DEV_S, "Packages", "Homebrew download cache",
     f"{CACHES}/Homebrew", "safe", None, "Old bottles/downloads."),
    ("npm-cache", DEV_S, "Packages", "npm cache",
     f"{HOME}/.npm/_cacache", "safe", None, "Re-downloaded on install."),
    ("yarn-cache", DEV_S, "Packages", "Yarn cache",
     f"{CACHES}/Yarn", "safe", None, "Re-downloaded on install."),
    ("pip-cache", DEV_S, "Packages", "pip cache",
     f"{CACHES}/pip", "safe", None, "Re-downloaded on install."),
    ("android-cache", DEV_S, "Packages", "Android SDK cache",
     f"{HOME}/.android/cache", "safe", None, "Re-downloaded by Android tools."),
    ("gradle-cache", DEV_S, "Packages", "Gradle caches",
     f"{HOME}/.gradle/caches", "review", "java",
     "Android/Java builds re-download dependencies (slow first build)."),
    ("mail-downloads", SYS_S, "Caches", "Mail attachment copies",
     MAIL_DOWNLOADS, "safe", "Mail",
     "Copies of opened attachments; originals stay in the emails."),
    ("ios-firmware", SYS_S, "Caches", "Downloaded iOS/iPadOS firmware (.ipsw)",
     f"{LIB}/iTunes", "safe", "Finder",
     "Re-downloaded by Finder when restoring a device."),
    ("trash", SYS_S, "Trash", "Trash", f"{HOME}/.Trash", "review", None,
     "Permanently removes items in Trash."),
]

ADMIN_COMMANDS = {
    "system-logs": "find /private/var/log -type f \\( -name '*.gz' -o -name "
                   "'*.bz2' \\) -delete; find /Library/Logs/DiagnosticReports "
                   "-mindepth 1 -delete",
    "system-caches": "find /Library/Caches -mindepth 1 -maxdepth 1 "
                     "-exec rm -rf {} +",
    "local-snapshots": "tmutil deletelocalsnapshots /",
}


def human(n):
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if n < 1024 or unit == "TB":
            return f"{n} B" if unit == "B" else f"{n:.1f} {unit}"
        n /= 1024.0


def du_bytes(path):
    if not path or not os.path.lexists(path):
        return 0
    try:
        out = subprocess.run(["du", "-sk", path], capture_output=True,
                             text=True, timeout=900).stdout
        return int(out.split()[0]) * 1024 if out.strip() else 0
    except (subprocess.SubprocessError, ValueError, IndexError):
        return 0


def files_bytes(paths):
    total = 0
    for p in paths:
        try:
            total += os.lstat(p).st_size
        except OSError:
            pass
    return total


def run_json(cmd):
    try:
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
        return json.loads(res.stdout) if res.returncode == 0 else None
    except (subprocess.SubprocessError, ValueError, FileNotFoundError):
        return None


def item(id_, section, cat, title, path, risk, app, note, size=None,
         how="delete folder contents", admin=False, exclude=()):
    return {"id": id_, "section": section, "category": cat, "title": title,
            "path": path, "risk": risk, "closeApp": app, "note": note,
            "sizeBytes": size, "how": how, "needsAdmin": admin,
            "exclude": list(exclude)}


# ---------- Developer data ----------

def device_support_items():
    items = []
    for base in sorted(glob.glob(f"{XC}/*DeviceSupport")):
        plat = os.path.basename(base)
        dirs = [n for n in os.listdir(base)
                if os.path.isdir(os.path.join(base, n))
                and not os.path.islink(os.path.join(base, n))]
        latest = latest_per_device(base, dirs)
        for name in sorted(dirs):
            if name in latest:
                risk, note = "review", ("Newest OS seen for this device — "
                                        "keep if you still debug on it.")
            else:
                risk, note = "safe", ("Older OS symbols; re-copied if that "
                                      "OS is connected again.")
            items.append(item(f"devicesupport:{plat}/{name}", DEV_S, "Xcode",
                              f"{plat}: {name}", os.path.join(base, name),
                              risk, "Xcode", note, how="delete folder"))
    return items


def latest_per_device(base, dirs):
    newest = {}
    for name in dirs:
        device = name.split(" ")[0] if " " in name else ""
        mtime = os.path.getmtime(os.path.join(base, name))
        if device not in newest or mtime > newest[device][1]:
            newest[device] = (name, mtime)
    return {name for name, _ in newest.values()}


def runtime_items():
    data = run_json(["xcrun", "simctl", "runtime", "list", "-j"]) or {}
    items = []
    for rid, rt in data.items():
        if not rt.get("deletable"):
            continue
        plat = rt.get("platformIdentifier", "").split(".")[-1]
        plat = plat.replace("simulator", " Simulator")
        used = (rt.get("lastUsedAt") or "never")[:10]
        items.append(item(
            f"runtime:{rid}", DEV_S, "Simulator",
            f"{plat} {rt.get('version')} ({rt.get('build')}) runtime",
            rt.get("path", ""), "review", "Simulator",
            f"Last used {used}. Re-downloadable from Xcode > Settings > "
            "Components.", size=rt.get("sizeBytes", 0),
            how=f"xcrun simctl runtime delete {rid}"))
    return items


def simulator_devices():
    data = run_json(["xcrun", "simctl", "list", "devices", "-j"]) or {}
    return [d for lst in data.get("devices", {}).values() for d in lst]


def stale_simulators(devices):
    cutoff = dt.datetime.now(dt.timezone.utc) - dt.timedelta(
        days=STALE_SIM_DAYS)
    stale = []
    for d in devices:
        if not d.get("isAvailable") or d.get("state") != "Shutdown":
            continue
        used = d.get("lastUsedAt")
        when = dt.datetime.fromisoformat(used.replace("Z", "+00:00")) \
            if used else None
        if when is None or when < cutoff:
            stale.append(d)
    return stale


def simulator_items():
    devices = simulator_devices()
    unavailable = [d for d in devices if not d.get("isAvailable")]
    stale = stale_simulators(devices)
    sims_dir = f"{DEV}/CoreSimulator/Devices"
    items = []
    if unavailable:
        items.append(item(
            "sim-unavailable", DEV_S, "Simulator",
            f"{len(unavailable)} unavailable simulator(s)", sims_dir, "safe",
            None, "Their runtime no longer exists; they cannot boot.",
            size=sum(d.get("dataPathSize", 0) for d in unavailable),
            how="xcrun simctl delete unavailable"))
    if stale:
        items.append(item(
            "sims-stale", DEV_S, "Simulator",
            f"{len(stale)} simulator(s) not used in {STALE_SIM_DAYS}+ days",
            sims_dir, "review", "Simulator",
            "Removes those simulators with their installed test apps/data. "
            "Xcode can create new ones any time.",
            size=sum(d.get("dataPathSize", 0) for d in stale),
            how="xcrun simctl delete <each stale udid>"))
    return items


def docker_items():
    if not shutil.which("docker"):
        return []
    res = subprocess.run(["docker", "system", "df"], capture_output=True,
                         text=True)
    if res.returncode != 0:
        return []
    return [item("docker-prune", DEV_S, "Docker",
                 "Docker stopped containers, dangling images, build cache",
                 "docker", "review", None,
                 "Volumes and tagged images are kept.", size=0,
                 how="docker system prune -f")]


def old_xcode_items():
    apps = sorted(glob.glob("/Applications/Xcode*.app"))
    if len(apps) < 2:
        return []
    return [item(f"xcode-app:{os.path.basename(a)}", DEV_S, "Xcode",
                 f"Xcode install: {os.path.basename(a)}", a, "manual",
                 "Xcode", "Several Xcode versions installed; delete unused "
                 "ones from Finder yourself.", how="manual") for a in apps]


# ---------- System Data ----------

def cache_child_items(known):
    items = []
    names = sorted(os.listdir(CACHES)) if os.path.isdir(CACHES) else []
    for name in names:
        path = os.path.join(CACHES, name)
        if path in known or os.path.islink(path) or not os.path.isdir(path):
            continue
        items.append(item(f"cache:{name}", SYS_S, "App caches", name, path,
                          "safe", None, "App cache; quit the app first. "
                          "Recreated automatically."))
    return items


def container_cache_items():
    items = []
    for path in sorted(glob.glob(f"{CONTAINERS}/*/Data/Library/Caches")):
        if path == CORE_DEVICE_CACHE or os.path.islink(path):
            continue
        bundle = path[len(CONTAINERS) + 1:].split("/")[0]
        items.append(item(f"container-cache:{bundle}", SYS_S,
                          "Sandboxed app caches", bundle, path, "safe", None,
                          "Sandboxed app cache; quit the app first."))
    return items


def app_support_cache_items():
    items = []
    if not os.path.isdir(APP_SUPPORT):
        return items
    root_depth = APP_SUPPORT.count(os.sep)
    for root, dirs, _ in os.walk(APP_SUPPORT):
        if os.path.relpath(root, APP_SUPPORT).split(os.sep)[0] in (
                "MobileSync", "AddressBook"):
            dirs[:] = []
            continue
        matched = [d for d in dirs if d in APP_SUPPORT_CACHE_NAMES]
        for d in matched:
            path = os.path.join(root, d)
            if os.path.islink(path):
                continue
            rel = os.path.relpath(path, APP_SUPPORT)
            items.append(item(f"appsupport-cache:{rel}", SYS_S,
                              "Electron/Chromium app caches", rel, path,
                              "safe", None, "Browser-engine cache "
                              "(Slack, VS Code, Chrome…); quit the app first."))
        dirs[:] = [d for d in dirs if d not in matched
                   and root.count(os.sep) - root_depth < 3]
    return items


def user_logs_item():
    return item("user-logs", SYS_S, "Logs",
                "User logs and crash reports (~/Library/Logs)",
                f"{LIB}/Logs", "safe", None,
                "App logs and DiagnosticReports; keep if debugging a crash.",
                exclude=["CoreSimulator"])


def system_items():
    rotated = [p for pat in ("*.gz", "*.bz2") for p in
               glob.glob(f"/private/var/log/**/{pat}", recursive=True)]
    reports = glob.glob("/Library/Logs/DiagnosticReports/**/*",
                        recursive=True)
    items = [
        item("system-logs", SYS_S, "Logs (admin)",
             "Rotated system logs + system crash reports",
             "/private/var/log/*.gz|*.bz2, /Library/Logs/DiagnosticReports",
             "safe", None, "Old compressed logs only; current logs are kept.",
             size=files_bytes(rotated + reports), how="admin", admin=True),
        item("system-caches", SYS_S, "Caches (admin)",
             "System-wide caches (/Library/Caches)", "/Library/Caches",
             "review", None, "Recreated by macOS/apps; restart afterwards.",
             size=du_bytes("/Library/Caches"), how="admin", admin=True),
    ]
    return items + snapshot_items() + installer_items() + manual_items()


def snapshot_items():
    out = subprocess.run(["tmutil", "listlocalsnapshots", "/"],
                         capture_output=True, text=True).stdout
    snaps = [l for l in out.splitlines() if l.startswith("com.apple")]
    if not snaps:
        return []
    return [item("local-snapshots", SYS_S, "Time Machine (admin)",
                 f"{len(snaps)} local Time Machine snapshot(s)", "/", "review",
                 None, "Local restore points; your Time Machine backup disk "
                 "is not affected. Size not measurable (shown as 0).",
                 size=0, how="admin", admin=True)]


def installer_items():
    return [item(f"macos-installer:{os.path.basename(a)}", SYS_S,
                 "Installers (admin)", os.path.basename(a), a, "review", None,
                 "Full macOS installer app; re-downloadable from App Store.",
                 how="admin", admin=True)
            for a in sorted(glob.glob("/Applications/Install macOS*.app"))]


def manual_items():
    items = []
    backups = f"{APP_SUPPORT}/MobileSync/Backup"
    if os.path.isdir(backups):
        items.append(item(
            "ios-backups", SYS_S, "Device backups", "iPhone/iPad backups",
            backups, "manual", None, "Personal data — never auto-deleted. "
            "Manage in Finder > your device > Manage Backups.", size=0,
            how="manual"))
    temp_dir = subprocess.run(["getconf", "DARWIN_USER_TEMP_DIR"],
                              capture_output=True, text=True).stdout.strip()
    temp = os.path.dirname(temp_dir.rstrip("/")) or "/private/var/folders"
    items.append(item(
        "temp-files", SYS_S, "Temp", "Per-user temp & cache (/var/folders)",
        temp, "manual", None, "Used by running apps — not deleted. "
        "Restarting the Mac clears it safely.", how="manual"))
    return items


# ---------- macOS ----------

def macos_item():
    info = subprocess.run(["diskutil", "info", "/"], capture_output=True,
                          text=True).stdout
    line = next((l for l in info.splitlines() if "Volume Used Space" in l), "")
    used = int(line.split("(")[1].split()[0]) if "(" in line else 0
    return item("macos-system", MAC_S, "macOS",
                "Signed system volume (macOS itself)", "/", "manual", None,
                "Read-only and sealed by Apple; cannot and must not be "
                "cleaned. macOS removes its own old update files.",
                size=used, how="manual")


def build_registry():
    items = [item(*f) for f in FOLDERS]
    known = {i["path"] for i in items}
    items += device_support_items() + runtime_items() + simulator_items()
    items += docker_items() + old_xcode_items()
    items += cache_child_items(known) + container_cache_items()
    items += app_support_cache_items() + [user_logs_item()]
    return items + system_items() + [macos_item()]


def measure(it):
    if it["sizeBytes"] is not None:
        return it["sizeBytes"]
    if not it["exclude"]:
        return du_bytes(it["path"])
    if not os.path.isdir(it["path"]):
        return 0
    return sum(du_bytes(os.path.join(it["path"], n))
               for n in os.listdir(it["path"]) if n not in it["exclude"])


def scan(min_mb, as_json):
    items = build_registry()
    with ThreadPoolExecutor(max_workers=8) as pool:
        for it, size in zip(items, pool.map(measure, items)):
            it["sizeBytes"] = size
    min_bytes = min_mb * 1024 * 1024
    keep = [i for i in items if i["sizeBytes"] >= min_bytes
            or i["risk"] == "manual"
            or i["id"] in ("docker-prune", "local-snapshots")]
    order = {DEV_S: 0, SYS_S: 1, MAC_S: 2}
    keep.sort(key=lambda i: (order[i["section"]], -i["sizeBytes"]))
    for i in keep:
        i["size"] = human(i["sizeBytes"])
    print_report(keep, as_json)


def totals(items, section, risk):
    return human(sum(i["sizeBytes"] for i in items
                     if i["section"] == section and i["risk"] == risk))


def print_report(items, as_json):
    disk = shutil.disk_usage(HOME)
    report = {"free": human(disk.free), "total": human(disk.total),
              "totals": {s: {r: totals(items, s, r)
                             for r in ("safe", "review", "manual")}
                         for s in (DEV_S, SYS_S, MAC_S)},
              "items": items}
    if as_json:
        print(json.dumps(report, indent=2))
        return
    print(f"Disk free: {report['free']} of {report['total']}")
    for s, t in report["totals"].items():
        print(f"{s}: safe {t['safe']} | review {t['review']} | "
              f"manual {t['manual']}")
    for i in items:
        flag = " [admin]" if i["needsAdmin"] else ""
        print(f"{i['size']:>10} | {i['section']:<11} | {i['risk']:<6} | "
              f"{i['id']}{flag} | {i['path']} | {i['note']}")


# ---------- clean ----------

def is_protected(path):
    real = os.path.realpath(path)
    home = os.path.realpath(HOME)
    if not real.startswith(home + os.sep):
        return True
    return any(real == p or real.startswith(p + os.sep)
               for p in (os.path.realpath(x) for x in PROTECTED))


def app_running(name):
    return bool(name) and subprocess.run(
        ["pgrep", "-xq", name]).returncode == 0


def remove_entry(path):
    if os.path.islink(path) or os.path.isfile(path):
        os.unlink(path)
    else:
        shutil.rmtree(path)


def remove_contents(path, exclude):
    errors = 0
    for name in os.listdir(path):
        if name in exclude:
            continue
        try:
            remove_entry(os.path.join(path, name))
        except OSError:
            errors += 1
    return errors


def run_cmd(id_, cmd, dry):
    if dry:
        return f"DRY-RUN {id_}: would run {' '.join(cmd)}"
    res = subprocess.run(cmd, capture_output=True, text=True)
    status = "OK" if res.returncode == 0 else "FAILED"
    return f"{status} {id_} {res.stderr.strip()[:200]}".rstrip()


def clean_command_item(it, dry):
    id_ = it["id"]
    if id_ == "sim-unavailable":
        return run_cmd(id_, ["xcrun", "simctl", "delete", "unavailable"], dry)
    if id_ == "sims-stale":
        udids = [d["udid"] for d in stale_simulators(simulator_devices())]
        return run_cmd(id_, ["xcrun", "simctl", "delete", *udids], dry)
    if id_ == "docker-prune":
        return run_cmd(id_, ["docker", "system", "prune", "-f"], dry)
    if id_.startswith("runtime:"):
        rid = id_.split(":", 1)[1]
        return run_cmd(id_, ["xcrun", "simctl", "runtime", "delete", rid],
                       dry)
    return f"REFUSED {id_}: no command defined"


def clean_folder_item(it, dry):
    path = it["path"]
    if is_protected(path):
        return f"REFUSED {it['id']}: protected location {path}"
    if not os.path.lexists(path):
        return f"OK {it['id']}: already gone"
    if dry:
        return f"DRY-RUN {it['id']}: would {it['how']} {path}"
    before = measure({**it, "sizeBytes": None})
    try:
        if it["how"] == "delete folder":
            remove_entry(path)
            errors = 0
        else:
            errors = remove_contents(path, it["exclude"])
    except OSError as exc:
        return f"FAILED {it['id']}: {exc}"
    freed = before - measure({**it, "sizeBytes": None})
    note = f" ({errors} item(s) in use / no permission)" if errors else ""
    return f"OK {it['id']}: freed {human(max(freed, 0))}{note}"


def admin_shell(it):
    if it["id"] in ADMIN_COMMANDS:
        return ADMIN_COMMANDS[it["id"]]
    if it["id"].startswith("macos-installer:"):
        return f"rm -rf {shlex.quote(it['path'])}"
    return None


def run_admin(items, dry):
    script = "; ".join(c for c in map(admin_shell, items) if c)
    ids = ", ".join(i["id"] for i in items)
    if dry:
        return f"DRY-RUN {ids}: would ask for the admin password and run: " \
               f"{script}"
    res = subprocess.run(
        ["osascript", "-e", "on run argv", "-e",
         "do shell script (item 1 of argv) with administrator privileges",
         "-e", "end run", script], capture_output=True, text=True)
    status = "OK" if res.returncode == 0 else "FAILED"
    return f"{status} {ids} {res.stderr.strip()[:200]}".rstrip()


def clean_one(it, allow_running, dry):
    if it["risk"] == "manual":
        return f"SKIPPED {it['id']}: manual item — {it['note']}"
    if app_running(it["closeApp"]) and not allow_running:
        return f"SKIPPED {it['id']}: quit {it['closeApp']} first"
    if it["how"] in FOLDER_HOWS:
        return clean_folder_item(it, dry)
    return clean_command_item(it, dry)


def clean(ids, allow_running, dry):
    free_before = shutil.disk_usage(HOME).free
    registry = {i["id"]: i for i in build_registry()}
    admin = []
    for id_ in ids:
        it = registry.get(id_)
        if not it:
            print(f"UNKNOWN {id_}: not in the scan allowlist, nothing done")
        elif it["needsAdmin"]:
            admin.append(it)
        else:
            print(clean_one(it, allow_running, dry))
    if admin:
        print(run_admin(admin, dry))
    after = shutil.disk_usage(HOME).free
    print(f"Disk free now: {human(after)} "
          f"(+{human(max(after - free_before, 0))})")


def main():
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    sub = parser.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("scan")
    s.add_argument("--min-mb", type=int, default=50)
    s.add_argument("--json", action="store_true")
    c = sub.add_parser("clean")
    c.add_argument("ids", nargs="+")
    c.add_argument("--dry-run", action="store_true")
    c.add_argument("--allow-running", action="store_true")
    args = parser.parse_args()
    if sys.platform != "darwin":
        sys.exit("This script only supports macOS.")
    if args.cmd == "scan":
        scan(args.min_mb, args.json)
    else:
        clean(args.ids, args.allow_running, args.dry_run)


if __name__ == "__main__":
    main()
