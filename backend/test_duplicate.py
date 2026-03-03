from backend.app.services.duplicate_therapy_service import detect_duplicate_therapy

meds = [
    "INSULIN",
    "INSULIN HUMAN REGULAR",
    "ASPIRIN",
    "ASPIRIN EC",
    "WARFARIN"
]

print(detect_duplicate_therapy(meds))