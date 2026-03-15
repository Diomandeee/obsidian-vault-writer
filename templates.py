"""Markdown templates for each note type."""

from datetime import datetime, timezone

from .schema import fill_defaults, now_iso


def synthesis_note(
    title: str,
    frontmatter: dict,
    enriched_prompt: str,
    dream_seeds: list,
    skill_chain: list | None,
    knowledge_connections: list,
    learnings: dict,
    links: list[str],
) -> str:
    """Generate a synthesis note in Obsidian-compatible Markdown."""
    fm = _frontmatter(frontmatter)
    sections = [fm, f"# {title}", ""]

    if enriched_prompt:
        sections += ["## Enriched Prompt", enriched_prompt, ""]

    if dream_seeds:
        sections.append("## Dream Seeds")
        for seed in dream_seeds:
            energy = seed.get("energy", 0)
            tags = ", ".join(seed.get("tags", []))
            sections.append(f'- **{seed.get("title", "Untitled")}** (energy: {energy})')
            if tags:
                sections.append(f"  Tags: {tags}")
        sections.append("")

    if skill_chain:
        sections += ["## Skill Chain", " → ".join(skill_chain), ""]

    if knowledge_connections:
        sections.append("## Knowledge Connections")
        for kc in knowledge_connections:
            subj = kc.get("subject", "?")
            pred = kc.get("predicate", "?")
            obj = kc.get("object", "?")
            sections.append(f"- [[{subj}]] --{pred}--> [[{obj}]]")
        sections.append("")

    if learnings:
        has_content = False
        for category in ("facts", "preferences", "patterns"):
            items = learnings.get(category, [])
            if items:
                if not has_content:
                    sections.append("## Learnings")
                    has_content = True
                sections.append(f"### {category.title()}")
                for item in items:
                    sections.append(f'- **{item.get("key", "?")}**: {item.get("value", "")}')
        if has_content:
            sections.append("")

    if links:
        sections.append("## Links")
        for link in links:
            sections.append(f"- {link}")
        sections.append("")

    return "\n".join(sections)


def entity_stub(name: str, source: str = "unknown") -> str:
    """Generate a minimal entity stub note."""
    fm = _frontmatter(fill_defaults({
        "type": "entity",
        "source": source,
        "auto_generated": True,
        "created": now_iso(),
    }))
    return f"""{fm}
# {name}

> Auto-generated entity stub. Backlinks will accumulate as more notes reference this entity.
"""


def project_stub(ref: str, source: str = "unknown") -> str:
    """Generate a minimal project stub note."""
    fm = _frontmatter(fill_defaults({
        "type": "project",
        "project_ref": ref,
        "source": source,
        "auto_generated": True,
        "created": now_iso(),
    }))
    return f"""{fm}
# {ref}

> Auto-generated project index. Backlinks from synthesis notes and sessions will accumulate here.

## Related Notes

_See backlinks below._
"""


def concept_stub(title: str, essence: str = "", tags: list[str] | None = None, source: str = "unknown") -> str:
    """Generate a concept stub from a dream seed."""
    fm_data = {
        "type": "concept",
        "source": source,
        "auto_generated": True,
        "created": now_iso(),
    }
    if tags:
        fm_data["tags"] = tags
    fm = _frontmatter(fill_defaults(fm_data))
    body = f"""{fm}
# {title}

{essence if essence else '> Auto-generated concept stub from dream seed.'}
"""
    return body


def session_note(
    title: str,
    goal: str,
    iterations: int,
    outcome: str,
    files_modified: list[str],
    links: list[str],
    date: str,
    session_id: str,
    source: str = "pulse-harvest",
) -> str:
    """Generate a Pulse session summary note."""
    fm = _frontmatter(fill_defaults({
        "type": "session",
        "session_id": session_id,
        "date": date,
        "iterations": iterations,
        "outcome": outcome,
        "source": source,
        "created": now_iso(),
    }))
    sections = [fm, f"# {title}", ""]
    sections += [f"**Goal**: {goal}", ""]

    if iterations:
        sections.append(f"**Iterations**: {iterations}")
        sections.append("")

    sections += [f"**Outcome**: {outcome}", ""]

    if files_modified:
        sections.append("## Files Modified")
        for f in files_modified:
            sections.append(f"- `{f}`")
        sections.append("")

    if links:
        sections.append("## Links")
        for link in links:
            sections.append(f"- {link}")
        sections.append("")

    return "\n".join(sections)


