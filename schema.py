"""Unified note schema for the Obsidian Vault.

Single source of truth for:
- Note types and their required/optional frontmatter fields
- Valid sources (pipeline identifiers)
- Section ownership (which pipeline writes which section)
- Validation at write time, read time, and repair time
"""

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any


# --- Note Types ---

VALID_TYPES = {
    "synthesis",
    "entity",
    "project",
    "concept",
    "session",          # Pulse sessions
    "agent-session",    # Universal agent sessions (claude-code, codex, etc.)
    "daily",
    "knowledge-index",
    "pane-session",
    "prediction",
    "claim",
    "topology",
    "handoff-thread",
    "acp-session",
}

# --- Sources (pipeline identifiers) ---

VALID_SOURCES = {
    "discord-synthesis",     # synthesis-preprocessor.js hook
    "session-end-hook",      # Claude Code SessionEnd hook
    "aao-reputation",        # AAO reputation collector
    "prompt-scan",           # vault_sync scan_agent_sessions
    "vault-pending",         # Syncthing-staged JSON ingestion
    "pulse-harvest",         # Pulse session backfill/harvest
    "graph-kernel-sync",     # Graph Kernel triple sync
    "dream-lifecycle",       # Noosphere dream tracking
    "memory-consolidation",  # Memory turn extraction
    "llm-enrichment",        # LLM-generated descriptions
    "morning-brief",         # Morning brief daily note
    "vault-repair",          # Repair flow (frontmatter fix, stub creation)
    "backfill",              # One-time backfill scripts
    "manual",                # Human-created notes
    "unknown",               # Legacy/untracked
    "pcg-compound",          # PCG compound signal detection
    "pcg-claims",            # PCG resource claim events
    "pcg-topology",          # PCG topology snapshots
    "pcg-handoff",           # PCG handoff threads
    "pcg-connection",        # PCG enhanced connection notes
    "acp-bridge",            # ACP session completion hook
}

# --- Required Fields per Note Type ---
# Each type maps to a dict of {field_name: default_value_or_None}.
# None means the field is required with no default.
# A value means the field is optional and defaults to that value.

REQUIRED_FIELDS: dict[str, dict[str, Any]] = {
    "synthesis": {
        "type": None,       # always "synthesis"
        "intent": "unknown",
        "confidence": 0.5,
        "route": "direct",
        "channel": "unknown",
        "source": "discord-synthesis",
        "created": None,
    },
    "entity": {
        "type": None,
        "source": "unknown",
        "auto_generated": True,
        "created": None,
    },
    "project": {
        "type": None,
        "project_ref": None,
        "source": "unknown",
        "auto_generated": True,
        "created": None,
    },
    "concept": {
        "type": None,
        "source": "unknown",
        "auto_generated": True,
        "created": None,
    },
    "session": {
        "type": None,
        "session_id": None,
        "date": None,
        "iterations": 0,
        "outcome": "unknown",
        "source": "pulse-harvest",
        "created": None,
    },
    "agent-session": {
        "type": None,
        "agent_type": None,
        "provider": "unknown",
        "model": "unknown",
        "session_id": None,
        "date": None,
        "outcome": "unknown",
        "source": "unknown",
        "duration_minutes": 0,
        "prompt_count": 0,
        "tool_calls": 0,
        "created": None,
    },
    "daily": {
        "type": None,
        "date": None,
        "source": "vault-sync",
        "created": None,
    },
    "knowledge-index": {
        "type": None,
        "category": None,
        "source": "unknown",
        "created": None,
    },
    "pane-session": {
        "type": None,
        "tty": None,
        "session_id": None,
        "status": "active",
        "source": "session-end-hook",
        "last_active": None,
        "created": None,
    },
    "prediction": {
        "type": None,
        "prediction_type": None,
        "confidence": 0.0,
        "status": "active",
        "source": "pcg-compound",
        "created": None,
    },
    "claim": {
        "type": None,
        "resource": None,
        "event": None,
        "source": "pcg-claims",
        "created": None,
    },
    "topology": {
        "type": None,
        "pane_count": 0,
        "source": "pcg-topology",
        "created": None,
    },
    "handoff-thread": {
        "type": None,
        "from_pane": None,
        "to_pane": None,
        "task": None,
        "source": "pcg-handoff",
        "created": None,
    },
    "acp-session": {
        "type": None,
        "acp_session_id": None,
        "parent_agent": "unknown",
        "sub_agents": [],
        "arena_mode": "none",
        "models_used": [],
        "routing_strategy": "default",
        "outcome": "unknown",
        "source": "acp-bridge",
        "created": None,
    },
}

