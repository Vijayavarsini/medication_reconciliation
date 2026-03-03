# Prompt-Based Explanation Rewrite Examples

## Input Contract

```json
{
  "normalized_explanation": "High-risk interaction identified between warfarin and heparin; immediate verification needed.",
  "target_role": "patient",
  "style_constraints": ["plain language", "max 2 sentences"]
}
```

## Prompt Template

```
rewrite_task: Rewrite the medication safety explanation for a target role.
target_role: {target_role}
role_guidance: {role_guidance}
style_constraints: {style_constraints}
input_explanation: {masked_explanation}
```

## Clinical Risk Masking

- `high-risk`, `medium-risk`, `low-risk`
- `contraindicated`, `critical warning`, `major interaction`
- Replaced with `[CLINICAL_RISK_LOGIC]`

Example:

- Before: `High-risk interaction identified between warfarin and heparin.`
- After: `[CLINICAL_RISK_LOGIC] interaction identified between warfarin and heparin.`

## Example Prompts

### Patient

```
rewrite_task: Rewrite the medication safety explanation for a target role.
target_role: patient.
role_guidance: Use simple language, short sentences, and avoid clinical jargon.
style_constraints: plain language; max 2 sentences
input_explanation: [CLINICAL_RISK_LOGIC] interaction identified between warfarin and heparin; immediate verification needed.
```

### Pharmacist

```
rewrite_task: Rewrite the medication safety explanation for a target role.
target_role: pharmacist.
role_guidance: Use medication-focused terminology and include verification-oriented detail.
style_constraints: concise; include verification step
input_explanation: [CLINICAL_RISK_LOGIC] interaction identified between warfarin and heparin; immediate verification needed.
```

### Doctor

```
rewrite_task: Rewrite the medication safety explanation for a target role.
target_role: doctor.
role_guidance: Use concise clinical language and decision-support framing.
style_constraints: clinical tone; decision support
input_explanation: [CLINICAL_RISK_LOGIC] interaction identified between warfarin and heparin; immediate verification needed.
```
