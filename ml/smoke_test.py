import joblib, pandas as pd

pipe = joblib.load("app/models/provider_reco.joblib")
mlb  = joblib.load("app/models/provider_reco_labels.joblib")

row = {
    "job_role":"HVAC Technician".lower(),
    "region":"Dubai",
    "age":29,"family_size":3,
    "monthly_income_aed":5200,"liabilities_aed":1800,"assets_aed":25000,"employment_history_months":10,
    "skills":["HVAC","AutoCAD","Site","Excel"]
}
X = pd.DataFrame([{
    **row, "skills":[s.lower() for s in row["skills"]], "job_role":row["job_role"].lower()
}])

proba = pipe.predict_proba(X)[0]
classes = list(mlb.classes_)
print(sorted(zip(classes, proba), key=lambda t: t[1], reverse=True)[:5])
