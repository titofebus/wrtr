"""Every doc stays evergreen: rules and run-time lookups, never snapshots.

Whoever edits a doc (a lane, a routine, an audit, a hand edit), AGENTS.md,
CLAUDE.md, the READMEs, docs/, the public skill under skill/ and the agent
skills describe how things work now. A tracker issue id, a PR number, a
calendar date, a commit hash or an "open items" list is true for a few days
and then steers later readers at stale work. Point-in-time facts belong in
the tracker, a dated report file, or git log. Every skill also states the
rule. The same check runs in gloam (`docs-evergreen` gate) and trygloam
(`tests/docs-evergreen.test.ts`).
"""

import re
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOC_SUFFIXES = {".md", ".mdx"}
AGENT_YAML_DIRS = ("skill", ".claude/skills", ".claude/agents")
AGENT_YAML_SUFFIXES = {".yaml", ".yml"}

# Records: files whose purpose is recording a point in time. They are the
# only docs outside the rule, and each one is listed here on purpose.
# wrtr has none; a dated report added to the repo is listed here.
RECORD_PATTERNS = ()

SKILL_FILE = re.compile(r"^(?:skill|\.claude/skills/[^/]+)/SKILL\.md$")
SKILL_RULE_MARKER = "`docs-evergreen`"

MONTHS = (
    r"(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|June?|July?"
    r"|Aug(?:ust)?|Sep(?:t(?:ember)?)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)"
)
STANDARD_ID_PREFIXES = {
    "AES", "CVE", "DNS", "ES", "GHSA", "HS", "HTTP", "IEEE", "ISO", "PS",
    "RFC", "RS", "SHA", "UTF", "WCAG",
}

# A worked example whose value is the point carries this on its line.
EXAMPLE_MARKER = re.compile(r"<!--\s*evergreen-ok:\s*\S[^>]*-->")

SNAPSHOT_PATTERNS = (
    ("tracker issue id", re.compile(r"\b([A-Z][A-Z0-9]{1,5})-\d{2,}\b"),
     lambda m: m.group(1) not in STANDARD_ID_PREFIXES),
    ("pull request or issue number",
     re.compile(r"\b(?:PR|pull request|issue)\s+#\d+\b", re.I), None),
    ("calendar date", re.compile(r"\b20\d{2}-[01]\d-[0-3]\d\b"), None),
    ("calendar date",
     re.compile(rf"\b{MONTHS}\.? (?:[0-3]?\d(?:st|nd|rd|th)?\b|20\d{{2}}\b)"),
     None),
    # A hex run joined to its neighbours by `-` or `_` is a segment of a
    # UUID or a slug, never a commit hash.
    ("commit hash",
     re.compile(r"(?<![\w-])(?=[0-9a-f]*[a-f])(?=[0-9a-f]*\d)[0-9a-f]{7,40}"
                r"(?![\w-])"), None),
    ("point-in-time status",
     re.compile(r"\b(?:known open items|currently open|open items:"
                r"|as of (?:today|now|this (?:week|month))"
                r"|remaining (?:bugs|issues|findings):)", re.I), None),
)


def snapshot_lines(source):
    hits = []
    for number, line in enumerate(source.split("\n"), start=1):
        if EXAMPLE_MARKER.search(line):
            continue
        for label, pattern, keep in SNAPSHOT_PATTERNS:
            if any(keep is None or keep(m) for m in pattern.finditer(line)):
                hits.append(f"{number} [{label}] {line.strip()}")
                break
    return hits


def _repo_files():
    """Tracked and not-ignored files, so gitignored clones (sloptotal/, the
    venv) and credentials never count as wrtr docs."""
    out = subprocess.run(
        ["git", "ls-files", "--cached", "--others", "--exclude-standard"],
        cwd=ROOT, capture_output=True, text=True, check=True,
    ).stdout
    return [rel for rel in out.splitlines() if (ROOT / rel).is_file()]


def is_record(rel):
    return any(pattern.search(rel) for pattern in RECORD_PATTERNS)


def doc_files():
    rels = []
    for rel in _repo_files():
        suffix = Path(rel).suffix
        if suffix in DOC_SUFFIXES or (
            suffix in AGENT_YAML_SUFFIXES
            and rel.startswith(tuple(f"{d}/" for d in AGENT_YAML_DIRS))
        ):
            rels.append(rel)
    return sorted(rel for rel in rels if not is_record(rel))


class TestDocsEvergreen(unittest.TestCase):
    def test_docs_hold_no_snapshots(self):
        files = doc_files()
        for expected in ("AGENTS.md", "README.md", "skill/SKILL.md",
                         "docs/start-here.md"):
            self.assertIn(expected, files)
        violations = [
            f"{rel}:{hit}"
            for rel in files
            for hit in snapshot_lines((ROOT / rel).read_text(encoding="utf-8"))
        ]
        self.assertEqual(violations, [])

    def test_every_skill_states_the_rule(self):
        skills = [rel for rel in doc_files() if SKILL_FILE.match(rel)]
        self.assertIn("skill/SKILL.md", skills)
        missing = [
            rel for rel in skills
            if SKILL_RULE_MARKER not in (ROOT / rel).read_text(encoding="utf-8")
        ]
        self.assertEqual(missing, [])

    def test_fires_on_each_stale_shape(self):
        for line in (
            "Ignore the legacy issues BCK-251 and BCK-253.",
            "The owner switched to auto-publish on Oct 13, 2026.",
            "Findings from the 2026-11-18 end-to-end test.",
            "The fix landed in ab03edf5.",
            "See PR #482 for the details.",
            "Known open items: the retry sweep fails.",
            "Shipped 2026-11-18. <!-- evergreen-ok: -->",
        ):
            self.assertEqual(len(snapshot_lines(line)), 1, line)

    def test_passes_rules_placeholders_and_standards(self):
        evergreen = "\n".join((
            "Only issues labeled Bug are in scope; list them live.",
            "Write the report to `reviews/audit-YYYY-MM-DD/`.",
            "Name the issue BCK-<number> in the commit message.",
            "Hash tokens with SHA-256 and encode them as UTF-8.",
            "Report what's still open and why.",
            "Round after the multiply to avoid IEEE-754 drift.",
            "Ids look like `action-3fa85f64-5717-4562-b3fc-2c963f66afa6`.",
            "New York 2027-05-01 is midnight. <!-- evergreen-ok: example -->",
        ))
        self.assertEqual(snapshot_lines(evergreen), [])


if __name__ == "__main__":
    unittest.main()
