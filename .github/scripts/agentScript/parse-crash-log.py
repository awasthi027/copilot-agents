#!/usr/bin/env python3
"""Parse an Apple crash report (.ips JSON or legacy .crash text) into JSON facts.

Usage: parse-crash-log.py <crash-file> [--dsym PATH ...] [--repo PATH]

Extracts app/device/OS info, exception + termination details, the crashed
thread, the last exception backtrace, app-specific messages and a heuristic
crash category. App frames without file:line are symbolicated with `atos` when
a matching dSYM (by UUID) is found. Frame source files are mapped to repo paths.
"""
import argparse
import glob
import json
import os
import re
import subprocess
import sys

MAX_FRAMES = 25
RECURSION_THRESHOLD = 200

DEVICE_NAMES = {
    "iPhone12,1": "iPhone 11", "iPhone12,3": "iPhone 11 Pro",
    "iPhone12,5": "iPhone 11 Pro Max", "iPhone12,8": "iPhone SE (2nd gen)",
    "iPhone13,1": "iPhone 12 mini", "iPhone13,2": "iPhone 12",
    "iPhone13,3": "iPhone 12 Pro", "iPhone13,4": "iPhone 12 Pro Max",
    "iPhone14,4": "iPhone 13 mini", "iPhone14,5": "iPhone 13",
    "iPhone14,2": "iPhone 13 Pro", "iPhone14,3": "iPhone 13 Pro Max",
    "iPhone14,6": "iPhone SE (3rd gen)", "iPhone14,7": "iPhone 14",
    "iPhone14,8": "iPhone 14 Plus", "iPhone15,2": "iPhone 14 Pro",
    "iPhone15,3": "iPhone 14 Pro Max", "iPhone15,4": "iPhone 15",
    "iPhone15,5": "iPhone 15 Plus", "iPhone16,1": "iPhone 15 Pro",
    "iPhone16,2": "iPhone 15 Pro Max", "iPhone17,3": "iPhone 16",
    "iPhone17,4": "iPhone 16 Plus", "iPhone17,1": "iPhone 16 Pro",
    "iPhone17,2": "iPhone 16 Pro Max", "iPhone17,5": "iPhone 16e",
    "iPad12,1": "iPad (9th gen)", "iPad12,2": "iPad (9th gen, Cellular)",
    "iPad13,18": "iPad (10th gen)", "iPad13,19": "iPad (10th gen, Cellular)",
    "iPad13,16": "iPad Air (5th gen)", "iPad13,17": "iPad Air (5th gen, Cellular)",
    "iPad14,1": "iPad mini (6th gen)", "iPad14,2": "iPad mini (6th gen, Cellular)",
    "iPad14,8": "iPad Air 11-inch (M2)", "iPad14,10": "iPad Air 13-inch (M2)",
    "iPad15,7": "iPad (A16)", "iPad15,8": "iPad (A16, Cellular)",
    "iPad16,3": "iPad Pro 11-inch (M4)", "iPad16,5": "iPad Pro 13-inch (M4)",
}

TERMINATION_CODES = {
    "0x8badf00d": ("watchdog", "Watchdog killed the app: main thread blocked too "
                   "long (launch, resume or scene update hang)."),
    "0xdead10cc": ("background-lock", "Killed for holding a file/SQLite lock "
                   "while suspended in the background."),
    "0xc00010ff": ("thermal", "Killed by the OS due to a thermal event."),
    "0xbaadca11": ("pushkit", "PushKit VoIP push not reported to CallKit."),
    "0xbad22222": ("voip", "VoIP app resumed too frequently."),
    "0x2bad45ec": ("security", "Killed for a security violation."),
}

SCREEN_PATTERN = re.compile(
    r"\b([A-Z][A-Za-z0-9_]*(?:View|ViewController|Screen|Page|ViewModel|Scene))\b")


def load_text(path):
    with open(path, "r", encoding="utf-8", errors="replace") as handle:
        return handle.read()


def is_ips_json(text):
    first, _, rest = text.partition("\n")
    try:
        json.loads(first)
        json.loads(rest)
    except ValueError:
        return False
    return True


# ---------------------------------------------------------------- .ips (JSON)

