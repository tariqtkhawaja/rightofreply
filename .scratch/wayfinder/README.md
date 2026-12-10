# Wayfinder tracker — rightofreply

Local-markdown issue tracker (no hosted tracker configured for this repo).

## Wayfinding operations

- **Map** — `.scratch/wayfinder/map.md`, label `wayfinder:map`. The single canonical artifact.
- **Tickets** — one file each under `.scratch/wayfinder/tickets/`, named `NN-<short-slug>.md`.
  The ticket's **name** is its H1 title; the filename is only an address.
- **Claim** a ticket by setting `Assignee:` to yourself in its frontmatter, *before* any work.
  An open, unassigned ticket is unclaimed.
- **Blocking** — `Blocked-by:` lines in frontmatter naming other ticket filenames.
  A ticket is unblocked when every `Blocked-by` ticket is `Status: closed`.
- **Resolve** a ticket by appending a `## Resolution` section and setting `Status: closed`,
  then appending one line to the map's **Decisions so far** (read-modify-write; other
  sessions may be editing the map concurrently).
- **Labels** — `wayfinder:map` on the map; `wayfinder:research`, `wayfinder:prototype`,
  `wayfinder:grilling`, `wayfinder:task` on tickets. The label after `wayfinder:` is the type.
