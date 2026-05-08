"""Cross-scene synthesis: combine per-scene analyses into structured intelligence report."""

import json

import anthropic


SYNTHESIS_PROMPT = """You are a senior solutions architect analyzing a SaaS product demo. You have been given scene-by-scene analysis of a demo video. Your job is to synthesize this into a comprehensive product intelligence report.

<scene_analyses>
{scene_analyses_json}
</scene_analyses>

<video_metadata>
Title: {video_title}
Duration: {duration}
Source: {url}
Total scenes analyzed: {scene_count}
</video_metadata>

Produce the following structured output as a single JSON object. Use this exact schema:

{{
  "executive_summary": "A 2-3 sentence summary of what this demo shows and the core value proposition demonstrated.",

  "use_cases": [
    {{
      "id": "UC-01",
      "name": "Descriptive use case name",
      "description": "What business problem this solves",
      "trigger": "What initiates this use case",
      "outcome": "The end result when completed",
      "scenes": [1, 2, 3],
      "primary_persona": "Role",
      "supporting_personas": ["Role1", "Role2"]
    }}
  ],

  "personas": [
    {{
      "role": "Role name",
      "type": "end_user | admin | approver | fulfiller | analyst",
      "goals": ["What they're trying to accomplish"],
      "pain_points_addressed": ["What problem the product solves for them"],
      "screens_used": ["Screen/module names they interact with"],
      "key_interactions": ["Specific actions they perform"]
    }}
  ],

  "workflow_mermaid": "graph TD\\n    A[Step 1] -->|trigger| B[Step 2]\\n    ...",

  "capabilities": [
    {{
      "name": "Capability name",
      "category": "Workflow Automation | Self-Service | Analytics & Reporting | Integration | Administration | AI/ML | Collaboration | Security & Compliance",
      "description": "What the product can do",
      "evidence": "shown | narrated_only | both",
      "business_value": "Why this matters to an enterprise buyer",
      "related_use_case": "UC-XX"
    }}
  ],

  "integrations": [
    {{
      "system": "External system name",
      "integration_type": "API | Webhook | Native Connector | SSO | Email | Chat | File Sync",
      "direction": "inbound | outbound | bidirectional",
      "purpose": "What data/action flows through this integration",
      "evidence": "shown | narrated_only"
    }}
  ],

  "gaps_and_observations": {{
    "narrated_but_not_shown": ["Capabilities claimed but not demonstrated"],
    "workflow_gaps": ["Steps skipped or glossed over"],
    "hidden_configuration": ["Areas where setup was not shown"],
    "demo_assumptions": ["Pre-populated data, pre-configured workflows, etc."]
  }},

  "competitive_tags": {{
    "ease_of_use": "Summary of self-service and low/no-code indicators",
    "scalability": "Scalability indicators observed",
    "ai_ml": "AI/ML features shown",
    "mobile_responsive": "Mobile/responsive indicators",
    "rbac_security": "RBAC/security features shown",
    "reporting_analytics": "Reporting/analytics depth",
    "customization": "Customization/extensibility shown"
  }}
}}

IMPORTANT RULES FOR THE MERMAID DIAGRAM:
- Use graph TD (top-down) orientation
- Each node should be a meaningful step, not just a screen name
- Include decision points (diamond nodes with curly braces) where branching was shown
- Label edges with the trigger/condition for transitions
- Use subgraphs to group steps by persona when multiple personas are involved
- The workflow should reflect what was ACTUALLY demonstrated, not an idealized process
- If the demo showed a partial workflow, represent only what was shown and note gaps
- Use proper Mermaid syntax with newlines represented as actual newlines in the string
- Quote node labels that contain special characters

GENERAL RULES:
- Be precise. "Automated case routing based on category" is good. "Smart routing" is too vague.
- Separate demonstrated facts from inferences. Mark inferences explicitly.
- The Mermaid diagram is the MOST IMPORTANT output — invest effort in making it accurate and complete.
- If the demo showed multiple independent use cases, create separate workflows for each.
- Do not pad the capabilities list with generic items. Only include what was specifically demonstrated.
- Deduplicate capabilities — no near-duplicate entries.
- Ensure personas are consistent — same role isn't named differently.
- Every scene should be accounted for in at least one use case.

Return ONLY the JSON object. No markdown formatting, no code fences."""


def _format_duration(seconds: float) -> str:
    """Format seconds into human-readable duration."""
    if seconds < 60:
        return f"{int(seconds)}s"
    minutes = int(seconds // 60)
    secs = int(seconds % 60)
    if minutes < 60:
        return f"{minutes}m {secs}s"
    hours = int(minutes // 60)
    mins = minutes % 60
    return f"{hours}h {mins}m"


def synthesize(
    scene_analyses: list[dict],
    metadata: dict,
    config: dict,
) -> dict:
    """
    Synthesize all scene analyses into a comprehensive product intelligence report.
    Returns the structured synthesis as a dict.
    """
    analysis_cfg = config.get("analysis", {})
    model = analysis_cfg.get("synthesis_model", "claude-sonnet-4-20250514")

    client = anthropic.Anthropic()

    duration_str = _format_duration(metadata.get("duration", 0))

    prompt = SYNTHESIS_PROMPT.format(
        scene_analyses_json=json.dumps(scene_analyses, indent=2),
        video_title=metadata.get("title", "Unknown"),
        duration=duration_str,
        url=metadata.get("url", "N/A"),
        scene_count=len(scene_analyses),
    )

    print(f"  Synthesizing {len(scene_analyses)} scenes with {model}...")

    response = client.messages.create(
        model=model,
        max_tokens=8000,
        messages=[{"role": "user", "content": prompt}],
    )

    raw_text = response.content[0].text.strip()

    # Strip markdown code fences if present
    if raw_text.startswith("```"):
        lines = raw_text.split("\n")
        raw_text = "\n".join(lines[1:-1] if lines[-1].strip() == "```" else lines[1:])

    try:
        synthesis = json.loads(raw_text)
    except json.JSONDecodeError as e:
        print(f"  WARNING: Failed to parse synthesis JSON: {e}")
        synthesis = {
            "executive_summary": "Synthesis parsing failed. See raw output.",
            "raw_response": raw_text,
        }

    return synthesis