# --- Section Ownership ---
# Maps section headers to the pipeline that owns them.
# Only the owning pipeline should write to these sections.
# Other pipelines must use update_note_section() with the correct owner.

SECTION_OWNERS: dict[str, str] = {
    "## Relations":           "graph-kernel-sync",
    "## Description":         "llm-enrichment",
    "## Dream History":       "dream-lifecycle",
    "## Knowledge Extract":   "memory-consolidation",
    "## Enriched Prompt":     "discord-synthesis",
    "## Dream Seeds":         "discord-synthesis",
    "## Knowledge Connections": "discord-synthesis",
    "## Learnings":           "discord-synthesis",
    "## Stats":               "vault-sync",
    "## Files Modified":      "session-end-hook",
    "## Files Read":          "session-end-hook",
    "## Recent Activity":     "session-end-hook",
    "## Resolution":          "pcg-compound",
    "## Claim History":       "pcg-claims",
    "## Pane Topology":       "pcg-topology",
    "## Handoff Context":     "pcg-handoff",
    "## Cross-Pollination":   "pcg-connection",
    "## Arena Results":        "acp-bridge",
    "## Agent Outputs":        "acp-bridge",
}

# --- Directories per Type ---

TYPE_DIRECTORIES: dict[str, str] = {
    "synthesis":       "Inbox",
    "entity":          "Entities",
    "project":         "Projects",
    "concept":         "Concepts",
    "session":         "Sessions",
    "agent-session":   "Sessions",
    "daily":           "Daily",
    "knowledge-index": "Knowledge",
    "pane-session":    "Panes",
    "prediction":      "Predictions",
    "claim":           "Claims",
    "topology":        "Topologies",
    "handoff-thread":  "Threads",
    "acp-session":     "Sessions",
}


@dataclass
class VaultNoteSchema:
    """Represents a parsed vault note's metadata."""
    path: str
    title: str
    note_type: str
    source: str = "unknown"
    frontmatter: dict = field(default_factory=dict)
    links_out: list[str] = field(default_factory=list)   # [[targets]] this note links to
    created: str = ""
    mtime: float = 0.0  # file modification time (epoch)

    @property
    def directory(self) -> str:
        """Expected directory for this note type."""
        return TYPE_DIRECTORIES.get(self.note_type, "Inbox")


def validate_frontmatter(frontmatter: dict) -> list[str]:
    """Validate frontmatter against the schema.

    Returns a list of error strings. Empty list means valid.
    """
    errors = []

    note_type = frontmatter.get("type")
    if not note_type:
        errors.append("Missing required field: type")
        return errors

    if note_type not in VALID_TYPES:
        errors.append(f"Invalid type: {note_type!r} (valid: {sorted(VALID_TYPES)})")
        return errors

    required = REQUIRED_FIELDS.get(note_type, {})
    for field_name, default in required.items():
        if field_name not in frontmatter:
            if default is None:
                errors.append(f"Missing required field: {field_name}")
            # Fields with defaults are optional — no error

    source = frontmatter.get("source")
    if source and source not in VALID_SOURCES:
        errors.append(f"Unknown source: {source!r}")

    return errors


def fill_defaults(frontmatter: dict) -> dict:
    """Fill missing optional fields with their defaults.

    Returns a new dict with defaults applied. Does not modify the input.
    """
    note_type = frontmatter.get("type")
    if not note_type or note_type not in REQUIRED_FIELDS:
        return dict(frontmatter)

    result = {}
    required = REQUIRED_FIELDS[note_type]

    # Apply defaults for missing optional fields
    for field_name, default in required.items():
        if field_name in frontmatter:
            result[field_name] = frontmatter[field_name]
        elif default is not None:
            result[field_name] = default

    # Preserve any extra fields not in the schema
    for key, val in frontmatter.items():
        if key not in result:
            result[key] = val

    return result


def now_iso() -> str:
    """Return current UTC time in ISO format for frontmatter."""
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
