"""ابقَ · لوحة توقع انسحاب العملاء. خادم صغير بدون أي إطار عمل.

    python train.py     # ينتج model.joblib و held_out_sample.csv
    python app.py       # يفتح http://127.0.0.1:8000
"""

import json
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

ROOT = Path(__file__).parent
BUNDLE = joblib.load(ROOT / "model.joblib")
MODEL = BUNDLE["model"]
NUMERIC = BUNDLE["numeric"]
CATEGORICAL = BUNDLE["categorical"]
HELD = pd.read_csv(ROOT / "held_out_sample.csv")
RESULTS = json.loads((ROOT / "results.json").read_text(encoding="utf-8"))

# الاختيارات اللي بتظهر في الواجهة، بنفس قيم البيانات
OPTIONS = {
    "Contract": ["Month-to-month", "One year", "Two year"],
    "InternetService": ["DSL", "Fiber optic", "No"],
    "PaymentMethod": ["Electronic check", "Mailed check", "Bank transfer (automatic)",
                      "Credit card (automatic)"],
    "OnlineSecurity": ["No", "Yes", "No internet service"],
    "TechSupport": ["No", "Yes", "No internet service"],
    "PaperlessBilling": ["Yes", "No"],
    "SeniorCitizen": ["0", "1"],
    "Partner": ["No", "Yes"],
    "Dependents": ["No", "Yes"],
    "MultipleLines": ["No", "Yes", "No phone service"],
    "DeviceProtection": ["No", "Yes", "No internet service"],
    "StreamingTV": ["No", "Yes", "No internet service"],
}

DEFAULTS = {
    "tenure": 12, "MonthlyCharges": 70.0, "TotalCharges": 840.0,
    "Contract": "Month-to-month", "InternetService": "Fiber optic",
    "PaymentMethod": "Electronic check", "OnlineSecurity": "No",
    "TechSupport": "No", "PaperlessBilling": "Yes", "SeniorCitizen": "0",
    "Partner": "No", "Dependents": "No", "MultipleLines": "No",
    "DeviceProtection": "No", "StreamingTV": "No",
}

# أسباب مختصرة بتظهر جنب الاحتمال، مبنية على اتجاهات البيانات مش على شرح SHAP
REASONS = {
    "Contract": {"Month-to-month": "عقد شهري مفتوح، أسهل عميل يمشي في أي وقت",
                 "One year": "عقد سنة، بيقلل احتمال الانسحاب",
                 "Two year": "عقد سنتين، ده أقوى حاجز ضد الانسحاب"},
    "InternetService": {"Fiber optic": "فايبر، وده أعلى فئة في الانسحاب في البيانات",
                        "DSL": "DSL، انسحابه أقل من الفايبر",
                        "No": "من غير إنترنت، احتمال الانسحاب أقل"},
    "TechSupport": {"No": "من غير دعم فني، والبيانات بتقول ده بيرفع الانسحاب",
                    "Yes": "عنده دعم فني، ده بيقلل الانسحاب",
                    "No internet service": "مالوش خدمة إنترنت أصلاً"},
    "PaymentMethod": {"Electronic check": "دفع بشيك إلكتروني، أعلى فئة انسحاب في البيانات",
                      "Mailed check": "دفع بشيك بالبريد",
                      "Bank transfer (automatic)": "تحويل بنكي تلقائي، أقل انسحاب",
                      "Credit card (automatic)": "بطاقة تلقائية، أقل انسحاب"},
}


