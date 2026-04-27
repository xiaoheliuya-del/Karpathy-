#!/usr/bin/env python3
"""
lint.py — Knowledge Base Health Check

Performs 9 checks on the wiki/ directory and writes a report to
wiki/outputs/lint-YYYY-MM-DD.md

Usage:
    python 脚本/lint.py

Checks:
  1. YAML frontmatter validity
  2. Broken Wikilinks
  3. Index consistency
  4. Stub pages
  5. Near-duplicate concept names (Jaccard > 0.7)
  6. SHA-256 integrity
  7. Stale pages
  8. Cross-language duplicates
  9. Wikilink format compliance
"""

import hashlib
import os
import re
import sys
from datetime import datetime, timedelta
from pathlib import Path

# Fix Windows console encoding for emoji output
if sys.platform == "win32":
    import io
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

try:
    import yaml
except ImportError:
    print("ERROR: PyYAML is required. Install with: pip install pyyaml")
    sys.exit(1)


# ── Configuration ──────────────────────────────────────────────────────────

VAULT_ROOT = Path(__file__).resolve().parent.parent
WIKI_DIR = VAULT_ROOT / "wiki"
RAW_DIR = VAULT_ROOT / "raw"
OUTPUTS_DIR = WIKI_DIR / "输出"
REPORT_DATE = datetime.now().strftime("%Y-%m-%d")
REPORT_PATH = OUTPUTS_DIR / f"lint-{REPORT_DATE}.md"

# System files that are exempt from certain checks
SYSTEM_FILES = {"log.md", "index.md", "overview.md", "QUESTIONS.md"}
SYSTEM_DIRS = {"模板", "输出"}

STALE_THRESHOLDS = {"high": 90, "medium": 180, "low": 365}
STUB_THRESHOLD = 100  # characters


# ── Helpers ────────────────────────────────────────────────────────────────

def is_wiki_file(path: Path) -> bool:
    """Check if a path is a regular .md file under wiki/ (not system/template)."""
    rel = path.relative_to(WIKI_DIR)
    parts = rel.parts
    if len(parts) >= 1 and parts[0] in SYSTEM_DIRS:
        return False
    return path.suffix == ".md" and path.name not in SYSTEM_FILES


def is_system_file(path: Path) -> bool:
    """Check if path is a system file (excluded from graph)."""
    return path.name in SYSTEM_FILES


def is_graph_excluded(path: Path) -> bool:
    """Check if a file has graph-excluded: true in frontmatter."""
    fm = parse_frontmatter(path)
    return fm is not None and fm.get("graph-excluded", False) is True


def parse_frontmatter(path: Path) -> dict | None:
    """Parse YAML frontmatter from a markdown file. Returns None if invalid/missing."""
    try:
        content = path.read_text(encoding="utf-8")
    except Exception:
        return None

    # Match frontmatter between --- delimiters
    m = re.match(r"^---\s*\n(.*?)\n---", content, re.DOTALL)
    if not m:
        return None

    try:
        data = yaml.safe_load(m.group(1))
        if isinstance(data, dict):
            return data
        return None
    except yaml.YAMLError:
        return None


def get_body_text(path: Path) -> str:
    """Get the body text (after frontmatter) of a markdown file."""
    content = path.read_text(encoding="utf-8")
    # Strip frontmatter
    m = re.match(r"^---\s*\n.*?\n---\s*\n?", content, re.DOTALL)
    if m:
        content = content[m.end():]
    return content.strip()


def extract_wikilinks(text: str) -> list[tuple[str, str | None]]:
    """
    Extract all wikilinks from text.
    Returns list of (target, alias) tuples.
    [[page]]  → ("page", None)
    [[page|alias]] → ("page", "alias")
    """
    # Match [[...]] but not ![[...]] (embeds)
    pattern = r"(?<!\!)\[\[([^\]]+)\]\]"
    links = []
    for m in re.finditer(pattern, text):
        target = m.group(1)
        alias = None
        if "|" in target:
            target, alias = target.split("|", 1)
        links.append((target.strip(), alias))
    return links


def slug_to_path(slug: str, subdir: str = "concepts") -> Path:
    """Convert a wikilink slug to a file path under wiki/<subdir>/."""
    if not slug.endswith(".md"):
        slug = slug + ".md"
    return WIKI_DIR / subdir / slug


def compute_sha256(path: Path) -> str:
    """Compute SHA-256 hash of a file."""
    h = hashlib.sha256()
    h.update(path.read_bytes())
    return h.hexdigest()


