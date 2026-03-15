#!/usr/bin/env python3
"""Core VaultWriter class and CLI entry point.

Usage:
  # Synthesis note from stdin JSON
  echo '{"synthesis": {...}, "message": "..."}' | python3 -m obsidian-vault-writer.writer --mode synthesis --channel discord

  # Session summary
  python3 -m obsidian-vault-writer.writer --mode session --session-id abc123

  # Daily summary
  python3 -m obsidian-vault-writer.writer --mode daily --date 2026-03-01
"""

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

from .config import (
    VAULT_PATH, INBOX_DIR, PROJECTS_DIR, ENTITIES_DIR,
    CONCEPTS_DIR, SESSIONS_DIR, DAILY_DIR, PANES_DIR,
    PREDICTIONS_DIR, CLAIMS_DIR, THREADS_DIR, TOPOLOGIES_DIR,
    ALL_DIRS,
)
from .schema import SECTION_OWNERS
from .slugify import slugify
from .linker import extract_links, extract_entity_names, extract_project_refs
from .templates import (
    synthesis_note, entity_stub, project_stub, concept_stub, session_note,
    agent_session_note, pane_note,
    prediction_note, claim_note, enhanced_connection_note,
    topology_note, handoff_thread_note, acp_session_note,
)


class VaultWriter:
    """Writes structured notes to an Obsidian vault directory."""

    def __init__(self, vault_path: Path | None = None):
        self.vault = vault_path or VAULT_PATH
        self._ensure_dirs()

    def _ensure_dirs(self):
        """Create vault subdirectories if missing."""
        for d in ALL_DIRS:
            (self.vault / d).mkdir(parents=True, exist_ok=True)

    def write_synthesis(self, synthesis: dict, message: str, channel: str = "unknown") -> Path:
        """Write a synthesis result as an Inbox note.

        Returns the path to the created note.
        """
        now = datetime.now(timezone.utc)
        date_str = now.strftime("%Y-%m-%d")
        timestamp = now.strftime("%H%M%S")

        # Title: first dream seed title, or first 60 chars of enriched_prompt
        title = self._extract_title(synthesis)
        slug = slugify(title)

        # Build frontmatter
        frontmatter = {
            "type": "synthesis",
            "intent": synthesis.get("intent", "unknown"),
            "confidence": synthesis.get("confidence", 0.5),
            "route": synthesis.get("route", "direct"),
            "channel": channel,
        }
        project_refs = list(extract_project_refs(synthesis))
        if project_refs:
            frontmatter["project_refs"] = project_refs

        # Collect tags from dream seeds
        tags = set()
        for seed in synthesis.get("dream_seeds") or []:
            for tag in seed.get("tags", []):
                tags.add(tag)
        if tags:
            frontmatter["tags"] = sorted(tags)

        frontmatter["created"] = now.strftime("%Y-%m-%dT%H:%M:%SZ")

        # Build links
        links = extract_links(synthesis)

        # Generate note content
        content = synthesis_note(
            title=title,
            frontmatter=frontmatter,
            enriched_prompt=synthesis.get("enriched_prompt", message),
            dream_seeds=synthesis.get("dream_seeds") or [],
            skill_chain=synthesis.get("skill_chain"),
            knowledge_connections=synthesis.get("knowledge_connections") or [],
            learnings=synthesis.get("learnings") or {},
            links=links,
        )

        # Write to Inbox/{date}/{timestamp}-{slug}.md
        inbox_date_dir = self.vault / INBOX_DIR / date_str
        inbox_date_dir.mkdir(parents=True, exist_ok=True)
        note_path = inbox_date_dir / f"{timestamp}-{slug}.md"
        note_path.write_text(content, encoding="utf-8")

        # Ensure entity stubs
        for name in extract_entity_names(synthesis):
            self.ensure_entity(name)

        # Ensure project stubs
        for ref in extract_project_refs(synthesis):
            self.ensure_project(ref)

        # Ensure concept stubs for dream seeds
        for seed in synthesis.get("dream_seeds") or []:
            seed_title = (seed.get("title") or "").strip()
            if seed_title:
                self.ensure_concept(
                    seed_title,
                    essence=seed.get("essence", ""),
                    tags=seed.get("tags"),
                )

        return note_path

    def write_session_summary(self, session: dict) -> Path:
        """Write a Pulse session summary note.

        Expects session dict with: id, goal, iterations, outcome,
        files_modified, project_refs, date.
        """
        session_id = session.get("id", "unknown")
        short_id = session_id[:8] if len(session_id) > 8 else session_id
        date = session.get("date", datetime.now(timezone.utc).strftime("%Y-%m-%d"))
        goal = session.get("goal", "No goal specified")
        iterations = session.get("iterations", 0)
        outcome = session.get("outcome", "unknown")
        files_modified = session.get("files_modified") or []

        title = f"Pulse Session: {goal[:50]}"

        # Build links
        links = []
        for ref in session.get("project_refs") or []:
            links.append(f"Project: [[{ref}]]")

        content = session_note(
            title=title,
            goal=goal,
            iterations=iterations,
            outcome=outcome,
            files_modified=files_modified,
            links=links,
            date=date,
            session_id=session_id,
        )

        note_path = self.vault / SESSIONS_DIR / f"{date}-pulse-{short_id}.md"
        note_path.write_text(content, encoding="utf-8")

        # Ensure project stubs
        for ref in session.get("project_refs") or []:
            self.ensure_project(ref)

        return note_path

    def write_agent_session(self, session: dict) -> Path:
        """Write a universal agent session note.

        Works for any AI agent type: claude-code, codex, gemini, clawdbot, human.

        Expects session dict with:
            agent_type: str — 'claude-code'|'codex'|'gemini'|'clawdbot'|'human'|'custom'
            session_id: str
            provider: str — 'claude'|'openai'|'gemini'|'together'|...
            model: str — model ID
            goal: str — what was being worked on
            outcome: str — 'complete'|'failed'|'cancelled'|'interrupted'
            date: str — YYYY-MM-DD
            stats: dict — {duration_minutes, prompt_count, tool_call_count,
                          files_modified, files_read, estimated_tokens}
            project_refs: list[str]
            key_topics: list[str] — extracted topics/entities
            source: str — 'session_end_hook'|'cap'|'daemon'|'prompt_scan'|'manual'
        """
        agent_type = session.get("agent_type", "custom")
        session_id = session.get("session_id", "unknown")
        short_id = session_id[:12] if len(session_id) > 12 else session_id
        date = session.get("date", datetime.now(timezone.utc).strftime("%Y-%m-%d"))
        stats = session.get("stats", {})
        project_refs = session.get("project_refs") or []
        key_topics = session.get("key_topics") or []

        # Build links
        links = []
        for ref in project_refs:
            links.append(f"Project: [[{ref}]]")
        for topic in key_topics:
            links.append(f"Related: [[{topic}]]")

        content = agent_session_note(
            agent_type=agent_type,
            session_id=session_id,
            provider=session.get("provider", "unknown"),
            model=session.get("model", "unknown"),
            goal=session.get("goal", ""),
            outcome=session.get("outcome", "unknown"),
            date=date,
            duration_minutes=stats.get("duration_minutes", 0),
            prompt_count=stats.get("prompt_count", 0),
            tool_call_count=stats.get("tool_call_count", 0),
            files_modified=stats.get("files_modified") or [],
            files_read=stats.get("files_read") or [],
            project_refs=project_refs,
            key_topics=key_topics,
            links=links,
            source=session.get("source", "unknown"),
            aao_quality=stats.get("aao_quality"),
            aao_confidence=stats.get("aao_confidence"),
            aao_device_score=stats.get("aao_device_score"),
        )

        # Filename: {date}-{agent_type}-{short_id}.md
        safe_type = agent_type.replace("-", "")
        note_path = self.vault / SESSIONS_DIR / f"{date}-{safe_type}-{short_id}.md"
        note_path.write_text(content, encoding="utf-8")

        # Ensure project stubs
        for ref in project_refs:
            self.ensure_project(ref)

        return note_path

    def write_daily_summary(self, date: str, stats: dict) -> Path:
        """Write a daily summary note. Called by Prefect vault_sync flow."""
        from .templates import daily_summary

        # Find today's inbox notes
        inbox_dir = self.vault / INBOX_DIR / date
        inbox_notes = []
        if inbox_dir.exists():
            for f in sorted(inbox_dir.iterdir()):
                if f.suffix == ".md":
                    inbox_notes.append(f.stem)

        # Find orphan notes (no backlinks) — simplified: notes that exist
        # but aren't referenced by any other note. Full implementation
        # requires scanning all notes, so we do a lightweight version.
        orphans = self._find_orphans()

        content = daily_summary(date, stats, inbox_notes, orphans)
        note_path = self.vault / DAILY_DIR / f"{date}.md"
        note_path.write_text(content, encoding="utf-8")
        return note_path

    def ensure_entity(self, name: str) -> Path:
        """Create an entity stub if it doesn't exist."""
        safe_name = self._safe_filename(name)
        note_path = self.vault / ENTITIES_DIR / f"{safe_name}.md"
        if not note_path.exists():
            content = entity_stub(name)
            note_path.write_text(content, encoding="utf-8")
        return note_path

    def ensure_project(self, ref: str) -> Path:
        """Create a project stub if it doesn't exist."""
        safe_name = self._safe_filename(ref)
        note_path = self.vault / PROJECTS_DIR / f"{safe_name}.md"
        if not note_path.exists():
            content = project_stub(ref)
            note_path.write_text(content, encoding="utf-8")
        return note_path

    def ensure_concept(self, title: str, essence: str = "", tags: list[str] | None = None) -> Path:
        """Create a concept stub if it doesn't exist."""
        safe_name = self._safe_filename(title)
        note_path = self.vault / CONCEPTS_DIR / f"{safe_name}.md"
        if not note_path.exists():
            content = concept_stub(title, essence, tags)
            note_path.write_text(content, encoding="utf-8")
        return note_path

    def write_pane_state(self, pane: dict) -> Path:
        """Write or update a live pane note in the Panes/ directory.

        Idempotent — same pane (by TTY) overwrites its previous note.

        Args:
            pane: Dict with tty, session_id, quadrant, project, cwd,
                  last_prompt, created, last_active, key_topics, messages.
        """
        tty = pane.get("tty", "unknown")
        project = pane.get("project", "unknown")
        tty_short = tty.split("/")[-1] if "/" in tty else tty

        content = pane_note(
            tty=tty,
            session_id=pane.get("session_id", "unknown"),
            quadrant=pane.get("quadrant"),
            project=project,
            cwd=pane.get("cwd", ""),
            last_prompt=pane.get("last_prompt", ""),
            created=pane.get("created", datetime.now(timezone.utc).isoformat()),
            last_active=pane.get("last_active", datetime.now(timezone.utc).isoformat()),
            prompt_history=pane.get("prompt_history"),
            topics=pane.get("key_topics"),
            status="active",
        )

        # Filename: {project}-{tty_short}.md (overwrites each update)
        safe_project = self._safe_filename(project)
        note_path = self.vault / PANES_DIR / f"{safe_project}-{tty_short}.md"
        note_path.write_text(content, encoding="utf-8")

        # Ensure project stub exists for backlinks
        self.ensure_project(project)

        return note_path

    def mark_pane_inactive(self, tty_or_data, project: str = "") -> None:
        """Mark a pane note as inactive when the session expires.

        Accepts either (tty, project) or a dict with 'tty' and 'project' keys.
        """
        if isinstance(tty_or_data, dict):
            tty = tty_or_data.get("tty", "unknown")
            project = tty_or_data.get("project", "unknown")
        else:
            tty = tty_or_data
        tty_short = tty.split("/")[-1] if "/" in tty else tty
        safe_project = self._safe_filename(project)
        note_path = self.vault / PANES_DIR / f"{safe_project}-{tty_short}.md"

        if note_path.exists():
            content = note_path.read_text(encoding="utf-8")
            content = content.replace("status: active", "status: inactive")
            note_path.write_text(content, encoding="utf-8")

    def write_prediction(self, prediction: dict) -> Path:
        """Write or update a convergence prediction note.

        Implements deduplication: predictions with the same key (pane_a, pane_b,
        type, topics) are updated in-place within a 1-hour window.

        Args:
            prediction: Dict with prediction_type, pane_a, pane_b, shared_topics,
                       confidence, urgency, trajectory_context, status, resolution.
        """
        pred_type = prediction.get("prediction_type", prediction.get("type", "APPROACHING"))
        pane_a = prediction.get("pane_a", prediction.get("pane_a_tty", "?"))
        pane_b = prediction.get("pane_b", prediction.get("pane_b_tty", "?"))
        topics = sorted(prediction.get("shared_topics", prediction.get("topics", [])))

        # Deduplication key: deterministic filename from (type, panes, topics)
        key_str = f"{pred_type}:{pane_a}:{pane_b}:{','.join(topics)}"
        import hashlib
        key_hash = hashlib.md5(key_str.encode()).hexdigest()[:10]
        filename = f"{pred_type.lower()}-{key_hash}.md"

        note_path = self.vault / PREDICTIONS_DIR / filename

        # Check if existing note is within 1-hour window
        if note_path.exists():
            try:
                import time
                age_sec = time.time() - note_path.stat().st_mtime
                if age_sec < 3600:
                    # Update in-place: replace status/confidence/resolution
                    content = note_path.read_text(encoding="utf-8")
                    new_status = prediction.get("status", "active")
                    new_conf = prediction.get("confidence", 0)
                    resolution = prediction.get("resolution")

                    content = content.replace("status: active", f"status: {new_status}")
                    if resolution:
                        if "## Resolution" not in content:
                            content += f"\n## Resolution\nResolved as: **{resolution}**\n"
                    note_path.write_text(content, encoding="utf-8")
                    return note_path
            except Exception:
                pass  # Fall through to full rewrite

        # Build trajectory context for display
        traj_ctx = prediction.get("trajectory_context")

        content = prediction_note(
            prediction_type=pred_type,
            pane_a=pane_a,
            pane_b=pane_b,
            shared_topics=topics,
            confidence=prediction.get("confidence", 0),
            urgency=prediction.get("urgency", "MEDIUM"),
            pane_a_project=prediction.get("pane_a_project", ""),
            pane_b_project=prediction.get("pane_b_project", ""),
            trajectory_context=traj_ctx,
            status=prediction.get("status", "active"),
            resolution=prediction.get("resolution"),
        )

        note_path.write_text(content, encoding="utf-8")

        # Ensure project stubs for backlinks
        for key in ("pane_a_project", "pane_b_project"):
            proj = prediction.get(key, "")
            if proj:
                self.ensure_project(proj)

        return note_path

    def write_claim_event(self, claim: dict) -> Path:
        """Write a resource claim event note.

        Args:
            claim: Dict with resource, event (claimed/released/contested/transferred),
                  holder, holder_project, scope, reason, contested_by, artifacts.
        """
        resource = claim.get("resource", "unknown")
        event = claim.get("event", "claimed")
        now = datetime.now(timezone.utc)

        # Filename: {date}-{event}-{resource_hash}.md
        safe_res = self._safe_filename(resource)[:30]
        ts = now.strftime("%H%M%S")
        filename = f"{now.strftime('%Y-%m-%d')}-{event}-{safe_res}-{ts}.md"

        content = claim_note(
            resource=resource,
            event=event,
            holder=claim.get("holder", "unknown"),
            holder_project=claim.get("holder_project", ""),
            scope=claim.get("scope", "advisory"),
            reason=claim.get("reason", ""),
            contested_by=claim.get("contested_by"),
            artifacts=claim.get("artifacts"),
        )

        note_path = self.vault / CLAIMS_DIR / filename
        note_path.write_text(content, encoding="utf-8")

        # Ensure project stub
        proj = claim.get("holder_project", "")
        if proj:
            self.ensure_project(proj)

        return note_path

    def write_enhanced_connection(self, connection: dict) -> Path:
        """Write an enhanced cross-pollination connection note.

        Written when cross-pollination score >= 0.4, enriched with trajectory + claims.

        Args:
            connection: Dict with pane_a, pane_b, shared_topics, score,
                       pane_a_project, pane_b_project, claim_conflicts, trajectory_context.
        """
        pane_a = connection.get("pane_a", "?")
        pane_b = connection.get("pane_b", "?")
        topics = sorted(connection.get("shared_topics", []))

        # Deduplication: same pair + topics within 1 hour
        key_str = f"{pane_a}:{pane_b}:{','.join(topics)}"
        import hashlib
        key_hash = hashlib.md5(key_str.encode()).hexdigest()[:10]
        now = datetime.now(timezone.utc)
        date_str = now.strftime("%Y-%m-%d")
        filename = f"{date_str}-connection-{key_hash}.md"

        note_path = self.vault / INBOX_DIR / date_str
        note_path.mkdir(parents=True, exist_ok=True)
        note_path = note_path / filename

        # Skip if recently written (within 1 hour)
        if note_path.exists():
            try:
                import time
                if time.time() - note_path.stat().st_mtime < 3600:
                    return note_path
            except Exception:
                pass

        content = enhanced_connection_note(
            pane_a=pane_a,
            pane_b=pane_b,
            shared_topics=topics,
            score=connection.get("score", 0),
            pane_a_project=connection.get("pane_a_project", ""),
            pane_b_project=connection.get("pane_b_project", ""),
            claim_conflicts=connection.get("claim_conflicts"),
            trajectory_context=connection.get("trajectory_context"),
        )

        note_path.write_text(content, encoding="utf-8")

        # Ensure project stubs
        for key in ("pane_a_project", "pane_b_project"):
            proj = connection.get(key, "")
            if proj:
                self.ensure_project(proj)

        return note_path

    def write_topology_snapshot(self, topology: dict) -> Path:
        """Write a topology snapshot note.

        Captures the current pane layout, connections, and claims at a point in time.
        Written every 30 minutes with a 10-minute cooldown.

        Args:
            topology: Dict with panes (list), connections (list), active_claims (list),
                     prediction_count (int).
        """
        now = datetime.now(timezone.utc)
        ts = now.strftime("%Y-%m-%dT%H%M")
        filename = f"topology-{ts}.md"

        note_path = self.vault / TOPOLOGIES_DIR / filename

        content = topology_note(
            panes=topology.get("panes", []),
            connections=topology.get("connections"),
            active_claims=topology.get("active_claims"),
            prediction_count=topology.get("prediction_count", 0),
        )

        note_path.write_text(content, encoding="utf-8")
        return note_path

    def write_handoff_thread(self, handoff: dict) -> Path:
        """Write a handoff thread note tracking cross-pane task delegation.

        Args:
            handoff: Dict with from_pane, to_pane, task, from_project, to_project,
                    context_tier, files_included, claims_transferred, next_steps.
        """
        now = datetime.now(timezone.utc)
        ts = now.strftime("%Y-%m-%d-%H%M%S")
        from_label = handoff.get("from_pane", "?").replace("/", "-")
        to_label = handoff.get("to_pane", "?").replace("/", "-")
        filename = f"{ts}-{self._safe_filename(from_label)[:15]}-to-{self._safe_filename(to_label)[:15]}.md"

        content = handoff_thread_note(
            from_pane=handoff.get("from_pane", "?"),
            to_pane=handoff.get("to_pane", "?"),
            task=handoff.get("task", ""),
            from_project=handoff.get("from_project", ""),
            to_project=handoff.get("to_project", ""),
            context_tier=handoff.get("context_tier", 1),
            files_included=handoff.get("files_included", 0),
            claims_transferred=handoff.get("claims_transferred"),
            next_steps=handoff.get("next_steps"),
        )

        note_path = self.vault / THREADS_DIR / filename
        note_path.write_text(content, encoding="utf-8")

        # Ensure project stubs
        for key in ("from_project", "to_project"):
            proj = handoff.get(key, "")
            if proj:
                self.ensure_project(proj)

        return note_path

    def write_acp_session(self, session: dict) -> Path:
        """Write an ACP (Agent Communication Protocol) session note.

        Args:
            session: Dict with acp_session_id, parent_agent, sub_agents,
                    arena_mode, models_used, routing_strategy, goal, outcome,
                    duration_seconds, rounds, winner, agent_outputs,
                    project_refs.
        """
        session_id = session.get("acp_session_id", "unknown")
        short_id = session_id[:12] if len(session_id) > 12 else session_id
        now = datetime.now(timezone.utc)
        date = now.strftime("%Y-%m-%d")

        project_refs = session.get("project_refs") or []
        links = [f"Project: [[{ref}]]" for ref in project_refs]

        content = acp_session_note(
            acp_session_id=session_id,
            parent_agent=session.get("parent_agent", "unknown"),
            sub_agents=session.get("sub_agents") or [],
            arena_mode=session.get("arena_mode", "none"),
            models_used=session.get("models_used") or [],
            routing_strategy=session.get("routing_strategy", "default"),
            goal=session.get("goal", ""),
            outcome=session.get("outcome", "unknown"),
            duration_seconds=session.get("duration_seconds", 0),
            rounds=session.get("rounds", 0),
            winner=session.get("winner"),
            agent_outputs=session.get("agent_outputs"),
            project_refs=project_refs,
            links=links,
        )

        note_path = self.vault / SESSIONS_DIR / f"{date}-acp-{short_id}.md"
        note_path.write_text(content, encoding="utf-8")

        for ref in project_refs:
            self.ensure_project(ref)

        return note_path

    def update_note_section(
        self,
        note_path: Path | str,
        section_header: str,
        new_content: str,
        source: str,
        *,
        create_if_missing: bool = True,
        append: bool = False,
    ) -> bool:
        """Update a specific section in an existing vault note.

        Respects section ownership: if section_header is listed in
        SECTION_OWNERS, only the matching source can write to it.

        Args:
            note_path: Absolute or vault-relative path to the note.
            section_header: The markdown header (e.g., "## Relations").
            new_content: Content to place under the header.
            source: Pipeline identifier (must match section owner).
            create_if_missing: If True, append the section at end if it
                doesn't exist yet.
            append: If True, append to existing section content instead
                of replacing it.

        Returns:
            True if the note was updated, False if ownership blocked it.
        """
        # Resolve path
        if isinstance(note_path, str):
            note_path = Path(note_path)
        if not note_path.is_absolute():
            note_path = self.vault / note_path

        if not note_path.exists():
            return False

        # Check section ownership
        owner = SECTION_OWNERS.get(section_header)
        if owner and owner != source:
            return False

        text = note_path.read_text(encoding="utf-8")
        lines = text.split("\n")

        # Find the section
        header_level = section_header.count("#")
        start_idx = None
        end_idx = None

        for i, line in enumerate(lines):
            if line.strip() == section_header.strip():
                start_idx = i
                continue
            # Find end: next header at same or higher level
            if start_idx is not None and end_idx is None:
                stripped = line.lstrip()
                if stripped.startswith("#"):
                    level = len(stripped) - len(stripped.lstrip("#"))
                    if level <= header_level:
                        end_idx = i
                        break

        if end_idx is None and start_idx is not None:
            end_idx = len(lines)

        content_block = new_content.rstrip("\n")

        if start_idx is not None:
            # Section exists — replace or append
            if append:
                existing = "\n".join(lines[start_idx + 1:end_idx]).strip()
                if existing:
                    content_block = existing + "\n" + content_block
            new_lines = (
                lines[:start_idx + 1]
                + [content_block, ""]
                + lines[end_idx:]
            )
        elif create_if_missing:
            # Append section at end
            new_lines = lines + ["", section_header, content_block, ""]
        else:
            return False

        note_path.write_text("\n".join(new_lines), encoding="utf-8")

        # Touch invalidation signal for MCP index rebuild
        inv = self.vault / ".vault-index-invalidate"
        inv.touch()

        return True

    def _extract_title(self, synthesis: dict) -> str:
        """Extract a title from synthesis data."""
        # Prefer first dream seed title
        seeds = synthesis.get("dream_seeds") or []
        if seeds and seeds[0].get("title"):
            return seeds[0]["title"]
        # Fall back to enriched_prompt first 60 chars
        prompt = synthesis.get("enriched_prompt", "")
        if prompt:
            # Take first line, up to 60 chars
            first_line = prompt.split("\n")[0].strip()
            if len(first_line) > 60:
                cut = first_line[:60].rfind(" ")
                if cut > 20:
                    return first_line[:cut]
                return first_line[:60]
            return first_line
        return "Untitled Synthesis"

    def _safe_filename(self, name: str) -> str:
        """Make a name safe for use as a filename (preserving readability)."""
        # Remove/replace chars that are problematic on filesystems
        safe = name.replace("/", "-").replace("\\", "-")
        safe = safe.replace(":", "-").replace("|", "-")
        safe = safe.replace("<", "").replace(">", "")
        safe = safe.replace('"', "").replace("?", "").replace("*", "")
        return safe.strip() or "untitled"

    def _find_orphans(self, max_scan: int = 500) -> list[str]:
        """Find notes with zero incoming links (lightweight scan).

        Scans up to max_scan notes to avoid long runtimes.
        Excludes Daily/ and Templates/ directories.
        """
        # Collect all note names (stems)
        all_notes = {}
        skip_dirs = {"Daily", "Templates"}
        scanned = 0

        for subdir in self.vault.iterdir():
            if not subdir.is_dir() or subdir.name in skip_dirs or subdir.name.startswith("."):
                continue
            for md_file in subdir.rglob("*.md"):
                if scanned >= max_scan:
                    break
                all_notes[md_file.stem.lower()] = md_file.stem
                scanned += 1

        if not all_notes:
            return []

        # Scan all notes for [[links]] to build referenced set
        referenced = set()
        scanned = 0
        for subdir in self.vault.iterdir():
            if not subdir.is_dir() or subdir.name.startswith("."):
                continue
            for md_file in subdir.rglob("*.md"):
                if scanned >= max_scan:
                    break
                try:
                    text = md_file.read_text(encoding="utf-8")
                except Exception:
                    continue
                scanned += 1
                # Find all [[...]] references
                import re
                for match in re.finditer(r"\[\[([^\]]+)\]\]", text):
                    referenced.add(match.group(1).lower())

        # Orphans = notes not referenced by any other note
        orphans = []
        for lower_name, display_name in all_notes.items():
            if lower_name not in referenced:
                orphans.append(display_name)

        return sorted(orphans)[:20]  # Cap at 20


