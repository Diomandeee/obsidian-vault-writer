"""Obsidian Vault Writer — Knowledge layer for agent activity.

Converts synthesis results, session summaries, and knowledge graph data
into Obsidian-compatible Markdown notes with [[bidirectional links]].
"""

__version__ = "0.2.0"

from .writer import VaultWriter  # noqa: F401
