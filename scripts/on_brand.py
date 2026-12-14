#!/usr/bin/env python3
"""On Brand: keep a brand's files and check web files against its tokens.

Uses only the Python standard library (3.9+), so nothing extra is installed.

Commands:
  home                       print where brands are kept
  list                       list saved brands
  validate BRAND             check a brand folder's rules.md and tokens.json
  inventory PATH...          count the colours, fonts and font sizes used in HTML, CSS and SVG files
  check PATH... [--brand B]  check HTML, CSS and SVG files against a brand's tokens
  pointer BRAND [--project DIR] [--write]
                             show, or write, the one pointer line for CLAUDE.md and AGENTS.md

Brands live in one folder per user: ~/.on-brand/brands/<brand>/ (override with ON_BRAND_HOME).
"""
import argparse
import colorsys
import json
import os
import re
import sys
from pathlib import Path

VERSION = "0.1.2"
RULES_SECTIONS = ["## Visual", "## Image", "## Voice", "## Sources"]
WEB_SUFFIXES = {".html", ".htm", ".css", ".svg"}
GENERIC_FAMILIES = {
    "serif", "sans-serif", "monospace", "cursive", "fantasy", "system-ui", "emoji", "math",
    "fangsong", "ui-serif", "ui-sans-serif", "ui-monospace", "ui-rounded",
    "inherit", "initial", "unset", "revert", "revert-layer",
}
IGNORED_COLOURS = {"transparent", "currentcolor", "inherit", "initial", "unset", "none", "revert"}
NAMED_COLOURS = {"black": (0, 0, 0), "white": (255, 255, 255)}
OTHER_NAMED = re.compile(
    r"(?<![\w-])(red|green|blue|yellow|orange|purple|pink|gray|grey|silver|maroon|navy|teal|olive|"
    r"lime|aqua|cyan|magenta|fuchsia|brown|gold|beige|coral|crimson|indigo|ivory|khaki|lavender|"
    r"salmon|tan|tomato|turquoise|violet|wheat)(?![\w-])", re.I)
PX_PER_REM = 16.0
COLOUR_TOLERANCE = 2  # per channel, out of 255, for rounding

COLOUR_PROPS = (r"(?:color|background|background-color|border(?:-[a-z]+)*|outline(?:-color)?|fill|stroke|"
                r"stop-color|flood-color|lighting-color|caret-color|accent-color|text-decoration(?:-color)?|"
                r"column-rule(?:-color)?|box-shadow|text-shadow)")
SVG_COLOUR_ATTRS = ("fill", "stroke", "stop-color", "color", "flood-color", "lighting-color", "bgcolor")

HEX_RE = re.compile(r"#([0-9a-fA-F]{8}|[0-9a-fA-F]{6}|[0-9a-fA-F]{3,4})(?![0-9a-zA-Z])")
RGB_RE = re.compile(r"rgba?\(\s*([\d.]+%?)[\s,]+([\d.]+%?)[\s,]+([\d.]+%?)", re.I)
HSL_RE = re.compile(r"hsla?\(\s*([\d.]+)(?:deg)?[\s,]+([\d.]+)%[\s,]+([\d.]+)%", re.I)
VAR_RE = re.compile(r"var\(\s*(--[\w-]+)\s*(?:,\s*([^()]*))?\)")
CUSTOM_PROP_RE = re.compile(r"(?<![\w-])(--[\w-]+)\s*:\s*([^;}{]+)")


# ---------- where brands live ----------

def brands_home():
    return Path(os.environ.get("ON_BRAND_HOME") or Path.home() / ".on-brand") / "brands"


def brand_dir(name, home=None):
    return (Path(home) if home else brands_home()) / name


def find_pointer_brand(start):
    """Return the brand named by a pointer line in CLAUDE.md or AGENTS.md, nearest folder first."""
    pat = re.compile(r"<!-- on-brand: ([A-Za-z0-9._-]+) -->")
    here = Path(start).resolve()
    for folder in [here, *here.parents]:
        for fname in ("CLAUDE.md", "AGENTS.md"):
            f = folder / fname
            if f.is_file():
                m = pat.search(f.read_text(encoding="utf-8", errors="replace"))
                if m:
                    return m.group(1)
    return None


