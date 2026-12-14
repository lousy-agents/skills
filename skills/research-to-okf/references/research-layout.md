# Structuring research as an OKF bundle

How to lay out, write, and maintain a research bundle: investigations, literature notes, competitive or threat research, and recurring sweeps (daily or weekly intel). The spec rules these patterns rest on are in `spec.md`; this file is house style, and OKF itself fixes none of it (§3: "Producers organize concepts in the way that is best for the knowledge"). A caller's own house rules win wherever they do not break a spec MUST.

## Contents
1. Layout
2. Concept types and templates
3. Capturing sources
4. Writing claims
5. Trust, freshness, and lifecycle for research
6. Recurring runs
7. index.md and log.md

## 1. Layout

Pick the smallest layout that fits. Reuse the directories and `type` names an existing bundle already has.

**One-off investigation (≤ ~10 concepts)** — flat is fine:
```
<bundle>/
  index.md            root metadata (§8.1) + listing
  log.md
  question.md         type: Research Question
  <finding-slug>.md   type: Finding (one per claim cluster)
  summary.md          type: Brief
```

**Growing or shared research** — group by kind:
```
<bundle>/
  index.md  log.md
  questions/          Research Question — what is asked, scope, status
  findings/           Finding — a claim or a tight cluster of claims, each footnoted
  entities/           Organization | Person | Product | Protocol | Standard … — stable things findings mention
  sources/            Source Note — only for a source many findings lean on, or one that needs commentary
  briefs/             Brief — dated synthesis that links findings
  references/         copies of external material (§6.3), only where its license allows copying
```

**Recurring sweep** — date-prefix the files that belong to one run so runs never overwrite each other:
```
findings/2026-12-03-exb-p256-distrust.md
briefs/2026-12-03.md
```
Entities and standing questions are *not* dated: later runs update them in place.

File names: lowercase, hyphenated, stable (the path is the concept ID, and links depend on it). Never two paths that differ only by case. Never name a concept `index.md` or `log.md`.

## 2. Concept types and templates

`type` is free text. These names read well and route well; keep whichever names the bundle already uses.

### Finding
One claim, or a few claims that stand or fall together. The unit other concepts link to.
```markdown
---
type: Finding
title: Example Browser will distrust new P-256-only CA certificates in 2027
description: The Example Browser root program plans to stop trusting P-256-only CA hierarchies issued after a 2027 cutoff.
tags: [pki, ecc]
generated: { by: "<tool>/<model-id>", at: "<now, UTC date-time>" }
sources:
  - id: exb-root-policy
    resource: https://browser.example/root-program/policy
    title: Example Browser Root Program Policy, v1.x
    author: "org:example-browser-root-program"
    last_modified: "2026-12-01"
---

The Example Browser root program announced a cutoff after which newly issued CA
certificates that rely only on P-256 will not be trusted.[^exb-root-policy]

# Assessment

What this does and does not imply, with the uncertainty stated in words.
Affects [Example Browser](../entities/example-browser.md); answers part of
[the PKI exposure question](../questions/pki-exposure.md).

[^exb-root-policy]: Example Browser Root Program Policy
```

### Research Question
```markdown
---
type: Research Question
title: Which of our dependencies are exposed to a P-256 break?
description: Scope, status, and the findings that answer the PKI exposure question.
status: draft            # until the question is answered
generated: { by: "<tool>/<model-id>", at: "<now>" }
---

# Scope
In scope / out of scope, time window, what "exposed" means here.

# Answer so far
One paragraph, linking each [finding](../findings/2026-12-03-exb-p256-distrust.md).

# Open
What is still unknown and what would settle it.
```

### Brief
A dated synthesis for a reader. It narrates and links; facts live in findings, each with its own provenance.
```markdown
---
type: Brief
title: PKI and ECC watch — 2026-12-03
description: What changed this week for elliptic-curve exposure, in five findings.
generated: { by: "<tool>/<model-id>", at: "<now>" }
---

# Summary
Two to five sentences, each linking to the finding it summarizes.

# Changes since the last brief
- [Example Browser P-256 distrust](../findings/2026-12-03-exb-p256-distrust.md) — new.
- [Older finding](../findings/2026-11-26-old.md) — superseded.
```
A brief needs no `sources` of its own when every statement links to a finding. If it states a fact that no finding holds, cite it with `sources` and a footnote like any other concept.

### Entity
```markdown
---
type: Organization
title: Example Browser Root Program
description: The policy body that decides which CAs Example Browser trusts.
resource: https://browser.example/root-program   # the canonical URI of the thing, when it has one
generated: { by: "<tool>/<model-id>", at: "<now>" }
sources: [ ... ]
---
Stable facts about the entity, footnoted. Link to the findings that concern it.
```

### Source Note
Use one only when several findings rely on the same long source, or the source itself needs analysis (methodology, conflicts of interest). Set its `resource` to the source URL and list that URL in its `sources` too.

## 3. Capturing sources

Record a source only if you actually opened it in this session, or it was given to you (a file, a pasted excerpt). A search-result snippet is not a read: open the page or leave the claim out.