# English copy for the same reasons, so the toggle changes the whole page
REASONS_EN = {
    "Contract": {"Month-to-month": "Open month-to-month contract, the easiest customer to lose",
                 "One year": "One-year contract, it lowers the risk",
                 "Two year": "Two-year contract, the strongest barrier against churn"},
    "InternetService": {"Fiber optic": "Fiber optic, the highest churn group in the data",
                        "DSL": "DSL, churns less than fiber",
                        "No": "No internet service, lower churn"},
    "TechSupport": {"No": "No tech support, and the data says that raises churn",
                    "Yes": "Has tech support, that lowers churn",
                    "No internet service": "No internet service at all"},
    "PaymentMethod": {"Electronic check": "Pays by electronic check, the highest churn group in the data",
                      "Mailed check": "Pays by mailed check",
                      "Bank transfer (automatic)": "Automatic bank transfer, lower churn",
                      "Credit card (automatic)": "Automatic card, lower churn"},
}

def build_row(raw):
    row = {}
    for k in NUMERIC:
        row[k] = float(raw.get(k, DEFAULTS[k]))
    for k in CATEGORICAL:
        row[k] = str(raw.get(k, DEFAULTS[k]))
    return row


def predict(raw):
    row = build_row(raw)
    X = pd.DataFrame([row])
    proba = float(MODEL.predict_proba(X)[0, 1])
    if proba >= 0.6:
        level = "high"
        ar, en = "خطر عالٍ: العميل مرشح ينسحب", "High risk: this customer is likely to leave"
    elif proba >= 0.3:
        level = "mid"
        ar, en = "خطر متوسط: يستاهل متابعة", "Medium risk: worth following up"
    else:
        level = "low"
        ar, en = "مستقر: احتمال الانسحاب ضعيف", "Stable: churn is unlikely"
    reasons = []
    for field, table in REASONS.items():
        text = table.get(row[field])
        if text:
            reasons.append({"field": field, "text": text, "text_en": REASONS_EN[field].get(row[field], text)})
    if row["tenure"] <= 6:
        reasons.insert(0, {"field": "tenure", "text": "عميل جديد، أقل من ٦ شهور، وده أخطر وقت",
                           "text_en": "New customer, under 6 months, the riskiest window"})
    elif row["tenure"] >= 48:
        reasons.append({"field": "tenure", "text": "عميل قديم، أربع سنين أو أكتر",
                        "text_en": "Long-standing customer, four years or more"})
    return {"proba": round(proba, 4), "level": level, "label_ar": ar, "label_en": en,
            "monthly": round(row["MonthlyCharges"], 2), "reasons": reasons[:5], "row": row}


class Handler(SimpleHTTPRequestHandler):
    server_version = "stay-dashboard/1.0"

    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(ROOT), **kwargs)

    def log_message(self, fmt, *args):
        pass

    def _json(self, payload, status=200):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = self.path.split("?")[0]
        if path == "/api/meta":
            return self._json({"results": RESULTS, "options": OPTIONS, "defaults": DEFAULTS})
        if path == "/api/rows":
            top = HELD.sort_values("proba", ascending=False).head(12)
            return self._json({"rows": [
                {"tenure": int(r["tenure"]), "monthly": round(float(r["MonthlyCharges"]), 2),
                 "contract": str(r["Contract"]), "proba": round(float(r["proba"]), 3),
                 "churn": int(r["churn"])}
                for _, r in top.iterrows()
            ]})
        if path == "/api/sample":
            pick = HELD.sample(1, random_state=int(np.random.randint(0, 10**6))).iloc[0]
            out = {k: (float(pick[k]) if k in NUMERIC else str(pick[k])) for k in NUMERIC + CATEGORICAL}
            return self._json(out)
        return super().do_GET()

    def do_POST(self):
        if self.path.split("?")[0] != "/api/predict":
            return self._json({"error": "not found"}, 404)
        length = int(self.headers.get("Content-Length") or 0)
        try:
            raw = json.loads(self.rfile.read(length) or b"{}")
        except json.JSONDecodeError:
            return self._json({"error": "bad json"}, 400)
        return self._json(predict(raw))


def main():
    port = 8000
    print(f"dashboard on http://127.0.0.1:{port}")
    ThreadingHTTPServer(("127.0.0.1", port), Handler).serve_forever()


if __name__ == "__main__":
    main()
