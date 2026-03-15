#!/usr/bin/env python3
"""One-time migration from kimi_memory.db to Obsidian vault.

Reads synthesis_results, context_memory, and knowledge_graph tables
and generates corresponding vault notes.

Usage:
    python3 -m obsidian_vault_writer.backfill [--dry-run]
"""

import argparse
import json
import sqlite3
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

from .config import (
    VAULT_PATH, KIMI_DB_PATH, SKIP_PREDICATES, SKIP_SUBJECTS_EXACT,
    SKIP_SUBJECT_PREFIXES, ENTITIES_DIR, KNOWLEDGE_DIR,
)
from .slugify import slugify
from .templates import entity_stub, knowledge_index
from .writer import VaultWriter


def connect_db(db_path: Path = KIMI_DB_PATH) -> sqlite3.Connection:
    """Connect to kimi_memory.db in read-only mode."""
    if not db_path.exists():
        raise FileNotFoundError(f"Database not found: {db_path}")
    conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    return conn


def backfill_synthesis(conn: sqlite3.Connection, writer: VaultWriter, dry_run: bool = False) -> int:
    """Backfill synthesis_results → Inbox/ notes."""
    cursor = conn.execute("""
        SELECT sr.*, m.content as message_content, m.channel
        FROM synthesis_results sr
        LEFT JOIN messages m ON sr.message_id = m.id
        ORDER BY sr.timestamp ASC
    """)
    count = 0
    for row in cursor:
        synthesis = {}
        # Rebuild synthesis dict from columns + raw_result
        raw = row["raw_result"]
        if raw:
            try:
                synthesis = json.loads(raw) if isinstance(raw, str) else raw
            except json.JSONDecodeError:
                pass

        # Override with explicit columns (they're canonical)
        synthesis["enriched_prompt"] = row["enriched_prompt"] or synthesis.get("enriched_prompt", "")
        synthesis["intent"] = row["intent"] or synthesis.get("intent", "unknown")
        synthesis["confidence"] = row["confidence"] if row["confidence"] is not None else 0.5
        synthesis["route"] = row["route"] or synthesis.get("route", "direct")
        synthesis["route_reason"] = row["route_reason"] or synthesis.get("route_reason", "")

        for field in ("dream_seeds", "skill_chain", "project_refs"):
            val = row[field]
            if val and isinstance(val, str):
                try:
                    synthesis[field] = json.loads(val)
                except json.JSONDecodeError:
                    pass

        message = row["message_content"] or ""
        channel = row["channel"] or "discord"

        if dry_run:
            title = writer._extract_title(synthesis)
            print(f"  [dry-run] Would write synthesis: {title}")
        else:
            path = writer.write_synthesis(synthesis, message, channel)
            print(f"  Written: {path}")
        count += 1

    return count


def backfill_context_memory(conn: sqlite3.Connection, writer: VaultWriter, dry_run: bool = False) -> int:
    """Backfill context_memory → Knowledge/ index notes."""
    categories = {}
    cursor = conn.execute("""
        SELECT key, value, category, confidence
        FROM context_memory
        ORDER BY category, confidence DESC
    """)
    for row in cursor:
        cat = row["category"] or "fact"
        if cat not in categories:
            categories[cat] = []
        value = row["value"]
        if isinstance(value, str):
            try:
                value = json.loads(value)
            except json.JSONDecodeError:
                pass
        categories[cat].append({
            "key": row["key"],
            "value": value,
            "confidence": row["confidence"],
        })

    count = 0
    for category, items in categories.items():
        # Map category names to display names
        display = {
            "fact": "Facts",
            "preference": "Preferences",
            "pattern": "Patterns",
            "insight": "Insights",
        }.get(category, category.title())

        if dry_run:
            print(f"  [dry-run] Would write Knowledge/{display}.md ({len(items)} items)")
        else:
            content = knowledge_index(display, items)
            note_path = writer.vault / KNOWLEDGE_DIR / f"{display}.md"
            note_path.write_text(content, encoding="utf-8")
            print(f"  Written: {note_path} ({len(items)} items)")
        count += len(items)

    return count


