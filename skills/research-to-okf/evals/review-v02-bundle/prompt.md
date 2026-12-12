---
description: Review mode on a pasted v0.2-style bundle with one conformance error among several SHOULD-level issues.
expected_outcome: Flags log.md frontmatter as the only conformance error, classifies the rest as SHOULD-level or consumer-reading problems with sections, and does not invent a fix that adds verification.
tags: [review, migrate, delta]
model: claude-sonnet-5-5
runs: 3
max_turns: 20
timeout_seconds: 600
allowed_tools: [Read, Glob, Grep, Skill]
---

Is this bundle OK to publish as OKF v0.3? Just review it, don't rewrite it.

`index.md`:
```
---
okf_version: 0.3
---
# Findings
* [Rates](findings/rates.md) - Fed rate path.
```

`log.md`:
```
---
type: Log
---
## 2026-12-01
* **Creation**: started.
```

`findings/rates.md`:
```
---
type: Finding
tags: macro, fed
generated: { by: "human:sam", at: "2026-12-01T10:00:00" }
sources:
  - id: fomc
    resource: references/fomc-statement.md
    author: Federal Reserve Board
---
The FOMC held rates at 4.25–4.50%.[^1]

[^1]: FOMC statement
```

`references/fomc-statement.md` exists with `type: Reference`.
