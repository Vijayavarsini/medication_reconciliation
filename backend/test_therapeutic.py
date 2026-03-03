from backend.app.services.therapeutic_class_service import detect_therapeutic_duplications

test_meds = [
    "IBUPROFEN",
    "KETOROLAC",
    "LISINOPRIL"
]

result = detect_therapeutic_duplications(test_meds)

print("Therapeutic Duplication Result:")
print(result)