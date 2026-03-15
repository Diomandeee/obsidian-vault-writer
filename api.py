"""Vault Stats Sidecar API — Serves Obsidian vault metrics for Nexus Portal.

Lightweight FastAPI service that reads the vault filesystem and serves stats.
Deployed on cloud-vm as systemd service on port 8005.

Endpoints:
    GET /health — service status + vault path
    GET /stats  — full vault stats (directory counts, recent notes, sync status)
    GET /recent — last N notes with frontmatter parsed
"""

import json
import os
import re
from datetime import datetime, timezone
from pathlib import Path

from fastapi import FastAPI, Query
from fastapi.middleware.cors import CORSMiddleware

VAULT_PATH = Path(os.environ.get("VAULT_PATH", os.path.expanduser("~/obsidian-vault")))

app = FastAPI(title="Vault Stats Sidecar", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["GET"],
    allow_headers=["*"],
)

VAULT_DIRS = [
    "Inbox", "Entities", "Projects", "Concepts",
    "Sessions", "Daily", "Knowledge", "Templates",
    "Predictions", "Claims", "Threads", "Topologies", "Panes",
]


def _count_notes(directory: Path) -> int:
    """Count .md files recursively in a directory."""
    if not directory.exists():
        return 0
    return sum(1 for _ in directory.rglob("*.md"))


def _parse_frontmatter(filepath: Path) -> dict:
    """Extract YAML frontmatter from a markdown file.

    Handles simple scalars and inline YAML lists like: tags: [tag1, tag2]
    """
    try:
        text = filepath.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return {}

    if not text.startswith("---"):
        return {}

    end = text.find("---", 3)
    if end == -1:
        return {}

    fm = {}
    for line in text[3:end].strip().splitlines():
        if ":" not in line:
            continue
        key, _, val = line.partition(":")
        val = val.strip().strip('"')
        # Handle inline YAML lists: [item1, item2, item3]
        if val.startswith("[") and val.endswith("]"):
            val = [v.strip().strip('"') for v in val[1:-1].split(",") if v.strip()]
        fm[key.strip()] = val
    return fm


def _recent_notes(limit: int = 20) -> list[dict]:
    """Get the most recently modified notes across all vault directories."""
    notes = []
    for subdir_name in VAULT_DIRS:
        subdir = VAULT_PATH / subdir_name
        if not subdir.exists():
            continue
        for md_file in subdir.rglob("*.md"):
            try:
                stat = md_file.stat()
                notes.append({
                    "path": str(md_file.relative_to(VAULT_PATH)),
                    "title": md_file.stem,
                    "directory": subdir_name,
                    "modified": datetime.fromtimestamp(
                        stat.st_mtime, tz=timezone.utc
                    ).isoformat(),
                    "size_bytes": stat.st_size,
                })
            except OSError:
                continue

    notes.sort(key=lambda n: n["modified"], reverse=True)
    return notes[:limit]


def _check_sync_status() -> dict:
    """Check obsidian-sync systemd service status."""
    try:
        import subprocess
        result = subprocess.run(
            ["systemctl", "is-active", "obsidian-sync"],
            capture_output=True, text=True, timeout=5,
        )
        active = result.stdout.strip() == "active"
        return {"service": "obsidian-sync", "active": active, "status": result.stdout.strip()}
    except Exception:
        return {"service": "obsidian-sync", "active": False, "status": "unknown"}