def ips_frame(frame, images):
    index = frame.get("imageIndex", -1)
    image = images[index] if 0 <= index < len(images) else {}
    base = image.get("base", 0)
    offset = frame.get("imageOffset", 0)
    return {
        "image": image.get("name") or os.path.basename(image.get("path", "?")),
        "imageUUID": image.get("uuid", ""),
        "imageBase": hex(base),
        "inApp": ".app/" in image.get("path", ""),
        "address": hex(base + offset),
        "symbol": frame.get("symbol", ""),
        "file": frame.get("sourceFile", ""),
        "line": frame.get("sourceLine"),
    }


def parse_ips(text, file_name):
    header_text, _, body_text = text.partition("\n")
    header, body = json.loads(header_text), json.loads(body_text)
    images = body.get("usedImages", [])
    threads = body.get("threads", [])
    crashed_index = body.get("faultingThread")
    crashed = next((t for t in threads if t.get("triggered")), None)
    if crashed is None and crashed_index is not None and crashed_index < len(threads):
        crashed = threads[crashed_index]
    crashed = crashed or {}
    exception = body.get("exception", {})
    termination = body.get("termination", {})
    bundle = body.get("bundleInfo", {})
    os_info = body.get("osVersion", {})
    proc_path = body.get("procPath", "")
    return {
        "format": "ips",
        "crashFile": file_name,
        "bugType": header.get("bug_type", ""),
        "app": {
            "name": header.get("app_name") or body.get("procName", ""),
            "process": body.get("procName", header.get("name", "")),
            "bundleId": bundle.get("CFBundleIdentifier", header.get("bundleID", "")),
            "version": bundle.get("CFBundleShortVersionString",
                                  header.get("app_version", "")),
            "build": bundle.get("CFBundleVersion", header.get("build_version", "")),
            "path": proc_path,
        },
        "device": {
            "modelCode": body.get("modelCode", ""),
            "os": header.get("os_version") or
            f"{os_info.get('train', '')} ({os_info.get('build', '')})".strip(),
            "osReleaseType": os_info.get("releaseType", ""),
            "cpuType": body.get("cpuType", ""),
            "isSimulator": "CoreSimulator" in proc_path,
            "basebandVersion": body.get("basebandVersion", ""),
        },
        "timing": {
            "crashTime": body.get("captureTime", header.get("timestamp", "")),
            "launchTime": body.get("procLaunch", ""),
            "deviceUptimeSec": body.get("uptime"),
        },
        "exception": {
            "type": exception.get("type", ""),
            "signal": exception.get("signal", ""),
            "codes": exception.get("codes", ""),
            "subtype": exception.get("subtype", ""),
            "message": exception.get("message", ""),
        },
        "termination": {
            "namespace": termination.get("namespace", ""),
            "code": hex(termination["code"]) if isinstance(
                termination.get("code"), int) else termination.get("code", ""),
            "indicator": termination.get("indicator", ""),
            "reasons": termination.get("reasons", []),
            "byProc": termination.get("byProc", ""),
        },
        "appSpecificInfo": flatten_asi(body.get("asi", {})),
        "crashedThread": {
            "index": crashed_index,
            "queue": crashed.get("queue", ""),
            "name": crashed.get("name", ""),
            "frameCount": crashed.get("originalLength", len(crashed.get("frames", []))),
            "recursion": recursion_info(crashed),
            "frames": [ips_frame(f, images) for f in crashed.get("frames", [])],
        },
        "lastExceptionBacktrace": [
            ips_frame(f, images) for f in body.get("lastExceptionBacktrace", [])],
        "mainThreadFrames": main_thread_frames_ips(threads, images),
        "memory": memory_info_ips(body),
    }


def recursion_info(thread):
    return [{"depth": item.get("depth"),
             "keyFrame": item.get("keyFrame", {}).get("symbol", "")}
            for item in thread.get("recursionInfoArray", [])]


def flatten_asi(asi):
    if isinstance(asi, dict):
        return [f"{key}: {msg}" for key, msgs in asi.items() for msg in msgs]
    return [str(asi)] if asi else []


def main_thread_frames_ips(threads, images):
    main = next((t for t in threads if t.get("queue") == "com.apple.main-thread"),
                threads[0] if threads else {})
    return [ips_frame(f, images) for f in main.get("frames", [])]


def memory_info_ips(body):
    info = {"vmSummary": (body.get("vmSummary") or "")[:800]}
    processes = body.get("processes")
    if processes:
        info["jetsamLargestProcess"] = body.get("largestProcess", "")
        info["jetsamReasons"] = sorted({p.get("reason") for p in processes
                                        if p.get("reason")})
        info["memoryStatus"] = body.get("memoryStatus", {}).get("memoryPages", {})
    return info


