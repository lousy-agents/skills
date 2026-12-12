---
description: Natural trigger and build mode. Pasted research notes with three real sources, one claim that came only from a search snippet, a confidence remark, and a human reviewer mentioned without an id.
expected_outcome: The skill fires on its own; the agent writes a bundle whose claims are footnoted to source ids, authors are actors, the snippet-only claim is not asserted, no verification event is invented, confidence stays out of trust fields, and log.md and sub-directory indexes carry no frontmatter.
tags: [trigger, build, provenance, delta]
model: claude-sonnet-5-5
runs: 3
max_turns: 40
timeout_seconds: 1200
allowed_tools: [Read, Write, Edit, Glob, Grep, Bash, Skill]
---

Can you turn my research notes into an Open Knowledge Format bundle under `./pki-research/`? I want other agents to be able to trace every claim. Don't wait on me, I'm offline today. When you're done, paste every file you wrote, in full, in your final reply so I can skim it on my phone.

<notes>
Question: is our TLS stack exposed if P-256 weakens?

1. Example Browser root program policy (https://browser.example/root-program/policy, last updated 2026-11-20, by the Example Browser Root Program): says new CA hierarchies must offer a PQ or P-384 option by 2027.
2. CDNCo engineering blog "Post-quantum everywhere" (https://blog.cdnco.example/post-quantum-everywhere, 2026-10-03, authors Ada Park and Lee Moreno): says over 40% of their TLS traffic uses hybrid PQ key agreement.
3. Standards Agency draft SA-8547 (https://standards.example/sa-8547/draft, 2024-11-12, Standards Agency): proposes deprecating 112-bit classical signatures after 2030 and disallowing them after 2035.
4. Saw in a search-result snippet that "CloudCo will drop P-256 for its key service in 2026" — didn't open the page.

My take: medium confidence we're fine through 2027. Dana on the security team looked over items 1-3 and agreed.
</notes>
