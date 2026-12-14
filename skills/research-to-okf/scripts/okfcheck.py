#!/usr/bin/env python3
"""Read-only validator for Open Knowledge Format (OKF) v0.3 bundles.

Usage:
    python3 okfcheck.py <bundle-root> [--now <RFC 3339 instant>] [--strict] [--json]

Needs Python 3.9+ and PyYAML (`pip install pyyaml`, or `uv run --with pyyaml python okfcheck.py ...`).

What it reports
  ERRORS    are failures of bundle conformance (SPEC §11.1) or of a producer MUST:
            a frontmatter block that does not parse as a YAML mapping, or that is not
            closed by a `---` line (§4); a duplicate frontmatter key (§4); frontmatter
            in a non-root index.md (§8) or in any log.md (§9); a log.md date heading
            that is not YYYY-MM-DD (§9); a root index.md frontmatter that is not a mapping.
  WARNINGS  are SHOULD-level problems, or values a consumer will ignore or read
            differently than the producer probably meant: a .md file that is not a
            concept (§3.2), malformed timestamps (§5), a scalar `tags` (§11.2), an unknown
            `status` (§5.4), `verified`/`generated`/`sources` entries missing their
            REQUIRED keys, a footnote with no matching `sources[].id` (§5.1), broken
            links and path fields (§6), a path field that only resolves through the
            v0.2 bundle-root fallback (§6.2), Attested Computation gaps (§10), and a
            missing root index.md or `okf_version` (§8.1).
  NOTES     are information, not defects: stale concepts (§5.5), verifications that
            are older than `generated.at` (§5.3), computations without an attester.

For every concept it prints the trust tier (calculated only from current verification
events, §5.3), the freshness at --now (default: the current UTC time), and the path.

Exit code: 0 when there are no errors (and, with --strict, no warnings); 1 otherwise;
2 on bad usage or when PyYAML is missing. It never writes a file, never follows a
symbolic link out of the bundle root, and never reads a link target outside the root.
"""
from __future__ import annotations

import datetime as dt
import json
import os
import re
import sys
import urllib.parse
from pathlib import Path, PurePosixPath

try:
    import yaml
except ImportError:  # pragma: no cover - exercised only without PyYAML
    yaml = None

RESERVED = {"index.md", "log.md"}
STATUSES = {"draft", "stable", "deprecated"}
MAX_FRONTMATTER_BYTES = 1_000_000

DATE_TIME = re.compile(
    r"^(\d{4})-(\d{2})-(\d{2})[Tt](\d{2}):(\d{2}):(\d{2})(\.\d+)?([Zz]|[+-](?:[01]\d|2[0-3]):[0-5]\d)$"
)
FULL_DATE = re.compile(r"^(\d{4})-(\d{2})-(\d{2})$")
ACTOR = re.compile(r"^(?:[^\s/:]+/\S+|[A-Za-z][A-Za-z0-9+.-]*:\S+)$")
SCHEME = re.compile(r"^[A-Za-z][A-Za-z0-9+.-]*:")
FENCE_OPEN = re.compile(r"^ {0,3}(`{3,}|~{3,})")
LIST_ITEM = re.compile(r"^ {0,3}([-*+]|\d{1,9}[.)])(\s|$)")
INLINE_CODE = re.compile(r"(`+)(?:(?!\1).)+?\1")
INLINE_LINK = re.compile(r"\]\(\s*(<[^>]*>|[^)\s]+)(?:\s+(?:\"[^\"]*\"|'[^']*'|\([^)]*\)))?\s*\)")
REF_DEF = re.compile(r"^ {0,3}\[(?!\^)[^\]]+\]:\s*(<[^>]*>|\S+)", re.M)
FOOTNOTE = re.compile(r"\[\^([^\]\s]+)\]")
ATX = re.compile(r"^ {0,3}(#{1,6})(?:[ \t]+(.*?))?[ \t#]*$")
LOG_HEADING = re.compile(r"^## (.*?)\s*$", re.M)


# --------------------------------------------------------------------------- YAML

