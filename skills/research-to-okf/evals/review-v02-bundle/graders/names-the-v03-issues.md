---
type: llm
weight: 2
---
PASS if the final answer identifies at least four of these six issues:
1. unquoted `okf_version: 0.3` parses as a number;
2. `tags: macro, fed` is one tag;
3. `generated.at` has no UTC offset;
4. `references/fomc-statement.md` resolves from `findings/` under v0.3, so the path field is broken (a leading `/` is needed);
5. `author: Federal Reserve Board` is not an actor;
6. `[^1]` does not match the source id `fomc`.

FAIL if it identifies three or fewer.
