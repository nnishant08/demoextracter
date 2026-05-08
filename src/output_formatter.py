"""Output generation: produce Markdown report, Mermaid diagram, YAML catalogues."""

import json
from pathlib import Path

import yaml


def generate_all_outputs(
    synthesis: dict,
    scene_analyses: list[dict],
    metadata: dict,
    output_dir: Path,
):
    """Generate all output files from the synthesis."""
    output_dir.mkdir(parents=True, exist_ok=True)

    report_path = generate_report(synthesis, metadata, output_dir)
    mermaid_path = generate_mermaid(synthesis, output_dir)
    caps_path = generate_capabilities_yaml(synthesis, output_dir)
    personas_path = generate_personas_yaml(synthesis, output_dir)
    scenes_path = save_raw_scenes(scene_analyses, output_dir)

    print(f"\n  Output files generated in {output_dir}/:")
    print(f"    - {report_path.name}")
    print(f"    - {mermaid_path.name}")
    print(f"    - {caps_path.name}")
    print(f"    - {personas_path.name}")
    print(f"    - {scenes_path.name}")

    return {
        "report": str(report_path),
        "mermaid": str(mermaid_path),
        "capabilities": str(caps_path),
        "personas": str(personas_path),
        "raw_scenes": str(scenes_path),
    }


def generate_report(synthesis: dict, metadata: dict, output_dir: Path) -> Path:
    """Generate the full Markdown report."""
    lines = []

    # Header
    title = metadata.get("title", "Demo Analysis")
    lines.append(f"# Demo Intelligence Report: {title}")
    lines.append("")
    lines.append(f"**Source:** {metadata.get('url', 'N/A')}")
    lines.append(f"**Duration:** {_format_duration(metadata.get('duration', 0))}")
    if metadata.get("uploader"):
        lines.append(f"**Uploader:** {metadata['uploader']}")
    if metadata.get("upload_date"):
        lines.append(f"**Upload Date:** {metadata['upload_date']}")
    lines.append("")
    lines.append("---")
    lines.append("")

    # 1. Executive Summary
    lines.append("## 1. Executive Summary")
    lines.append("")
    lines.append(synthesis.get("executive_summary", "N/A"))
    lines.append("")

    # 2. Use Cases
    lines.append("## 2. Use Cases")
    lines.append("")
    for uc in synthesis.get("use_cases", []):
        lines.append(f"### {uc.get('id', 'UC-??')}: {uc.get('name', 'Unnamed')}")
        lines.append("")
        lines.append(f"- **Description:** {uc.get('description', 'N/A')}")
        lines.append(f"- **Trigger:** {uc.get('trigger', 'N/A')}")
        lines.append(f"- **Outcome:** {uc.get('outcome', 'N/A')}")
        lines.append(f"- **Primary Persona:** {uc.get('primary_persona', 'N/A')}")
        supporting = uc.get("supporting_personas", [])
        if supporting:
            lines.append(f"- **Supporting Personas:** {', '.join(supporting)}")
        scenes = uc.get("scenes", [])
        if scenes:
            lines.append(f"- **Scenes:** {', '.join(str(s) for s in scenes)}")
        lines.append("")

    # 3. Personas
    lines.append("## 3. Personas")
    lines.append("")
    for persona in synthesis.get("personas", []):
        lines.append(f"### {persona.get('role', 'Unknown')} ({persona.get('type', 'N/A')})")
        lines.append("")
        goals = persona.get("goals", [])
        if goals:
            lines.append("**Goals:**")
            for g in goals:
                lines.append(f"- {g}")
            lines.append("")
        pain = persona.get("pain_points_addressed", [])
        if pain:
            lines.append("**Pain Points Addressed:**")
            for p in pain:
                lines.append(f"- {p}")
            lines.append("")
        screens = persona.get("screens_used", [])
        if screens:
            lines.append(f"**Screens Used:** {', '.join(screens)}")
            lines.append("")
        interactions = persona.get("key_interactions", [])
        if interactions:
            lines.append("**Key Interactions:**")
            for k in interactions:
                lines.append(f"- {k}")
            lines.append("")

    # 4. Workflow
    lines.append("## 4. Workflow")
    lines.append("")
    mermaid = synthesis.get("workflow_mermaid", "")
    if mermaid:
        lines.append("```mermaid")
        lines.append(mermaid)
        lines.append("```")
    else:
        lines.append("*No workflow diagram generated.*")
    lines.append("")

    # 5. Capabilities Catalogue
    lines.append("## 5. Capabilities Catalogue")
    lines.append("")
    lines.append("| Capability | Category | Evidence | Business Value | Use Case |")
    lines.append("|---|---|---|---|---|")
    for cap in synthesis.get("capabilities", []):
        name = cap.get("name", "N/A")
        cat = cap.get("category", "N/A")
        evidence = cap.get("evidence", "N/A")
        bv = cap.get("business_value", "N/A")
        uc = cap.get("related_use_case", "N/A")
        lines.append(f"| {name} | {cat} | {evidence} | {bv} | {uc} |")
    lines.append("")

    # 6. Integration Points
    lines.append("## 6. Integration Points")
    lines.append("")
    integrations = synthesis.get("integrations", [])
    if integrations:
        lines.append("| System | Type | Direction | Purpose | Evidence |")
        lines.append("|---|---|---|---|---|")
        for integ in integrations:
            lines.append(
                f"| {integ.get('system', 'N/A')} "
                f"| {integ.get('integration_type', 'N/A')} "
                f"| {integ.get('direction', 'N/A')} "
                f"| {integ.get('purpose', 'N/A')} "
                f"| {integ.get('evidence', 'N/A')} |"
            )
    else:
        lines.append("*No integrations identified.*")
    lines.append("")

    # 7. Gaps & Observations
    lines.append("## 7. Gaps & Observations")
    lines.append("")
    gaps = synthesis.get("gaps_and_observations", {})
    _section = [
        ("narrated_but_not_shown", "Narrated but Not Shown"),
        ("workflow_gaps", "Workflow Gaps"),
        ("hidden_configuration", "Hidden Configuration"),
        ("demo_assumptions", "Demo Assumptions"),
    ]
    for key, label in _section:
        items = gaps.get(key, [])
        if items:
            lines.append(f"### {label}")
            for item in items:
                lines.append(f"- {item}")
            lines.append("")

    # 8. Competitive Intelligence Tags
    lines.append("## 8. Competitive Intelligence Tags")
    lines.append("")
    tags = synthesis.get("competitive_tags", {})
    tag_labels = {
        "ease_of_use": "Ease of Use",
        "scalability": "Scalability",
        "ai_ml": "AI/ML",
        "mobile_responsive": "Mobile/Responsive",
        "rbac_security": "RBAC/Security",
        "reporting_analytics": "Reporting/Analytics",
        "customization": "Customization/Extensibility",
    }
    for key, label in tag_labels.items():
        val = tags.get(key, "Not observed")
        lines.append(f"- **{label}:** {val}")
    lines.append("")

    report_path = output_dir / "report.md"
    report_path.write_text("\n".join(lines))
    return report_path


