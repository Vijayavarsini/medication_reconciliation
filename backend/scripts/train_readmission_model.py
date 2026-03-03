"""
Readmission Risk Prediction Model Training Script

This script trains a production-ready XGBoost classifier to predict 30-day readmission
using medication reconciliation data combined with clinical features from diagnoses and 
patient demographics.

Output: Saves trained model, scaler, and feature metadata to:
  backend/app/data/model_artifacts/readmission_risk_model_v1/
"""

import os
import sys
import json
import pickle
import logging
from datetime import datetime, timedelta
from pathlib import Path

import pandas as pd
import numpy as np
from sklearn.preprocessing import StandardScaler, LabelEncoder
from sklearn.model_selection import train_test_split, cross_val_score, StratifiedKFold
from sklearn.metrics import (
    roc_auc_score,
    roc_curve,
    precision_recall_curve,
    f1_score,
    confusion_matrix,
    classification_report,
)
import xgboost as xgb

# Add backend to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app.utils.data_loader import (
    load_patients,
    load_admissions,
    load_prescriptions,
    load_diagnoses,
)
from app.services.drug_knowledge_service import drug_knowledge_service

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)


class ReadmissionDataProcessor:
    """Engineer features for readmission risk prediction"""

    def __init__(self):
        pass

    def _is_openfda_high_risk(self, drug_name, cache):
        normalized_name = str(drug_name).strip()
        if not normalized_name:
            return False

        cache_key = normalized_name.lower()
        if cache_key in cache:
            return cache[cache_key]

        try:
            # During training, use cached data only to avoid slow API calls
            profile = drug_knowledge_service.get_medication_safety_profile(
                normalized_name,
                allow_live_lookup=False,  # Use cache only during training
            )
            is_high_risk = bool(profile.get("boxed_warning")) or bool(profile.get("warnings"))
        except Exception as exc:
            logger.debug(f"OpenFDA lookup failed for '{normalized_name}': {exc}")
            is_high_risk = False

        cache[cache_key] = is_high_risk
        return is_high_risk

    def load_and_prepare_data(self):
        """Load all required data files"""
        logger.info("Loading data files...")
        
        patients_df = load_patients()
        admissions_df = load_admissions()
        prescriptions_df = load_prescriptions()
        diagnoses_df = load_diagnoses()
        
        logger.info(f"Loaded {len(patients_df)} patients")
        logger.info(f"Loaded {len(admissions_df)} admissions")
        logger.info(f"Loaded {len(prescriptions_df)} prescriptions")
        logger.info(f"Loaded {len(diagnoses_df)} diagnoses")
        
        return patients_df, admissions_df, prescriptions_df, diagnoses_df

    def create_readmission_target(self, admissions_df):
        """
        Create 30-day readmission target variable.
        
        For each admission, check if same subject was readmitted within 30 days.
        Exclude patients who died or were discharged to hospice/died.
        """
        logger.info("Creating readmission target variable...")
        
        # Convert timestamps to datetime (tolerate malformed rows)
        admissions_df = admissions_df.copy()
        admissions_df["admittime"] = pd.to_datetime(
            admissions_df["admittime"],
            errors="coerce",
            format="mixed",
        )
        admissions_df["dischtime"] = pd.to_datetime(
            admissions_df["dischtime"],
            errors="coerce",
            format="mixed",
        )
        admissions_df["deathtime"] = pd.to_datetime(
            admissions_df["deathtime"],
            errors="coerce",
            format="mixed",
        )

        # Drop rows with invalid admission/discharge times
        before_count = len(admissions_df)
        admissions_df = admissions_df.dropna(subset=["admittime", "dischtime"])
        dropped = before_count - len(admissions_df)
        if dropped > 0:
            logger.warning(f"Dropped {dropped} admissions with invalid timestamps")
        
        # Sort by subject_id and admittime
        admissions_df = admissions_df.sort_values(["subject_id", "admittime"])
        
        readmission_30d = []
        
        for idx, row in admissions_df.iterrows():
            subject_id = row["subject_id"]
            admission_id = row["hadm_id"]
            dischtime = row["dischtime"]
            hospital_expire = row["hospital_expire_flag"]
            discharge_location = row["discharge_location"]
            
            # Skip patients who died in hospital
            if hospital_expire == 1:
                readmission_30d.append(0)
                continue
            
            # Get all subsequent admissions for this patient
            future_admissions = admissions_df[
                (admissions_df["subject_id"] == subject_id)
                & (admissions_df["admittime"] > dischtime)
                & (admissions_df["admittime"] <= dischtime + timedelta(days=30))
            ]
            
            # If there's a readmission within 30 days, mark as 1
            readmission_30d.append(1 if len(future_admissions) > 0 else 0)
        
        admissions_df["readmission_30d"] = readmission_30d
        
        n_readmitted = sum(readmission_30d)
        logger.info(
            f"Created target: {n_readmitted}/{len(admissions_df)} "
            f"({100*n_readmitted/len(admissions_df):.1f}%) readmitted within 30 days"
        )
        
        return admissions_df

    def extract_medication_features(self, admissions_df, prescriptions_df):
        """Extract medication-based features for each admission"""
        logger.info("Extracting medication features...")
        
        prescriptions_df = prescriptions_df.copy()
        
        med_features = []
        high_risk_lookup_cache = {}
        
        for _, admission in admissions_df.iterrows():
            subject_id = admission["subject_id"]
            hadm_id = admission["hadm_id"]
            
            # Get medications for this admission
            meds = prescriptions_df[
                (prescriptions_df["subject_id"] == subject_id)
                & (prescriptions_df["hadm_id"] == hadm_id)
            ]
            
            total_medications = len(meds)
            unique_drugs = meds["drug"].nunique() if len(meds) > 0 else 0
            
            # Average doses per 24 hours
            avg_doses = (
                meds["doses_per_24_hrs"].mean()
                if len(meds) > 0 and "doses_per_24_hrs" in meds.columns
                else 0
            )
            
            # High-risk drug count
            high_risk_count = 0
            if len(meds) > 0:
                for drug in meds["drug"]:
                    if self._is_openfda_high_risk(drug, high_risk_lookup_cache):
                        high_risk_count += 1
            
            med_features.append({
                "subject_id": subject_id,
                "hadm_id": hadm_id,
                "total_medications": total_medications,
                "unique_drugs": unique_drugs,
                "avg_doses_per_24h": avg_doses,
                "high_risk_drug_count": high_risk_count,
                "polypharmacy": 1 if total_medications >= 5 else 0,
            })
        
        result = pd.DataFrame(med_features)
        logger.info(f"Extracted medication features for {len(result)} admissions")
        
        return result

    def create_feature_matrix(
        self,
        admissions_df,
        prescriptions_df,
        diagnoses_df,
        patients_df,
    ):
        """Combine all features into a single feature matrix"""
        logger.info("Creating feature matrix...")
        
        # Start with admissions data
        features = admissions_df[["subject_id", "hadm_id", "readmission_30d"]].copy()
        
        # Convert dates
        features["admittime"] = pd.to_datetime(admissions_df["admittime"])
        features["dischtime"] = pd.to_datetime(admissions_df["dischtime"])
        
        # Calculate length of stay
        features["length_of_stay"] = (
            features["dischtime"] - features["admittime"]
        ).dt.total_seconds() / (24 * 3600)
        features["length_of_stay"] = features["length_of_stay"].astype(int)
        
        # Add demographics: age, gender, admission_type
        features["admission_type"] = admissions_df["admission_type"].values
        features["insurance"] = admissions_df["insurance"].values
        features["race"] = admissions_df["race"].values
        
        # Add patient age
        patients_df_clean = patients_df.copy()
        patients_df_clean.rename(columns={"anchor_age": "age"}, inplace=True)
        patients_df_clean["gender"] = patients_df_clean["gender"].map({"M": 0, "F": 1})
        
        features = features.merge(
            patients_df_clean[["subject_id", "age", "gender"]],
            on="subject_id",
            how="left"
        )
        
        # Add medication features
        med_features = self.extract_medication_features(admissions_df, prescriptions_df)
        features = features.merge(
            med_features,
            on=["subject_id", "hadm_id"],
            how="left"
        )
        
        # Fill missing values
        feature_cols = [
            "total_medications",
            "unique_drugs",
            "avg_doses_per_24h",
            "high_risk_drug_count",
            "polypharmacy",
            "age",
            "gender",
        ]
        
        for col in feature_cols:
            if col in features.columns:
                features[col] = features[col].fillna(features[col].median() if features[col].dtype in [int, float] else 0)
        
        logger.info(f"Created feature matrix with {len(features)} rows and {len(features.columns)} columns")
        logger.info(f"Target distribution:\n{features['readmission_30d'].value_counts()}")
        
        return features

    def prepare_training_data(self, features):
        """Encode categorical features and prepare for modeling"""
        logger.info("Preparing training data...")
        
        features_clean = features.copy()
        
        # Drop unnecessary columns
        drop_cols = ["subject_id", "hadm_id", "admittime", "dischtime"]
        features_clean = features_clean.drop(columns=drop_cols, errors="ignore")
        
        # Encode categorical variables
        le_dict = {}
        categorical_cols = ["admission_type", "insurance", "race"]
        
        for col in categorical_cols:
            if col in features_clean.columns:
                le = LabelEncoder()
                features_clean[col] = le.fit_transform(features_clean[col].astype(str))
                le_dict[col] = le
        
        # Get feature names for later
        feature_names = [col for col in features_clean.columns if col != "readmission_30d"]
        
        # Separate X and y
        y = features_clean["readmission_30d"]
        X = features_clean[feature_names]

        # Store feature medians for inference-time defaults
        feature_medians = X.median(numeric_only=True).to_dict()
        
        logger.info(f"Feature matrix shape: {X.shape}")
        logger.info(f"Features: {feature_names}")
        
        return X, y, feature_names, le_dict, feature_medians