def jaccard_similarity(s1: str, s2: str) -> float:
    """Compute Jaccard similarity between two strings based on character bigrams."""
    set1 = set(s1[i:i+2] for i in range(len(s1)-1))
    set2 = set(s2[i:i+2] for i in range(len(s2)-1))
    if not set1 and not set2:
        return 0.0  # Single-char strings (e.g. Chinese 「和」「礼」) are not similar
    intersection = set1 & set2
    union = set1 | set2
    return len(intersection) / len(union) if union else 0.0



# ── Check Functions ────────────────────────────────────────────────────────

def check_frontmatter() -> list[dict]:
    """Check 1: YAML frontmatter validity."""
    issues = []
    for path in sorted(WIKI_DIR.rglob("*.md")):
        if not is_wiki_file(path):
            continue
        fm = parse_frontmatter(path)
        if fm is None:
            issues.append({"severity": "ERROR", "file": str(path.relative_to(WIKI_DIR)), "detail": "Missing or invalid YAML frontmatter"})
        else:
            if "type" not in fm:
                issues.append({"severity": "WARNING", "file": str(path.relative_to(WIKI_DIR)), "detail": "Frontmatter missing 'type' field"})
            if "date" not in fm:
                issues.append({"severity": "WARNING", "file": str(path.relative_to(WIKI_DIR)), "detail": "Frontmatter missing 'date' field"})
    return issues


def check_broken_wikilinks() -> list[dict]:
    """Check 2: Broken Wikilinks."""
    issues = []
    existing_files = set()
    for path in WIKI_DIR.rglob("*.md"):
        rel = path.relative_to(WIKI_DIR)
        existing_files.add(rel.as_posix())
        existing_files.add(rel.with_suffix("").as_posix())

    for path in sorted(WIKI_DIR.rglob("*.md")):
        if not is_wiki_file(path) and not is_system_file(path):
            continue
        content = path.read_text(encoding="utf-8")
        links = extract_wikilinks(content)
        for target, alias in links:
            found = False
            for subdir in ["概念", "实体", "来源", "综合", "输出", "模板"]:
                candidate = f"{subdir}/{target}.md"
                if candidate in existing_files:
                    found = True
                    break
                candidate = f"{subdir}/{target}"
                if candidate in existing_files:
                    found = True
                    break
            if not found:
                if f"{target}.md" in existing_files or target in existing_files:
                    found = True
            if not found:
                issues.append({
                    "severity": "ERROR",
                    "file": str(path.relative_to(WIKI_DIR)),
                    "detail": f"Broken wikilink: [[{target}]]" + (f" (alias: {alias})" if alias else "")
                })
    return issues


def check_index_consistency() -> list[dict]:
    """Check 3: Index consistency."""
    issues = []
    index_path = WIKI_DIR / "index.md"
    if not index_path.exists():
        return [{"severity": "ERROR", "file": "index.md", "detail": "Index file not found"}]

    content = index_path.read_text(encoding="utf-8")
    links = extract_wikilinks(content)

    for target, alias in links:
        target_path = target if target.endswith(".md") else target + ".md"
        found = False
        for p in WIKI_DIR.rglob(target_path):
            if p.is_file():
                found = True
                break
        if not found:
            base = target_path.replace(".md", "")
            for p in WIKI_DIR.rglob(f"{base}.md"):
                if p.is_file():
                    found = True
                    break
        if not found:
            issues.append({
                "severity": "ERROR",
                "file": "index.md",
                "detail": f"Index references non-existent file: [[{target}]]"
            })
    return issues


def check_stub_pages() -> list[dict]:
    """Check 4: Stub pages."""
    issues = []
    for path in sorted(WIKI_DIR.rglob("*.md")):
        if not is_wiki_file(path):
            continue
        body = get_body_text(path)
        if len(body) < STUB_THRESHOLD:
            issues.append({
                "severity": "WARNING",
                "file": str(path.relative_to(WIKI_DIR)),
                "detail": f"Stub page: only {len(body)} chars of body content (< {STUB_THRESHOLD})"
            })
    return issues