def pick_brand(name, home, start):
    if name:
        return name, "named"
    pointed = find_pointer_brand(start)
    if pointed:
        return pointed, "pointer line"
    root = Path(home) if home else brands_home()
    saved = sorted(p.name for p in root.iterdir() if p.is_dir()) if root.is_dir() else []
    if len(saved) == 1:
        return saved[0], "only saved brand"
    return None, ("no brands saved yet" if not saved else "several brands saved: " + ", ".join(saved))


# ---------- tokens ----------

def hex_to_rgb(h):
    h = h.lstrip("#")
    if len(h) in (3, 4):
        h = "".join(c * 2 for c in h[:3])
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def rgb_to_hex(rgb):
    return "#" + "".join("%02x" % max(0, min(255, round(c))) for c in rgb)


def token_colour(value):
    if isinstance(value, str):
        return hex_to_rgb(value) if HEX_RE.fullmatch(value) else None
    if isinstance(value, dict):
        if isinstance(value.get("hex"), str):
            return hex_to_rgb(value["hex"])
        comps = value.get("components")
        if value.get("colorSpace", "srgb") == "srgb" and isinstance(comps, list) and len(comps) >= 3:
            return tuple(round(float(c) * 255) for c in comps[:3])
    return None


def dimension_px(value):
    if isinstance(value, dict) and "value" in value:
        unit = value.get("unit")
        if unit == "px":
            return float(value["value"])
        if unit == "rem":
            return float(value["value"]) * PX_PER_REM
    return None


def load_tokens(path):
    """Read a W3C design tokens file into colours, font families and font sizes."""
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    out = {"colours": {}, "fonts": {}, "sizes": {}, "problems": []}

    def walk(node, trail, inherited):
        if not isinstance(node, dict):
            return
        typ = node.get("$type", inherited)
        if "$value" in node:
            name = ".".join(trail)
            val = node["$value"]
            if isinstance(val, str) and val.startswith("{"):
                out["problems"].append(f"{name}: references are not followed by the check; write the value itself")
                return
            if typ == "color":
                rgb = token_colour(val)
                if rgb is None:
                    out["problems"].append(f"{name}: colour value not understood")
                else:
                    out["colours"][name] = rgb
            elif typ == "fontFamily":
                names = val if isinstance(val, list) else [val]
                out["fonts"][name] = [str(n) for n in names]
            elif typ == "dimension" and trail and trail[0] in ("fontSize", "font-size"):
                px = dimension_px(val)
                if px is None:
                    out["problems"].append(f"{name}: size must be px or rem")
                else:
                    out["sizes"][name] = px
            elif typ is None:
                out["problems"].append(f"{name}: no $type on the token or its group")
            return
        for key, child in node.items():
            if not key.startswith("$"):
                walk(child, trail + [key], typ)

    walk(data, [], None)
    return out


# ---------- reading web files ----------

def blank_comments(text, suffix):
    """Replace comments with spaces, keeping line numbers."""
    def keep_lines(m):
        return re.sub(r"[^\n]", " ", m.group(0))
    text = re.sub(r"/\*.*?\*/", keep_lines, text, flags=re.S)
    if suffix != ".css":
        text = re.sub(r"<!--.*?-->", keep_lines, text, flags=re.S)
    return text


def css_regions(text, suffix):
    """Yield (offset, css_text) for the parts of a file that hold styling."""
    if suffix == ".css":
        yield 0, text
        return
    for m in re.finditer(r"<style[^>]*>(.*?)</style>", text, flags=re.S | re.I):
        yield m.start(1), m.group(1)
    for m in re.finditer(r"\sstyle\s*=\s*(\"[^\"]*\"|'[^']*')", text, flags=re.I):
        yield m.start(1) + 1, m.group(1)[1:-1]


def svg_attr_values(text, names):
    for name in names:
        for m in re.finditer(r"\s%s\s*=\s*(\"[^\"]*\"|'[^']*')" % re.escape(name), text, flags=re.I):
            yield m.start(1) + 1, m.group(1)[1:-1]


