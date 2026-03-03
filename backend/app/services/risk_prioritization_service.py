from datetime import datetime, timedelta
from hashlib import sha256
from typing import Any, Dict, Tuple


SEVERITY_POINTS = {
    "high": 6,
    "medium": 3,
    "low": 1,
}


def _normalize_text(value: str) -> str:
    return " ".join((value or "").strip().lower().split())


def _highest_interaction_severity(interactions: Any) -> str:
    if isinstance(interactions, str):
        normalized = _normalize_text(interactions)
        if normalized in SEVERITY_POINTS:
            return normalized
        return "low"

    if not isinstance(interactions, list):
        return "low"

    ranking = {"low": 1, "medium": 2, "high": 3}
    highest = "low"
    for interaction in interactions:
        if not isinstance(interaction, dict):
            continue
        level = _normalize_text(interaction.get("risk", "low"))
        if ranking.get(level, 0) > ranking.get(highest, 0):
            highest = level
    return highest


def _count_discrepancies(discrepancies: Dict[str, Any]) -> int:
    if not isinstance(discrepancies, dict):
        return 0

    changes = discrepancies.get("changes", discrepancies)
    if not isinstance(changes, dict):
        return 0

    total = 0
    for key in ("stopped", "started", "missing", "added", "modified"):
        value = changes.get(key, [])
        if isinstance(value, list):
            total += len(value)
    return total


def _context_counts(context_verification_output: Dict[str, Any]) -> Tuple[int, int]:
    if not isinstance(context_verification_output, dict):
        return 0, 0

    intentional = context_verification_output.get("intentional_changes", [])
    unexplained = context_verification_output.get("unexplained_changes", [])

    intentional_count = len(intentional) if isinstance(intentional, list) else 0
    unexplained_count = len(unexplained) if isinstance(unexplained, list) else 0
    return intentional_count, unexplained_count


def _get_alert_profile(alert_level: str) -> Tuple[str, str]:
    if alert_level == "high":
        return (
            "Immediate clinical review required for medication safety risk.",
            "immediate_alert",
        )
    if alert_level == "medium":
        return (
            "Moderate medication risk identified for clinician dashboard review.",
            "clinician_dashboard",
        )
    return (
        "Low medication risk logged for monitoring.",
        "log_only",
    )


def build_dedupe_key(subject_id: int, hadm_id: int, alert_level: str, message: str) -> str:
    raw_key = f"{subject_id}|{hadm_id}|{_normalize_text(alert_level)}|{_normalize_text(message)}"
    return sha256(raw_key.encode("utf-8")).hexdigest()


def run_risk_prioritization_engine(
    discrepancies: Dict[str, Any],
    interaction_severity: Any,
    context_verification_output: Dict[str, Any],
) -> Dict[str, str]:
    discrepancy_count = _count_discrepancies(discrepancies)
    intentional_count, unexplained_count = _context_counts(context_verification_output)
    interaction_level = _highest_interaction_severity(interaction_severity)

    score = 0
    factors = []

    interaction_points = SEVERITY_POINTS.get(interaction_level, 1)
    score += interaction_points
    factors.append(f"Interaction severity is {interaction_level}")

    if discrepancy_count > 0:
        score += min(discrepancy_count, 4)
        factors.append(f"{discrepancy_count} reconciliation discrepancy signal(s)")

    if unexplained_count > 0:
        score += min(unexplained_count * 2, 6)
        factors.append(f"{unexplained_count} unexplained context verification change(s)")

    if unexplained_count > intentional_count and unexplained_count > 0:
        score += 2
        factors.append("Unexplained changes outweigh intentional changes")

    if score >= 9:
        alert_level = "high"
    elif score >= 5:
        alert_level = "medium"
    else:
        alert_level = "low"

    message, recommended_action = _get_alert_profile(alert_level)

    return {
        "alert_level": alert_level,
        "message": message,
        "explanation": "; ".join(factors),
        "recommended_action": recommended_action,
    }


async def apply_alert_controls(
    alerts_collection,
    subject_id: int,
    hadm_id: int,
    risk_alert: Dict[str, str],
    throttle_minutes: int = 60,
    alert_type: str = "risk_prioritization_alert",
) -> Tuple[Dict[str, str], Dict[str, Any]]:
    now = datetime.utcnow()
    dedupe_key = build_dedupe_key(
        subject_id=subject_id,
        hadm_id=hadm_id,
        alert_level=risk_alert["alert_level"],
        message=risk_alert["message"],
    )

    latest = await alerts_collection.find_one(
        {
            "type": alert_type,
            "subject_id": subject_id,
            "hadm_id": hadm_id,
            "dedupe_key": dedupe_key,
        },
        sort=[("created_at", -1)],
    )

    suppression_reason = None
    if latest:
        last_created_at = latest.get("created_at")
        if isinstance(last_created_at, datetime):
            if now - last_created_at <= timedelta(minutes=throttle_minutes):
                suppression_reason = "throttled"
            else:
                suppression_reason = "duplicate"
        else:
            suppression_reason = "duplicate"

    if suppression_reason:
        controlled_alert = {
            "alert_level": risk_alert["alert_level"],
            "message": "Alert suppressed to reduce fatigue.",
            "explanation": (
                f"Original alert suppressed due to {suppression_reason}. "
                f"{risk_alert['explanation']}"
            ),
            "recommended_action": "log_only",
        }
        return controlled_alert, {
            "dedupe_key": dedupe_key,
            "suppressed": True,
            "suppression_reason": suppression_reason,
            "throttle_minutes": throttle_minutes,
            "alert_type": alert_type,
        }

    return risk_alert, {
        "dedupe_key": dedupe_key,
        "suppressed": False,
        "suppression_reason": None,
        "throttle_minutes": throttle_minutes,
        "alert_type": alert_type,
    }