#!/usr/bin/env python3
"""Behavioral and adversarial tests for skills/research-to-okf/scripts/okfcheck.py.

Each test builds a small bundle in a temporary directory, runs the script as a
user would (a subprocess with --json), and asserts on what a consumer of the
report relies on: conformance, exit code, trust tier, freshness, and the
presence or absence of a specific finding. The rules under test are cited to
OKF v0.3 SPEC.md sections.

The script needs PyYAML. Without it these tests are skipped with a reason, and
test_missing_pyyaml_is_reported checks the script's own refusal.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import textwrap
import time
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = REPO_ROOT / "skills" / "research-to-okf" / "scripts" / "okfcheck.py"

try:
    import yaml  # noqa: F401

    HAVE_YAML = True
except ImportError:  # pragma: no cover
    HAVE_YAML = False

ROOT_INDEX = '---\nokf_version: "0.3"\ntitle: Test bundle\ndescription: A test bundle.\nlicense: CC-BY-4.0\n---\n\n# Concepts\n'


def write(root: Path, rel: str, text: str) -> Path:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(textwrap.dedent(text).lstrip("\n"), encoding="utf-8")
    return path


def run(root: Path, *extra: str, now: str = "2026-07-01T00:00:00Z"):
    proc = subprocess.run(
        [sys.executable, str(SCRIPT), str(root), "--json", "--now", now, *extra],
        capture_output=True,
        text=True,
        timeout=60,
    )
    report = json.loads(proc.stdout) if proc.stdout.strip().startswith("{") else None
    return proc.returncode, report, proc


def messages(report, kind: str, path: str | None = None) -> list[str]:
    return [i["message"] for i in report[kind] if path is None or i["path"] == path]


def concept(report, path: str) -> dict:
    found = [c for c in report["concepts"] if c["path"] == path]
    if not found:
        raise AssertionError(f"{path} is not listed as a concept: {report['concepts']}")
    return found[0]


@unittest.skipUnless(HAVE_YAML, "PyYAML is not installed; okfcheck.py requires it")
class OkfCheckTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name) / "bundle"
        self.root.mkdir()
        write(self.root, "index.md", ROOT_INDEX)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    @unittest.skipIf(os.name == "nt", "symlinks need privileges on Windows")
    def test_root_index_cannot_import_external_metadata(self):
        outside = write(self.root.parent, "outside.md", "---\nokf_version: EXTERNAL\n---\n")
        index = self.root / "index.md"
        index.unlink()
        index.symlink_to(outside)
        _, report, proc = run(self.root)
        self.assertNotIn("EXTERNAL", proc.stdout)
        self.assertTrue(messages(report, "warnings", "index.md"))

    def test_invalid_dates_and_structured_values_do_not_abort_review(self):
        for field in ("stale_after: 2026-02-30", "stale_after: {}", "stale_after: 2026-01-01T00:00:00+01:69"):
            with self.subTest(field=field):
                write(self.root, "a.md", f"---\ntype: Finding\n{field}\n---\n")
                _, report, proc = run(self.root)
                self.assertIsNotNone(report, proc.stderr)
                self.assertEqual(concept(report, "a.md")["freshness"], "malformed")
        write(self.root, "b.md", "---\ntype: Finding\nstatus: [draft]\n---\n")
        _, report, proc = run(self.root)
        self.assertIsNotNone(report, proc.stderr)
        self.assertTrue(messages(report, "warnings", "b.md"))

    def test_invalid_actors_cannot_confer_trust(self):
        write(self.root, "a.md", '---\ntype: Finding\nverified: [{by: "human:", at: 2026-04-01}, {by: [x], at: 2026-05-01}]\n---\n')
        _, report, _ = run(self.root)
        self.assertEqual(concept(report, "a.md")["tier"], "unverified")

    def test_only_usable_sources_resolve_footnotes(self):
        write(self.root, "a.md", "---\ntype: Finding\nsources: [{id: a}, {id: on, resource: https://example.org}]\n---\nA[^a] B[^on]")
        _, report, _ = run(self.root)
        warnings = " ".join(messages(report, "warnings"))
        self.assertIn("[^a]", warnings)
        self.assertNotIn("[^on]", warnings)

    def test_null_is_not_a_frontmatter_mapping(self):
        for name in ("a.md", "index.md"):
            write(self.root, name, "---\nnull\n---\n")
        _, report, _ = run(self.root)
        self.assertEqual({e["path"] for e in report["errors"]}, {"a.md", "index.md"})

    def test_undated_generation_cannot_establish_current_verification(self):
        write(self.root, "a.md", """
            ---
            type: Finding
            generated: {by: tool/v}
            verified: {by: "human:ada", at: 2025-01-01}
            ---
            """)
        _, report, _ = run(self.root)
        self.assertEqual(concept(report, "a.md")["tier"], "unverified")
        self.assertTrue(any("generated.at" in m for m in messages(report, "warnings")))
        self.assertFalse(messages(report, "notes"))

    def test_log_rejects_impossible_calendar_dates(self):
        write(self.root, "log.md", "## 2026-02-30\n")
        code, report, _ = run(self.root)
        self.assertEqual(code, 1)
        self.assertTrue(messages(report, "errors", "log.md"))

    # ---------------------------------------------------------------- Appendix A

    def appendix_a(self) -> None:
        write(self.root, "metrics/income-statement.md", """
            ---
            type: Metric
            title: Income statement (fiscal year)
            generated: { by: reference_agent/gemini-2.5-pro, at: "2026-06-20T22:53:05Z" }
            verified: { by: "human:ahormati", at: "2026-06-25T09:00:00Z" }
            stale_after: "2026-12-31T00:00:00Z"
            sources:
              - id: fpa-handbook
                resource: https://wiki.acme/finance/fpa-handbook
            ---
            Reports [revenue](../computations/revenue.md) and [gross profit](../computations/profit.md).[^fpa-handbook]

            [^fpa-handbook]: FP&A reporting handbook
            """)
        write(self.root, "computations/revenue.md", """
            ---
            type: Attested Computation
            runtime: bigquery
            parameters:
              - { name: year, type: integer, required: true }
            executor:
              resource: /references/skills/run-on-bq.md
              receipt: [job_id, executed_sql, result]
            attester:
              resource: /references/attesters/sql-equality.py
            generated: { by: reference_agent/gemini-2.5-pro, at: "2026-06-20T14:00:00Z" }
            verified: { by: "human:ahormati", at: "2026-06-25T09:00:00Z" }
            stale_after: "2026-12-31T00:00:00Z"
            ---
            # Computation

            ```sql
            SELECT SUM(amount) AS revenue FROM finance.recognized_revenue WHERE fiscal_year = @year
            ```
            """)
        write(self.root, "computations/profit.md", """
            ---
            type: Attested Computation
            runtime: dbt
            parameters:
              - { name: year, type: integer, required: true }
            executor:
              resource: /references/skills/run-dbt.md
              receipt: [run_id, compiled_sql, result]
            attester:
              resource: /references/attesters/dbt-binding.py
            generated: { by: reference_agent/gemini-2.5-pro, at: "2026-06-10T14:00:00Z" }
            verified: { by: "process:finance-nightly", at: "2026-06-12T08:00:00Z" }
            stale_after: "2026-06-15T00:00:00Z"
            ---
            # Computation

            ```sql
            SELECT gross_profit FROM {{ ref('fct_income_statement') }}
            ```
            """)
        write(self.root, "references/skills/run-on-bq.md", "---\ntype: Skill\n---\nRun on BigQuery.\n")
        write(self.root, "references/skills/run-dbt.md", "---\ntype: Skill\n---\nRun dbt.\n")
        write(self.root, "references/attesters/sql-equality.py", "print('ok')\n")
        write(self.root, "references/attesters/dbt-binding.py", "print('ok')\n")

    def test_appendix_a_matches_the_spec_results_table(self) -> None:
        """SPEC Appendix A: the table of results for a read between 2026-06-15 and 2026-12-31."""
        self.appendix_a()
        code, report, _ = run(self.root, now="2026-07-01T00:00:00Z")
        self.assertEqual(code, 0)
        self.assertTrue(report["conformant"])
        self.assertEqual(report["warnings"], [])
        self.assertEqual(concept(report, "metrics/income-statement.md")["tier"], "human-reviewed")
        self.assertEqual(concept(report, "computations/revenue.md")["tier"], "human-reviewed")
        self.assertEqual(concept(report, "computations/revenue.md")["freshness"], "fresh")
        self.assertEqual(concept(report, "computations/profit.md")["tier"], "machine-confirmed")
        self.assertEqual(concept(report, "computations/profit.md")["freshness"], "stale")

    # ---------------------------------------------------------------- trust (§5.3, §7)

    def test_verification_older_than_generated_does_not_count(self) -> None:
        """v0.3 breaking change: an agent rewrite after a human review drops the tier to unverified."""
        write(self.root, "a.md", """
            ---
            type: Finding
            generated: { by: claude-code/some-model, at: "2026-06-26T00:00:00Z" }
            verified: { by: "human:ana", at: "2026-06-25T09:00:00Z" }
            ---
            Body.
            """)
        _, report, _ = run(self.root)
        self.assertEqual(concept(report, "a.md")["tier"], "unverified")
        self.assertTrue(any("older than generated.at" in m for m in messages(report, "notes", "a.md")))

    def test_equal_timestamps_count_as_current(self) -> None:
        write(self.root, "a.md", """
            ---
            type: Finding
            generated: { by: claude-code/m, at: "2026-06-25T09:00:00Z" }
            verified: { by: "human:ana", at: "2026-06-25T09:00:00Z" }
            ---
            """)
        _, report, _ = run(self.root)
        self.assertEqual(concept(report, "a.md")["tier"], "human-reviewed")

    def test_offsets_are_compared_as_instants_not_strings(self) -> None:
        """09:00+02:00 is 07:00Z, which is before generated.at 08:00Z: not current."""
        write(self.root, "a.md", """
            ---
            type: Finding
            generated: { by: claude-code/m, at: "2026-06-25T08:00:00Z" }
            verified: { by: "human:ana", at: "2026-06-25T09:00:00+02:00" }
            ---
            """)
        _, report, _ = run(self.root)
        self.assertEqual(concept(report, "a.md")["tier"], "unverified")

    def test_team_actor_is_machine_confirmed_and_human_author_does_not_raise_tier(self) -> None:
        write(self.root, "team.md", '---\ntype: Finding\nverified: { by: "team:fpa", at: "2026-06-25T09:00:00Z" }\n---\n')
        write(self.root, "author.md", '---\ntype: Finding\ngenerated: { by: "human:ana", at: "2026-06-25T09:00:00Z" }\n---\n')
        _, report, _ = run(self.root)
        self.assertEqual(concept(report, "team.md")["tier"], "machine-confirmed")
        self.assertEqual(concept(report, "author.md")["tier"], "unverified")

    def test_verified_event_without_at_is_ignored_with_a_warning(self) -> None:
        write(self.root, "a.md", '---\ntype: Finding\nverified:\n  - by: "human:ana"\n---\n')
        _, report, _ = run(self.root)
        self.assertEqual(concept(report, "a.md")["tier"], "unverified")
        self.assertTrue(any("needs both by and at" in m for m in messages(report, "warnings", "a.md")))

    def test_malformed_generated_at_never_promotes_the_tier(self) -> None:
        write(self.root, "a.md", """
            ---
            type: Finding
            generated: { by: claude-code/m, at: "last tuesday" }
            verified: { by: "human:ana", at: "2026-06-25T09:00:00Z" }
            ---
            """)
        _, report, _ = run(self.root)
        self.assertEqual(concept(report, "a.md")["tier"], "unverified")

    # ---------------------------------------------------------------- freshness (§5, §5.5)

    def test_stale_after_boundary_instant_is_stale(self) -> None:
        write(self.root, "a.md", '---\ntype: Finding\nstale_after: "2026-07-01T00:00:00Z"\n---\n')
        _, report, _ = run(self.root, now="2026-07-01T00:00:00Z")
        self.assertEqual(concept(report, "a.md")["freshness"], "stale")
        _, report, _ = run(self.root, now="2026-06-30T23:59:59Z")
        self.assertEqual(concept(report, "a.md")["freshness"], "fresh")

    def test_unparseable_and_offsetless_stale_after_are_never_fresh(self) -> None:
        write(self.root, "words.md", '---\ntype: Finding\nstale_after: "next quarter"\n---\n')
        write(self.root, "naive.md", '---\ntype: Finding\nstale_after: "2030-01-01T00:00:00"\n---\n')
        write(self.root, "impossible.md", '---\ntype: Finding\nstale_after: "2030-02-30"\n---\n')
        _, report, _ = run(self.root)
        for name in ("words.md", "naive.md", "impossible.md"):
            with self.subTest(name=name):
                self.assertEqual(concept(report, name)["freshness"], "malformed")

    def test_date_only_and_native_yaml_timestamps_are_valid(self) -> None:
        write(self.root, "a.md", """
            ---
            type: Finding
            stale_after: 2030-01-01
            sources:
              - id: s
                resource: https://example.com
                last_modified: "2026-05-30"
            ---
            Claim.[^s]

            [^s]: Source
            """)
        _, report, _ = run(self.root)
        self.assertEqual(concept(report, "a.md")["freshness"], "fresh")
        self.assertEqual(messages(report, "warnings", "a.md"), [])

    def test_empty_stale_after_is_absent(self) -> None:
        write(self.root, "a.md", '---\ntype: Finding\nstale_after:\n---\n')
        _, report, _ = run(self.root)
        self.assertEqual(concept(report, "a.md")["freshness"], "fresh")
        self.assertEqual(messages(report, "warnings", "a.md"), [])

    # ---------------------------------------------------------------- reserved files (§3.1, §8, §9)

    def test_log_md_with_frontmatter_is_not_conformant(self) -> None:
        write(self.root, "log.md", "---\ntype: Log\n---\n# Log\n\n## 2026-06-01\n* **Creation**: x\n")
        code, report, _ = run(self.root)
        self.assertEqual(code, 1)
        self.assertFalse(report["conformant"])
        self.assertNotIn("log.md", [c["path"] for c in report["concepts"]])

    def test_log_headings_must_be_iso_dates_but_code_blocks_are_ignored(self) -> None:
        write(self.root, "log.md", """
            # Log

            ## 2026-06-02
            * **Update**: x

            ```
            ## not a heading
            ```

            ## June 1st
            * **Creation**: y
            """)
        _, report, _ = run(self.root)
        errors = messages(report, "errors", "log.md")
        self.assertEqual(len(errors), 1, errors)
        self.assertIn("June 1st", errors[0])

    def test_log_out_of_order_dates_warn(self) -> None:
        write(self.root, "log.md", "# Log\n\n## 2026-06-01\n* a\n\n## 2026-06-02\n* b\n")
        code, report, _ = run(self.root)
        self.assertEqual(code, 0)
        self.assertTrue(any("newest date first" in m for m in messages(report, "warnings", "log.md")))

    def test_subdirectory_index_with_frontmatter_is_an_error_root_metadata_is_not(self) -> None:
        write(self.root, "topics/index.md", "---\ntitle: Topics\n---\n# Topics\n")
        _, report, _ = run(self.root)
        self.assertEqual(messages(report, "errors", "topics/index.md"), [
            "an index.md below the bundle root has frontmatter (§8)"
        ])
        self.assertEqual(messages(report, "errors", "index.md"), [])

    def test_missing_root_index_and_unquoted_version_warn_but_conform(self) -> None:
        (self.root / "index.md").unlink()
        write(self.root, "a.md", "---\ntype: Finding\n---\n")
        code, report, _ = run(self.root)
        self.assertEqual(code, 0)
        self.assertTrue(any("no bundle-root index.md" in m for m in messages(report, "warnings")))
        write(self.root, "index.md", "---\nokf_version: 0.3\n---\n")
        _, report, _ = run(self.root)
        self.assertTrue(any("quote okf_version" in m for m in messages(report, "warnings", "index.md")))

    # ---------------------------------------------------------------- frontmatter syntax (§3.2, §4)

    def test_duplicate_keys_are_an_error(self) -> None:
        write(self.root, "a.md", "---\ntype: Finding\ntitle: One\ntitle: Two\n---\n")
        code, report, _ = run(self.root)
        self.assertEqual(code, 1)
        self.assertTrue(any("repeats a key" in m for m in messages(report, "errors", "a.md")))

    def test_duplicate_keys_inside_nested_mappings_are_an_error(self) -> None:
        write(self.root, "a.md", '---\ntype: Finding\ngenerated:\n  by: a/b\n  by: c/d\n---\n')
        code, _, _ = run(self.root)
        self.assertEqual(code, 1)

    def test_unterminated_and_unparseable_frontmatter_are_errors(self) -> None:
        write(self.root, "open.md", "---\ntype: Finding\nno closing line\n")
        write(self.root, "bad.md", "---\ntype: [unclosed\n---\n")
        write(self.root, "scalar.md", "---\njust a string\n---\n")
        code, report, _ = run(self.root)
        self.assertEqual(code, 1)
        for name in ("open.md", "bad.md", "scalar.md"):
            with self.subTest(name=name):
                self.assertTrue(messages(report, "errors", name), report["errors"])

    def test_readme_without_frontmatter_is_not_a_concept_and_still_conforms(self) -> None:
        write(self.root, "README.md", "# Read me\n\nNo frontmatter here.\n")
        write(self.root, "notype.md", "---\ntitle: No type\n---\n")
        code, report, _ = run(self.root)
        self.assertEqual(code, 0)
        self.assertEqual(report["concepts"], [])
        self.assertTrue(messages(report, "warnings", "README.md"))
        self.assertTrue(messages(report, "warnings", "notype.md"))

    def test_bom_and_crlf_are_accepted(self) -> None:
        (self.root / "a.md").write_bytes(b"\xef\xbb\xbf---\r\ntype: Finding\r\n---\r\nBody\r\n")
        _, report, _ = run(self.root)
        self.assertEqual(concept(report, "a.md")["type"], "Finding")

    def test_invalid_utf8_is_an_error_not_a_crash(self) -> None:
        (self.root / "a.md").write_bytes(b"---\ntype: Finding\n---\n\xff\xfe broken")
        code, report, proc = run(self.root)
        self.assertEqual(code, 1, proc.stderr)
        self.assertTrue(messages(report, "errors", "a.md"))

    def test_yaml_alias_bomb_finishes_quickly(self) -> None:
        lines = ["---", "type: Finding", 'a0: &a0 ["x","x","x","x","x","x","x","x","x"]']
        for i in range(1, 9):
            prev = f"*a{i - 1}"
            lines.append(f"a{i}: &a{i} [{', '.join([prev] * 9)}]")
        lines += ["tags: *a8", "---", ""]
        (self.root / "bomb.md").write_text("\n".join(lines), encoding="utf-8")
        start = time.monotonic()
        _, report, proc = run(self.root)
        self.assertLess(time.monotonic() - start, 30, "alias expansion was walked")
        self.assertIsNotNone(report, proc.stderr)

    def test_deeply_nested_frontmatter_is_reported_not_a_traceback(self) -> None:
        (self.root / "deep.md").write_text("---\ntype: Finding\nx: " + "[" * 5000 + "]" * 5000 + "\n---\n", encoding="utf-8")
        _, report, proc = run(self.root)
        self.assertIsNotNone(report, proc.stderr)
        self.assertNotIn("Traceback", proc.stderr)

    def test_scalar_tags_with_commas_warn(self) -> None:
        write(self.root, "a.md", "---\ntype: Finding\ntags: sales, orders\n---\n")
        _, report, _ = run(self.root)
        self.assertTrue(any("ONE tag" in m and "one-item list" in m for m in messages(report, "warnings", "a.md")))

    def test_unknown_status_and_orphan_superseded_by_warn(self) -> None:
        write(self.root, "a.md", "---\ntype: Finding\nstatus: archived\n---\n")
        write(self.root, "b.md", "---\ntype: Finding\nsuperseded_by: /a.md\n---\n")
        _, report, _ = run(self.root)
        self.assertEqual(concept(report, "a.md")["status"], "archived")
        self.assertTrue(any("not current" in m for m in messages(report, "warnings", "a.md")))
        self.assertTrue(any("only with status: deprecated" in m for m in messages(report, "warnings", "b.md")))

    def test_extension_keys_are_accepted_at_any_level(self) -> None:
        write(self.root, "a.md", """
            ---
            type: Finding
            x-acme-confidence: high
            sources:
              - id: s
                resource: https://example.com
                x-acme-archived: https://archive.example/s
            ---
            Claim.[^s]

            [^s]: Source
            """)
        code, report, _ = run(self.root, "--strict")
        self.assertEqual(code, 0, report)

    # ---------------------------------------------------------------- provenance (§5.1, §7)

    def test_footnote_without_source_id_warns_but_footnote_in_code_does_not(self) -> None:
        write(self.root, "a.md", """
            ---
            type: Finding
            sources:
              - id: real
                resource: https://example.com
            ---
            One.[^real] Two.[^1] Inline `[^code]` span.

            ```
            [^fenced]
            ```

            [^real]: Real
            [^1]: Positional
            """)
        _, report, _ = run(self.root)
        warnings = messages(report, "warnings", "a.md")
        self.assertEqual(len(warnings), 1, warnings)
        self.assertIn("[^1]", warnings[0])

    def test_sources_entry_without_resource_and_duplicate_ids_warn(self) -> None:
        write(self.root, "a.md", """
            ---
            type: Finding
            sources:
              - id: a
                title: No resource
              - id: b
                resource: https://example.com/1
              - id: b
                resource: https://example.com/2
            ---
            """)
        _, report, _ = run(self.root)
        warnings = " | ".join(messages(report, "warnings", "a.md"))
        self.assertIn("no resource", warnings)
        self.assertIn("not unique", warnings)

    def test_free_text_author_warns_actor_author_does_not(self) -> None:
        write(self.root, "a.md", """
            ---
            type: Finding
            sources:
              - resource: https://example.com/1
                author: Jane Doe (Example News)
              - resource: https://example.com/2
                author: "org:example-news"
            ---
            """)
        _, report, _ = run(self.root)
        warnings = messages(report, "warnings", "a.md")
        self.assertEqual(len(warnings), 1, warnings)
        self.assertIn("sources[0].author", warnings[0])

    def test_list_of_authors_is_not_an_actor(self) -> None:
        write(self.root, "a.md", '---\ntype: Finding\nsources:\n  - resource: https://x.example\n    author: ["human:a", "human:b"]\n---\n')
        _, report, _ = run(self.root)
        self.assertTrue(any("sources[0].author is not an actor" in m for m in messages(report, "warnings", "a.md")))

    def test_usage_count_needs_a_window(self) -> None:
        write(self.root, "a.md", "---\ntype: Finding\nsources:\n  - resource: https://x.example\n    usage_count: 5\n---\n")
        _, report, _ = run(self.root)
        self.assertTrue(any("usage_window" in m for m in messages(report, "warnings", "a.md")))

    def test_scope_descriptor_resource_is_not_a_broken_path(self) -> None:
        write(self.root, "a.md", "---\ntype: Finding\nsources:\n  - resource: all queries in BigQuery project X\n---\n")
        _, report, _ = run(self.root)
        self.assertEqual(messages(report, "warnings", "a.md"), [])

    # ---------------------------------------------------------------- links and paths (§6)

    def test_relative_and_root_links_both_resolve_and_broken_links_warn(self) -> None:
        write(self.root, "topics/a.md", "---\ntype: Topic\n---\n[b](b.md) [c](/topics/b.md) [d](missing.md) [e](https://x.example)\n")
        write(self.root, "topics/b.md", "---\ntype: Topic\n---\n")
        code, report, _ = run(self.root)
        self.assertEqual(code, 0)
        warnings = messages(report, "warnings", "topics/a.md")
        self.assertEqual(len(warnings), 1, warnings)
        self.assertIn("missing.md", warnings[0])

    def test_percent_encoded_link_resolves(self) -> None:
        write(self.root, "my concept.md", "---\ntype: Topic\n---\n")
        write(self.root, "a.md", "---\ntype: Topic\n---\n[x](my%20concept.md)\n")
        _, report, _ = run(self.root)
        self.assertEqual(messages(report, "warnings", "a.md"), [])

    def test_link_out_of_the_bundle_root_is_not_read_or_reported(self) -> None:
        secret = Path(self._tmp.name) / "outside.md"
        secret.write_text("---\ntype: Secret\n---\nTOKEN-123\n", encoding="utf-8")
        write(self.root, "a.md", "---\ntype: Topic\n---\n[up](../outside.md) [gone](../../../../etc/nope.md)\n")
        _, report, proc = run(self.root)
        self.assertEqual(messages(report, "warnings", "a.md"), [])
        self.assertNotIn("TOKEN-123", proc.stdout)

    @unittest.skipIf(os.name == "nt", "symlinks need privileges on Windows")
    def test_symlink_out_of_the_bundle_is_not_read(self) -> None:
        secret = Path(self._tmp.name) / "secret.md"
        secret.write_text("---\ntype: Secret\ntitle: TOKEN-123\n---\n", encoding="utf-8")
        os.symlink(secret, self.root / "leak.md")
        _, report, proc = run(self.root)
        self.assertNotIn("TOKEN-123", proc.stdout)
        self.assertNotIn("leak.md", [c["path"] for c in report["concepts"]])
        self.assertTrue(any("leaves the bundle root" in m for m in messages(report, "warnings", "leak.md")))

    def test_dot_directories_are_not_part_of_the_bundle(self) -> None:
        write(self.root, ".git/notes.md", "---\ntype: [broken\n---\n")
        code, report, _ = run(self.root)
        self.assertEqual(code, 0)
        self.assertEqual(report["errors"], [])

    def test_bare_path_field_uses_v02_fallback_only_for_legacy_bundles(self) -> None:
        write(self.root, "policies/p.md", "---\ntype: Policy\n---\n")
        write(self.root, "metrics/m.md", "---\ntype: Metric\nsources:\n  - resource: policies/p.md\n---\n")
        _, report, _ = run(self.root)  # okf_version 0.3: resolves from metrics/, so it is missing
        self.assertTrue(any("does not resolve" in m for m in messages(report, "warnings", "metrics/m.md")))
        write(self.root, "index.md", '---\nokf_version: "0.2"\n---\n')
        _, report, _ = run(self.root)
        self.assertTrue(any("v0.2 fallback" in m for m in messages(report, "warnings", "metrics/m.md")))

    # ---------------------------------------------------------------- attested computation (§10)

    def test_computation_without_runtime_or_block_warns(self) -> None:
        write(self.root, "c.md", "---\ntype: Attested Computation\n---\n# Computation\n\nNo block here.\n\n# Notes\n\n```sql\nSELECT 1\n```\n")
        _, report, _ = run(self.root)
        warnings = " | ".join(messages(report, "warnings", "c.md"))
        self.assertIn("no runtime", warnings)
        self.assertIn("no computation", warnings)
        self.assertTrue(any("no attester" in m for m in messages(report, "notes", "c.md")))

    def test_computation_section_ends_at_same_level_heading(self) -> None:
        write(self.root, "c.md", "---\ntype: Attested Computation\nruntime: postgres\n---\n## Computation\n\n### Detail\n\n```sql\nSELECT 1\n```\n")
        _, report, _ = run(self.root)
        self.assertFalse(any("no computation" in m for m in messages(report, "warnings", "c.md")))

    # ---------------------------------------------------------------- CLI

    def test_exit_codes(self) -> None:
        write(self.root, "a.md", "---\ntype: Finding\ntags: one, two\n---\n")
        code, _, _ = run(self.root)
        self.assertEqual(code, 0)
        code, _, _ = run(self.root, "--strict")
        self.assertEqual(code, 1)
        proc = subprocess.run([sys.executable, str(SCRIPT), str(self.root / "nope")], capture_output=True, text=True)
        self.assertEqual(proc.returncode, 2)
        proc = subprocess.run([sys.executable, str(SCRIPT), str(self.root), "--now", "soon"], capture_output=True, text=True)
        self.assertEqual(proc.returncode, 2)

    def test_text_output_ends_with_verdict(self) -> None:
        write(self.root, "a.md", "---\ntype: Finding\n---\n")
        proc = subprocess.run([sys.executable, str(SCRIPT), str(self.root)], capture_output=True, text=True)
        self.assertEqual(proc.returncode, 0)
        self.assertEqual(proc.stdout.strip().splitlines()[-1], "CONFORMANT")

    def test_never_writes_into_the_bundle(self) -> None:
        self.appendix_a()
        before = {p: p.stat().st_mtime_ns for p in self.root.rglob("*")}
        run(self.root)
        after = {p: p.stat().st_mtime_ns for p in self.root.rglob("*")}
        self.assertEqual(before, after)


class MissingYamlTest(unittest.TestCase):
    def test_missing_pyyaml_is_reported(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            shim = Path(tmp) / "yaml.py"
            shim.write_text("raise ImportError('blocked for test')\n", encoding="utf-8")
            env = dict(os.environ, PYTHONPATH=tmp)
            proc = subprocess.run([sys.executable, str(SCRIPT), tmp], capture_output=True, text=True, env=env)
            self.assertEqual(proc.returncode, 2)
            self.assertIn("PyYAML is required", proc.stderr)


if __name__ == "__main__":
    unittest.main()
