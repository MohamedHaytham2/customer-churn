"""تدريب موديل توقع انسحاب عميل (churn) على بيانات IBM Telco.

    python train.py

بيطبع المقاييس ويكتب results.json وmodel.joblib وheld_out_sample.csv.
"""

import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.inspection import permutation_importance
from sklearn.metrics import (average_precision_score, confusion_matrix,
                             precision_recall_curve, roc_auc_score)
from sklearn.model_selection import StratifiedKFold, train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder

DATA = Path("churn.csv")
SEED = 42

NUMERIC = ["tenure", "MonthlyCharges", "TotalCharges"]
CATEGORICAL = ["Contract", "InternetService", "PaymentMethod", "OnlineSecurity",
               "TechSupport", "PaperlessBilling", "SeniorCitizen", "Partner",
               "Dependents", "MultipleLines", "DeviceProtection", "StreamingTV"]


def load():
    df = pd.read_csv(DATA)
    # TotalCharges فيها خلايا فاضية في البيانات الأصلية، بنحوّلها لرقم أو NaN
    df["TotalCharges"] = pd.to_numeric(df["TotalCharges"], errors="coerce")
    df["TotalCharges"] = df["TotalCharges"].fillna(df["MonthlyCharges"] * df["tenure"])
    df["SeniorCitizen"] = df["SeniorCitizen"].astype(str)
    df["churn"] = (df["Churn"] == "Yes").astype(int)
    return df


def build_model():
    prep = ColumnTransformer([
        ("cat", OneHotEncoder(handle_unknown="ignore", min_frequency=20), CATEGORICAL),
    ], remainder="passthrough")
    return Pipeline([
        ("prep", prep),
        ("model", HistGradientBoostingClassifier(
            max_depth=4, learning_rate=0.06, max_iter=300,
            l2_regularization=1.0, class_weight="balanced", random_state=SEED)),
    ])


def recall_at_precision(y_true, scores, target=0.80):
    precision, recall, _ = precision_recall_curve(y_true, scores)
    ok = precision[:-1] >= target
    return float(recall[:-1][ok].max()) if ok.any() else 0.0


def top_decile_lift(y_true, scores):
    order = np.argsort(scores)[::-1]
    n = max(1, len(y_true) // 10)
    top = np.asarray(y_true)[order[:n]]
    base = float(np.mean(y_true))
    return float(top.mean() / base), int(top.sum()), n


def main():
    df = load()
    X = df[NUMERIC + CATEGORICAL]
    y = df["churn"]
    X_tr, X_te, y_tr, y_te = train_test_split(
        X, y, test_size=0.25, stratify=y, random_state=SEED)

    cv_scores = []
    skf = StratifiedKFold(n_splits=5, shuffle=True, random_state=SEED)
    for tr, val in skf.split(X_tr, y_tr):
        m = build_model().fit(X_tr.iloc[tr], y_tr.iloc[tr])
        cv_scores.append(average_precision_score(y_tr.iloc[val], m.predict_proba(X_tr.iloc[val])[:, 1]))

    model = build_model().fit(X_tr, y_tr)
    proba = model.predict_proba(X_te)[:, 1]
    ap = average_precision_score(y_te, proba)
    auc = roc_auc_score(y_te, proba)
    rec = recall_at_precision(y_te, proba, 0.80)
    pred = (proba >= 0.5).astype(int)
    tn, fp, fn, tp = confusion_matrix(y_te, pred).ravel()
    lift, caught, top_n = top_decile_lift(y_te, proba)

    # فلوس معرضة للخطر: مجموع الشهري للعملاء في أعلى 10% خطر
    order = np.argsort(proba)[::-1][:top_n]
    revenue_at_risk = float(df.loc[X_te.index[order], "MonthlyCharges"].sum())
    total_revenue = float(df.loc[X_te.index, "MonthlyCharges"].sum())

    imp = permutation_importance(model, X_te, y_te, n_repeats=8,
                                 random_state=SEED, scoring="average_precision")
    order_imp = np.argsort(imp.importances_mean)[::-1]

    results = {
        "rows": int(len(df)),
        "churners": int(y.sum()),
        "churn_rate": round(float(y.mean()), 4),
        "train_rows": int(len(X_tr)),
        "test_rows": int(len(X_te)),
        "test_churners": int(y_te.sum()),
        "cv_average_precision_mean": round(float(np.mean(cv_scores)), 3),
        "cv_average_precision_std": round(float(np.std(cv_scores)), 3),
        "test_average_precision": round(float(ap), 3),
        "test_roc_auc": round(float(auc), 3),
        "recall_at_80pct_precision": round(rec, 3),
        "top_decile_lift": round(lift, 2),
        "top_decile_caught": caught,
        "top_decile_size": top_n,
        "monthly_revenue_at_risk": round(revenue_at_risk, 2),
        "monthly_revenue_test_total": round(total_revenue, 2),
        "confusion_matrix": {"tn": int(tn), "fp": int(fp), "fn": int(fn), "tp": int(tp)},
        "top_features": [{"feature": X.columns[i], "importance": round(float(imp.importances_mean[i]), 4)}
                         for i in order_imp[:6]],
    }
    Path("results.json").write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")
    joblib.dump({"model": model, "numeric": NUMERIC, "categorical": CATEGORICAL, "seed": SEED}, "model.joblib")

    held = X_te.copy()
    held["churn"] = y_te.values
    held["proba"] = proba
    held["MonthlyCharges"] = df.loc[X_te.index, "MonthlyCharges"].values
    held.head(500).to_csv("held_out_sample.csv", index=False)
    print(json.dumps(results, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
