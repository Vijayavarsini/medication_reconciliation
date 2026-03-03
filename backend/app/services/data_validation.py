def validate_patients(patients_df):
    assert "subject_id" in patients_df.columns

def validate_admissions(admissions_df):
    assert "subject_id" in admissions_df.columns
    assert "hadm_id" in admissions_df.columns

def validate_prescriptions(prescriptions_df):
    assert "hadm_id" in prescriptions_df.columns
    assert "drug" in prescriptions_df.columns