def generate_mermaid(synthesis: dict, output_dir: Path) -> Path:
    """Extract and save the Mermaid workflow diagram."""
    mermaid = synthesis.get("workflow_mermaid", "graph TD\n    A[No workflow generated]")
    mermaid_path = output_dir / "workflow.mermaid"
    mermaid_path.write_text(mermaid)
    return mermaid_path


def generate_capabilities_yaml(synthesis: dict, output_dir: Path) -> Path:
    """Save capabilities as YAML."""
    caps = synthesis.get("capabilities", [])
    caps_path = output_dir / "capabilities.yaml"
    caps_path.write_text(yaml.dump({"capabilities": caps}, default_flow_style=False, sort_keys=False))
    return caps_path


def generate_personas_yaml(synthesis: dict, output_dir: Path) -> Path:
    """Save personas as YAML."""
    personas = synthesis.get("personas", [])
    personas_path = output_dir / "personas.yaml"
    personas_path.write_text(yaml.dump({"personas": personas}, default_flow_style=False, sort_keys=False))
    return personas_path


def save_raw_scenes(scene_analyses: list[dict], output_dir: Path) -> Path:
    """Save raw scene analyses as JSON."""
    scenes_path = output_dir / "raw_scenes.json"
    with open(scenes_path, "w") as f:
        json.dump(scene_analyses, f, indent=2)
    return scenes_path


def _format_duration(seconds: float) -> str:
    if seconds < 60:
        return f"{int(seconds)}s"
    minutes = int(seconds // 60)
    secs = int(seconds % 60)
    if minutes < 60:
        return f"{minutes}m {secs}s"
    hours = int(minutes // 60)
    mins = minutes % 60
    return f"{hours}h {mins}m"
