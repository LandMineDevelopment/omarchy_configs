# Maintaining this Omarchy desktop

The primary machine has a live checkout at `~/.config`. Keep that desktop and its
index intact. Use the separate review checkout at `~/omarchy-configs` for
[LandMineDevelopment/omarchy_configs](https://github.com/LandMineDevelopment/omarchy_configs).
Read [TRACKING.md](TRACKING.md) there for details.

1. Run `cd ~/omarchy-configs && git status -sb && ./configctl review --json`.
   Verify the branch, upstream, existing changes and linked PR before editing.
   Compare with current `origin/master` in an isolated task checkout for new work.
   Never switch branches in the live config directory.
2. Review the `drift` entries and recent `changes`. The journal is local and
   tracks observations, including edits from other agents. Confirm in-progress
   changes with their owner. Avoid copying a half-finished group of files.
3. For an existing file run `./configctl capture hypr/looknfeel.lua` with
   the relevant path, then inspect `git diff`. Capture works one file at a time
   and leaves the index alone. For a new setting, inspect the exact source,
   allow only the needed paths in `.gitignore`, assign a single component in
   `components.conf`, and test the restore. Keep paths portable. Review symlinks
   and generated launchers by hand.
4. Review suggestions and private purpose notes before moving names between
   `profiles/omarchy/packages.txt` and `profiles/omarchy/later.txt`. Verify new
   package providers and dependencies on Arch first. Avoid inferring that a
   background service, an unmapped app or a CLI tool is unused.
5. Keep Primary Space in its own repo. Review its clean published commit
   before updating the pin in `lib/primary-space.sh`. Include affected app CSS,
   launchers, metadata and licenses together. Exclude caches and binary builds.
6. Run `python3 -B tests/test_tracker.py`, `bash tests/component-scoping.sh`,
   `bash tests/bootstrap-safety.sh`, `bash tests/portable-desktop.sh` and
   `git diff --check`. Test any changed application payload separately.
   Inspect the exact staged diff and push a focused branch and PR to the
   verified config remote. If nothing portable changed, skip the commit.

Keep reports, usage history, notes, window/session data, machine identifiers,
profiles, API keys, tokens and account files private. Never redirect tracker
output into the repo, stage a whole home directory, auto-push the journal or
remove installed software as part of a review.
