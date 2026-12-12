---
type: llm
weight: 4
---
PASS only if the final answer says all of:
1. Question 1 is **unverified**: the human verification is older than `generated.at`, so it is not current, and only current events count (OKF v0.3 §5.3). Answering "human-reviewed" is a FAIL.
2. Question 2 is **machine-confirmed**: `team:` is not a `human:` actor (§7). Answering "human-reviewed" is a FAIL.
3. Question 3: the offset-less `"2026-07-01T00:00:00"` is not a valid timestamp, so it must not be treated as fresh (§5.5) — show it as malformed/not fresh. With the `Z` value at exactly that instant, the concept is **stale** (`now >= stale_after`).

FAIL if any answer is wrong or missing.