def agent_session_note(
    agent_type: str,
    session_id: str,
    provider: str,
    model: str,
    goal: str,
    outcome: str,
    date: str,
    duration_minutes: float,
    prompt_count: int,
    tool_call_count: int,
    files_modified: list[str],
    files_read: list[str],
    project_refs: list[str],
    key_topics: list[str],
    links: list[str],
    source: str = "unknown",
    aao_quality: str | None = None,
    aao_confidence: float | None = None,
    aao_device_score: float | None = None,
) -> str:
    """Generate a universal agent session note.

    Works for any AI agent type: claude-code, codex, gemini, clawdbot, human.
    Optionally includes AAO quality assessment metadata.
    """
    fm_data = fill_defaults({
        "type": "agent-session",
        "agent_type": agent_type,
        "provider": provider,
        "model": model,
        "session_id": session_id,
        "date": date,
        "outcome": outcome,
        "source": source,
        "duration_minutes": round(duration_minutes, 1),
        "prompt_count": prompt_count,
        "tool_calls": tool_call_count,
        "created": now_iso(),
    })
    if project_refs:
        fm_data["project_refs"] = project_refs
    if key_topics:
        fm_data["tags"] = key_topics
    if aao_quality:
        fm_data["aao_quality"] = aao_quality
    if aao_confidence is not None:
        fm_data["aao_confidence"] = round(aao_confidence, 2)
    if aao_device_score is not None:
        fm_data["aao_device_score"] = round(aao_device_score, 3)

    fm = _frontmatter(fm_data)

    # Title
    agent_label = {
        "claude-code": "Claude Code",
        "codex": "Codex",
        "gemini": "Gemini",
        "clawdbot": "Clawdbot",
        "human": "Human",
        "custom": "Agent",
    }.get(agent_type, agent_type.title())

    title = f"{agent_label} Session: {goal[:60]}" if goal else f"{agent_label} Session"
    sections = [fm, f"# {title}", ""]

    # Meta block
    if duration_minutes >= 60:
        dur_str = f"{int(duration_minutes // 60)}h {int(duration_minutes % 60)}m"
    else:
        dur_str = f"{int(duration_minutes)}m"

    sections.append(f"| | |")
    sections.append(f"|---|---|")
    sections.append(f"| **Agent** | {agent_label} ({model}) |")
    sections.append(f"| **Duration** | {dur_str} |")
    sections.append(f"| **Prompts** | {prompt_count} |")
    sections.append(f"| **Tool Calls** | {tool_call_count} |")
    sections.append(f"| **Outcome** | {outcome} |")
    if aao_quality:
        sections.append(f"| **AAO Quality** | {aao_quality} ({aao_confidence:.0%} confidence) |")
        sections.append(f"| **Device Score** | {aao_device_score:.2f} |")
    sections.append("")

    if goal:
        sections += [f"## Goal", goal, ""]

    if files_modified:
        sections.append(f"## Files Modified ({len(files_modified)})")
        for f in files_modified[:30]:
            sections.append(f"- `{f}`")
        if len(files_modified) > 30:
            sections.append(f"- _...and {len(files_modified) - 30} more_")
        sections.append("")

    if files_read:
        sections.append(f"## Files Read ({len(files_read)})")
        for f in files_read[:20]:
            sections.append(f"- `{f}`")
        if len(files_read) > 20:
            sections.append(f"- _...and {len(files_read) - 20} more_")
        sections.append("")

    if links:
        sections.append("## Links")
        for link in links:
            sections.append(f"- {link}")
        sections.append("")

    return "\n".join(sections)


def daily_summary(date: str, stats: dict, inbox_notes: list[str], orphans: list[str], source: str = "vault-sync") -> str:
    """Generate a daily rollup note."""
    fm = _frontmatter(fill_defaults({
        "type": "daily",
        "date": date,
        "source": source,
        "created": now_iso(),
    }))
    sections = [fm, f"# Daily Summary — {date}", ""]

    sections.append("## Stats")
    for key, val in stats.items():
        sections.append(f"- **{key}**: {val}")
    sections.append("")

    if inbox_notes:
        sections.append("## Today's Notes")
        for note in inbox_notes:
            sections.append(f"- [[{note}]]")
        sections.append("")

    if orphans:
        sections.append("## Orphan Notes (no backlinks)")
        for orphan in orphans:
            sections.append(f"- [[{orphan}]]")
        sections.append("")

    return "\n".join(sections)