if yaml is not None:

    class DuplicateKeyError(yaml.YAMLError):
        pass

    class StrictLoader(yaml.SafeLoader):
        """SafeLoader that refuses duplicate mapping keys (SPEC §4: producers MUST NOT write them)."""

    # Preserve timestamp spelling for RFC 3339 validation and YAML 1.2 IDs like "on".
    StrictLoader.yaml_implicit_resolvers = {
        key: [(tag, pattern) for tag, pattern in rules
              if tag not in ("tag:yaml.org,2002:timestamp", "tag:yaml.org,2002:bool")]
        for key, rules in yaml.SafeLoader.yaml_implicit_resolvers.items()
    }
    StrictLoader.add_implicit_resolver("tag:yaml.org,2002:bool",
                                       re.compile(r"^(true|True|TRUE|false|False|FALSE)$"), list("tTfF"))

    def _construct_mapping(loader, node, deep=False):
        loader.flatten_mapping(node)
        seen = set()
        for key_node, _ in node.value:
            key = loader.construct_object(key_node, deep=deep)
            try:
                hashable_key = key if not isinstance(key, (list, dict)) else repr(key)
                duplicate = hashable_key in seen
                seen.add(hashable_key)
            except TypeError:
                duplicate = False
            if duplicate:
                raise DuplicateKeyError(f"duplicate key {key!r} (line {key_node.start_mark.line + 2})")
        return yaml.SafeLoader.construct_mapping(loader, node, deep=deep)

    StrictLoader.add_constructor(yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, _construct_mapping)


def load_yaml(text):
    """Return (value, error_message). Never raises."""
    if len(text.encode("utf-8")) > MAX_FRONTMATTER_BYTES:
        return None, f"frontmatter is larger than {MAX_FRONTMATTER_BYTES} bytes"
    try:
        return yaml.load(text, Loader=StrictLoader), None  # noqa: S506 - StrictLoader is a SafeLoader
    except DuplicateKeyError as e:
        return None, f"DUP:{e}"
    except (yaml.YAMLError, ValueError, OverflowError) as e:
        return None, " ".join(str(e).split())
    except RecursionError:
        return None, "frontmatter is nested too deeply to parse"


def split_frontmatter(text):
    """Return (state, frontmatter_text, body); state is 'none', 'ok' or 'unterminated' (§4)."""
    if text.startswith("﻿"):
        text = text[1:]
    lines = text.split("\n")
    if lines[0] != "---":
        return "none", None, text
    for i in range(1, len(lines)):
        if lines[i] == "---":
            return "ok", "\n".join(lines[1:i]), "\n".join(lines[i + 1:])
    return "unterminated", None, text


# --------------------------------------------------------------------------- body

def strip_code(body):
    """Remove fenced and indented code blocks and inline code spans (approximates CommonMark)."""
    out, fence, in_code, prev_blank, in_list = [], None, False, True, False
    for line in body.split("\n"):
        if fence:
            m = FENCE_OPEN.match(line)
            if m and m.group(1)[0] == fence[0] and len(m.group(1)) >= len(fence) and not line.strip(" `~"):
                fence = None
            prev_blank = False
            continue
        blank = not line.strip()
        indented = line.startswith("    ") or line.startswith("\t")
        if in_code:
            if blank or indented:
                prev_blank = blank
                continue
            in_code = False
        if not blank and indented and prev_blank and not in_list:
            in_code = True
            prev_blank = False
            continue
        m = FENCE_OPEN.match(line)
        if m:
            fence = m.group(1)
            prev_blank = False
            continue
        if not blank and not indented:
            in_list = bool(LIST_ITEM.match(line))
        out.append(INLINE_CODE.sub("", line))
        prev_blank = blank
    return "\n".join(out)


