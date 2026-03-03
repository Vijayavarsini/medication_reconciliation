from fastapi import APIRouter, Depends, HTTPException, status

from backend.app.auth.dependencies import require_role
from backend.app.db.database import (
    medication_admission_collection,
    medication_pharmacy_collection,
    medication_patient_reported_collection,
)
from backend.app.schemas.medication_integration import MedicationPayload, StandardApiResponse
from backend.app.services.medication_integration_service import upsert_medication

router = APIRouter(prefix="/medications", tags=["Medication Data Integration"])


def build_response(*, success: bool, message: str, data=None, meta=None, errors=None) -> StandardApiResponse:
    return StandardApiResponse(
        success=success,
        message=message,
        data=data,
        meta=meta,
        errors=errors,
    )


@router.post("/admission", response_model=StandardApiResponse, status_code=status.HTTP_201_CREATED)
async def ingest_admission_medication(
    payload: MedicationPayload,
    user=Depends(require_role(["pharmacist"]))
):
    try:
        inserted, details = await upsert_medication(
            payload=payload.model_dump(),
            expected_source="admission",
            collection=medication_admission_collection,
        )

        if inserted:
            return build_response(
                success=True,
                message="Admission medication stored successfully",
                data=details,
                meta={"collection": "medication_admission"},
            )

        return build_response(
            success=True,
            message="Duplicate medication ignored",
            data=details,
            meta={"collection": "medication_admission"},
        )
    except HTTPException:
        raise
    except ValueError as exc:
        return build_response(
            success=False,
            message="Validation failed",
            errors=[str(exc)],
        )
    except Exception:
        return build_response(
            success=False,
            message="Unable to process medication ingestion",
            errors=["Internal Server Error"],
        )


@router.post("/pharmacy", response_model=StandardApiResponse, status_code=status.HTTP_201_CREATED)
async def ingest_pharmacy_medication(
    payload: MedicationPayload,
    user=Depends(require_role(["pharmacist"]))
):
    try:
        inserted, details = await upsert_medication(
            payload=payload.model_dump(),
            expected_source="pharmacy",
            collection=medication_pharmacy_collection,
        )

        if inserted:
            return build_response(
                success=True,
                message="Pharmacy medication stored successfully",
                data=details,
                meta={"collection": "medication_pharmacy"},
            )

        return build_response(
            success=True,
            message="Duplicate medication ignored",
            data=details,
            meta={"collection": "medication_pharmacy"},
        )
    except HTTPException:
        raise
    except ValueError as exc:
        return build_response(
            success=False,
            message="Validation failed",
            errors=[str(exc)],
        )
    except Exception:
        return build_response(
            success=False,
            message="Unable to process medication ingestion",
            errors=["Internal Server Error"],
        )


@router.post("/patient-reported", response_model=StandardApiResponse, status_code=status.HTTP_201_CREATED)
async def ingest_patient_reported_medication(
    payload: MedicationPayload,
    user=Depends(require_role(["pharmacist", "doctor", "patient"]))
):
    try:
        if user.get("role") == "patient":
            if user.get("subject_id") is None:
                raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Patient identity is missing in token")

            if str(payload.patient_id).strip() != str(user.get("subject_id")):
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Patients can only submit medications for their own profile",
                )

        inserted, details = await upsert_medication(
            payload=payload.model_dump(),
            expected_source="patient_reported",
            collection=medication_patient_reported_collection,
        )

        if inserted:
            return build_response(
                success=True,
                message="Patient-reported medication stored successfully",
                data=details,
                meta={"collection": "medication_patient_reported"},
            )

        return build_response(
            success=True,
            message="Duplicate medication ignored",
            data=details,
            meta={"collection": "medication_patient_reported"},
        )
    except HTTPException:
        raise
    except ValueError as exc:
        return build_response(
            success=False,
            message="Validation failed",
            errors=[str(exc)],
        )
    except Exception:
        return build_response(
            success=False,
            message="Unable to process medication ingestion",
            errors=["Internal Server Error"],
        )
