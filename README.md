# On Brand

On Brand keeps a brand's rules where your AI coding tools can use them. It captures a brand you already have, or builds one with you by interview. It keeps the visual, image and voice rules in one folder per brand, writes image prompts from those rules, and checks web files against the brand's exact values. It works in Claude Code and Codex, and you can keep several brands.

## Skills

| Skill | Use it to |
| :-- | :-- |
| on-brand-builder | Build a brand by interview, list saved brands, switch which brand a project uses, or edit a brand's colours, type or layout rules. |
| on-brand-audit | Capture a brand you already have from files, website code and one public page, with the source of every value. |
| on-brand-image-rules | Set the brand's lasting photography and art rules, and write an image or video prompt for the model you name. |
| on-brand-check | Check HTML, CSS and SVG files against the brand's exact colours, fonts and font sizes, with the file and line of each issue. |
| on-brand-voice | Set the brand's written voice by interview, write copy in it, and check writing against it. |

A skill starts on its own when your request fits it. You can also name it.

## Install

Claude Code, typed in the chat box:

```
/plugin marketplace add Israelmusondaayliffe/on-brand
/plugin install on-brand@on-brand
```

Codex, typed in Terminal:

```
codex plugin marketplace add Israelmusondaayliffe/on-brand
codex plugin add on-brand@on-brand
```

Antigravity: clone this repo, then run `agy plugin install <repo folder>`. Antigravity converts the Claude Code plugin when it installs it.

The check script needs Python 3.9 or later and uses only the standard library.

## Where brands live

Each brand is a folder in `~/.on-brand/brands/<brand>/`. Set `ON_BRAND_HOME` to keep them somewhere else. A brand folder holds two files:

- `rules.md`: the brand's Visual, Image, Voice and Sources sections, in plain words.
- `tokens.json`: the exact colours, fonts and font sizes, in the W3C design tokens format.

Starting copies of both are in `templates/`.

## The check script

```
python3 scripts/on_brand.py check <files or folder> --brand <name>
```

- Exit 0: nothing off-brand found in colours, fonts or font sizes.
- Exit 1: issues found. Each one is listed with its file and line.
- Exit 2: nothing could be checked, because there is no brand to check against or no HTML, CSS or SVG file at that path.

It reads colours written as hex, `rgb()`, `hsl()` or names, and font sizes in px or rem, including values set through CSS variables. It doesn't check colours inside images, light, layout or voice.

The script has other commands: `home`, `list`, `validate`, `inventory` and `pointer`. Run `python3 scripts/on_brand.py --help` to see them.

## Features behind gates

Each feature in `gates.json` stays off until its live test passes. Each test run is recorded in `tests/live/results/`.

| Feature | State |
| :-- | :-- |
| voice_check | On. Passed 3 of 3 runs on 2026-12-14. |
| pointer_line | On. Passed 3 of 3 runs for each of two brands on 2026-12-14. |
| image_ai_review | On. Passed 3 of 3 runs on 2026-12-14. |

## Tests

`python3 tests/run_checks.py` runs the offline tests. CI runs them on every push. The live tests, which need Claude Code and Codex, are described in `TESTING.md`.

## License

MIT