def check_near_duplicate_concepts() -> list[dict]:
    """Check 5: Near-duplicate concept names (Jaccard > 0.7)."""
    issues = []
    concepts_dir = WIKI_DIR / "概念"
    if not concepts_dir.exists():
        return issues
    concept_files = sorted(concepts_dir.glob("*.md"))
    slugs = [f.stem for f in concept_files]
    for i in range(len(slugs)):
        for j in range(i + 1, len(slugs)):
            sim = jaccard_similarity(slugs[i], slugs[j])
            if sim > 0.7:
                aliases_i = set()
                aliases_j = set()
                fm_i = parse_frontmatter(concept_files[i])
                fm_j = parse_frontmatter(concept_files[j])
                if fm_i and "aliases" in fm_i and isinstance(fm_i["aliases"], list):
                    aliases_i = set(fm_i["aliases"])
                if fm_j and "aliases" in fm_j and isinstance(fm_j["aliases"], list):
                    aliases_j = set(fm_j["aliases"])
                alias_overlap = aliases_i & aliases_j
                detail = f"Similar slugs: [[{slugs[i]}]] (J={sim:.2f}) [[{slugs[j]}]]"
                if alias_overlap:
                    detail += f" + {len(alias_overlap)} overlapping alias(es): {alias_overlap}"
                issues.append({
                    "severity": "ERROR" if sim > 0.85 else "WARNING",
                    "file": f"概念/{slugs[i]}.md ↔ 概念/{slugs[j]}.md",
                    "detail": detail
                })
    return issues


def check_sha256_integrity() -> list[dict]:
    """Check 6: SHA-256 integrity."""
    issues = []
    sources_dir = WIKI_DIR / "来源"
    if not sources_dir.exists():
        return issues

    for path in sorted(sources_dir.glob("*.md")):
        fm = parse_frontmatter(path)
        if fm is None:
            continue
        raw_sha256 = fm.get("raw_sha256")
        raw_file = fm.get("raw_file")
        if not raw_file or not raw_sha256:
            continue
        raw_path = VAULT_ROOT / raw_file
        if not raw_path.exists():
            issues.append({
                "severity": "ERROR",
                "file": str(path.relative_to(WIKI_DIR)),
                "detail": f"Raw file not found: {raw_file}"
            })
            continue
        try:
            current_hash = compute_sha256(raw_path)
            if current_hash != raw_sha256:
                issues.append({
                    "severity": "ERROR",
                    "file": str(path.relative_to(WIKI_DIR)),
                    "detail": f"⚠ SOURCE MODIFIED: {raw_file} — SHA-256 changed"
                })
        except Exception as e:
            issues.append({
                "severity": "ERROR",
                "file": str(path.relative_to(WIKI_DIR)),
                "detail": f"Error reading raw file {raw_file}: {e}"
            })
    return issues


def check_stale_pages() -> list[dict]:
    """Check 7: Stale pages."""
    issues = []
    today = datetime.now()

    for path in sorted(WIKI_DIR.rglob("*.md")):
        if not is_wiki_file(path):
            continue
        fm = parse_frontmatter(path)
        if fm is None:
            continue
        threshold_str = STALE_THRESHOLDS.get(fm.get("domain_volatility", "medium"))
        if threshold_str is None:
            threshold_str = 180
        last_reviewed_str = fm.get("last_reviewed")
        if last_reviewed_str is None:
            continue
        try:
            last_reviewed = datetime.strptime(str(last_reviewed_str), "%Y-%m-%d")
        except (ValueError, TypeError):
            issues.append({
                "severity": "WARNING",
                "file": str(path.relative_to(WIKI_DIR)),
                "detail": f"Invalid last_reviewed date: {last_reviewed_str}"
            })
            continue
        days_since = (today - last_reviewed).days
        if days_since > threshold_str:
            issues.append({
                "severity": "WARNING",
                "file": str(path.relative_to(WIKI_DIR)),
                "detail": f"Stale: {days_since}d since review (threshold: {threshold_str}d)"
            })
    return issues


def check_cross_language_duplicates() -> list[dict]:
    """Check 8: Cross-language duplicates."""
    issues = []
    concepts_dir = WIKI_DIR / "概念"
    if concepts_dir.exists():
        concept_data = []
        for path in concepts_dir.glob("*.md"):
            fm = parse_frontmatter(path)
            if fm and "aliases" in fm and isinstance(fm["aliases"], list):
                concept_data.append((path.stem, set(fm["aliases"]), fm))
        for i in range(len(concept_data)):
            for j in range(i + 1, len(concept_data)):
                slug_i, aliases_i, _ = concept_data[i]
                slug_j, aliases_j, _ = concept_data[j]
                overlap = aliases_i & aliases_j
                if overlap:
                    issues.append({
                        "severity": "WARNING",
                        "file": f"概念/{slug_i}.md ↔ 概念/{slug_j}.md",
                        "detail": f"Aliases overlap ({len(overlap)} shared): {overlap}"
                    })
    return issues


def check_wikilink_format() -> list[dict]:
    """Check 9: Wikilink format compliance. (No restriction — Chinese filenames are used.)"""
    return []


# ── Report Generation ──────────────────────────────────────────────────────

