from backend.app.services.ddi_pair_service import generate_drug_pairs

meds = {"HEPARIN", "IBUPROFEN", "INSULIN"}

pairs = generate_drug_pairs(meds)
print(pairs)