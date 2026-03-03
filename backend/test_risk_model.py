from backend.app.ml.risk_model import RiskModel

model = RiskModel()

result = model.predict(
    total_medications=10,
    ddi_count=2,
    duplicate_count=1,
    high_risk_count=1
)

print(result)
