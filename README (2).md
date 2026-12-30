# ابقَ · customer churn, priced

Most churn models tell you *who* might leave. This one tells you how much monthly money is sitting in the customers most likely to go, and lets you move a customer's numbers and watch the risk move with them.

The page is one screen, English by default with an **EN / العربية** switch that mirrors it to right-to-left: a headline number (monthly revenue inside the riskiest 10% of the held-out customers), a live customer editor, the twelve highest-risk customers in the test set with what actually happened to them, and the model's measured scores.

## How to run

```bash
pip install -r requirements.txt
python train.py      # rebuilds model.joblib and results.json from churn.csv (~40 s)
python app.py        # http://127.0.0.1:8000
```

`model.joblib`, `results.json` and `held_out_sample.csv` are committed, so you can skip `train.py` and go straight to `python app.py`. Python 3.10+.

Tests: `python -m unittest test_app -v` (5 tests, no network, no browser).

## Measured result

Dataset: IBM Telco Customer Churn, 7,043 customers, 1,869 of them churned (26.5%). Split 75/25, stratified, fixed seed. Model: `HistGradientBoostingClassifier`, class weight balanced, categorical features handled natively.

| Metric (held-out 1,761 customers, 467 churners) | Value |
| --- | --- |
| Average precision | **0.643** |
| 5-fold CV average precision | 0.662 ± 0.035 |
| ROC AUC | 0.836 |
| Recall at 80% precision | 0.201 |
| Lift in the top decile | **2.79x** (130 of 467 churners found in the top 176 customers) |
| Monthly revenue in the top decile | **14,087.95 EGP** of 113,543.90 EGP in the test set (12.4%) |

Confusion matrix at threshold 0.5: tn 966, fp 328, fn 105, tp 362.

Top features by permutation importance: tenure 0.143, Contract 0.110, TotalCharges 0.029, TechSupport 0.023, InternetService 0.023, MonthlyCharges 0.021. In plain terms: how long someone has stayed and whether they are on a month-to-month contract carry most of the signal.

## Limitations

- One dataset, one telecom market, and it is a sample IBM published for demos. A model trained here will not transfer to another company's customers without retraining on their data.
- The revenue figure is monthly recurring charges of the top decile, not predicted lost revenue over a horizon, and it assumes the probability ranking holds. It is a triage number, not a forecast.
- Recall at 80% precision is 0.201: if you only act at that precision you reach one in five churners. The top decile is the more useful operating point.
- No time dimension. The file is a snapshot, so the model cannot see a customer's trend over the last months, only where they are now.
- Threshold 0.5 is arbitrary. The app shows the probability, not a decision.

## In plain terms (for an interview)

**What did you build?** A churn scoring page. You set a customer's tenure, bill, contract type and services, and it gives the probability they will leave, with the reasons it thinks so, plus a table of the customers it considers most at risk.

**Why gradient boosting?** The data is tabular, small, mixed numeric and categorical, and nonlinear (a new customer on a monthly contract behaves very differently from a new customer on a two-year one). Boosted trees handle that without much feature engineering, and they trained in seconds, which meant I could spend the time on the evaluation instead.

**How do you know it works?** Held-out average precision of 0.643 against a 0.265 base rate, and a 2.79x lift in the top decile. I chose average precision rather than accuracy because with 26% positives, a model that says "nobody churns" is 73% accurate and useless.

**What was the hard part?** Choosing the metric and the operating point. The business wants to spend retention money on a small list, so the top decile matters more than the whole curve. I also had to stop the model from leaning on `TotalCharges` as a proxy for tenure, which is why tenure ends up as the top feature.

**What would you do next?** Get a monthly snapshot per customer and model the trend, add the retention offer that was actually made and whether it worked, and calibrate the probabilities so the revenue-at-risk number can be trusted as a sum rather than a ranking.

Data: IBM Telco Customer Churn sample dataset, published by IBM (source: `IBM/telco-customer-churn-on-icp4d`). Code written from scratch for this repo.