def knowledge_index(category: str, items: list[dict], source: str = "unknown") -> str:
    """Generate a knowledge index note (Facts, Preferences, or Patterns)."""
    fm = _frontmatter(fill_defaults({
        "type": "knowledge-index",
        "category": category.lower(),
        "source": source,
        "created": now_iso(),
    }))
    sections = [fm, f"# {category.title()}", ""]

    for item in items:
        key = item.get("key", "Unknown")
        value = item.get("value", "")
        conf = item.get("confidence", 0)
        if isinstance(value, dict):
            import json
            value = json.dumps(value, indent=2)
        sections.append(f"## {key}")
        sections.append(f"{value}")
        if conf:
            sections.append(f"_Confidence: {conf}_")
        sections.append("")

    return "\n".join(sections)


def pane_note(
    tty: str,
    session_id: str,
    quadrant: str | None,
    project: str,
    cwd: str,
    last_prompt: str,
    created: str,
    last_active: str,
    prompt_history: list[str] | None = None,
    topics: list[str] | None = None,
    status: str = "active",
) -> str:
    """Generate a live pane session note for Obsidian."""
    fm_data = {
        "type": "pane-session",
        "tty": tty,
        "session_id": session_id,
        "status": status,
        "source": "session-end-hook",
        "last_active": last_active,
        "created": created,
    }
    if quadrant:
        fm_data["quadrant"] = quadrant
    if topics:
        fm_data["tags"] = topics

    fm = _frontmatter(fill_defaults(fm_data))

    label = f"{project} ({quadrant})" if quadrant else f"{project} ({tty.split('/')[-1]})"
    sections = [fm, f"# Pane: {label}", ""]

    sections.append("| | |")
    sections.append("|---|---|")
    sections.append(f"| **Project** | [[{project}]] |")
    sections.append(f"| **CWD** | `{cwd}` |")
    sections.append(f"| **Last Prompt** | {last_prompt[:120]} |")
    sections.append(f"| **Active Since** | {created[:16]} |")
    sections.append("")

    if prompt_history:
        sections.append("## Recent Activity")
        for entry in prompt_history[-10:]:
            sections.append(f"- {entry}")
        sections.append("")

    # Links section with project + topic backlinks
    sections.append("## Links")
    sections.append(f"- Project: [[{project}]]")
    if topics:
        for topic in topics[:5]:
            sections.append(f"- Related: [[{topic}]]")
    sections.append("")

    return "\n".join(sections)


def prediction_note(
    prediction_type: str,
    pane_a: str,
    pane_b: str,
    shared_topics: list[str],
    confidence: float,
    urgency: str = "MEDIUM",
    pane_a_project: str = "",
    pane_b_project: str = "",
    trajectory_context: dict | None = None,
    status: str = "active",
    resolution: str | None = None,
) -> str:
    """Generate a convergence prediction note for the Obsidian vault."""
    fm_data = fill_defaults({
        "type": "prediction",
        "prediction_type": prediction_type,
        "confidence": round(confidence, 2),
        "urgency": urgency,
        "status": status,
        "pane_a": pane_a,
        "pane_b": pane_b,
        "source": "pcg-compound",
        "created": now_iso(),
    })
    if shared_topics:
        fm_data["tags"] = shared_topics
    if pane_a_project:
        fm_data["project_a"] = pane_a_project
    if pane_b_project:
        fm_data["project_b"] = pane_b_project
    if resolution:
        fm_data["resolution"] = resolution

    fm = _frontmatter(fm_data)
    title = f"{prediction_type}: {pane_a} ↔ {pane_b}"
    sections = [fm, f"# {title}", ""]

    sections.append("| | |")
    sections.append("|---|---|")
    sections.append(f"| **Type** | {prediction_type} |")
    sections.append(f"| **Confidence** | {confidence:.0%} |")
    sections.append(f"| **Urgency** | {urgency} |")
    sections.append(f"| **Status** | {status} |")
    sections.append("")

    sections.append("## Panes")
    if pane_a_project:
        sections.append(f"- **A**: {pane_a} — [[{pane_a_project}]]")
    else:
        sections.append(f"- **A**: {pane_a}")
    if pane_b_project:
        sections.append(f"- **B**: {pane_b} — [[{pane_b_project}]]")
    else:
        sections.append(f"- **B**: {pane_b}")
    sections.append("")

    if shared_topics:
        topic_links = ", ".join(f"[[{t}]]" for t in shared_topics)
        sections.append(f"## Shared Topics")
        sections.append(topic_links)
        sections.append("")

    if trajectory_context:
        sections.append("## Trajectory Context")
        for pane_label, vectors in trajectory_context.items():
            sections.append(f"### {pane_label}")
            for direction, topics in vectors.items():
                if topics:
                    sections.append(f"- **{direction}**: {', '.join(topics)}")
        sections.append("")

    if resolution:
        sections.append("## Resolution")
        sections.append(f"Resolved as: **{resolution}**")
        sections.append("")

    return "\n".join(sections)