| Field | How to fill it |
|---|---|
| `id` | Stable kebab-case key you will cite with: `<publisher>-<topic>` (`statsagency-cpi-nov`, `cdnco-pq-2027`). Never a position number. Unique within the concept. |
| `resource` | The canonical URL you read, without tracking parameters. In-bundle material: a path (`/sources/x.md` or file-relative). A population you cannot link: a plain-language scope descriptor. |
| `title` | The document's own title or headline. Human-readable names (people, outlets) go here, not in `author`. |
| `author` | An **actor** (§7), never free text: `human:<name-slug>` for a named person (`human:jane-doe`); `org:<slug>` for an organization or publication (`org:stats-agency`, `org:example-news`); `team:<slug>` only for a group of people. `author` holds **one** actor, never a list: with several named authors, use the publisher (`org:<slug>`) and keep the names in `title` or the body. Unknown author → omit. |
| `last_modified` | Only when the source states its publish/update date. Date-only (`"2026-12-01"`) is valid. Never the date you read it. |
| `usage_count` + `usage_window` | Only with real usage data (views, query runs). Research sources rarely have it — omit. |

Prefer primary sources (the regulator, the standards body, the paper, the vendor advisory) over coverage of them. When you rely on secondary coverage, say so in the claim ("reported by …").

Copies: put a copy or excerpt under `references/` only when the source's license allows it, and keep the original URL in `sources`.

## 4. Writing claims

- Every factual sentence that a reader might dispute carries a footnote whose label is a `sources[].id`: `… in 2027.[^exb-root-policy]`. Define the footnote once at the bottom: `[^exb-root-policy]: Example Browser Root Program Policy`. Consumers join on the label, not the text.
- Separate what a source says from your inference. Put inference under a heading such as `# Assessment`, and make it visibly yours ("This suggests …").
- **Contradictions**: record both claims, each footnoted to its source, and state which is better supported and why. Do not average them or silently pick one.
- **Confidence is not trust.** OKF's trust tier says who confirmed the document; it says nothing about how likely a claim is to be true. If confidence matters, state it in words in the body ("Confidence: medium — one primary source, not yet corroborated"), or in an extension key you name `x-<producer>-confidence`. Never express confidence through `verified`.
- Link entities and related findings with ordinary Markdown links, relative to the file (`../entities/example-browser.md`) — they display correctly on GitHub. Write *path fields* with a leading `/` (`/sources/x.md`) so they do not depend on the file's directory.
- No invented numbers, dates, URLs, quotes, or names. If a source does not give it, the bundle does not have it.

## 5. Trust, freshness, and lifecycle for research

- `generated`: set `{ by: "<tool>/<model-id>", at: "<current UTC date-time>" }` on every concept you create or change in meaning. Use the agent product and model ID the runtime actually reports; if the model ID is unknown, use the tool name with `/unknown` rather than guessing. Fixing format, links, or typos does not change `generated`.
- `verified`: never add an event for content you generated in this run. Add `human:<id>` only when that person confirmed the content and gave you the id. Add `process:<name>` only when a deterministic check actually ran and passed (for example, a script that re-reads a price from the exchange's API). Without either, the concept is `unverified` — that is the honest state of fresh research.
- `stale_after`: set it only from a known cadence: a scheduled data release, a stated expiry, an event date, or a house rule the user or calling skill gave you ("briefs go stale after 7 days"). Otherwise omit it. Do not invent review dates.
- `status: draft` for an open question or an incomplete finding. Omit `status` for normal content (absent = stable).
- A finding overtaken by newer evidence: keep the file, set `status: deprecated`, set `superseded_by: /findings/<newer>.md`, and say why in one line of the body. v0.3 has no `refuted` event; a deprecated finding with the reason in the body is the closest standard form.

## 6. Recurring runs

1. Read the root `index.md`, the newest `log.md` entries, and the previous run's brief before writing anything.
2. New evidence → new dated findings. Do not rewrite an old finding to say something new; supersede it (§5 above).
3. Update an entity or question in place only when its meaning changes; then bump `generated.at`, which drops any earlier verification to non-current. List those concepts in your report as needing re-verification.
4. Write the run's brief, linking this run's findings and the ones it supersedes.
5. Update the affected `index.md` files and add one `log.md` entry for the run.

## 7. index.md and log.md

Root `index.md` — frontmatter plus listing. Keep existing frontmatter whenever you regenerate it.
```markdown
---
okf_version: "0.3"
title: PKI and ECC exposure research
description: Findings, entities, and weekly briefs on elliptic-curve risk to our stack. Use it for questions about PKI or curve exposure.
license: CC-BY-4.0     # only if the user stated one
---

# Questions
* [PKI exposure](questions/pki-exposure.md) - Which dependencies are exposed to a P-256 break?

# Briefs
* [2026-12-03](briefs/2026-12-03.md) - What changed this week for elliptic-curve exposure.

# Findings
* [Findings](findings/) - One claim per file, dated by run.
```
Sub-directory `index.md`: same entry format, **no frontmatter**. Entries carry the concept's `description`.

`log.md` — **no frontmatter**, newest date first, `## YYYY-MM-DD` headings:
```markdown
# Research log

## 2026-12-03
* **Update**: Weekly sweep: 3 new findings, 1 superseded ([brief](briefs/2026-12-03.md)).

## 2026-11-26
* **Creation**: Started the bundle with [the PKI exposure question](questions/pki-exposure.md).
```
