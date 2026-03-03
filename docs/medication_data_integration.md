# Medication Data Integration Module

## 1) MongoDB Schema Design

### Collections
- `medication_admission`
- `medication_pharmacy`
- `medication_patient_reported`

### Document Shape
```json
{
  "drug_name": "Lisinopril",
  "dosage": "10 mg",
  "frequency": "Once daily",
  "source": "admission",
  "timestamp": "2026-02-19T09:30:00Z",
  "patient_id": "10009628",
  "normalized": {
    "drug_name": "lisinopril",
    "dosage": "10 mg",
    "frequency": "once daily"
  },
  "dedupe_hash": "<sha256>",
  "created_at": "2026-02-19T09:31:10Z",
  "updated_at": "2026-02-19T09:31:10Z"
}
```

### Duplicate Prevention Rule
Duplicate key is computed from:
- `patient_id`
- `drug_name`
- `dosage`
- `frequency`
- `source`
- Calendar day of `timestamp`

Hash field: `dedupe_hash`.

## 2) API Endpoints

### POST `/medications/admission`
- Accepts admission-sourced medications.
- Requires `source = "admission"`.

### POST `/medications/pharmacy`
- Accepts pharmacy-sourced medications.
- Requires `source = "pharmacy"`.

### POST `/medications/patient-reported`
- Accepts patient self-reported medications.
- Requires `source = "patient_reported"`.

## 3) Validation Logic

- Required fields:
  - `drug_name`
  - `dosage`
  - `frequency`
  - `source`
  - `timestamp`
  - `patient_id`
- String fields are trimmed and rejected if empty.
- `source` must match endpoint source.
- `timestamp` must parse as valid datetime.
- Duplicate records are ignored using `dedupe_hash` upsert.

## 4) Standardized JSON Response

All endpoints return:

```json
{
  "success": true,
  "message": "Admission medication stored successfully",
  "data": {
    "inserted": true,
    "duplicate": false,
    "collection": "medication_admission",
    "dedupe_hash": "<sha256>",
    "patient_id": "10009628",
    "source": "admission",
    "timestamp": "2026-02-19T09:30:00Z"
  },
  "meta": {
    "collection": "medication_admission"
  },
  "errors": null
}
```

Duplicate case example:

```json
{
  "success": true,
  "message": "Duplicate medication ignored",
  "data": {
    "inserted": false,
    "duplicate": true,
    "collection": "medication_admission",
    "dedupe_hash": "<sha256>",
    "existing": {
      "dedupe_hash": "<sha256>",
      "patient_id": "10009628",
      "timestamp": "2026-02-19T09:30:00Z",
      "source": "admission"
    }
  },
  "meta": {
    "collection": "medication_admission"
  },
  "errors": null
}
```

Validation failure example:

```json
{
  "success": false,
  "message": "Validation failed",
  "data": null,
  "meta": null,
  "errors": [
    "Invalid source 'pharmacy' for this endpoint"
  ]
}
```

## 5) Example JSON Payloads

### Admission payload
```json
{
  "drug_name": "Lisinopril",
  "dosage": "10 mg",
  "frequency": "Once daily",
  "source": "admission",
  "timestamp": "2026-02-19T09:30:00Z",
  "patient_id": "10009628"
}
```

### Pharmacy payload
```json
{
  "drug_name": "Metformin",
  "dosage": "500 mg",
  "frequency": "Twice daily",
  "source": "pharmacy",
  "timestamp": "2026-02-19T10:00:00Z",
  "patient_id": "10009628"
}
```

### Patient self-reported payload
```json
{
  "drug_name": "Vitamin D",
  "dosage": "1000 IU",
  "frequency": "Once daily",
  "source": "patient_reported",
  "timestamp": "2026-02-19T12:15:00Z",
  "patient_id": "10009628"
}
```
