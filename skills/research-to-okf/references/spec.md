# OKF v0.3 — normative digest

A working digest of the Open Knowledge Format **v0.3** specification (`SPEC.md` in [open-knowledge-format/open-knowledge-format](https://github.com/open-knowledge-format/open-knowledge-format), Apache-2.0). Section numbers match the spec. Quoted text is verbatim. When an exact wording matters (a dispute, a review comment, a validator rule), read the spec itself: this digest omits examples and rationale.

## Contents
- §2 Terms · §3 Bundle structure · §4 Concept documents · §5 Provenance, trust, lifecycle
- §6 Links and paths · §7 Actors · §8 index.md · §9 log.md · §10 Attested computations
- §11 Conformance · §12 Versioning · §13 Changes from v0.2
- D. Decision procedures · T. Traps

## §2 Terms
- **Bundle**: a self-contained directory tree of knowledge documents; the unit of distribution. **Bundle root**: its top directory; `/`-paths resolve from here.
- **Concept**: one Markdown document = one unit of knowledge. **Concept ID**: the file's path in the bundle without `.md`.
- **Asset**: any file whose name does not end in `.md` (images, code). Not a concept.
- **Link**: a standard Markdown link between concepts: an *untyped, directed* relationship. Only the directory tree gives parent/child structure.
- **Path field**: a frontmatter field whose value is a path or URI (§6.2).
- **Credibility signal**: an objective fact about a source (`author`, `usage_count`, `last_modified`). OKF records signals, never a credibility score.
- **Trust tier**: unverified / machine-confirmed / human-reviewed, calculated by the consumer from *current* `verified` events (§5.3).

## §3 Bundle structure
- A bundle is a directory tree of Markdown files. Layout is the producer's choice; OKF fixes no taxonomy of types or directories.
- Distribute as a git repository (RECOMMENDED), an archive, or a subdirectory of a larger repository.
- **§3.1 Reserved filenames** `index.md` and `log.md`, at every level: "Producers MUST NOT use them for concepts. Consumers MUST NOT treat them as concepts, whatever frontmatter they contain."
- No tag-collection file is specified; tag views are built by scanning frontmatter.
- **§3.2 Which files are concepts:**
  1. A non-reserved `.md` file whose frontmatter has a non-empty `type` is a concept.
  2. A `.md` file with no frontmatter, or no `type`, is not a concept. Consumers skip it; it does not affect conformance; validators SHOULD warn. (This is what lets `README.md`, `AGENTS.md`, `SKILL.md` live in a bundle.)
  3. Non-`.md` files are assets. They may be link or path-field targets.
  4. Files and directories whose names start with `.` are not part of the bundle.
  5. Consumers read only under the bundle root and do not follow symbolic links out of it.

## §4 Concept documents
Syntax rules:
- The file MUST start with a line that is exactly `---`; the block ends at the next line that is exactly `---`.
- The frontmatter MUST parse as a YAML 1.2 mapping (core schema).
- Producers MUST NOT write duplicate keys. Consumers MAY reject them.
- Producers SHOULD quote values that look like numbers or booleans (`okf_version: "0.3"`), SHOULD NOT use custom YAML tags, and SHOULD NOT re-serialize values they did not change.

**§4.1 Frontmatter keys.**
- `type` — REQUIRED, the only always-required key. Free text (`Metric`, `Playbook`, `Reference`, `Attested Computation`, …). "Consumers MUST accept unknown types."
- Optional: `title` (display name), `description` (one sentence), `resource` (canonical URI of the underlying asset; abstract concepts have none), `tags` (a YAML list of short strings).
- **Extensions**: producers MAY add keys at any level, including inside spec-defined mappings. "Consumers MUST NOT reject documents that contain unknown keys." A producer modifying a file MUST keep keys it does not know. Future versions will not define keys starting with `x-`; producers SHOULD name their keys `x-<producer>-<name>`.

**§4.2 Body.** CommonMark with GFM tables and `[^label]` footnotes; producers SHOULD NOT depend on other extensions. No section is required. Conventional headings: `# Schema`, `# Examples`, `# Computation`. Attribute a single claim with a footnote whose label is a `sources[].id`, not with a body citation list.

## §5 Provenance, trust, lifecycle
All families are optional. Absence has a meaning (unverified), but consumers never reject a concept for it.

**Timestamps** — keys: `generated.at`, `verified[].at`, `stale_after`, `sources[].last_modified`, `usage_window.from`, `usage_window.to`. Exactly two valid forms (RFC 3339):
| Form | Example | Meaning |
|---|---|---|
| date-time with offset | `"2026-06-30T14:00:00Z"` | that instant |
| full date | `"2026-06-30"` | start of that day in UTC |
Consumers MUST accept quoted strings and YAML-native timestamps. Producers SHOULD use the date-time form for `generated.at` and `verified[].at` because consumers compare them. A date-time **without** an offset is invalid.

**§5.1 `sources`** — each entry:
- `resource` REQUIRED in an entry: an absolute URL, an in-bundle path (§6.2), or a non-followable scope descriptor (`all queries in BigQuery project X`).
- `id` optional; SHOULD be present when the body cites the source. Footnote labels join on it: "Consumers find the attribution through the matching entry. They do not parse the footnote text." Use a stable key, never a list position.
- `title` optional label.
- Credibility signals, each optional: `author` (an actor, §7), `usage_count` (uses during `usage_window`), `last_modified` (when the *source* last changed — not `generated.at`).
- `usage_window: { from, to }` is a sibling of `sources`, written once; an entry MAY carry its own.
- `usage_count` is coarse: compare for alive/dead, order of magnitude, or the same source's trend. Consumers SHOULD read it as liveness, not a score.
- Lineage is expressed by links and path fields; when a source `resource` is another concept, a consumer MAY recurse into its `sources`.

**§5.2 `generated` and `verified`** — kept separate because the writer is not necessarily the confirmer.
- `generated.by` REQUIRED in `generated` (an actor). `generated.at` = time of the last *meaningful* content change; format/whitespace/link-repair edits do not change it.
- `verified`: a list of `{ by, at }` events; both keys REQUIRED, events missing either are ignored. A bare mapping MUST be treated as a one-item list.

**§5.3 Trust tiers.** An event is **current** when its `at` ≥ `generated.at`, or when `generated` is absent. "Consumers MUST calculate the trust tier only from current events."
- no current event ⇒ **unverified**
- current events only from non-`human:` actors ⇒ **machine-confirmed**
- a current event from a `human:<id>` actor ⇒ **human-reviewed**
Older events stay as history. Tiers are advisory, not access control.

**§5.4 `status`**: `draft | stable | deprecated`; absent ⇒ `stable`. An unknown value is *not* `stable`: filters to current knowledge exclude it, and consumers SHOULD show the raw value. `superseded_by`: one path (§6.2) to the replacement, meaningful only with `status: deprecated`. To retire, keep the file and deprecate it; to move or rename, leave a short deprecated concept at the old path pointing to the new one.

**§5.5 `stale_after`**: an absolute instant; stale when `now >= stale_after`. Stale means "check again", not "false". Omit it when no review date is known — "Do not invent one." Empty/null = absent. "A consumer MUST NOT treat a `stale_after` value that it cannot parse as fresh."

## §6 Links and paths
Resolution, for both links and path fields:
1. a value with a URI scheme is an absolute URL;
2. a value starting with `/` resolves from the bundle root;
3. anything else resolves from the directory of the file containing it.
"Consumers MUST resolve both forms." A value resolving outside the bundle root is external; consumers MUST NOT read it from the local file system. Values are RFC 3986 URI references: percent-encode spaces (`my%20concept.md`). Paths are case-sensitive; producers SHOULD NOT create paths differing only by case.

**§6.1 Links.** A link refers to a concept when its target (minus `#fragment`) resolves to a concept file. Only `[text](target)` and reference-style links count — `[[wikilinks]]` do not. "Consumers MUST accept broken links."

**§6.2 Path fields**: `resource`, `sources[].resource` (unless a scope descriptor), `computation`, `executor.resource`, `attester.resource`, `superseded_by`. v0.2 compatibility: when a bare path does not resolve from its file's directory and the bundle declares `okf_version` ≤ 0.2 or none, a consumer MAY try the bundle root.

**§6.3** `references/` is a *conventional* home for copies of external material, run instructions, and code. Not a requirement.

**§6.4 Bundle graph**: directed edges from links and from path fields that resolve to in-bundle concepts.

## §7 Actors
Used by `generated.by`, `verified[].by`, `sources[].author`. Two forms:
- `<producer>/<version>` for agents and tools (`reference_agent/gemini-2.5-pro`);
- `<scheme>:<id>` otherwise. Defined schemes: `human:` (a person), `team:` (a group of people), `process:` (an automated process). Producers MAY use other schemes; consumers MUST accept them and treat them as non-human.
"Producers MUST use `human:` for content that a person wrote or confirmed." A `team:` verifier yields machine-confirmed, because a team name does not identify who checked.

## §8 index.md
Optional in any directory; lists the directory for progressive disclosure. A subdirectory `index.md` has **no frontmatter**. Body: headed sections of entries `* [Title](relative-url) - description`; entries SHOULD carry the linked concept's `description`. Producers MAY generate it; consumers MAY synthesize one.

**§8.1 Bundle metadata** — the bundle-root `index.md` MAY carry: `okf_version` (quoted string), `title`, `description` (one sentence on scope and when to use the bundle; agents use it to pick a bundle), `license` (SPDX expression or a path to a license file), plus extension keys. "A producer that regenerates `index.md` MUST keep the existing frontmatter of the bundle-root `index.md`." Producers SHOULD put a root `index.md` with `okf_version` in every bundle.

## §9 log.md
Optional at any level; history of changes in that scope; flat entries grouped under date headings, newest date first. Date headings MUST be `YYYY-MM-DD`. Entries are prose; a leading bold word (`**Update**`, `**Creation**`, `**Deprecation**`) is a convention. "`log.md` has no frontmatter."

## §10 Attested computations
A `type: Attested Computation` concept holds the sanctioned way to compute a value so a consumer can check that a run used it. One computation per concept (each has its own trust state); concepts that use the value link to it.
- `runtime` REQUIRED for this type (`bigquery`, `postgres`, `dbt`, `python`, …); it defines what `parameters` mean.
- `parameters`: list of `{ name, type, required }`; `name` and `type` REQUIRED, `required` defaults to `false`.
- `computation`: optional path to a file holding the computation; otherwise the computation is the first fenced block in the section headed `Computation` (any ATX level; the section ends at the next heading of the same or higher level). No block / missing file ⇒ "Consumers MUST treat the concept as not attestable." Producers SHOULD put exactly one fenced block in that section.
- `executor`: `resource` (run instructions or code) and `receipt` (list of fields a run returns, e.g. `job_id`, `executed_sql`).
- `attester`: `resource` = deterministic code, no LLM, run consumer-side; returns at least `{ ok, reason? }`.
- "Consumers MUST NOT show a value as attested when the concept has no `runtime` or no `attester`."
- "The agent MAY only supply *values* for the declared `parameters`. The agent MUST NOT write or edit the computation." The attester re-derives the binding and compares it with the expanded artifact in the receipt.
- Receipts are runtime artifacts; the bundle does not store them. `verified` (slow, per document, stored) ≠ attestation (per run, not stored). Both are needed.

## §11 Conformance
**§11.1** A bundle is conformant when (1) every frontmatter block in a `.md` under the root parses as a YAML mapping, and (2) each present `index.md`/`log.md` agrees with §8/§9. A `.md` without frontmatter or `type` does not break conformance.

**§11.2 Consumer rules** — MUST resolve both in-bundle path forms; MUST NOT read outside the root; MUST NOT treat reserved files as concepts; MUST NOT reject unknown keys; MUST NOT treat unparseable `stale_after` as fresh; MUST NOT show a value as attested without `runtime` and `attester`; MUST NOT reject for a missing optional family; MUST compute tiers only from current events; SHOULD compute staleness only from `stale_after`; SHOULD show a failed attestation rather than drop it.
Value rules: (1) null, `""` and `[]` equal absent; (2) list fields (`tags`, `sources`, `verified`, `parameters`) accept one item as a one-item list, and a scalar `tags` is ONE tag — "Consumers MUST NOT split it at commas"; (3) entries missing a REQUIRED key are ignored (SHOULD warn); (4) out-of-vocabulary values are kept (MAY warn).
Consumers MUST NOT reject a bundle for missing optional fields, unknown types, unknown extension keys, broken links, or missing `index.md` files.

## §12 Versioning
Versions are `<major>.<minor>`. Before 1.0 a minor version MAY break things (listed in the changes section with fallbacks); from 1.0 only majors break. Declare with `okf_version` in the root `index.md`. A consumer that does not know the declared version SHOULD try best-effort reading and SHOULD NOT refuse. Deferred: receipt/verdict wire formats, attester ABI and sandboxing, attestation caches, semantic-layer templates, typed relationships, validity windows, source-drift signals, a `refuted` event — use extension keys meanwhile.

## §13 Changes from v0.2
Breaking:
| Change | Effect on v0.2 bundles | Fallback |
|---|---|---|
| A path field without leading `/` resolves from its file's directory | Bare root-relative paths no longer resolve | §12.1: try the bundle root |
| Only current verification events give the tier | Some concepts drop from human-reviewed | None needed; the tier only goes down |
Also new or clarified: concept detection rules (§3.2); YAML syntax rules (§4); date-only timestamps valid again (start of day UTC); `generated.at` = last meaningful change; unknown `status` is not stable; `team:` scheme and the actor form for `sources[].author`; `log.md` has no frontmatter; `superseded_by`; root-index `title`/`description`/`license`; `x-` extension keys. v0.1 fallbacks (Appendix B): legacy `timestamp` when `generated` is absent; legacy `# Citations` body list.

---

## D. Decision procedures

**Is this file a concept?** Reserved name → no. Not `.md` → asset. Name or any parent starts with `.` → not in the bundle. No frontmatter, or no non-empty `type` → not a concept (warn only). Otherwise → concept.

**Is the bundle conformant?** Only §11.1: every frontmatter block parses as a YAML mapping; no frontmatter in sub-directory `index.md` or any `log.md`; `log.md` date headings are `YYYY-MM-DD`. Everything else is SHOULD/MAY.

**Trust tier at a given moment.** Normalize `verified` to a list → drop events missing `by` or `at` → keep events with `at >= generated.at` (all, if `generated` is absent) → none ⇒ unverified; any `human:` ⇒ human-reviewed; else machine-confirmed. `generated.by` never affects the tier.

**Freshness at T.** `stale_after` absent/empty ⇒ fresh; unparseable ⇒ never fresh (show as malformed); `T >= stale_after` ⇒ stale.

**Resolve a path.** Has scheme ⇒ external URL. Leading `/` ⇒ root. Else file's directory. Outside the root ⇒ external, do not read. Bundle ≤ v0.2 and not found ⇒ MAY retry from root.

**Is a value attestable?** `type: Attested Computation` + `runtime` + a locatable computation + an `attester` + a receipt that the attester accepts. Missing any ⇒ do not present it as attested.

## T. Traps
- A human in `generated.by` does not make a concept human-reviewed.
- `team:` and custom schemes (`org:`) are non-human for the tier.
- Re-generating content after a review silently drops it to unverified — tell the user it needs re-verification.
- `tags: a, b` is one tag `"a, b"`.
- `stale_after: "2026-12-31T00:00:00"` (no offset) is malformed, therefore never fresh.
- Numbered footnotes (`[^1]`) do not join to `sources`; use the source `id`.
- `[[wikilinks]]` are not links.
- Regenerating the root `index.md` must keep its frontmatter (`okf_version`, `title`, …).
- `log.md` with frontmatter makes the bundle non-conformant in v0.3.
- A bare path in a path field is file-relative in v0.3; write `/references/x.md` for root-relative.
