---
name: research-to-okf
description: "Structure research — web and document sources, investigations, literature notes, recurring intel or threat sweeps — into an Open Knowledge Format (OKF) v0.3 bundle in which every claim traces to a source, and validate, review, or migrate OKF bundles. Use when asked to save or organize research as OKF, turn findings or a brief into an OKF bundle, add sources, footnotes, trust, or staleness to Markdown knowledge, check a bundle for OKF conformance, migrate a v0.1/v0.2 bundle to v0.3, or answer a question about the OKF spec (frontmatter, trust tiers, verified, stale_after, links and paths, index.md/log.md, attested computations), even if the user does not say 'OKF'. Do NOT use to document warehouse tables from schema metadata or to answer questions from an existing bundle when the upstream okf-generate or okf-consume skills are installed."
argument-hint: "A research topic, question, notes or brief to structure; a bundle path to validate, review or migrate; or an OKF spec question"
allowed-tools: Read, Grep, Glob, Edit, Write, WebFetch, WebSearch, Bash(python3:*), Bash(uv run:*)
---

# Research to OKF

Turns research into an [Open Knowledge Format](https://github.com/open-knowledge-format/open-knowledge-format) (OKF) **v0.3** bundle: a directory of Markdown files with YAML frontmatter, where each concept says where it came from, who confirmed it, and when it goes stale. Agents and people can read it with `cat`, and git diffs, reviews and ships it.

The risk in research is a fluent, confident bundle that cannot be traced. Every rule below exists so a later reader can answer "where did this sentence come from, and has anyone checked it?" from the files alone.

## When to use

- You have research to keep — pasted notes, sources you have opened, a draft brief, the output of a sweep — and want it as a bundle another agent or person can trace claim by claim.
- You run a recurring sweep (daily intel, weekly threat watch) and need each run added without overwriting the last.
- You need an OKF bundle checked, reviewed, or migrated to v0.3, or an OKF spec question answered.

Not for documenting warehouse tables or APIs from schema metadata, and not for answering questions from someone else's bundle: the upstream `okf-generate` and `okf-consume` skills do those (see Related skills).

## Non-negotiables

1. **Write only what a source you actually read supports.** No invented URLs, numbers, dates, quotes, authors, or review dates. A search snippet is not a read. Missing fact → leave it out and report the gap.
2. **Footnote every disputable claim to a `sources[].id`** (`…in 2027.[^exb-root-policy]`). Never use numbered footnotes or a citation list in the body.
3. **Record authorship honestly; never fake verification.** `generated.by` is your own actor (`<tool>/<model-id>`, as the runtime reports it). Add a `verified` event only when a named person confirmed the content and gave their id (`human:<id>`), or when a deterministic process actually ran and passed (`process:<name>`). Fresh research is `unverified`, and that is fine.
4. **Confidence is not trust.** State how sure you are in the body or in an `x-<producer>-confidence` key. Never express it through `verified`.
5. **Keep what you do not own.** When editing a bundle, preserve unknown keys, `verified` history, root `index.md` frontmatter, and human-written text. Change `generated.at` only for a change in meaning.
6. **Never write an Attested Computation's computation.** Copy it from a sanctioned source or leave the type out (`./references/pitfalls.md`, §10).

## Choose the mode

| The user wants to… | Mode | Read first |
|---|---|---|
| Turn a topic, notes, sources, or a draft brief into a bundle | **Build** | `./references/research-layout.md` |
| Add a new run or new findings to an existing bundle | **Extend** | `./references/research-layout.md` §6 |
| Check, review, or fix a bundle | **Review** | `./references/pitfalls.md` |
| Bring a v0.1/v0.2 bundle to v0.3 | **Migrate** | `./references/pitfalls.md` §M |
| Know what the spec says | **Answer** | `./references/spec.md` |

If a calling skill or the project gives house rules for its bundle (a layout file, required types, a staleness cadence), follow them wherever they do not break a spec MUST. If they do break one, follow the spec and say which rule conflicted.

## Build and Extend

1. **Scope.** Find or choose the bundle root; if the user named none, propose `./<topic-slug>/` and proceed. If it exists, read its root `index.md` (note `okf_version`), its newest `log.md` entries, and the last brief before writing. Restate the research question and its time window in one or two sentences. Ask only if the scope would change what you collect.
2. **Collect.** Read sources, preferring primary ones. If you have no web or file access, work only from what the user supplied and say so in the report. For each source you will cite, record the `sources` fields while it is open, following the table in `./references/research-layout.md` §3 (`author` is one actor such as `human:<slug>` or `org:<slug>`, never free text or a list; `last_modified` only when the page states it).
3. **Plan the tree.** Use the layout and type names in `./references/research-layout.md` §1–2, or the bundle's existing ones. One claim cluster per Finding. Entities and questions are undated; per-run findings and briefs are date-prefixed. If you plan more than 10 new files, show the tree to the user first.
4. **Write concepts.** Frontmatter starts and ends with an exact `---` line. Use `type`, `title`, a one-sentence `description`, `tags` as a YAML list, and `generated` with a UTC date-time (`"2026-12-03T14:05:00Z"`). Put facts in footnoted sentences and inference under `# Assessment`. Record contradictions side by side. Link related concepts with file-relative Markdown links, and write path fields with a leading `/`.
5. **Lifecycle.** Set `status: draft` for open questions or incomplete findings. Add `stale_after` only from a known cadence. When newer evidence overtakes a finding, deprecate it with `superseded_by`; do not rewrite it.
6. **Index and log.** Update `index.md` in each changed directory (`* [Title](path) - description`). Only the root index carries frontmatter (`okf_version: "0.3"`, `title`, `description`), and you keep what is already there. Add one dated `log.md` entry with no frontmatter, newest first.
7. **Validate.** Run the validator (below). Fix every error. Fix each warning, or say why it stays (for example, a `README.md` that is deliberately not a concept).
8. **Report.** In this order: files created or changed (one line each); facts you could not source; concepts now needing re-verification; the validator verdict and any warnings kept.

## Review and Migrate

1. Run the validator, then read `./references/pitfalls.md` for what it cannot see: claims with no footnote, inference presented as fact, `verified` events that no one actually made, guessed `stale_after`, a confidence signal smuggled into trust fields, and a computation an agent wrote.
2. Report every finding with the file, the spec section, and its class. Only these are **conformance errors** (§11.1): a frontmatter block that does not parse as a YAML mapping or is not closed by `---`, frontmatter in a sub-directory `index.md` or in any `log.md`, and a `log.md` date heading that is not `YYYY-MM-DD` (a duplicate key also breaks a producer MUST). Everything else — invalid timestamps, broken links or paths, scalar tags, free-text authors, missing `type` — is a SHOULD, a value consumers will misread or ignore, or house style, however much it matters. Fix only what the user asked you to fix.
3. Migration is a format change: follow `./references/pitfalls.md` §M, keep `generated` and `verified` as they are, and tell the user which concepts lost their trust tier under v0.3's current-events rule.

## Answer

Give the verdict first, cite the section (`§5.3`), and state the normative strength (MUST / SHOULD / MAY / convention). Most of OKF is SHOULD or MAY, and conformance (§11.1) is narrow. Use the decision procedures in `./references/spec.md` §D for trust tier, freshness, path resolution, and attestability. Quote the spec when wording matters, and say when an answer differs between v0.2 and v0.3 (§13).

## Validator

`./scripts/okfcheck.py` is a read-only v0.3 checker. It needs Python 3.9+ and PyYAML. Run it from the project, where `<skill-dir>` is the directory holding this `SKILL.md`:

```bash
python3 <skill-dir>/scripts/okfcheck.py <bundle-root>
uv run --with pyyaml python <skill-dir>/scripts/okfcheck.py <bundle-root>      # if PyYAML is not installed
python3 <skill-dir>/scripts/okfcheck.py <bundle-root> --json --now 2026-12-31T00:00:00Z --strict
```

- It lists each concept's trust tier (from current events only), freshness, status, and type. Then it prints ERRORS (conformance or producer MUSTs), WARNINGS (SHOULDs and values that consumers will ignore or misread), and NOTES (stale concepts, verifications that no longer count, unattested computations).
- Exit codes: 0 = conformant (with `--strict`, also no warnings); 1 = errors, or warnings under `--strict`; 2 = bad usage or PyYAML missing.
- It never writes files, and never reads outside the bundle root or through symbolic links that leave it.
- If Python is unavailable, check §11.1 by hand: every frontmatter block parses as a YAML mapping, no frontmatter in sub-directory `index.md` or any `log.md`, and `log.md` headings are `YYYY-MM-DD`.

## Related skills

When installed, the upstream OKF skills cover adjacent work (`npx skills add open-knowledge-format/open-knowledge-format`):

- `okf-generate` for bundles built from schema metadata (tables, datasets, APIs) and for attested computations;
- `okf-consume` for answering questions from an existing bundle with trust and freshness checks.

This skill does not need them.
