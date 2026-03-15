"""Configuration constants for the Obsidian Vault Writer."""

import os
from pathlib import Path

# Vault root — overridable via VAULT_PATH env var
VAULT_PATH = Path(os.environ.get("VAULT_PATH", os.path.expanduser("~/obsidian-vault")))

# Subdirectories
INBOX_DIR = "Inbox"
PROJECTS_DIR = "Projects"
ENTITIES_DIR = "Entities"
CONCEPTS_DIR = "Concepts"
SESSIONS_DIR = "Sessions"
DAILY_DIR = "Daily"
KNOWLEDGE_DIR = "Knowledge"
TEMPLATES_DIR = "Templates"
PANES_DIR = "Panes"
PREDICTIONS_DIR = "Predictions"
CLAIMS_DIR = "Claims"
THREADS_DIR = "Threads"
TOPOLOGIES_DIR = "Topologies"

ALL_DIRS = [
    INBOX_DIR, PROJECTS_DIR, ENTITIES_DIR, CONCEPTS_DIR,
    SESSIONS_DIR, DAILY_DIR, KNOWLEDGE_DIR, TEMPLATES_DIR, PANES_DIR,
    PREDICTIONS_DIR, CLAIMS_DIR, THREADS_DIR, TOPOLOGIES_DIR,
]

# Kimi memory DB path (for backfill)
KIMI_DB_PATH = Path(os.environ.get(
    "KIMI_DB_PATH",
    os.path.expanduser("~/projects/dream-weaver-engine/memory/kimi_memory.db")
))

# Knowledge graph predicates to skip during backfill (filesystem noise)
SKIP_PREDICATES = {
    "has_file", "has_path", "contains_file", "located_at",
    "has_directory", "has_extension", "lives_in",
}

# Exact subject names to skip (generic/noise entities)
SKIP_SUBJECTS_EXACT = {
    "user", "context", "system", "project", "app", "node",
    "assistant", "server", "client", "service", "module",
}

# Subjects to skip by prefix (ephemeral/transient)
SKIP_SUBJECT_PREFIXES = (
    "user ", "context ", "system ", "assistant ",
    "/", "~", ".", "http",
)

# Max title length for slugs
MAX_TITLE_LENGTH = 60