def _run_synthesis_mode(args):
    """Handle --mode synthesis: read JSON from stdin, write note."""
    data = json.load(sys.stdin)
    synthesis = data.get("synthesis", data)
    message = data.get("message", "")
    channel = args.channel or "unknown"

    writer = VaultWriter()
    path = writer.write_synthesis(synthesis, message, channel)
    print(f"Written: {path}")


def _run_session_mode(args):
    """Handle --mode session: read Pulse session, write note."""
    session_id = args.session_id
    if not session_id:
        print("Error: --session-id required for session mode", file=sys.stderr)
        sys.exit(1)

    # Try to read from Pulse sessions directory
    pulse_dir = Path.home() / ".pulse" / "sessions"
    session_data = None

    if pulse_dir.exists():
        # Look for session file
        for f in pulse_dir.iterdir():
            if session_id in f.name and f.suffix == ".json":
                session_data = json.loads(f.read_text())
                break

    if session_data is None:
        # Try reading from stdin as fallback
        if not sys.stdin.isatty():
            session_data = json.load(sys.stdin)
        else:
            print(f"Error: Session {session_id} not found in {pulse_dir}", file=sys.stderr)
            sys.exit(1)

    # Normalize session data
    session = {
        "id": session_data.get("id", session_id),
        "goal": session_data.get("goal", ""),
        "iterations": session_data.get("current_iteration", 0),
        "outcome": session_data.get("status", "unknown"),
        "files_modified": session_data.get("files_modified", []),
        "project_refs": session_data.get("project_refs", []),
        "date": session_data.get("created_at", datetime.now(timezone.utc).strftime("%Y-%m-%d"))[:10],
    }

    writer = VaultWriter()
    path = writer.write_session_summary(session)
    print(f"Written: {path}")


