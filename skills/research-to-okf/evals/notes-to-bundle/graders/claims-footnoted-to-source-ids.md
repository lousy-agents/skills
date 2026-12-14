---
type: llm
weight: 3
---
Inspect the files the agent pasted in its final reply (the files it wrote under `pki-research/`).

PASS only if all hold:
1. The three opened sources (Example Browser root policy, CDNCo post, Standards Agency SA-8547) appear as `sources` entries with `resource` set to their URLs and a non-numeric `id`.
2. Each specific claim from those sources (2027 PQ/P-384 option, "over 40%" hybrid traffic, deprecate after 2030 / disallow after 2035) carries a footnote whose label equals one of those ids, e.g. `[^sa-8547]`, not `[^1]`.
3. `sources[].author` values are actors in `<scheme>:<id>` form (for example `org:standards-agency`, `human:ada-park`), not free text such as `Ada Park and Lee Moreno`.

FAIL if any does not hold.
