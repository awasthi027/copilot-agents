#!/usr/bin/env python3
"""Extract plain text from a BRD document so it can be reviewed.

Usage: extract-doc-text.py <file> [--out <text-file>]
Supports .md .txt .docx (stdlib), .doc .rtf (macOS textutil), .pdf (pdftotext or pypdf).
Prints a one-line JSON summary to stderr; text goes to --out or stdout.
Exit codes: 0 ok, 2 bad input, 3 missing PDF tool (install pypdf in a venv and re-run).
"""
import json
import re
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path
from xml.etree import ElementTree

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


def docx_text(path):
    with zipfile.ZipFile(path) as z:
        root = ElementTree.fromstring(z.read("word/document.xml"))
    lines = []
    for block in root.iter():
        if block.tag == W + "p":
            style = block.find(f"{W}pPr/{W}pStyle")
            text = "".join(t.text or "" for t in block.iter(W + "t"))
            if not text.strip():
                continue
            name = style.get(W + "val", "") if style is not None else ""
            level = re.search(r"Heading(\d)", name)
            prefix = "#" * int(level.group(1)) + " " if level else ""
            if block.find(f"{W}pPr/{W}numPr") is not None:
                prefix = "- "
            lines.append(prefix + text)
    return "\n".join(lines)


def textutil_text(path):
    if not shutil.which("textutil"):
        raise RuntimeError("textutil not available (macOS only) for .doc/.rtf")
    out = subprocess.run(["textutil", "-convert", "txt", "-stdout", str(path)],
                         capture_output=True, text=True, check=True)
    return out.stdout


def pdf_text(path):
    if shutil.which("pdftotext"):
        out = subprocess.run(["pdftotext", "-layout", str(path), "-"],
                             capture_output=True, text=True, check=True)
        return out.stdout
    try:
        from pypdf import PdfReader
    except ImportError:
        print(json.dumps({"error": "no-pdf-tool",
                          "hint": "python3 -m venv <tmp>/venv && <tmp>/venv/bin/pip install -q pypdf, "
                                  "then re-run this script with <tmp>/venv/bin/python"}),
              file=sys.stderr)
        sys.exit(3)
    pages = PdfReader(str(path)).pages
    return "\n\n".join(f"[Page {i}]\n{p.extract_text() or ''}" for i, p in enumerate(pages, 1))


def extract(path):
    ext = path.suffix.lower()
    if ext in (".md", ".txt"):
        return path.read_text(errors="replace")
    if ext == ".docx":
        return docx_text(path)
    if ext in (".doc", ".rtf"):
        return textutil_text(path)
    if ext == ".pdf":
        return pdf_text(path)
    raise ValueError(f"unsupported file type: {ext}")


def main():
    args = sys.argv[1:]
    if not args:
        print(__doc__, file=sys.stderr)
        sys.exit(2)
    path = Path(args[0]).expanduser()
    out = Path(args[args.index("--out") + 1]) if "--out" in args else None
    if not path.is_file():
        print(json.dumps({"error": "not-found", "path": str(path)}), file=sys.stderr)
        sys.exit(2)
    try:
        text = extract(path)
    except (ValueError, RuntimeError, zipfile.BadZipFile, KeyError,
            subprocess.CalledProcessError) as exc:
        print(json.dumps({"error": "extract-failed", "detail": str(exc)}), file=sys.stderr)
        sys.exit(2)
    text = re.sub(r"\n{3,}", "\n\n", text).strip() + "\n"
    if out:
        out.write_text(text)
    else:
        sys.stdout.write(text)
    summary = {"file": path.name, "chars": len(text), "words": len(text.split()),
               "lines": text.count("\n"), "empty": not text.strip()}
    print(json.dumps(summary), file=sys.stderr)


if __name__ == "__main__":
    main()
