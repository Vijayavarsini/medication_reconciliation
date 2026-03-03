from backend.app.utils.data_loader import load_patients

def get_all_patients():
    patients = load_patients()
    return patients[["subject_id", "gender", "anchor_age"]]