def computation_block(body):
    """§10.3: count fenced blocks in the first section headed `Computation`, at any ATX level."""
    level, fences, fence = None, 0, None
    for line in body.split("\n"):
        if fence:
            m = FENCE_OPEN.match(line)
            if m and m.group(1)[0] == fence[0] and len(m.group(1)) >= len(fence) and not line.strip(" `~"):
                fence = None
            continue
        m = FENCE_OPEN.match(line)
        if m:
            fence = m.group(1)
            if level is not None:
                fences += 1
            continue
        h = ATX.match(line)
        if h:
            depth, title = len(h.group(1)), (h.group(2) or "").strip()
            if level is not None and depth <= level:
                break
            if level is None and title == "Computation":
                level = depth
    return level is not None, fences


# --------------------------------------------------------------------------- values

def empty(value):
    """§11.2 rule 1: null, empty string and empty list are the same as absent."""
    return value is None or value == "" or value == []


def as_list(value):
    """§11.2 rule 2: a single item counts as a list with one item."""
    if empty(value):
        return []
    return value if isinstance(value, list) else [value]


def parse_instant(value):
    """Return (aware datetime or None, kind) where kind is 'date-time', 'date', or 'invalid' (§5)."""
    if isinstance(value, dt.datetime):
        if value.tzinfo is None:
            return None, "invalid"
        return value, "date-time"
    if isinstance(value, dt.date):
        return dt.datetime(value.year, value.month, value.day, tzinfo=dt.timezone.utc), "date"
    if not isinstance(value, str):
        return None, "invalid"
    s = value.strip()
    m = FULL_DATE.match(s)
    if m:
        try:
            d = dt.date(int(m[1]), int(m[2]), int(m[3]))
        except ValueError:
            return None, "invalid"
        return dt.datetime(d.year, d.month, d.day, tzinfo=dt.timezone.utc), "date"
    if DATE_TIME.match(s):
        try:
            parsed = dt.datetime.fromisoformat(s[:-1] + "+00:00" if s[-1] in "Zz" else s)
        except ValueError:
            return None, "invalid"
        return parsed, "date-time"
    return None, "invalid"


def show(value):
    return value.isoformat() if isinstance(value, (dt.date, dt.datetime)) else repr(value)


# --------------------------------------------------------------------------- checker