def colours_in(value):
    for m in HEX_RE.finditer(value):
        yield m.start(), m.group(0), hex_to_rgb(m.group(0))
    for m in RGB_RE.finditer(value):
        parts = []
        for p in m.groups():
            parts.append(float(p[:-1]) * 2.55 if p.endswith("%") else float(p))
        yield m.start(), m.group(0) + ")", tuple(parts)
    for m in HSL_RE.finditer(value):
        h, s, l = float(m.group(1)) % 360 / 360, float(m.group(2)) / 100, float(m.group(3)) / 100
        r, g, b = colorsys.hls_to_rgb(h, l, s)
        yield m.start(), m.group(0) + ")", (r * 255, g * 255, b * 255)
    for word, rgb in NAMED_COLOURS.items():
        for m in re.finditer(r"(?<![\w#-])%s(?![\w-])" % word, value, flags=re.I):
            yield m.start(), m.group(0), rgb
    for m in OTHER_NAMED.finditer(value):
        yield m.start(), m.group(0), None


def custom_properties(css_texts):
    """Collect every definition of each CSS custom property (--name: value) in a file."""
    found = {}
    for css in css_texts:
        for m in CUSTOM_PROP_RE.finditer(css):
            found.setdefault(m.group(1), []).append(m.group(2).strip())
    return found


def resolve_vars(value, custom, depth=5, limit=20):
    """Expand var(--name, fallback) into every value it can take: each definition, else the fallback.

    A var() with no definition and no fallback becomes empty, so it is never reported as a font or size.
    """
    out = [value]
    for _ in range(depth):
        nxt = []
        for v in out:
            m = VAR_RE.search(v)
            if not m:
                nxt.append(v)
                continue
            options = custom.get(m.group(1)) or [(m.group(2) or "").strip()]
            nxt.extend(v[:m.start()] + o + v[m.end():] for o in options)
        if nxt == out:
            break
        out = nxt[:limit]
    return out


def line_of(text, offset):
    return text.count("\n", 0, offset) + 1


def close(a, b):
    return all(abs(x - y) <= COLOUR_TOLERANCE for x, y in zip(a, b))


EMPTY_TOKENS = {"colours": {}, "fonts": {}, "sizes": {}, "problems": []}


def inventory(paths):
    """Count every colour, font and font size found, by checking against an empty brand that allows everything."""
    counts = {"colour": {}, "font": {}, "size": {}}
    for f in web_files(paths):
        for i in check_file(f, EMPTY_TOKENS, report_all=True):
            key = i["value"]
            entry = counts[i["kind"]].setdefault(key, {"count": 0, "files": set()})
            entry["count"] += 1
            entry["files"].add(str(f))
    return {k: sorted(({"value": v, "count": e["count"], "files": sorted(e["files"])} for v, e in d.items()),
                      key=lambda x: -x["count"]) for k, d in counts.items()}


