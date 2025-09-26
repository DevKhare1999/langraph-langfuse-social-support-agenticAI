# ml/train_provider_reco.py
import os
import json
import random
import argparse
import joblib
import numpy as np
import pandas as pd

from ml.components import SkillsJoiner
from sklearn.pipeline import Pipeline
from sklearn.compose import ColumnTransformer
from sklearn.preprocessing import OneHotEncoder, StandardScaler, MultiLabelBinarizer
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.multiclass import OneVsRestClassifier
from sklearn.metrics import f1_score
from sklearn.model_selection import train_test_split
from sklearn.base import BaseEstimator, TransformerMixin

###############################################################################
# Synthetic dataset generator
###############################################################################

ROLES = [
    "hvac technician", "care worker", "data analyst", "nurse",
    "electrician", "cashier", "storekeeper", "cleaner"
]

SKILL_BANK = {
    "hvac technician": ["hvac","autocad","revit","site","excel","mechanical"],
    "care worker": ["care","firstaid","patient","nursing","empathy","service"],
    "data analyst": ["python","excel","sql","pandas","etl","statistics"],
    "nurse": ["nursing","firstaid","patient","emr","infection","phlebotomy"],
    "electrician": ["wiring","safety","tools","installation","maintenance"],
    "cashier": ["pos","customer","math","excel","inventory"],
    "storekeeper": ["inventory","forklift","warehouse","erp","excel"],
    "cleaner": ["janitor","safety","chemical","housekeeping","service"]
}

PROVIDERS = [
    "Nafis", "Dubai Careers", "Abu Dhabi HR",
    "Coursera", "Udacity", "Local Job Fair", "Career Center"
]

REGIONS = ["UAE", "Abu Dhabi", "Dubai", "Sharjah", "Ajman"]

def _sample_applicant():
    role = random.choice(ROLES)
    base_skills = SKILL_BANK[role][:]
    # Add 1-2 random skills cross-domain to create noise
    extra_pool = list({s for v in SKILL_BANK.values() for s in v} - set(base_skills))
    skills = list(set(random.sample(base_skills, k=min(len(base_skills), random.randint(2,5))) + random.sample(extra_pool, k=random.randint(0,2))))
    age = random.randint(20, 55)
    family_size = random.randint(1, 6)
    income = {
        "cleaner": random.randint(2500, 5000),
        "cashier": random.randint(2800, 5200),
        "storekeeper": random.randint(3000, 5500),
        "hvac technician": random.randint(4500, 9000),
        "electrician": random.randint(4000, 8000),
        "care worker": random.randint(3500, 6500),
        "data analyst": random.randint(7000, 15000),
        "nurse": random.randint(6000, 12000),
    }[role]
    liabilities = int(income * random.uniform(0.1, 0.8))
    assets = random.randint(0, 200000)
    months = random.randint(0, 72)
    region = random.choice(REGIONS)
    return role, skills, age, family_size, income, liabilities, assets, months, region

def _labeling_heuristics(role, skills, income, liabilities, months, region):
    """
    Multi-label targets: select providers likely useful given features.
    This creates ground truth for training (synthetic but structured).
    """
    y = set()

    # Government job portals by region
    if region in ("Abu Dhabi",):
        y.add("Abu Dhabi HR")
    if region in ("Dubai",):
        y.add("Dubai Careers")
    # national
    y.add("Nafis")

    # Courses by skills/role
    if any(s in skills for s in ["python","sql","pandas","etl","statistics"]) or role == "data analyst":
        y.add("Coursera")
    if any(s in skills for s in ["hvac","autocad","revit","mechanical"]) or role in ["hvac technician","electrician"]:
        y.add("Udacity")

    # Employment stability & income → fairs / counseling
    liab_ratio = liabilities / max(1, income)
    if months < 6 or liab_ratio > 0.6 or income < 4500:
        y.add("Career Center")
        y.add("Local Job Fair")

    return sorted(y)

def make_dataset(n=800, seed=42):
    random.seed(seed)
    rows = []
    for _ in range(n):
        role, skills, age, family_size, income, liabilities, assets, months, region = _sample_applicant()
        y = _labeling_heuristics(role, skills, income, liabilities, months, region)
        rows.append({
            "job_role": role,
            "skills": skills,
            "age": age,
            "family_size": family_size,
            "monthly_income_aed": income,
            "liabilities_aed": liabilities,
            "assets_aed": assets,
            "employment_history_months": months,
            "region": region,
            "labels": y
        })
    return pd.DataFrame(rows)

###############################################################################
# Transformers that play nice with lists/dicts
###############################################################################



class Identity(BaseEstimator, TransformerMixin):
    """Pass-through for numerical columns (kept for clarity)."""
    def fit(self, X, y=None): return self
    def transform(self, X): return X

###############################################################################
# Train & Save
###############################################################################

def train_and_save(model_dir: str = "app/models", dataset_csv: str | None = None):
    os.makedirs(model_dir, exist_ok=True)
    if dataset_csv and os.path.exists(dataset_csv):
        df = pd.read_csv(dataset_csv)
        # columns 'skills' and 'labels' should be JSON-encoded arrays in CSV
        df["skills"] = df["skills"].apply(lambda s: json.loads(s) if isinstance(s, str) else (s or []))
        df["labels"] = df["labels"].apply(lambda s: json.loads(s) if isinstance(s, str) else (s or []))
    else:
        df = make_dataset()

    # Multi-label binarization for y
    all_labels = sorted(list({l for row in df["labels"] for l in row}))
    mlb = MultiLabelBinarizer(classes=all_labels)
    Y = mlb.fit_transform(df["labels"])

    # Feature columns
    cat_cols = ["job_role", "region"]
    num_cols = ["age","family_size","monthly_income_aed","liabilities_aed","assets_aed","employment_history_months"]
    skills_col = "skills"

    preprocess = ColumnTransformer(
        transformers=[
            ("cat", OneHotEncoder(handle_unknown="ignore"), cat_cols),
            ("num", StandardScaler(), num_cols),
            ("skills", Pipeline(steps=[
                ("join", SkillsJoiner()),
                ("tfidf", TfidfVectorizer())
            ]), skills_col),
        ],
        remainder="drop"
    )

    # One-vs-Rest Logistic Regression for multi-label
    clf = OneVsRestClassifier(
        LogisticRegression(max_iter=200, n_jobs=None)  # keep simple & portable
    )

    pipe = Pipeline(steps=[
        ("pre", preprocess),
        ("clf", clf),
    ])

    X = df[cat_cols + num_cols + [skills_col]]
    X_train, X_test, Y_train, Y_test = train_test_split(X, Y, test_size=0.20, random_state=1337, stratify=Y)

    pipe.fit(X_train, Y_train)
    Y_pred = pipe.predict(X_test)
    micro_f1 = f1_score(Y_test, Y_pred, average="micro")
    macro_f1 = f1_score(Y_test, Y_pred, average="macro")
    print(f"Validation F1 micro={micro_f1:.3f}, macro={macro_f1:.3f}")

    # Save model + label binarizer
    joblib.dump(pipe, os.path.join(model_dir, "provider_reco.joblib"))
    joblib.dump(mlb, os.path.join(model_dir, "provider_reco_labels.joblib"))
    print(f"Saved: {os.path.join(model_dir, 'provider_reco.joblib')}")

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--model_dir", type=str, default="app/models")
    parser.add_argument("--dataset_csv", type=str, default="")
    args = parser.parse_args()
    train_and_save(model_dir=args.model_dir, dataset_csv=args.dataset_csv or None)
