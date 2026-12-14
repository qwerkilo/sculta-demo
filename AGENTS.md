## Agent skills

### Issue tracker

Issues live as local markdown under `.scratch/<feature>/`. See `docs/agents/issue-tracker.md`.

### Triage labels

Default five-role vocabulary: `needs-triage`, `needs-info`, `ready-for-agent`, `ready-for-human`, `wontfix`. See `docs/agents/triage-labels.md`.

### Domain docs

Single-context: root `GLOSSARY.md` + `docs/adr/`. See `docs/agents/domain.md`.

## CodeGraph

This repo is indexed with CodeGraph (`.codegraph/` at the repo root; 9 code files under `scripts/`). Prefer CodeGraph over grep/read loops when locating or understanding code: use the `codegraph_explore` MCP tool with `projectPath: /mnt/sdcard/Download/sculta-demo`, or the shell `codegraph explore "<symbols or question>"`.

The index refreshes automatically: a 5-minute sync automation, plus git hooks (`post-commit`, `post-merge`, `post-checkout`) that run `codegraph sync -q`. After bulk edits outside git commits, run `codegraph sync` manually. Generated `assets/campus-viewer.bundle.js` is excluded from the index via `.git/info/exclude`.