def train_model(X, y, feature_names):
    """Train XGBoost classifier with cross-validation"""
    logger.info("Training XGBoost model...")
    
    # Split data (70% train, 15% val, 15% test)
    X_train, X_temp, y_train, y_temp = train_test_split(
        X, y, test_size=0.3, stratify=y, random_state=42
    )
    X_val, X_test, y_val, y_test = train_test_split(
        X_temp, y_temp, test_size=0.5, stratify=y_temp, random_state=42
    )
    
    logger.info(
        f"Train set: {len(X_train)} samples ({sum(y_train)}/{len(y_train)} readmitted)"
    )
    logger.info(
        f"Validation set: {len(X_val)} samples ({sum(y_val)}/{len(y_val)} readmitted)"
    )
    logger.info(
        f"Test set: {len(X_test)} samples ({sum(y_test)}/{len(y_test)} readmitted)"
    )
    
    # Scale features
    scaler = StandardScaler()
    X_train_scaled = scaler.fit_transform(X_train)
    X_val_scaled = scaler.transform(X_val)
    X_test_scaled = scaler.transform(X_test)
    
    # Train XGBoost
    model = xgb.XGBClassifier(
        max_depth=6,
        learning_rate=0.1,
        n_estimators=200,
        subsample=0.8,
        colsample_bytree=0.8,
        random_state=42,
        early_stopping_rounds=10,
        eval_metric="logloss",
        scale_pos_weight=(len(y_train) - sum(y_train)) / sum(y_train),  # Handle class imbalance
    )
    
    # Fit with early stopping on validation set
    model.fit(
        X_train_scaled,
        y_train,
        eval_set=[(X_val_scaled, y_val)],
        verbose=False,
    )
    
    # Evaluate on test set
    logger.info("\n" + "="*60)
    logger.info("TEST SET PERFORMANCE METRICS")
    logger.info("="*60)
    
    y_pred = model.predict(X_test_scaled)
    y_pred_proba = model.predict_proba(X_test_scaled)[:, 1]
    
    auc_score = roc_auc_score(y_test, y_pred_proba)
    f1 = f1_score(y_test, y_pred)
    
    logger.info(f"AUC-ROC: {auc_score:.4f}")
    logger.info(f"F1 Score: {f1:.4f}")
    logger.info(f"\nClassification Report:\n{classification_report(y_test, y_pred)}")
    logger.info(f"\nConfusion Matrix:\n{confusion_matrix(y_test, y_pred)}")
    
    # Cross-validation on full training data
    logger.info("\n" + "="*60)
    logger.info("5-FOLD CROSS-VALIDATION RESULTS")
    logger.info("="*60)
    
    skf = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
    cv_scores = cross_val_score(
        xgb.XGBClassifier(
            max_depth=6,
            learning_rate=0.1,
            n_estimators=200,
            subsample=0.8,
            colsample_bytree=0.8,
            random_state=42,
            eval_metric="logloss",
            scale_pos_weight=(len(y) - sum(y)) / sum(y),
        ),
        scaler.fit_transform(X),
        y,
        cv=skf,
        scoring="roc_auc",
    )
    
    logger.info(f"CV AUC Scores: {cv_scores}")
    logger.info(f"Mean CV AUC: {cv_scores.mean():.4f} (+/- {cv_scores.std():.4f})")
    
    logger.info("="*60)
    
    return model, scaler, {
        "auc_roc": float(auc_score),
        "f1_score": float(f1),
        "cv_auc_mean": float(cv_scores.mean()),
        "cv_auc_std": float(cv_scores.std()),
        "feature_names": feature_names,
        "training_date": datetime.now().isoformat(),
        "n_samples": len(X),
        "n_positive": int(sum(y)),
    }