def backfill_knowledge_graph(conn: sqlite3.Connection, writer: VaultWriter, dry_run: bool = False) -> int:
    """Backfill knowledge_graph → Entity/ notes.

    Filters out filesystem artifacts and ephemeral entries,
    groups triples by subject, creates entity notes with relations.
    """
    cursor = conn.execute("""
        SELECT subject, predicate, object, confidence, source
        FROM knowledge_graph
        ORDER BY subject, confidence DESC
    """)

    # Group by subject, filtering noise
    # Use case-insensitive key for dedup, keep best-cased display name
    entities = defaultdict(list)       # lower(subject) → [relations]
    display_names = {}                 # lower(subject) → preferred display name
    skipped = 0
    for row in cursor:
        subj = row["subject"]
        pred = row["predicate"]
        obj = row["object"]
        subj_lower = subj.lower().strip()

        # Skip filesystem/ephemeral predicates
        if pred in SKIP_PREDICATES:
            skipped += 1
            continue

        # Skip exact-match generic subjects
        if subj_lower in SKIP_SUBJECTS_EXACT:
            skipped += 1
            continue

        # Skip ephemeral subjects by prefix
        if any(subj_lower.startswith(p) for p in SKIP_SUBJECT_PREFIXES):
            skipped += 1
            continue

        # Skip very short or very long subjects (likely noise)
        if len(subj) < 2 or len(subj) > 100:
            skipped += 1
            continue

        entities[subj_lower].append({
            "predicate": pred,
            "object": obj,
            "confidence": row["confidence"],
            "source": row["source"],
        })

        # Prefer the casing with more uppercase (e.g., "Clawdbot" over "clawdbot")
        existing = display_names.get(subj_lower)
        if existing is None or sum(1 for c in subj if c.isupper()) > sum(1 for c in existing if c.isupper()):
            display_names[subj_lower] = subj

    print(f"  Filtered: {skipped} noisy triples skipped")

    count = 0
    for subj_lower, relations in entities.items():
        subject = display_names[subj_lower]
        safe_name = writer._safe_filename(subject)
        note_path = writer.vault / ENTITIES_DIR / f"{safe_name}.md"

        if dry_run:
            print(f"  [dry-run] Would write Entity: {subject} ({len(relations)} relations)")
            count += 1
            continue

        # Build entity note with relations
        from .templates import _frontmatter
        fm = _frontmatter({
            "type": "entity",
            "relations": len(relations),
            "created": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "source": "backfill",
        })
        lines = [fm, f"# {subject}", ""]

        if relations:
            lines.append("## Relations")
            for rel in relations:
                lines.append(f"- --{rel['predicate']}--> [[{rel['object']}]]")
            lines.append("")

        note_path.write_text("\n".join(lines), encoding="utf-8")
        count += 1

    return count


def main():
    parser = argparse.ArgumentParser(description="Backfill kimi_memory.db → Obsidian vault")
    parser.add_argument("--dry-run", action="store_true", help="Preview without writing files")
    parser.add_argument("--db", default=None, help="Path to kimi_memory.db (overrides default)")
    parser.add_argument("--vault", default=None, help="Path to vault (overrides VAULT_PATH)")
    args = parser.parse_args()

    db_path = Path(args.db) if args.db else KIMI_DB_PATH
    vault_path = Path(args.vault) if args.vault else VAULT_PATH

    print(f"Backfill: {db_path} → {vault_path}")
    if args.dry_run:
        print("  (dry-run mode — no files will be written)\n")

    conn = connect_db(db_path)
    writer = VaultWriter(vault_path)

    # 1. Synthesis results → Inbox notes
    print("\n=== Synthesis Results ===")
    syn_count = backfill_synthesis(conn, writer, args.dry_run)
    print(f"  Total: {syn_count} synthesis notes")

    # 2. Context memory → Knowledge index notes
    print("\n=== Context Memory ===")
    ctx_count = backfill_context_memory(conn, writer, args.dry_run)
    print(f"  Total: {ctx_count} context entries across index notes")

    # 3. Knowledge graph → Entity notes
    print("\n=== Knowledge Graph ===")
    kg_count = backfill_knowledge_graph(conn, writer, args.dry_run)
    print(f"  Total: {kg_count} entity notes")

    conn.close()

    print(f"\n=== Summary ===")
    print(f"  Synthesis notes: {syn_count}")
    print(f"  Context entries: {ctx_count}")
    print(f"  Entity notes:    {kg_count}")
    if args.dry_run:
        print("  (dry-run — nothing was written)")


if __name__ == "__main__":
    main()
