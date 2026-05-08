# Scene Analysis Prompt Template

You are analyzing a single scene from a SaaS product demo video. You are given:
- One or more screenshots from this scene
- The presenter's narration during this scene
- The timestamp range

Your job is to extract precise product intelligence from what is SHOWN and SAID.

## Scene Context

Scene {{scene_id}} of {{total_scenes}}
Timestamp: {{timestamp_start}} → {{timestamp_end}}
Narration: "{{transcript}}"

## Required Output

Return a JSON object with:

```json
{
  "screen_identified": "Name of the screen/module/page shown",
  "product_area": "The product module or area",
  "persona": {
    "role": "The role of the person performing the action",
    "goal": "What this persona is trying to accomplish"
  },
  "action_performed": "Specific action being demonstrated",
  "capabilities_demonstrated": [
    {
      "name": "Short capability name",
      "description": "What the product can do",
      "evidence_type": "shown | narrated_only | both",
      "detail": "Specific details observed"
    }
  ],
  "navigation_from": "Previous screen or null",
  "navigation_to": "Next screen or null",
  "integrations_observed": [
    {
      "system": "External system name",
      "type": "Integration type",
      "context": "How it appeared"
    }
  ],
  "data_elements": ["Key data fields visible"],
  "ui_patterns": ["Notable UI patterns"],
  "confidence": "high | medium | low"
}
```

## Rules

- Only report what you can SEE or HEAR. Do not hallucinate.
- Distinguish "shown" vs "narrated_only" evidence.
- Mark non-informative frames as confidence "low".
- Be specific about UI elements.
- Identify personas from narration cues and UI context.