class Checker:
    def __init__(self, root, now):
        self.root = root.resolve()
        self.now = now
        self.errors, self.warnings, self.notes, self.concepts = [], [], [], []
        self.legacy = True  # okf_version 0.2 or earlier, or none declared (§6.2 fallback)

    # --- reporting
    def error(self, rel, msg):
        self.errors.append({"path": rel, "message": msg})

    def warn(self, rel, msg):
        self.warnings.append({"path": rel, "message": msg})

    def note(self, rel, msg):
        self.notes.append({"path": rel, "message": msg})

    # --- discovery (§3.2 rules 4 and 5)
    def files(self):
        for dirpath, dirnames, filenames in os.walk(self.root, followlinks=False):
            dirnames[:] = sorted(d for d in dirnames if not d.startswith("."))
            for name in sorted(filenames):
                if name.startswith(".") or not name.endswith(".md"):
                    continue
                path = Path(dirpath) / name
                rel = path.relative_to(self.root).as_posix()
                if path.is_symlink() and not self.inside(path):
                    self.warn(rel, "symbolic link leaves the bundle root or cannot resolve; not read (§3.2)")
                    continue
                if path.is_file():
                    yield path, rel

    def inside(self, path):
        try:
            path.resolve().relative_to(self.root)
            return True
        except (ValueError, OSError, RuntimeError):
            return False

    # --- path resolution (§6)
    def resolve(self, value, base_dir):
        """Return ('external'|'found'|'fallback'|'missing'|'outside', path). Never reads outside the root."""
        if SCHEME.match(value):
            return "external", None
        target = urllib.parse.unquote(value.split("#", 1)[0].split("?", 1)[0])
        if not target:
            return "found", None  # same-document fragment
        if target.startswith("/"):
            candidate = self.root / target.lstrip("/")
        else:
            candidate = base_dir / target
        if not self.inside(candidate):
            return "outside", None
        if candidate.exists():
            return "found", candidate
        if not target.startswith("/") and self.legacy:
            fallback = self.root / target
            if self.inside(fallback) and fallback.exists():
                return "fallback", fallback
        return "missing", None

    def check_path_field(self, rel, base_dir, field, value, descriptor_ok=False):
        if not isinstance(value, str) or not value.strip():
            if not empty(value):
                self.warn(rel, f"{field} should be a path or URI string; found {show(value)}")
            return
        value = value.strip()
        if descriptor_ok and (" " in value or not ("/" in value or "." in value)):
            return  # a scope descriptor, not a path (§5.1)
        state, _ = self.resolve(value, base_dir)
        if state == "missing":
            self.warn(rel, f"{field} {value!r} does not resolve to a file in the bundle (§6.2)")
        elif state == "fallback":
            self.warn(rel, f"{field} {value!r} resolves only from the bundle root through the v0.2 fallback; write /{value} (§6.2)")

    # --- timestamps (§5)
    def check_instant(self, rel, field, value, prefer_date_time=False):
        if empty(value):
            return None
        parsed, kind = parse_instant(value)
        if kind == "invalid":
            self.warn(rel, f"{field} is not an RFC 3339 date-time with an offset or a full date (§5); found {show(value)}")
        elif kind == "date" and prefer_date_time:
            self.warn(rel, f"{field} should be a date-time, because consumers compare it (§5); found {show(value)}")
        return parsed

    def check_actor(self, rel, field, value):
        if empty(value):
            return False
        if not isinstance(value, str) or not ACTOR.fullmatch(value.strip()):
            self.warn(rel, f"{field} is not an actor (<producer>/<version> or <scheme>:<id>, §7); found {show(value)}")
            return False
        return True

    # --- files
    def run(self):
        root_index = self.root / "index.md"
        if self.inside(root_index) and root_index.is_file():
            self.check_root_index(root_index)
        else:
            self.warn("index.md", 'no bundle-root index.md; add one with okf_version: "0.3" (§8.1)')
        for path, rel in self.files():
            if rel == "index.md":
                continue
            try:
                text = path.read_text(encoding="utf-8").replace("\r\n", "\n")
            except UnicodeDecodeError as e:
                self.error(rel, f"not valid UTF-8 ({e.reason}) (§4)")
                continue
            except OSError as e:
                self.error(rel, f"cannot be read: {e.strerror}")
                continue
            if path.name == "log.md":
                self.check_log(rel, text)
            elif path.name == "index.md":
                state, _, body = split_frontmatter(text)
                if state != "none":
                    self.error(rel, "an index.md below the bundle root has frontmatter (§8)")
                self.check_links(rel, path.parent, body if state == "ok" else text, set(), footnotes=False)
            else:
                self.check_concept(path, rel, text)

    def check_root_index(self, path):
        rel = "index.md"
        try:
            text = path.read_text(encoding="utf-8").replace("\r\n", "\n")
        except (UnicodeDecodeError, OSError) as e:
            self.error(rel, f"cannot be read as UTF-8: {e}")
            return
        state, fm_text, body = split_frontmatter(text)
        if state == "unterminated":
            self.error(rel, "frontmatter is not closed by a '---' line (§4)")
            return
        if state == "none":
            self.warn(rel, 'root index.md has no frontmatter; add okf_version: "0.3" (§8.1)')
        else:
            fm, problem = load_yaml(fm_text)
            if problem:
                self.error(rel, ("duplicate frontmatter key: " + problem[4:]) if problem.startswith("DUP:")
                           else f"frontmatter does not parse as YAML: {problem} (§4)")
                return
            if not isinstance(fm, dict):
                self.error(rel, "root index.md frontmatter is not a mapping (§4, §8.1)")
                return
            version = fm.get("okf_version")
            if empty(version):
                self.warn(rel, 'root index.md has no okf_version; add okf_version: "0.3" (§8.1)')
            else:
                if not isinstance(version, str):
                    self.warn(rel, f'quote okf_version as a string, e.g. "0.3" (§4, §8.1); found {show(version)}')
                text_version = str(version).strip()
                m = re.match(r"^(\d+)\.(\d+)$", text_version)
                if m and (int(m[1]), int(m[2])) >= (0, 3):
                    self.legacy = False
                elif not m:
                    self.warn(rel, f"okf_version is not <major>.<minor> (§12); found {show(version)}")
            if "license" in fm and isinstance(fm["license"], str):
                lic = fm["license"].strip()
                if ("/" in lic or lic.endswith((".md", ".txt"))) and not SCHEME.match(lic):
                    self.check_path_field(rel, self.root, "license", lic)
        self.check_links(rel, self.root, body if state == "ok" else text, set(), footnotes=False)

    def check_log(self, rel, text):
        state, _, body = split_frontmatter(text)
        if state != "none":
            self.error(rel, "log.md has frontmatter; log.md has no frontmatter (§9)")
            body = body if state == "ok" else text
        previous = None
        for heading in LOG_HEADING.findall(strip_code(body)):
            if parse_instant(heading)[1] != "date":
                self.error(rel, f"log.md date heading is not YYYY-MM-DD: '## {heading}' (§9)")
                continue
            if previous is not None and heading > previous:
                self.warn(rel, f"log.md puts the newest date first; {heading} follows {previous} (§9)")
            previous = heading

    def check_concept(self, path, rel, text):
        state, fm_text, body = split_frontmatter(text)
        if state == "none":
            self.warn(rel, "not a concept: no frontmatter (§3.2); fine for a README or AGENTS.md")
            return
        if state == "unterminated":
            self.error(rel, "frontmatter is not closed by a '---' line (§4)")
            return
        fm, problem = load_yaml(fm_text)
        if problem:
            if problem.startswith("DUP:"):
                self.error(rel, f"frontmatter repeats a key, which producers MUST NOT do (§4): {problem[4:]}")
            else:
                self.error(rel, f"frontmatter does not parse as a YAML mapping (§4, §11.1): {problem}")
            return
        if not isinstance(fm, dict):
            self.error(rel, "frontmatter is not a YAML mapping (§4, §11.1)")
            return
        typ = fm.get("type")
        if empty(typ) or (isinstance(typ, str) and not typ.strip()):
            self.warn(rel, "not a concept: frontmatter has no non-empty type (§3.2)")
            return
        if not isinstance(typ, str):
            self.warn(rel, f"type should be a string (§4.1); found {show(typ)}")
        base = path.parent

        tags = fm.get("tags")
        if isinstance(tags, str) and tags.strip():
            self.warn(rel, f"tags is a scalar, which consumers read as ONE tag {tags!r} (§11.2); preserve it as a one-item list")
        elif not empty(tags) and not isinstance(tags, list):
            self.warn(rel, f"tags should be a YAML list of strings (§4.1); found {show(tags)}")

        status = fm.get("status")
        status_value = "stable" if empty(status) else str(status)
        if not empty(status) and status_value not in STATUSES:
            self.warn(rel, f"status {show(status)} is not draft|stable|deprecated; consumers treat it as not current (§5.4)")
        if not empty(fm.get("superseded_by")):
            if status != "deprecated":
                self.warn(rel, "superseded_by has a meaning only with status: deprecated (§5.4)")
            self.check_path_field(rel, base, "superseded_by", fm.get("superseded_by"))

        if not empty(fm.get("resource")):
            self.check_path_field(rel, base, "resource", fm.get("resource"))

        # generated (§5.2)
        generated = fm.get("generated")
        generated_at, generated_bad = None, False
        if not empty(generated):
            if not isinstance(generated, dict) or empty(generated.get("by")):
                self.warn(rel, "generated needs a by actor (§5.2); consumers ignore it")
            else:
                self.check_actor(rel, "generated.by", generated.get("by"))
                generated_at = self.check_instant(rel, "generated.at", generated.get("at"), prefer_date_time=True)
                generated_bad = generated_at is None

        # verified (§5.2, §5.3)
        events = []
        for i, event in enumerate(as_list(fm.get("verified"))):
            field = f"verified[{i}]"
            if not isinstance(event, dict) or empty(event.get("by")) or empty(event.get("at")):
                self.warn(rel, f"{field} needs both by and at; consumers ignore it (§5.2)")
                continue
            if not self.check_actor(rel, f"{field}.by", event.get("by")):
                continue
            at = self.check_instant(rel, f"{field}.at", event.get("at"), prefer_date_time=True)
            if at is not None:
                events.append((str(event.get("by")).strip(), at))
        if generated_bad:
            current = []  # cannot prove any event is current; the safe direction is down
        elif generated_at is None:
            current = events
        else:
            current = [e for e in events if e[1] >= generated_at]
        if events and generated_bad:
            self.warn(rel, "missing or invalid generated.at prevents confirming whether verifications are current (§5.3)")
        elif len(current) < len(events):
            self.note(rel, f"{len(events) - len(current)} verification(s) are older than generated.at and do not count (§5.3)")
        if not current:
            tier = "unverified"
        elif any(by.startswith("human:") for by, _ in current):
            tier = "human-reviewed"
        else:
            tier = "machine-confirmed"

        # lifecycle (§5.5)
        stale_raw = fm.get("stale_after")
        if empty(stale_raw):
            freshness = "fresh"
        else:
            stale_at, kind = parse_instant(stale_raw)
            if kind == "invalid":
                freshness = "malformed"
                self.warn(rel, f"stale_after does not parse, so it is never fresh (§5.5); found {show(stale_raw)}")
            elif self.now >= stale_at:
                freshness = "stale"
                self.note(rel, f"stale: stale_after {show(stale_raw)} has passed (§5.5)")
            else:
                freshness = "fresh"

        # sources (§5.1)
        ids, has_usage_count = set(), False
        top_window = fm.get("usage_window")
        self.check_window(rel, "usage_window", top_window)
        for i, source in enumerate(as_list(fm.get("sources"))):
            field = f"sources[{i}]"
            if not isinstance(source, dict):
                self.warn(rel, f"{field} is not a mapping; consumers ignore it (§5.1)")
                continue
            resource = source.get("resource")
            if not isinstance(resource, str) or not resource.strip():
                self.warn(rel, f"{field} has no resource string, which is REQUIRED; consumers ignore it (§5.1)")
                continue
            self.check_path_field(rel, base, f"{field}.resource", resource, descriptor_ok=True)
            sid = source.get("id")
            if not empty(sid):
                if str(sid) in ids:
                    self.warn(rel, f"{field}.id {str(sid)!r} is not unique (§5.1)")
                ids.add(str(sid))
            self.check_actor(rel, f"{field}.author", source.get("author"))
            self.check_instant(rel, f"{field}.last_modified", source.get("last_modified"))
            self.check_window(rel, f"{field}.usage_window", source.get("usage_window"))
            count = source.get("usage_count")
            if not empty(count):
                if isinstance(count, bool) or not isinstance(count, int) or count < 0:
                    self.warn(rel, f"{field}.usage_count should be a non-negative integer (§5.1); found {show(count)}")
                if empty(source.get("usage_window")):
                    has_usage_count = True
        if has_usage_count and empty(top_window):
            self.warn(rel, "usage_count has no usage_window that gives its period (§5.1)")

        # Attested Computation (§10)
        if isinstance(typ, str) and typ.strip() == "Attested Computation":
            self.check_computation(rel, base, fm, body)

        self.check_links(rel, base, body, ids, footnotes=True)
        self.concepts.append({"path": rel, "type": str(typ), "tier": tier, "freshness": freshness, "status": status_value})

    def check_window(self, rel, field, window):
        if empty(window):
            return
        if not isinstance(window, dict):
            self.warn(rel, f"{field} should be a {{ from, to }} mapping (§5.1)")
            return
        for key in ("from", "to"):
            self.check_instant(rel, f"{field}.{key}", window.get(key))

    def check_computation(self, rel, base, fm, body):
        if empty(fm.get("runtime")):
            self.warn(rel, "Attested Computation has no runtime, which is REQUIRED for this type; not attestable (§10.2)")
        has_section, fences = computation_block(body)
        if not empty(fm.get("computation")):
            self.check_path_field(rel, base, "computation", fm.get("computation"))
            if fences:
                self.warn(rel, "computation field is set, so drop the fenced block from the Computation section (§10.3)")
        elif not has_section or fences == 0:
            self.warn(rel, "no computation: no computation field and no fenced block under a Computation heading; not attestable (§10.3)")
        elif fences > 1:
            self.warn(rel, f"Computation section has {fences} fenced blocks; consumers use only the first (§10.3)")
        for i, param in enumerate(as_list(fm.get("parameters"))):
            if not isinstance(param, dict) or empty(param.get("name")) or empty(param.get("type")):
                self.warn(rel, f"parameters[{i}] needs name and type (§10.2)")
        for key in ("executor", "attester"):
            value = fm.get(key)
            if empty(value):
                continue
            if not isinstance(value, dict) or empty(value.get("resource")):
                self.warn(rel, f"{key} should be a mapping with a resource (§10.2)")
            else:
                self.check_path_field(rel, base, f"{key}.resource", value.get("resource"))
        if empty(fm.get("attester")):
            self.note(rel, "no attester, so consumers MUST NOT show its values as attested (§10.2)")

    def check_links(self, rel, base, body, ids, footnotes):
        prose = strip_code(body)
        if footnotes:
            for label in sorted(set(FOOTNOTE.findall(prose))):
                if label not in ids:
                    self.warn(rel, f"footnote [^{label}] has no sources entry with that id (§5.1)")
        targets = [m.group(1) for m in INLINE_LINK.finditer(prose)] + [m.group(1) for m in REF_DEF.finditer(prose)]
        for raw in targets:
            target = raw[1:-1].strip() if raw.startswith("<") else raw
            state, _ = self.resolve(target, base)
            if state == "missing":
                self.warn(rel, f"broken link {target!r}: target is not in the bundle (§6.1; tolerated)")
            elif state == "fallback":
                self.warn(rel, f"link {target!r} resolves only from the bundle root; under v0.3 it resolves from this file's directory (§6)")