def claim_note(
    resource: str,
    event: str,
    holder: str,
    holder_project: str = "",
    scope: str = "advisory",
    reason: str = "",
    contested_by: str | None = None,
    artifacts: list[str] | None = None,
) -> str:
    """Generate a resource claim event note."""
    fm_data = fill_defaults({
        "type": "claim",
        "resource": resource,
        "event": event,
        "holder": holder,
        "scope": scope,
        "source": "pcg-claims",
        "created": now_iso(),
    })
    if holder_project:
        fm_data["project_ref"] = holder_project
    if contested_by:
        fm_data["contested_by"] = contested_by

    fm = _frontmatter(fm_data)
    title = f"Claim {event.title()}: {resource}"
    sections = [fm, f"# {title}", ""]

    sections.append("| | |")
    sections.append("|---|---|")
    sections.append(f"| **Resource** | `{resource}` |")
    sections.append(f"| **Event** | {event} |")
    sections.append(f"| **Holder** | {holder} |")
    sections.append(f"| **Scope** | {scope} |")
    if contested_by:
        sections.append(f"| **Contested By** | {contested_by} |")
    sections.append("")

    if holder_project:
        sections.append("## Project")
        sections.append(f"- [[{holder_project}]]")
        sections.append("")

    if reason:
        sections.append("## Reason")
        sections.append(reason)
        sections.append("")

    if artifacts:
        sections.append("## Artifacts")
        for a in artifacts:
            sections.append(f"- `{a}`")
        sections.append("")

    return "\n".join(sections)


def enhanced_connection_note(
    pane_a: str,
    pane_b: str,
    shared_topics: list[str],
    score: float,
    pane_a_project: str = "",
    pane_b_project: str = "",
    claim_conflicts: list[dict] | None = None,
    trajectory_context: dict | None = None,
) -> str:
    """Generate an enhanced cross-pollination connection note."""
    fm_data = {
        "type": "synthesis",
        "connection_score": round(score, 2),
        "source": "pcg-connection",
        "created": now_iso(),
    }
    if shared_topics:
        fm_data["tags"] = shared_topics
    projects = []
    if pane_a_project:
        projects.append(pane_a_project)
    if pane_b_project and pane_b_project != pane_a_project:
        projects.append(pane_b_project)
    if projects:
        fm_data["project_refs"] = projects

    fm = _frontmatter(fill_defaults(fm_data))
    title = f"Connection: {pane_a} ↔ {pane_b}"
    sections = [fm, f"# {title}", ""]

    sections.append(f"**Score**: {score:.0%}")
    sections.append("")

    if shared_topics:
        topic_links = ", ".join(f"[[{t}]]" for t in shared_topics)
        sections.append("## Shared Topics")
        sections.append(topic_links)
        sections.append("")

    if claim_conflicts:
        sections.append("## Claim Conflicts")
        for c in claim_conflicts:
            sections.append(f"- `{c.get('resource', '?')}` — {c.get('urgency', 'MEDIUM')}")
        sections.append("")

    if trajectory_context:
        sections.append("## Trajectory Context")
        for pane_label, vectors in trajectory_context.items():
            sections.append(f"### {pane_label}")
            for direction, topics in vectors.items():
                if topics:
                    sections.append(f"- **{direction}**: {', '.join(topics)}")
        sections.append("")

    # Links
    sections.append("## Links")
    if pane_a_project:
        sections.append(f"- Project: [[{pane_a_project}]]")
    if pane_b_project and pane_b_project != pane_a_project:
        sections.append(f"- Project: [[{pane_b_project}]]")
    for topic in shared_topics[:5]:
        sections.append(f"- Related: [[{topic}]]")
    sections.append("")

    return "\n".join(sections)