def save_artifacts(model, scaler, metadata, output_dir):
    """Save trained model and metadata to disk"""
    logger.info(f"Saving artifacts to {output_dir}...")
    
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)
    
    # Save model
    model_path = output_path / "model.pkl"
    with open(model_path, "wb") as f:
        pickle.dump(model, f)
    logger.info(f"Saved model to {model_path}")
    
    # Save scaler
    scaler_path = output_path / "scaler.pkl"
    with open(scaler_path, "wb") as f:
        pickle.dump(scaler, f)
    logger.info(f"Saved scaler to {scaler_path}")
    
    # Save metadata
    metadata_path = output_path / "model_metadata.json"
    with open(metadata_path, "w") as f:
        json.dump(metadata, f, indent=2)
    logger.info(f"Saved metadata to {metadata_path}")
    
    logger.info(f"✓ All artifacts saved successfully")


def main():
    """Main training pipeline"""
    try:
        logger.info("Starting Readmission Risk Prediction Model Training")
        logger.info("="*60)
        
        # Initialize processor
        processor = ReadmissionDataProcessor()
        
        # Load data
        patients_df, admissions_df, prescriptions_df, diagnoses_df = (
            processor.load_and_prepare_data()
        )
        
        # Create target variable
        admissions_df = processor.create_readmission_target(admissions_df)
        
        # Create feature matrix
        features = processor.create_feature_matrix(
            admissions_df,
            prescriptions_df,
            diagnoses_df,
            patients_df,
        )
        
        # Prepare for training
        X, y, feature_names, le_dict, feature_medians = processor.prepare_training_data(features)
        
        # Train model
        model, scaler, metrics = train_model(X, y, feature_names)

        # Persist encoders and feature defaults for inference
        metrics["label_encoders"] = {
            col: le.classes_.tolist()
            for col, le in le_dict.items()
        }
        metrics["categorical_columns"] = list(le_dict.keys())
        metrics["feature_medians"] = feature_medians
        
        # Save artifacts
        output_dir = Path(__file__).parent.parent / "app" / "data" / "model_artifacts" / "readmission_risk_model_v1"
        save_artifacts(model, scaler, metrics, output_dir)
        
        logger.info("\n" + "="*60)
        logger.info("✓ Training complete!")
        logger.info("="*60)
        
    except Exception as e:
        logger.error(f"Training failed: {str(e)}", exc_info=True)
        sys.exit(1)


if __name__ == "__main__":
    main()
