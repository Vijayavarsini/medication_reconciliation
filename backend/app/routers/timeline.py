from datetime import datetime

from fastapi import APIRouter, Depends
from backend.app.db.database import reconciliation_collection
from backend.app.auth.dependencies import require_role

router = APIRouter(prefix="/timeline", tags=["Patient Timeline"])


def _as_epoch(value):
    if isinstance(value, datetime):
        return value.timestamp()
    if isinstance(value, str):
        try:
            return datetime.fromisoformat(value.replace("Z", "+00:00")).timestamp()
        except ValueError:
            return float("-inf")
    return float("-inf")

@router.get("/{subject_id}")
async def medication_timeline(
    subject_id: int,
    user=Depends(require_role(["doctor"]))
):
    results = reconciliation_collection.find(
        {
            "subject_id": subject_id,
            "risk.score": {"$exists": True},
        }
    )

    deduped_by_hadm = {}

    async for doc in results:
        hadm_id = doc.get("current_hadm_id") or doc.get("hadm_id")
        hadm_key = str(hadm_id).strip() if hadm_id is not None else f"doc:{str(doc.get('_id'))}"

        updated_epoch = _as_epoch(doc.get("updated_at"))
        created_epoch = _as_epoch(doc.get("created_at"))
        current_sort_key = (updated_epoch, created_epoch)

        existing = deduped_by_hadm.get(hadm_key)
        if existing and existing["_sort_key"] >= current_sort_key:
            continue

        risk = doc.get("risk") or {}
        reconciled_medications = doc.get("reconciled_medications") or []
        ddi_alerts = doc.get("ddi_alerts") or []

        deduped_by_hadm[hadm_key] = {
            "hadm_id": hadm_id,
            "risk_score": risk.get("score", 0),
            "medication_count": len(reconciled_medications),
            "ddi_count": len(ddi_alerts),
            "timestamp": doc.get("updated_at") or doc.get("created_at"),
            "_sort_key": current_sort_key,
        }

    timeline = sorted(
        [
            {
                "hadm_id": item["hadm_id"],
                "risk_score": item["risk_score"],
                "medication_count": item["medication_count"],
                "ddi_count": item["ddi_count"],
                "timestamp": item["timestamp"],
            }
            for item in deduped_by_hadm.values()
        ],
        key=lambda entry: _as_epoch(entry.get("timestamp")),
    )

    return timeline