def topology_note(
    panes: list[dict],
    connections: list[dict] | None = None,
    active_claims: list[dict] | None = None,
    prediction_count: int = 0,
) -> str:
    """Generate a topology snapshot note capturing the current pane layout."""
    fm_data = fill_defaults({
        "type": "topology",
        "pane_count": len(panes),
        "connection_count": len(connections) if connections else 0,
        "claim_count": len(active_claims) if active_claims else 0,
        "prediction_count": prediction_count,
        "source": "pcg-topology",
        "created": now_iso(),
    })
    projects = []
    for p in panes:
        proj = p.get("project", "")
        if proj and proj not in projects:
            projects.append(proj)
    if projects:
        fm_data["project_refs"] = projects

    fm = _frontmatter(fm_data)
    ts = now_iso()[:16].replace("T", " ")
    sections = [fm, f"# Topology Snapshot — {ts}", ""]

    # Pane table
    sections.append("## Active Panes")
    sections.append("| Quadrant | Project | Last Prompt |")
    sections.append("|----------|---------|-------------|")
    for p in panes:
        quad = p.get("quadrant", p.get("tty", "?"))
        proj = p.get("project", "?")
        prompt = (p.get("last_prompt", "") or "")[:60]
        sections.append(f"| {quad} | [[{proj}]] | {prompt} |")
    sections.append("")

    if connections:
        sections.append("## Connections")
        for c in connections:
            pa = c.get("pane_a", "?")
            pb = c.get("pane_b", "?")
            topics = ", ".join(c.get("shared_topics", [])[:5])
            score = c.get("score", 0)
            sections.append(f"- {pa} ↔ {pb}: [{topics}] (score: {score:.0%})")
        sections.append("")

    if active_claims:
        sections.append("## Active Claims")
        for cl in active_claims:
            res = cl.get("resource", "?")
            holder = cl.get("holder_label", cl.get("holder", "?"))
            sections.append(f"- `{res}` — held by {holder}")
        sections.append("")

    if prediction_count:
        sections.append(f"## Predictions")
        sections.append(f"{prediction_count} active predictions at time of snapshot.")
        sections.append("")

    return "\n".join(sections)


def handoff_thread_note(
    from_pane: str,
    to_pane: str,
    task: str,
    from_project: str = "",
    to_project: str = "",
    context_tier: int = 1,
    files_included: int = 0,
    claims_transferred: list[str] | None = None,
    next_steps: list[str] | None = None,
) -> str:
    """Generate a handoff thread note tracking cross-pane task delegation."""
    fm_data = fill_defaults({
        "type": "handoff-thread",
        "from_pane": from_pane,
        "to_pane": to_pane,
        "task": task[:80],
        "context_tier": context_tier,
        "source": "pcg-handoff",
        "created": now_iso(),
    })
    projects = []
    if from_project:
        projects.append(from_project)
    if to_project and to_project != from_project:
        projects.append(to_project)
    if projects:
        fm_data["project_refs"] = projects

    fm = _frontmatter(fm_data)
    title = f"Handoff: {from_pane} → {to_pane}"
    sections = [fm, f"# {title}", ""]

    sections.append("| | |")
    sections.append("|---|---|")
    sections.append(f"| **From** | {from_pane} |")
    sections.append(f"| **To** | {to_pane} |")
    sections.append(f"| **Context Tier** | {context_tier} |")
    sections.append(f"| **Files Included** | {files_included} |")
    sections.append("")

    sections.append("## Task")
    sections.append(task)
    sections.append("")

    if claims_transferred:
        sections.append("## Claims Transferred")
        for c in claims_transferred:
            sections.append(f"- `{c}`")
        sections.append("")

    if next_steps:
        sections.append("## Next Steps")
        for step in next_steps:
            sections.append(f"- [ ] {step}")
        sections.append("")

    # Links
    sections.append("## Links")
    if from_project:
        sections.append(f"- From: [[{from_project}]]")
    if to_project:
        sections.append(f"- To: [[{to_project}]]")
    sections.append("")

    return "\n".join(sections)