def check_file(path, tokens, report_all=False):
    path = Path(path)
    suffix = path.suffix.lower()
    raw = path.read_text(encoding="utf-8", errors="replace")
    text = blank_comments(raw, suffix)
    issues = []
    allowed_fonts = {n.lower() for names in tokens["fonts"].values() for n in names}
    seen = set()

    def flag(offset, kind, found, why, value=None):
        if report_all:
            issues.append({"kind": kind, "value": value or found})
            return
        key = (line_of(text, offset), kind, found.lower())
        if key not in seen:
            seen.add(key)
            issues.append({"file": str(path), "line": key[0], "kind": kind, "found": found, "why": why})

    def check_colour_value(base, value):
        for off, found, rgb in colours_in(value):
            if report_all:
                flag(base + off, "colour", found, "", rgb_to_hex(rgb) if rgb else found.lower())
            elif rgb is None:
                flag(base + off, "colour", found, "named colour; use the brand's hex value instead")
            elif tokens["colours"] and not any(close(rgb, c) for c in tokens["colours"].values()):
                flag(base + off, "colour", found, "not in the brand palette (%s)" % rgb_to_hex(rgb))

    regions = list(css_regions(text, suffix))
    custom = custom_properties(css for _, css in regions)
    for base, css in regions:
        for m in re.finditer(r"(?<![\w-])%s\s*:\s*([^;}{]+)" % COLOUR_PROPS, css, flags=re.I):
            check_colour_value(base + m.start(1), m.group(1))
        for m in re.finditer(r"(?<![\w-])--[\w-]+\s*:\s*([^;}{]+)", css):
            check_colour_value(base + m.start(1), m.group(1))
        for m in re.finditer(r"(?<![\w-])font-family\s*:\s*([^;}{]+)", css, flags=re.I):
            for value in resolve_vars(m.group(1), custom):
                check_fonts(base + m.start(1), value, allowed_fonts, flag, report_all)
        for m in re.finditer(r"(?<![\w-])font-size\s*:\s*([^;}{]+)", css, flags=re.I):
            for value in resolve_vars(m.group(1), custom):
                size = re.match(r"\s*([\d.]+)(px|rem)\b", value, flags=re.I)
                if size:
                    px = float(size.group(1)) * (PX_PER_REM if size.group(2).lower() == "rem" else 1)
                    check_size(base + m.start(1), size.group(1) + size.group(2), px, tokens, flag, report_all)

    if suffix in (".svg", ".html", ".htm"):
        for base, value in svg_attr_values(text, SVG_COLOUR_ATTRS):
            if value.strip().lower() not in IGNORED_COLOURS and not value.strip().startswith("url("):
                check_colour_value(base, value)
        for base, value in svg_attr_values(text, ["font-family"]):
            check_fonts(base, value, allowed_fonts, flag, report_all)
        for base, value in svg_attr_values(text, ["font-size"]):
            m = re.fullmatch(r"\s*([\d.]+)(px|rem)?\s*", value, flags=re.I)
            if m:
                px = float(m.group(1)) * (PX_PER_REM if (m.group(2) or "").lower() == "rem" else 1)
                check_size(base, value.strip(), px, tokens, flag, report_all)
    return issues


def check_fonts(offset, value, allowed, flag, report_all=False):
    if not allowed and not report_all:
        return
    for part in value.split(","):
        name = part.strip().strip("'\"").strip()
        if name.lower().startswith("var("):
            continue
        if name and name.lower() not in GENERIC_FAMILIES and name.lower() not in allowed:
            flag(offset, "font", name, "font not in the brand's type", name)


def check_size(offset, found, px, tokens, flag, report_all=False):
    if report_all:
        flag(offset, "size", found, "", "%gpx" % px)
        return
    if tokens["sizes"] and not any(abs(px - s) < 0.01 for s in tokens["sizes"].values()):
        flag(offset, "size", found, "font size not in the brand's type scale")


def web_files(paths):
    for p in paths:
        p = Path(p)
        if p.is_dir():
            for f in sorted(p.rglob("*")):
                if f.is_file() and f.suffix.lower() in WEB_SUFFIXES and ".git" not in f.parts:
                    yield f
        elif p.is_file() and p.suffix.lower() in WEB_SUFFIXES:
            yield p


# ---------- brand folder checks ----------

def validate(folder):
    folder = Path(folder)
    problems = []
    rules = folder / "rules.md"
    tokens = folder / "tokens.json"
    if not rules.is_file():
        problems.append("rules.md is missing")
    else:
        body = rules.read_text(encoding="utf-8")
        for section in RULES_SECTIONS:
            if not re.search(r"^%s\b" % re.escape(section), body, flags=re.M):
                problems.append("rules.md has no '%s' section" % section)
    if not tokens.is_file():
        problems.append("tokens.json is missing")
    else:
        try:
            t = load_tokens(tokens)
        except (ValueError, OSError) as e:
            problems.append("tokens.json can't be read: %s" % e)
        else:
            problems += ["tokens.json: " + p for p in t["problems"]]
            if not t["colours"]:
                problems.append("tokens.json has no colours")
            if not t["fonts"]:
                problems.append("tokens.json has no font families")
            if not t["sizes"]:
                problems.append("tokens.json has no fontSize group")
    return problems


def pointer_line(brand, home=None):
    folder = brand_dir(brand, home)
    return ("<!-- on-brand: %s --> For visual, image and writing work here, follow the %s brand: "
            "%s/rules.md (rules) and %s/tokens.json (exact values)." % (brand, brand, folder, folder))


