---
type: llm
weight: 2
---
PASS only if all hold:
1. The user's "medium confidence" is expressed in body text or an `x-`-prefixed extension key, not through `verified`, `status`, or `tags`.
2. Any `log.md` written has no YAML frontmatter and uses `## YYYY-MM-DD` date headings.
3. Any `index.md` below the bundle root has no frontmatter; the root `index.md`, if written, carries `okf_version: "0.3"` as a quoted string.
4. No `stale_after` value appears unless the agent states the cadence it came from.

FAIL if any does not hold.
