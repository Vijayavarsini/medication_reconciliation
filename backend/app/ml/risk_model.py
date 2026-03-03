import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.preprocessing import StandardScaler
import os


def build_features():

    prescriptions = pd.read_csv("data/raw/prescriptions.csv")

    features = pd.DataFrame([{
    "total_medications": total_medications,
    "ddi_count": ddi_count,
    "duplicate_therapy_count": duplicate_count,
    "high_risk_med_count": high_risk_med_count
}])

    features.rename(columns={"drug": "total_medications"}, inplace=True)

    # Placeholder features (improve later)
    features["ddi_count"] = 0
    features["duplicate_therapy_count"] = 0
    features["high_risk_med_count"] = 0

    os.makedirs("data/processed", exist_ok=True)
    features.to_csv("data/processed/reconciliation_features.csv", index=False)


class RiskModel:

    def __init__(self):
        self.model = RandomForestClassifier(n_estimators=100)
        self.scaler = StandardScaler()

        if not os.path.exists("data/processed/reconciliation_features.csv"):
            build_features()

        self._train_from_dataset()

    def _train_from_dataset(self):

        df = pd.read_csv("data/processed/reconciliation_features.csv")

        X = df[
            [
                "total_medications",
                "ddi_count",
                "duplicate_therapy_count",
                "high_risk_med_count",
            ]
        ]

        # Simple rule-based label
        y = (
            (df["ddi_count"] >= 2)
            | (df["duplicate_therapy_count"] >= 1)
            | (df["total_medications"] >= 8)
        ).astype(int)

        X_scaled = self.scaler.fit_transform(X)
        self.model.fit(X_scaled, y)

        print("Training samples:", len(df))

    def predict(self, total_medications, ddi_count, duplicate_count, high_risk_count):
        X = [[
            total_medications,
            ddi_count,
            duplicate_count,
            high_risk_count
        ]]

        X_scaled = self.scaler.transform(X)

        prediction = self.model.predict(X_scaled)[0]

        return {
            "risk_prediction": "High" if prediction == 1 else "Low",
            "raw_output": int(prediction)
        }