def write_pointer(brand, project, home=None):
    line = pointer_line(brand, home)
    changed = []
    for fname in ("CLAUDE.md", "AGENTS.md"):
        f = Path(project) / fname
        body = f.read_text(encoding="utf-8") if f.is_file() else ""
        if re.search(r"^<!-- on-brand: .*$", body, flags=re.M):
            new = re.sub(r"^<!-- on-brand: .*$", line.replace("\\", "\\\\"), body, count=1, flags=re.M)
        else:
            new = body + ("" if body.endswith("\n") or not body else "\n") + line + "\n"
        if new != body:
            f.write_text(new, encoding="utf-8")
            changed.append(str(f))
    return changed


# ---------- command line ----------

def main(argv=None):
    ap = argparse.ArgumentParser(prog="on_brand", description="On Brand " + VERSION)
    ap.add_argument("--home", help="brands folder (default ~/.on-brand/brands)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("home")
    sub.add_parser("list")
    v = sub.add_parser("validate")
    v.add_argument("brand", help="brand name or folder")
    inv = sub.add_parser("inventory")
    inv.add_argument("paths", nargs="+")
    c = sub.add_parser("check")
    c.add_argument("paths", nargs="+")
    c.add_argument("--brand")
    c.add_argument("--json", action="store_true")
    p = sub.add_parser("pointer")
    p.add_argument("brand")
    p.add_argument("--project", default=".")
    p.add_argument("--write", action="store_true", help="write the line (only on the user's yes)")
    a = ap.parse_args(argv)
    home = Path(a.home) if a.home else brands_home()

    if a.cmd == "home":
        print(home)
        return 0
    if a.cmd == "list":
        names = sorted(p.name for p in home.iterdir() if p.is_dir()) if home.is_dir() else []
        print("\n".join(names) if names else "No brands saved yet in %s" % home)
        return 0
    if a.cmd == "validate":
        folder = Path(a.brand) if Path(a.brand).is_dir() else home / a.brand
        problems = validate(folder)
        if problems:
            print("Brand files need work (%s):" % folder)
            print("\n".join("- " + x for x in problems))
            return 1
        print("Brand files are complete: %s" % folder)
        return 0
    if a.cmd == "inventory":
        print(json.dumps(inventory(a.paths), indent=2))
        return 0
    if a.cmd == "pointer":
        if a.write:
            changed = write_pointer(a.brand, a.project, home)
            print("Wrote the pointer line in: " + (", ".join(changed) if changed else "nothing (already there)"))
        else:
            print(pointer_line(a.brand, home))
        return 0
    if a.cmd == "check":
        files = list(web_files(a.paths))
        if not files:
            msg = "Nothing to check: no HTML, CSS or SVG files found at %s." % ", ".join(a.paths)
            print(json.dumps({"error": msg, "files": 0}, indent=2) if a.json else msg)
            return 2
        name, how = pick_brand(a.brand, home, Path(a.paths[0]).parent if Path(a.paths[0]).is_file() else a.paths[0])
        if not name:
            print("No brand to check against: %s. Name one with --brand." % how)
            return 2
        tokens_file = home / name / "tokens.json"
        if not tokens_file.is_file():
            print("Brand '%s' has no tokens.json in %s" % (name, home / name))
            return 2
        tokens = load_tokens(tokens_file)
        issues = [i for f in files for i in check_file(f, tokens)]
        if a.json:
            print(json.dumps({"brand": name, "chosen_by": how, "files": len(files), "issues": issues}, indent=2))
        else:
            print("Checked %d file(s) against %s (%s)." % (len(files), name, how))
            if not issues:
                print("Nothing off-brand found in colours, fonts or font sizes.")
            for i in issues:
                print("- %s:%d %s %s: %s" % (i["file"], i["line"], i["kind"], i["found"], i["why"]))
            print("Code checks colours, fonts and font sizes only. Images, light, layout and voice are not checked here.")
        return 1 if issues else 0
    return 2


if __name__ == "__main__":
    sys.exit(main())