@app.get("/health")
def health():
    return {
        "status": "ok",
        "vault_path": str(VAULT_PATH),
        "vault_exists": VAULT_PATH.exists(),
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


@app.get("/stats")
def stats():
    directories = {}
    total = 0
    for d in VAULT_DIRS:
        count = _count_notes(VAULT_PATH / d)
        directories[d] = count
        total += count

    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")

    # Count today's sessions and syntheses
    sessions_dir = VAULT_PATH / "Sessions"
    today_sessions = 0
    if sessions_dir.exists():
        today_sessions = sum(1 for f in sessions_dir.glob(f"{today}*.md"))

    inbox_dir = VAULT_PATH / "Inbox" / today
    today_syntheses = 0
    if inbox_dir.exists():
        today_syntheses = sum(1 for _ in inbox_dir.glob("*.md"))

    # Pending ingestion count
    pending_dir = Path.home() / "Desktop" / "homelab" / "vault-pending"
    pending_count = sum(1 for _ in pending_dir.glob("*.json")) if pending_dir.exists() else 0

    return {
        "total_notes": total,
        "directories": directories,
        "recent_notes": _recent_notes(10),
        "today_sessions": today_sessions,
        "today_syntheses": today_syntheses,
        "pending_ingestion": pending_count,
        "sync_status": _check_sync_status(),
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


@app.get("/recent")
def recent(limit: int = Query(default=20, ge=1, le=100)):
    notes = _recent_notes(limit)

    # Enrich with frontmatter
    for note in notes:
        filepath = VAULT_PATH / note["path"]
        fm = _parse_frontmatter(filepath)
        note["type"] = fm.get("type", "unknown")
        note["created"] = fm.get("created", note["modified"])
        if "tags" in fm:
            note["tags"] = fm["tags"]

    return {"notes": notes, "count": len(notes)}


def _read_pcg_notes(directory: str, limit: int = 50) -> list[dict]:
    """Read PCG vault notes from a directory, returning parsed frontmatter + body preview."""
    d = VAULT_PATH / directory
    if not d.exists():
        return []
    notes = []
    for md in sorted(d.glob("*.md"), key=lambda f: f.stat().st_mtime, reverse=True)[:limit]:
        fm = _parse_frontmatter(md)
        # Extract first heading as title
        text = md.read_text(encoding="utf-8", errors="replace")
        title = md.stem
        for line in text.splitlines():
            if line.startswith("# "):
                title = line[2:].strip()
                break
        notes.append({
            "filename": md.name,
            "title": title,
            "modified": datetime.fromtimestamp(md.stat().st_mtime, tz=timezone.utc).isoformat(),
            **fm,
        })
    return notes


@app.get("/panes")
def panes():
    """Pane Awareness dashboard data — reads from PCG vault directories."""
    active_panes = _read_pcg_notes("Panes", 20)
    predictions = _read_pcg_notes("Predictions", 20)
    claims = _read_pcg_notes("Claims", 30)
    threads = _read_pcg_notes("Threads", 20)

    # Latest topology
    topos = _read_pcg_notes("Topologies", 1)
    latest_topology = topos[0] if topos else None

    # Topology has pane table in body — extract it
    if latest_topology:
        topo_path = VAULT_PATH / "Topologies" / latest_topology["filename"]
        text = topo_path.read_text(encoding="utf-8", errors="replace")
        # Extract pane rows from markdown table
        pane_rows = []
        in_table = False
        for line in text.splitlines():
            if "| Quadrant |" in line:
                in_table = True
                continue
            if in_table and line.startswith("|---"):
                continue
            if in_table and line.startswith("|"):
                cols = [c.strip() for c in line.split("|")[1:-1]]
                if len(cols) >= 3:
                    # Extract [[project]] link
                    project = cols[1].replace("[[", "").replace("]]", "")
                    pane_rows.append({
                        "quadrant": cols[0] or "None",
                        "project": project,
                        "last_prompt": cols[2][:80] if len(cols) > 2 else "",
                    })
            elif in_table and not line.startswith("|"):
                in_table = False

        latest_topology["pane_rows"] = pane_rows

    # Summary counts
    active_count = sum(1 for p in active_panes if p.get("status") == "active")
    active_predictions = sum(1 for p in predictions if p.get("status") == "active")

    return {
        "panes": active_panes,
        "predictions": predictions,
        "claims": claims,
        "threads": threads,
        "latest_topology": latest_topology,
        "summary": {
            "active_panes": active_count,
            "total_panes": len(active_panes),
            "active_predictions": active_predictions,
            "total_predictions": len(predictions),
            "total_claims": len(claims),
            "total_threads": len(threads),
            "topology_snapshots": _count_notes(VAULT_PATH / "Topologies"),
        },
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


PANE_REGISTRY_PATH = Path.home() / ".claude" / "state" / "pane_registry.json"


def _read_pane_registry() -> dict:
    """Read the pane registry JSON (synced from Mac1 via Syncthing)."""
    try:
        if PANE_REGISTRY_PATH.exists():
            return json.loads(PANE_REGISTRY_PATH.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        pass
    return {}


@app.get("/panes/messages")
def pane_messages(limit: int = Query(default=50, ge=1, le=200)):
    """Recent cross-pane message log from the pane registry."""
    registry = _read_pane_registry()
    messages = registry.get("message_log", [])

    # Return most recent first
    recent = list(reversed(messages[-limit:]))

    return {
        "messages": recent,
        "total": len(messages),
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


PANE_PREDICTIONS_PATH = Path.home() / ".claude" / "state" / "pane_predictions.json"


def _read_pane_predictions() -> dict:
    """Read the pane predictions JSON (synced from Mac1 via Syncthing)."""
    try:
        if PANE_PREDICTIONS_PATH.exists():
            return json.loads(PANE_PREDICTIONS_PATH.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        pass
    return {}


@app.get("/panes/prediction-stats")
def prediction_stats():
    """Prediction accuracy statistics from the pane predictions state file."""
    pred_data = _read_pane_predictions()
    active_preds = pred_data.get("active_predictions", [])
    resolved_preds = pred_data.get("resolved", [])
    accuracy = pred_data.get("accuracy", {})

    stats = {
        "total": len(active_preds) + len(resolved_preds),
        "active": len(active_preds),
        "resolved": len(resolved_preds),
        "prevented": accuracy.get("prevented", 0),
        "occurred": accuracy.get("occurred", 0),
        "false_positive": accuracy.get("false_positive", 0),
        "expired": accuracy.get("expired", 0),
    }

    # Prevention rate
    resolvable = stats["prevented"] + stats["occurred"]
    stats["prevention_rate"] = round(
        (stats["prevented"] / resolvable * 100) if resolvable > 0 else 0, 1
    )

    return {
        "stats": stats,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


CONVERGENCE_METRICS_PATH = Path.home() / ".claude" / "state" / "convergence_metrics.json"
LEARNED_DOMAINS_PATH = Path.home() / ".claude" / "state" / "learned_domains.json"


def _read_convergence_metrics() -> dict:
    """Read the persistent convergence metrics JSON (synced from Mac1)."""
    try:
        if CONVERGENCE_METRICS_PATH.exists():
            return json.loads(CONVERGENCE_METRICS_PATH.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        pass
    return {}


def _read_learned_domains() -> dict:
    """Read the learned domain map JSON (synced from Mac1)."""
    try:
        if LEARNED_DOMAINS_PATH.exists():
            return json.loads(LEARNED_DOMAINS_PATH.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        pass
    return {}


@app.get("/convergence")
def convergence():
    """Full convergence dashboard data: metrics, thresholds, domains, timeline."""
    pred_data = _read_pane_predictions()
    metrics = _read_convergence_metrics()
    learned = _read_learned_domains()

    # Current thresholds
    global_threshold = pred_data.get("dynamic_threshold", 0.8)
    domain_thresholds = pred_data.get("domain_thresholds", {})
    threshold_history = pred_data.get("threshold_history", [])

    # Accuracy
    accuracy = pred_data.get("accuracy", {})
    total_accuracy = sum(accuracy.values())
    fp_rate = round(accuracy.get("false_positive", 0) / max(total_accuracy, 1), 2)

    return {
        "global_threshold": global_threshold,
        "domain_thresholds": domain_thresholds,
        "threshold_history": threshold_history,
        "threshold_timeline": metrics.get("threshold_timeline", []),
        "accuracy": accuracy,
        "fp_rate": fp_rate,
        "total_resolved": total_accuracy,
        "daily_stats": metrics.get("daily_stats", []),
        "domain_stats": metrics.get("domain_stats", {}),
        "resolution_events": metrics.get("resolution_events", [])[-50:],
        "learned_domains": learned.get("learned", {}),
        "learned_domains_meta": {
            "last_scan": learned.get("last_scan"),
            "scan_count": learned.get("scan_count", 0),
            "files_scanned": learned.get("files_scanned", 0),
        },
        "active_predictions": len(pred_data.get("active_predictions", [])),
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8005)