def main(argv):
    args = argv[1:]
    as_json = strict = False
    now = dt.datetime.now(dt.timezone.utc)
    positional = []
    i = 0
    while i < len(args):
        a = args[i]
        if a == "--json":
            as_json = True
        elif a == "--strict":
            strict = True
        elif a == "--now" and i + 1 < len(args):
            parsed, kind = parse_instant(args[i + 1])
            if parsed is None:
                print(f"okfcheck: --now is not an RFC 3339 instant: {args[i + 1]!r}", file=sys.stderr)
                return 2
            now = parsed
            i += 1
        elif a in ("-h", "--help"):
            print(__doc__)
            return 0
        else:
            positional.append(a)
        i += 1
    if len(positional) != 1 or not Path(positional[0]).is_dir():
        print("usage: python3 okfcheck.py <bundle-root> [--now <instant>] [--strict] [--json]", file=sys.stderr)
        return 2
    if yaml is None:
        print("okfcheck: PyYAML is required (pip install pyyaml, or uv run --with pyyaml ...)", file=sys.stderr)
        return 2

    checker = Checker(Path(positional[0]), now)
    checker.run()
    conformant = not checker.errors
    failed = not conformant or (strict and checker.warnings)

    if as_json:
        print(json.dumps({
            "okf_version_checked": "0.3",
            "conformant": conformant,
            "concepts": checker.concepts,
            "errors": checker.errors,
            "warnings": checker.warnings,
            "notes": checker.notes,
        }, indent=2))
        return 1 if failed else 0

    for c in checker.concepts:
        print(f"{c['tier']:18} {c['freshness']:9} {c['status']:10} {c['type'][:28]:28} {c['path']}")
    print()
    for title, items in (("ERRORS", checker.errors), ("WARNINGS", checker.warnings), ("NOTES", checker.notes)):
        print(f"{title} ({len(items)}):" + ("" if items else " none"))
        for item in items:
            print(f"  {item['path']}: {item['message']}")
    print("CONFORMANT" if conformant else "NOT CONFORMANT")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
