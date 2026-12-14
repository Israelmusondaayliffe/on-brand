#!/usr/bin/env python3
"""Tests for scripts/on_brand.py. Standard library only. Run: python tests/run_checks.py"""
import contextlib
import io
import json
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import on_brand  # noqa: E402

FIX = ROOT / "tests" / "fixtures"
HOME = FIX / "brands"
WORK = FIX / "work"
results = []


def test(name, ok, detail=""):
    results.append((name, ok, detail))


# 1. Planted errors are all caught, and clean files raise nothing.
tokens = on_brand.load_tokens(HOME / "mono-studio" / "tokens.json")
expected = json.loads((ROOT / "tests" / "expected.json").read_text())
for fname, want in expected.items():
    got = sorted((i["kind"], i["found"]) for i in on_brand.check_file(WORK / fname, tokens))
    want = sorted(tuple(x) for x in want)
    test("check " + fname, got == want, "" if got == want else "got %s, wanted %s" % (got, want))

# 1b. Inventory counts every value, including ones the brand allows.
inv = on_brand.inventory([WORK])
test("inventory colours", any(c["value"] == "#000000" and c["count"] >= 4 for c in inv["colour"]))
test("inventory fonts", {f["value"] for f in inv["font"]} >= {"Inter", "Comic Sans MS", "Georgia", "Papyrus"})
test("inventory sizes", {s["value"] for s in inv["size"]} >= {"16px", "32px", "13px", "11px"}, str(inv["size"]))

# 2. The fixture brand and the templates have every section and token group.
test("validate fixture brand", on_brand.validate(HOME / "mono-studio") == [], str(on_brand.validate(HOME / "mono-studio")))
test("validate templates", on_brand.validate(ROOT / "templates") == [], str(on_brand.validate(ROOT / "templates")))
test("validate live test brand", on_brand.validate(ROOT / "tests" / "live" / "brands" / "night-market") == [], str(on_brand.validate(ROOT / "tests" / "live" / "brands" / "night-market")))

with tempfile.TemporaryDirectory() as tmp:
    tmp = Path(tmp)
    # 3. A brand missing parts is reported, not passed.
    broken = tmp / "broken"
    broken.mkdir()
    (broken / "rules.md").write_text("# Broken\n\n## Visual\n")
    (broken / "tokens.json").write_text('{"color": {"ink": {"$value": "#000000"}}}')
    probs = on_brand.validate(broken)
    test("validate catches gaps", len(probs) >= 5, str(probs))

    # 4. Pointer line: written once into both files, replaced not duplicated, and found again.
    proj = tmp / "project"
    (proj / "sub").mkdir(parents=True)
    (proj / "CLAUDE.md").write_text("# Project rules\n")
    on_brand.write_pointer("mono-studio", proj, HOME)
    on_brand.write_pointer("mono-studio", proj, HOME)
    on_brand.write_pointer("other-brand", proj, HOME)
    claude = (proj / "CLAUDE.md").read_text()
    test("pointer written to both files", (proj / "AGENTS.md").is_file() and "# Project rules" in claude)
    test("pointer replaced, not duplicated", claude.count("<!-- on-brand:") == 1 and "other-brand" in claude, claude)
    test("pointer found from a subfolder", on_brand.find_pointer_brand(proj / "sub") == "other-brand")

    # 5. Brand choice: named wins, one saved brand is used, several saved needs a name.
    test("named brand wins", on_brand.pick_brand("x", HOME, tmp)[0] == "x")
    test("only saved brand used", on_brand.pick_brand(None, HOME, tmp)[0] == "mono-studio")
    many = tmp / "many"
    for n in ("a", "b"):
        (many / n).mkdir(parents=True)
    test("several brands need a name", on_brand.pick_brand(None, many, tmp)[0] is None)

    # 6. The command line exits 1 on issues and 0 when clean.
    with contextlib.redirect_stdout(io.StringIO()):
        clean_rc = on_brand.main(["--home", str(HOME), "check", str(WORK / "clean.css"), "--brand", "mono-studio"])
        planted_rc = on_brand.main(["--home", str(HOME), "check", str(WORK), "--brand", "mono-studio", "--json"])
        missing_rc = on_brand.main(["--home", str(HOME), "check", str(tmp / "missing.html"), "--brand", "mono-studio"])
        (tmp / "empty").mkdir()
        empty_rc = on_brand.main(["--home", str(HOME), "check", str(tmp / "empty"), "--brand", "mono-studio"])
    test("cli clean exit 0", clean_rc == 0)
    test("cli planted exit 1", planted_rc == 1)
    test("cli missing file exit 2", missing_rc == 2)
    test("cli folder with no web files exit 2", empty_rc == 2)

# 7. Plugin files: both manifests agree, every skill has a SKILL.md with name and description.
cl = json.loads((ROOT / ".claude-plugin" / "plugin.json").read_text())
cx = json.loads((ROOT / ".codex-plugin" / "plugin.json").read_text())
test("manifests agree", cl["name"] == cx["name"] == "on-brand" and cl["version"] == cx["version"] == on_brand.VERSION)
skills = sorted(p.name for p in (ROOT / "skills").iterdir() if p.is_dir())
test("five skills", skills == ["on-brand-audit", "on-brand-builder", "on-brand-check", "on-brand-image-rules", "on-brand-voice"], str(skills))
for s in skills:
    body = (ROOT / "skills" / s / "SKILL.md").read_text()
    head = body.split("---")[1] if body.startswith("---") else ""
    test("skill %s front matter" % s, ("name: %s" % s) in head and "description:" in head)
    test("skill %s codex card" % s, (ROOT / "skills" / s / "agents" / "openai.yaml").is_file())

# 8. Gated features stay off until their test passes.
gates = json.loads((ROOT / "gates.json").read_text())
test("gates listed", {"image_ai_review", "voice_check", "pointer_line"} <= set(gates))

failed = [r for r in results if not r[1]]
for name, ok, detail in results:
    print(("PASS " if ok else "FAIL ") + name + ("" if ok or not detail else "\n     " + detail))
print("\n%d/%d passed" % (len(results) - len(failed), len(results)))
sys.exit(1 if failed else 0)