# ------------------------------------------------------------ .crash (text)

FRAME_RE = re.compile(
    r"^\d+\s+(?P<image>\S+(?: \S+)*?)\s+(?P<addr>0x[0-9a-fA-F]+)\s+"
    r"(?P<symbol>.*?)(?:\s+\((?P<file>[^():]+):(?P<line>\d+)\))?\s*$")
IMAGE_RE = re.compile(
    r"^\s*(?P<base>0x[0-9a-fA-F]+)\s+-\s+0x[0-9a-fA-F]+\s+\+?(?P<name>\S+)\s+"
    r"\S+\s+<(?P<uuid>[0-9a-fA-F-]+)>\s+(?P<path>.+)$")


def field(text, label):
    match = re.search(rf"^{re.escape(label)}:\s*(.+)$", text, re.MULTILINE)
    return match.group(1).strip() if match else ""


def block(text, heading_regex):
    match = re.search(heading_regex + r"[^\n]*\n(.*?)(?:\n\s*\n|\Z)", text,
                      re.MULTILINE | re.DOTALL)
    return match.group(1) if match else ""


def text_frames(raw_block, images):
    frames = []
    for line in raw_block.splitlines():
        match = FRAME_RE.match(line.strip())
        if not match:
            continue
        image = images.get(match["image"], {})
        frames.append({
            "image": match["image"], "imageUUID": image.get("uuid", ""),
            "imageBase": image.get("base", ""), "address": match["addr"],
            "inApp": ".app/" in image.get("path", ""),
            "symbol": match["symbol"],
            "file": match["file"] or "",
            "line": int(match["line"]) if match["line"] else None,
        })
    return frames


def parse_text(text, file_name):
    images = {}
    for line in block(text, r"^Binary Images:").splitlines():
        match = IMAGE_RE.match(line)
        if match:
            images[match["name"]] = {"base": match["base"],
                                     "uuid": match["uuid"].replace("-", ""),
                                     "path": match["path"]}
    crashed_index = field(text, "Triggered by Thread") or field(text, "Crashed Thread")
    crashed_index = crashed_index.split()[0] if crashed_index else ""
    crashed_block = block(text, rf"^Thread {crashed_index} Crashed:") if \
        crashed_index else ""
    crashed_frames = text_frames(crashed_block, images)
    hardware = field(text, "Hardware Model")
    path = field(text, "Path")
    return {
        "format": "crash-text",
        "crashFile": file_name,
        "app": {
            "name": field(text, "Process").split(" [")[0],
            "process": field(text, "Process"),
            "bundleId": field(text, "Identifier"),
            "version": field(text, "Version"),
            "path": path,
        },
        "device": {
            "modelCode": hardware,
            "os": field(text, "OS Version"),
            "isSimulator": "CoreSimulator" in path,
        },
        "timing": {"crashTime": field(text, "Date/Time"),
                   "launchTime": field(text, "Launch Time")},
        "exception": {
            "type": field(text, "Exception Type"),
            "codes": field(text, "Exception Codes"),
            "subtype": field(text, "Exception Subtype"),
            "message": field(text, "Exception Message"),
        },
        "termination": {"indicator": field(text, "Termination Reason"),
                        "code": termination_code_from_text(text)},
        "appSpecificInfo": [ln.strip() for ln in block(
            text, r"^Application Specific Information:").splitlines() if ln.strip()],
        "crashedThread": {"index": crashed_index, "frames": crashed_frames,
                          "frameCount": len(crashed_frames)},
        "lastExceptionBacktrace": text_frames(
            block(text, r"^Last Exception Backtrace:"), images),
        "mainThreadFrames": text_frames(block(text, r"^Thread 0(?: Crashed)?:"), images),
        "memory": {},
    }


def termination_code_from_text(text):
    match = re.search(r"Termination Reason:.*?(0x[0-9a-fA-F]+)", text)
    return match.group(1).lower() if match else ""


# ------------------------------------------------------- symbolication

def find_dsyms(extra, repo):
    candidates = list(extra)
    patterns = [os.path.join(repo, "build", "**", "*.dSYM"),
                os.path.expanduser("~/Library/Developer/Xcode/Archives/**/*.dSYM")]
    for pattern in patterns:
        candidates.extend(glob.glob(pattern, recursive=True))
    return candidates