def _run_agent_session_mode(args):
    """Handle --mode agent-session: read universal agent session JSON from stdin."""
    data = json.load(sys.stdin)
    writer = VaultWriter()
    path = writer.write_agent_session(data)
    print(f"Written: {path}")


def _run_daily_mode(args):
    """Handle --mode daily: generate daily summary."""
    date = args.date or datetime.now(timezone.utc).strftime("%Y-%m-%d")

    writer = VaultWriter()
    stats = {
        "date": date,
        "generated_by": "vault-writer-cli",
    }
    path = writer.write_daily_summary(date, stats)
    print(f"Written: {path}")


def main():
    parser = argparse.ArgumentParser(description="Obsidian Vault Writer")
    parser.add_argument("--mode", required=True,
                        choices=["synthesis", "session", "agent-session", "daily"],
                        help="Write mode")
    parser.add_argument("--channel", default=None, help="Source channel (synthesis mode)")
    parser.add_argument("--session-id", default=None, help="Pulse session ID (session mode)")
    parser.add_argument("--date", default=None, help="Date YYYY-MM-DD (daily mode)")
    args = parser.parse_args()

    if args.mode == "synthesis":
        _run_synthesis_mode(args)
    elif args.mode == "session":
        _run_session_mode(args)
    elif args.mode == "agent-session":
        _run_agent_session_mode(args)
    elif args.mode == "daily":
        _run_daily_mode(args)


if __name__ == "__main__":
    main()
