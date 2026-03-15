"""Extract [[wikilinks]] from synthesis fields."""


def extract_links(synthesis: dict) -> list[str]:
    """Extract all linkable references from a synthesis result.

    Returns a list of formatted link strings like:
    - 'Project: [[project-name]]'
    - 'Related: [[entity1]], [[entity2]]'
    """
    links = []
    entities = set()

    # Project refs → [[project]]
    project_refs = synthesis.get("project_refs") or []
    for ref in project_refs:
        ref = ref.strip()
        if ref:
            links.append(f"Project: [[{ref}]]")

    # Knowledge connections → [[subject]], [[object]]
    kc_list = synthesis.get("knowledge_connections") or []
    for kc in kc_list:
        subj = (kc.get("subject") or "").strip()
        obj = (kc.get("object") or "").strip()
        if subj:
            entities.add(subj)
        if obj:
            entities.add(obj)

    # Dream seed tags and titles → [[concept]]
    dream_seeds = synthesis.get("dream_seeds") or []
    for seed in dream_seeds:
        title = (seed.get("title") or "").strip()
        if title:
            entities.add(title)
        for tag in seed.get("tags", []):
            tag = tag.strip()
            if tag:
                entities.add(tag)

    # Deduplicate against project_refs
    project_set = {r.strip().lower() for r in project_refs}
    related = sorted(e for e in entities if e.lower() not in project_set)

    if related:
        link_str = ", ".join(f"[[{e}]]" for e in related)
        links.append(f"Related: {link_str}")

    return links


def extract_entity_names(synthesis: dict) -> set[str]:
    """Extract all entity names that should have stub notes.

    Returns names from knowledge_connections (subjects + objects)
    and dream_seed titles.
    """
    names = set()

    for kc in synthesis.get("knowledge_connections") or []:
        subj = (kc.get("subject") or "").strip()
        obj = (kc.get("object") or "").strip()
        if subj:
            names.add(subj)
        if obj:
            names.add(obj)

    for seed in synthesis.get("dream_seeds") or []:
        title = (seed.get("title") or "").strip()
        if title:
            names.add(title)

    return names


def extract_project_refs(synthesis: dict) -> set[str]:
    """Extract project reference names."""
    return {r.strip() for r in (synthesis.get("project_refs") or []) if r.strip()}


def extract_pane_links(pane_data: dict) -> list[str]:
    """Extract [[wikilinks]] from pane-related data.

    Works with prediction, claim, connection, and handoff dicts.
    Returns formatted link strings for the Links section.
    """
    links = []
    seen = set()

    # Project refs
    for key in ("project", "project_a", "project_b", "from_project", "to_project",
                "holder_project", "pane_a_project", "pane_b_project"):
        val = pane_data.get(key)
        if val and isinstance(val, str) and val.strip():
            name = val.strip()
            if name.lower() not in seen:
                seen.add(name.lower())
                links.append(f"Project: [[{name}]]")

    for ref in pane_data.get("project_refs", []):
        if isinstance(ref, str) and ref.strip():
            name = ref.strip()
            if name.lower() not in seen:
                seen.add(name.lower())
                links.append(f"Project: [[{name}]]")

    # Topics / shared topics
    for key in ("shared_topics", "key_topics", "tags"):
        topics = pane_data.get(key) or []
        for topic in topics:
            if isinstance(topic, str) and topic.strip():
                name = topic.strip()
                if name.lower() not in seen:
                    seen.add(name.lower())
                    links.append(f"Related: [[{name}]]")

    return links