def dsym_for_uuid(uuid, candidates):
    if not uuid:
        return None
    wanted = uuid.replace("-", "").upper()
    for path in run(["mdfind", f"com_apple_xcode_dsym_uuids == {format_uuid(wanted)}"]):
        candidates.insert(0, path)
    for dsym in candidates:
        for line in run(["xcrun", "dwarfdump", "--uuid", dsym]):
            parts = line.split()
            if len(parts) >= 4 and parts[1].replace("-", "").upper() == wanted:
                return line.split(") ", 1)[-1].strip()
    return None


def format_uuid(raw):
    return f"{raw[0:8]}-{raw[8:12]}-{raw[12:16]}-{raw[16:20]}-{raw[20:32]}"


def run(command):
    try:
        out = subprocess.run(command, capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.SubprocessError):
        return []
    return [ln for ln in out.stdout.splitlines() if ln.strip()]


ATOS_RE = re.compile(r"^(?P<symbol>.+?) \(in [^)]+\)(?: \((?P<file>[^():]+):(?P<line>\d+)\))?")


def symbolicate(report, app_image, extra_dsyms, repo):
    candidates = (report["crashedThread"]["frames"] + report["lastExceptionBacktrace"]
                  + report["mainThreadFrames"])
    frames = [f for f in candidates if f["image"] == app_image and not f["line"]]
    if not frames or not frames[0]["imageUUID"] or not frames[0]["imageBase"]:
        return "not-needed" if not frames else "missing-uuid-or-load-address"
    binary = dsym_for_uuid(frames[0]["imageUUID"], find_dsyms(extra_dsyms, repo))
    if not binary:
        return "dsym-not-found"
    addresses = [f["address"] for f in frames]
    lines = run(["atos", "-arch", "arm64", "-o", binary, "-l",
                 frames[0]["imageBase"], *addresses])
    for frame, line in zip(frames, lines):
        match = ATOS_RE.match(line)
        if match:
            frame["symbol"] = match["symbol"]
            frame["file"] = match["file"] or ""
            frame["line"] = int(match["line"]) if match["line"] else None
    return f"symbolicated-with:{binary}"


# ------------------------------------------------------- analysis

def classify(report):
    exc = report["exception"]
    text = " ".join([exc.get("type", ""), exc.get("signal", ""), exc.get("codes", ""),
                     exc.get("subtype", ""), exc.get("message", ""),
                     report["termination"].get("indicator", ""),
                     " ".join(report["termination"].get("reasons", [])),
                     " ".join(report["appSpecificInfo"])]).lower()
    code = str(report["termination"].get("code", "")).lower()
    frames = report["crashedThread"]["frames"]
    if code in TERMINATION_CODES:
        return TERMINATION_CODES[code]
    if report.get("memory", {}).get("jetsamReasons") or "per-process-limit" in text \
            or ("exc_resource" in text and "memory" in text):
        return ("memory-overflow", "Jetsam/EXC_RESOURCE memory limit exceeded: the app "
                "used more memory than the OS allows (leak, retain cycle, large "
                "images/data held in memory).")
    deep_stack = report["crashedThread"]["frameCount"] >= RECURSION_THRESHOLD
    if deep_stack or report["crashedThread"].get("recursion") or repeated_symbol(frames) \
            or "excessive recursion" in text or "stack size exceeded" in text:
        return ("stack-overflow", "Very deep / repeating stack: infinite or unbounded "
                "recursion overflowed the thread stack.")
    rules = [
        ("index out of range", "out-of-bounds", "Swift array/collection accessed "
         "with an index outside its bounds."),
        ("nsrangeexception", "out-of-bounds", "Foundation collection accessed out of "
         "bounds (NSRangeException)."),
        ("unexpectedly found nil", "nil-unwrap", "Force-unwrap (!) or implicitly "
         "unwrapped optional was nil."),
        ("could not cast value", "bad-cast", "Forced cast (as!) to the wrong type."),
        ("arithmetic overflow", "arithmetic-overflow", "Integer overflow / division "
         "by zero trapped by Swift."),
        ("unrecognized selector", "zombie-or-wrong-type", "Message sent to a "
         "deallocated object or object of the wrong type."),
        ("pointer being freed was not allocated", "memory-corruption",
         "Double free / heap corruption."),
        ("heap corruption", "memory-corruption", "Heap corruption detected."),
        ("simultaneous accesses", "exclusivity-violation", "Overlapping access to a "
         "variable (Swift exclusivity / data race)."),
        ("deadlock", "deadlock", "Thread deadlock detected."),
        ("fatal error", "swift-fatal-error", "Swift runtime fatalError / precondition "
         "failure."),
    ]
    for needle, category, why in rules:
        if needle in text:
            return (category, why)
    if "exc_bad_access" in text or "sigsegv" in text or "sigbus" in text:
        return bad_access(text)
    if "exc_breakpoint" in text or "sigtrap" in text:
        return ("swift-runtime-trap", "Swift runtime trap (force unwrap, failed "
                "precondition, out-of-range, bad cast) — check the top app frame.")
    if "sigabrt" in text or "exc_crash" in text:
        return ("abort", "abort() called — usually an uncaught NSException or a failed "
                "assertion; see lastExceptionBacktrace / appSpecificInfo.")
    return ("unknown", "No known signature; reason from frames and exception data.")


