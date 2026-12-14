# Pitfalls and migration

Mistakes that pass a casual read but change what a consumer sees, and the steps to bring a v0.1 or v0.2 bundle to v0.3. Section numbers refer to the v0.3 spec (see `spec.md`).

## Contents
- P. Pitfalls when writing or tooling a bundle
- M. Migrating a bundle to v0.3

## P. Pitfalls

None of the pitfalls below makes a bundle non-conformant except the two marked **not conformant** (frontmatter in `log.md` or in a sub-directory `index.md`). Conformance (§11.1) is only: every frontmatter block parses as a YAML mapping, and reserved files follow §8 and §9. Report the rest as SHOULD-level problems or misread values, not as conformance errors.

### Links and paths (§6)
| Pitfall | Effect | Do instead |
|---|---|---|
| A bare path in a path field written from the bundle root (`sources[].resource: policies/x.md` in `metrics/m.md`) | v0.3 resolves it from `metrics/`; it is broken unless the bundle declares ≤ v0.2 | Write `/policies/x.md` in path fields |
| Assuming one link form | Both `/abs.md` and `../rel.md` are valid; consumers MUST resolve both | Body links: file-relative (renders on GitHub). Path fields: `/`-rooted |
| `[[wikilinks]]` | Not links in OKF; no graph edge | `[text](target.md)` |
| Unencoded spaces in targets | Not a valid URI reference | `my%20concept.md`, or avoid spaces in file names |
| Two paths that differ only by case | Breaks on case-insensitive file systems | One lowercase name per concept |
| Tooling that follows `../` or symlinks out of the root | Reads files the bundle does not own | Treat out-of-root targets as external; never read them |
| Tooling that graphs only one link form | Valid links silently produce no edges | Resolve both forms before building a graph |

### Reserved files (§3.1, §8, §9)
| Pitfall | Effect | Do instead |
|---|---|---|
| Frontmatter in `log.md` (e.g. `type: Log`) | v0.3: the bundle is **not conformant**, and naive tools list the log as a concept | Plain Markdown, `## YYYY-MM-DD` headings, newest first |
| Frontmatter in a sub-directory `index.md` | **Not conformant** | Only the root `index.md` carries frontmatter |
| Index regeneration that rewrites the root `index.md` from scratch | Erases `okf_version`, `title`, `description`, `license` (§8.1 MUST keep them) | Read the existing frontmatter and write it back unchanged |
| Index or viewer code that skips only `index.md` | `log.md` becomes a concept or graph node | Skip both reserved names at every level |

### Frontmatter values (§4, §5, §11.2)
| Pitfall | Effect | Do instead |
|---|---|---|
| `tags: a, b` | One tag, `"a, b"`; consumers MUST NOT split | `tags: [a, b]` |
| `okf_version: 0.3` unquoted | Parses as a float | `okf_version: "0.3"` |
| Date-time with no offset (`2026-06-30T14:00:00`) | Invalid; a `stale_after` like that is never fresh | `"2026-06-30T14:00:00Z"` or a full date |
| `generated.at` or `verified[].at` as a date only | Valid, but comparisons lose the time of day | Date-time with `Z` |
| Free-text `sources[].author` (`Jane Doe (Example News)`) | Not an actor (§7); validators warn | `author: "human:jane-doe"` or `"org:example-news"`; names in `title` |
| A list of authors (`author: ["human:a", "human:b"]`) | `author` is one actor; consumers may ignore a list | The publisher as `org:<slug>`; names in `title` or the body |
| Numbered footnotes `[^1]` | Do not join to `sources` | `[^<sources id>]` |
| Duplicate frontmatter keys | Producer MUST NOT; YAML parsers silently keep the last one | One key, one value |
| Rewriting values you did not change | Noisy diffs; can drop unknown keys | Edit only what changed; keep unknown keys (§4.1 MUST) |

### Trust and lifecycle (§5)
| Pitfall | Effect | Do instead |
|---|---|---|
| Recording `human:` in `generated.by` and expecting a human tier | Tier comes only from `verified` | Add a `verified` event only when the person confirmed it |
| `team:` verifier for a human sign-off | Machine-confirmed, not human-reviewed | `human:<id>` of the person who checked |
| Rewriting content after review without saying so | Verification becomes non-current; tier drops to unverified | Tell the user which concepts need re-verification |
| Bumping `generated.at` for a typo fix | Needlessly invalidates verifications | Leave `generated` alone for format, whitespace and link fixes |
| Guessing a `stale_after` | False freshness signal | Omit unless a cadence is known |
| Using `verified` or tags to express confidence in a claim | Conflates trust with truth | Body text or `x-<producer>-confidence` |
| Unknown `status` (`archived`, `wip`) | Treated as not current; excluded from current-knowledge filters | `draft`, `stable`, or `deprecated` |
| `superseded_by` on a non-deprecated concept | Has no meaning | Set `status: deprecated` too |

### Attested computations (§10)
| Pitfall | Effect | Do instead |
|---|---|---|
| An agent writing or "fixing" the computation | Breaks the guarantee the type exists for | Copy it verbatim from a sanctioned source; otherwise describe the metric without a computation and report the gap |
| No `runtime` or no `attester` | Consumers MUST NOT show the value as attested | Provide both, or do not use the type |
| Several fenced blocks under `# Computation` | Consumers use only the first | Exactly one block, or a `computation` file |
| Attester that trusts `receipt.result` | Proves provenance, not fidelity | Re-read the value from the system of record by job ID |
| Storing receipts in the bundle | Receipts are runtime artifacts | Keep them out of the bundle |

## M. Migrating a bundle to v0.3

From **v0.2** (§13):
1. Run `scripts/okfcheck.py` on the original bundle. Record the paths that resolve only through the v0.2 fallback. Prefix those paths with `/` and check ambiguous targets before changing them.
2. Set `okf_version: "0.3"` in the root `index.md`. Preserve existing metadata. Add a missing title and description, and add a license only if known.
3. Remove frontmatter from every `log.md`.
4. Preserve each scalar as a single list item (`tags: macro, fed` becomes `tags: ["macro, fed"]`). Split only if the user confirms separate tags.
5. Rewrite free-text `sources[].author` values as actors; move the human-readable name into `title` if it is not already there.
6. Add an offset to every date-time that lacks one. If the time zone is unknown, ask; do not assume UTC.
7. Add `superseded_by` to deprecated concepts that have a known replacement.
8. Run the validator and compare the old tier from all valid events with the new tier from current events only. Report actual changes, including human-reviewed to machine-confirmed when only a process verification remains current. Do not "fix" this by adding verification events.

From **v0.1** (Appendix B), first:
1. `timestamp` → `generated: { by, at }` when the producer is known; otherwise keep `timestamp` (consumers MAY use it as a fallback).
2. A body `# Citations` list → `sources` entries with ids, cite claims with footnotes, then remove the section.
3. Then do the v0.2 steps.

A migration is a format change, not a content change: keep `generated.at` and `verified` as they are, and record the migration in `log.md`.