def generate_report(all_issues: list[dict]) -> str:
    """Generate a markdown report."""
    lines = []
    lines.append("---")
    lines.append("type: lint-report")
    lines.append("graph-excluded: true")
    lines.append(f"date: {REPORT_DATE}")
    lines.append("---")
    lines.append("")
    lines.append(f"# Lint Report: {REPORT_DATE}")
    lines.append("")
    lines.append(f"_Generated by scripts/lint.py_")
    lines.append("")

    by_severity = {"ERROR": 0, "WARNING": 0, "INFO": 0}
    for issue in all_issues:
        sev = issue.get("severity", "INFO")
        by_severity[sev] = by_severity.get(sev, 0) + 1

    lines.append("## Summary")
    lines.append("")
    lines.append(f"- **Total issues**: {len(all_issues)}")
    lines.append(f"- **Errors**: {by_severity['ERROR']}")
    lines.append(f"- **Warnings**: {by_severity['WARNING']}")
    lines.append(f"- **Info**: {by_severity['INFO']}")
    lines.append("")

    check_names = [
        "1. YAML Frontmatter Validity",
        "2. Broken Wikilinks",
        "3. Index Consistency",
        "4. Stub Pages",
        "5. Near-Duplicate Concept Names",
        "6. SHA-256 Integrity",
        "7. Stale Pages",
        "8. Cross-Language Duplicates",
        "9. Wikilink Format Compliance",
    ]

    lines.append("## Checks Performed")
    lines.append("")
    for name in check_names:
        lines.append(f"- {name}")
    lines.append("")

    if not all_issues:
        lines.append("## Results")
        lines.append("")
        lines.append("_No issues found. All checks passed._")
        lines.append("")
    else:
        lines.append("## Issues Found")
        lines.append("")
        for i, issue in enumerate(all_issues, 1):
            sev = issue.get("severity", "INFO")
            icon = {"ERROR": "\U0001f534", "WARNING": "\U0001f7e1", "INFO": "\U0001f535"}.get(sev, "⚪")
            lines.append(f"{i}. {icon} **[{sev}]** `{issue['file']}` — {issue['detail']}")
        lines.append("")

    return "\n".join(lines)


def main():
    print("Running lint checks on wiki/ ...")
    print(f"   Report will be written to: {REPORT_PATH}")
    print()

    all_issues = []

    print("  [1/9] YAML Frontmatter Validity ... ", end="", flush=True)
    all_issues.extend(check_frontmatter())
    print(f"{len(all_issues)} issue(s)")

    print("  [2/9] Broken Wikilinks ... ", end="", flush=True)
    all_issues.extend(check_broken_wikilinks())
    print(f"{len(all_issues)} issue(s)")

    print("  [3/9] Index Consistency ... ", end="", flush=True)
    all_issues.extend(check_index_consistency())
    print(f"{len(all_issues)} issue(s)")

    print("  [4/9] Stub Pages ... ", end="", flush=True)
    all_issues.extend(check_stub_pages())
    print(f"{len(all_issues)} issue(s)")

    print("  [5/9] Near-Duplicate Concept Names ... ", end="", flush=True)
    all_issues.extend(check_near_duplicate_concepts())
    print(f"{len(all_issues)} issue(s)")

    print("  [6/9] SHA-256 Integrity ... ", end="", flush=True)
    all_issues.extend(check_sha256_integrity())
    print(f"{len(all_issues)} issue(s)")

    print("  [7/9] Stale Pages ... ", end="", flush=True)
    all_issues.extend(check_stale_pages())
    print(f"{len(all_issues)} issue(s)")

    print("  [8/9] Cross-Language Duplicates ... ", end="", flush=True)
    all_issues.extend(check_cross_language_duplicates())
    print(f"{len(all_issues)} issue(s)")

    print("  [9/9] Wikilink Format Compliance ... ", end="", flush=True)
    all_issues.extend(check_wikilink_format())
    print(f"{len(all_issues)} issue(s)")

    print()
    OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)
    report = generate_report(all_issues)
    REPORT_PATH.write_text(report, encoding="utf-8")

    by_severity = {"ERROR": 0, "WARNING": 0, "INFO": 0}
    for issue in all_issues:
        sev = issue.get("severity", "INFO")
        by_severity[sev] = by_severity.get(sev, 0) + 1

    print(f"Complete. Report: {REPORT_PATH.relative_to(VAULT_ROOT)}")
    print(f"   Total: {len(all_issues)} | Errors: {by_severity['ERROR']} | Warnings: {by_severity['WARNING']}")


if __name__ == "__main__":
    main()