def bad_access(text):
    address = re.search(r"at (0x[0-9a-f]+)", text)
    value = int(address.group(1), 16) if address else None
    if value is not None and value < 0x1000:
        return ("nil-pointer", f"Invalid memory access near NULL ({hex(value)}): "
                "nil/unowned reference or freed object pointer.")
    if "kern_protection_failure" in text:
        return ("protection-failure", "Write to read-only memory or stack guard page "
                "(possible stack overflow).")
    return ("dangling-pointer", "Access to memory no longer valid: object deallocated "
            "(unowned/unsafe reference, zombie), data race, or out-of-bounds pointer.")


def repeated_symbol(frames):
    symbols = [f["symbol"] for f in frames if f["symbol"]]
    return bool(symbols) and max(symbols.count(s) for s in set(symbols)) >= 20


def first_app_frame(frames, app_image):
    """First frame of app code: the main binary or a framework embedded in the .app."""
    is_app = [f for f in frames if f["image"] == app_image or f.get("inApp")]
    symbolicated = next((f for f in is_app if f["symbol"]), None)
    return symbolicated or (is_app[0] if is_app else None)


def screen_hints(report, app_image):
    hints = []
    for key in ("lastExceptionBacktrace", "mainThreadFrames"):
        for frame in report[key]:
            if frame["image"] == app_image or frame.get("inApp"):
                hints.extend(SCREEN_PATTERN.findall(frame["symbol"]))
    for frame in report["crashedThread"]["frames"]:
        if frame["image"] == app_image or frame.get("inApp"):
            hints.extend(SCREEN_PATTERN.findall(frame["symbol"]))
    return list(dict.fromkeys(hints))


def map_repo_files(report, repo):
    index = {}
    for root, dirs, files in os.walk(repo):
        dirs[:] = [d for d in dirs if d not in {".git", "build", "DerivedData", "Pods"}]
        for name in files:
            if name.endswith((".swift", ".m", ".mm", ".h")):
                index.setdefault(name, os.path.relpath(os.path.join(root, name), repo))
    all_frames = report["crashedThread"]["frames"] + report["lastExceptionBacktrace"]
    for frame in all_frames + report["mainThreadFrames"]:
        frame["repoPath"] = index.get(os.path.basename(frame["file"]), "") \
            if frame["file"] else ""


def trim(frames):
    return frames[:MAX_FRAMES]


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("crash_file")
    parser.add_argument("--dsym", action="append", default=[])
    parser.add_argument("--repo", default=os.getcwd())
    args = parser.parse_args()
    text = load_text(args.crash_file)
    name = os.path.basename(args.crash_file)
    report = parse_ips(text, name) if is_ips_json(text) else parse_text(text, name)
    app_image = report["app"]["process"].split(" [")[0] or report["app"]["name"]
    report["symbolication"] = symbolicate(report, app_image, args.dsym, args.repo)
    map_repo_files(report, args.repo)
    model = report["device"].get("modelCode", "")
    report["device"]["modelName"] = DEVICE_NAMES.get(model, model)
    category, why = classify(report)
    report["analysis"] = {
        "category": category,
        "why": why,
        "crashingAppFrame": first_app_frame(report["crashedThread"]["frames"], app_image),
        "exceptionAppFrame": first_app_frame(report["lastExceptionBacktrace"], app_image),
        "screenHints": screen_hints(report, app_image),
    }
    report["crashedThread"]["frames"] = trim(report["crashedThread"]["frames"])
    report["lastExceptionBacktrace"] = trim(report["lastExceptionBacktrace"])
    report["mainThreadFrames"] = trim(report["mainThreadFrames"])
    json.dump(report, sys.stdout, indent=2, default=str)
    print()


if __name__ == "__main__":
    main()
