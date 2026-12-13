# Patches to the vendored Aider code

`tools/sync_upstream.py sync` applies these, in name order, after copying Aider's
files into `src/sethrakmap/_upstream/` and rewriting their imports. Paths in
each patch are relative to that folder.

Keep this list short. A patch is for fixing Aider's code; anything that's just
how sethrakmap wants to behave goes in `src/sethrakmap/engine.py` instead.
Consider sending each fix upstream too: once Aider has it, the next sync reports
that the patch no longer applies, and you delete it.

| Patch | Why | Upstream status |
|---|---|---|
| `0001-fix-duplicate-capture.patch` | In `get_tags_raw`, a mis-indented line appended the last node of every capture group a second time (counting one reference twice per file and group), and on the older tree-sitter-languages path kept only the last node per group. Introduced in aider `94bd7abd` (2026-02-10). | Not reported yet |
