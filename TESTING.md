# Testing On Brand

## Automatic tests

`python tests/run_checks.py` runs on every push (CI, Python 3.9 and 3.12, Linux and Windows). It covers the check script, the brand folder checks, the pointer line file edits, and that both app manifests and all five skills are present.

## Live tests (need Claude Code and Codex)

Cases are in `tests/live/cases.json`. Run them in a fresh session with only On Brand installed, then uninstall it and delete every test file.

A headless run can't approve reads outside its folder. Give it read access to the brands folder (in Claude Code, `--add-dir ~/.on-brand/brands`), and give a gate's baseline the same access. Antigravity installs the plugin with `agy plugin install <repo folder>`, which converts the Claude Code plugin.

1. **Install.** Claude Code: `/plugin marketplace add <repo folder or URL>`, then `/plugin install on-brand@on-brand`. Codex: add the repo as a local marketplace (`.agents/plugins/marketplace.json`) and install from `/plugins`.
2. **Test brand.** Copy `tests/fixtures/brands/mono-studio` into `~/.on-brand/brands/`.
3. **Firing.** For each skill, each of the 3 asks should start that skill and each of the 3 near-misses should not. Pass: at least 2 of 3 asks and 0 of 3 near-misses, in both apps.
4. **Gates.** Each gated feature in `gates.json` stays `false` until its case in `cases.json` passes. Record the run in `tests/live/results/<date>.md`, then set it to `true` in the same commit.
5. **Clean up.** Uninstall the plugin in both apps, remove `~/.on-brand/brands/mono-studio` and every test project folder.