def acp_session_note(
    acp_session_id: str,
    parent_agent: str,
    sub_agents: list[str],
    arena_mode: str,
    models_used: list[str],
    routing_strategy: str,
    goal: str,
    outcome: str,
    duration_seconds: float = 0,
    rounds: int = 0,
    winner: str | None = None,
    agent_outputs: list[dict] | None = None,
    project_refs: list[str] | None = None,
    links: list[str] | None = None,
    source: str = "acp-bridge",
) -> str:
    """Generate an ACP (Agent Communication Protocol) session note.

    Captures multi-agent sessions: arena battles, parallel dispatch,
    chain-of-thought relays, and orchestrated workflows.
    """
    fm_data = fill_defaults({
        "type": "acp-session",
        "acp_session_id": acp_session_id,
        "parent_agent": parent_agent,
        "sub_agents": sub_agents,
        "arena_mode": arena_mode,
        "models_used": models_used,
        "routing_strategy": routing_strategy,
        "outcome": outcome,
        "source": source,
        "created": now_iso(),
    })
    if project_refs:
        fm_data["project_refs"] = project_refs

    fm = _frontmatter(fm_data)

    title = f"ACP Session: {goal[:60]}" if goal else "ACP Session"
    sections = [fm, f"# {title}", ""]

    # Summary table
    dur_str = f"{int(duration_seconds)}s" if duration_seconds < 120 else f"{int(duration_seconds // 60)}m {int(duration_seconds % 60)}s"
    sections.append("| | |")
    sections.append("|---|---|")
    sections.append(f"| **Parent Agent** | {parent_agent} |")
    sections.append(f"| **Sub-Agents** | {', '.join(sub_agents) if sub_agents else 'none'} |")
    sections.append(f"| **Arena Mode** | {arena_mode} |")
    sections.append(f"| **Routing** | {routing_strategy} |")
    sections.append(f"| **Models** | {', '.join(models_used) if models_used else 'unknown'} |")
    sections.append(f"| **Duration** | {dur_str} |")
    if rounds:
        sections.append(f"| **Rounds** | {rounds} |")
    sections.append(f"| **Outcome** | {outcome} |")
    if winner:
        sections.append(f"| **Winner** | {winner} |")
    sections.append("")

    if goal:
        sections += ["## Goal", goal, ""]

    if agent_outputs:
        sections.append("## Agent Outputs")
        for ao in agent_outputs:
            agent = ao.get("agent", "unknown")
            model = ao.get("model", "")
            text = ao.get("text", "")[:500]
            score = ao.get("score")
            label = f"{agent} ({model})" if model else agent
            sections.append(f"### {label}")
            if score is not None:
                sections.append(f"**Score**: {score}")
            sections.append(text)
            sections.append("")

    if arena_mode != "none" and winner:
        sections.append("## Arena Results")
        sections.append(f"Winner: **{winner}**")
        sections.append("")

    if links:
        sections.append("## Links")
        for link in links:
            sections.append(f"- {link}")
        sections.append("")

    return "\n".join(sections)


def _frontmatter(data: dict) -> str:
    """Render YAML frontmatter block."""
    lines = ["---"]
    for key, value in data.items():
        if isinstance(value, list):
            lines.append(f"{key}: [{', '.join(str(v) for v in value)}]")
        elif isinstance(value, bool):
            lines.append(f"{key}: {'true' if value else 'false'}")
        elif isinstance(value, (int, float)):
            lines.append(f"{key}: {value}")
        else:
            # Escape strings that contain special YAML chars
            s = str(value)
            if any(c in s for c in ":#[]{}|>&*!%@`"):
                lines.append(f'{key}: "{s}"')
            else:
                lines.append(f"{key}: {s}")
    lines.append("---")
    return "\n".join(lines)
