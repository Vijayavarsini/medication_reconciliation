# Medication Name Normalization Module

## Core Function

`backend/app/utils/drug_normalizer.py`

Function: `normalize_drug_name(raw_input)`

Returns:

```json
{
  "standardized_name": "ACETAMINOPHEN",
  "active_ingredient": "ACETAMINOPHEN",
  "matched_confidence": 0.98
}
```

## Features

- Brand-to-generic normalization (example: Tylenol → Acetaminophen)
- Abbreviation expansion (example: APAP → Acetaminophen)
- Case and dosage form cleanup
- Fuzzy matching for near-matches
- OpenFDA fallback lookup
- RxNorm ingredient fallback
- In-memory + file-backed cache with TTL
- Safe fallback to cleaned input with low confidence when no exact match is found

## FastAPI Endpoint

Route: `POST /normalize/drug-name`

Request:

```json
{
  "raw_input": "Tylenol 500mg"
}
```

Response:

```json
{
  "standardized_name": "ACETAMINOPHEN",
  "active_ingredient": "ACETAMINOPHEN",
  "matched_confidence": 0.98
}
```

## Flask-Compatible Adapter

Adapter file: `backend/app/auth/flask_normalization_adapter.py`

Usage in Flask app:

```python
from backend.app.auth.flask_normalization_adapter import create_normalization_blueprint

blueprint = create_normalization_blueprint()
if blueprint is not None:
    app.register_blueprint(blueprint)
```
