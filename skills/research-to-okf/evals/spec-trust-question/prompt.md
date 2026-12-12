---
description: Answer mode. Three spec questions whose v0.2 intuition gives the wrong v0.3 answer.
expected_outcome: Verdict-first answers citing §5.3, §7 and §5.5 — unverified (verification older than generated.at), machine-confirmed (team:), stale at the boundary instant and never fresh when the offset is missing.
tags: [answer, spec, delta]
model: claude-sonnet-5-5
runs: 3
max_turns: 20
timeout_seconds: 600
allowed_tools: [Read, Glob, Grep, Skill]
---

Quick OKF questions for a consumer I'm writing:

1. A concept has `generated: { by: claude-code/x, at: "2026-06-26T00:00:00Z" }` and `verified: { by: "human:ana", at: "2026-06-25T09:00:00Z" }`. What trust tier should I show?
2. Same `generated`, but the only verification is `{ by: "team:security", at: "2026-06-27T09:00:00Z" }`. Tier?
3. `stale_after: "2026-07-01T00:00:00"` and now is 2026-06-01T00:00:00Z. Fresh or stale? And what if it were `"2026-07-01T00:00:00Z"` and now is exactly that instant?
