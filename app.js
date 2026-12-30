const AR = new Intl.NumberFormat('en-US', { maximumFractionDigits: 0 });
const state = {};

function fmtMoney(n) {
  return AR.format(Math.round(n));
}

async function loadMeta() {
  const meta = await (await fetch('/api/meta')).json();
  const r = meta.results;
  document.getElementById('risk-money').textContent = fmtMoney(r.monthly_revenue_at_risk);
  document.getElementById('total-money').textContent = fmtMoney(r.monthly_revenue_test_total);
  const share = (r.monthly_revenue_at_risk / r.monthly_revenue_test_total) * 100;
  document.getElementById('share').textContent = share.toFixed(1) + '%';
  document.getElementById('risk-bar').style.width = share.toFixed(1) + '%';
  document.getElementById('m-auc').textContent = r.test_roc_auc.toFixed(3);
  document.getElementById('m-ap').textContent = r.test_average_precision.toFixed(3);
  document.getElementById('m-lift').textContent = r.top_decile_lift.toFixed(2) + 'x';
  document.getElementById('m-caught').textContent = r.top_decile_caught + ' / ' + r.test_churners;

  for (const [id, values] of Object.entries(meta.options)) {
    const sel = document.getElementById(id);
    if (!sel) continue;
    sel.innerHTML = values.map(v => '<option>' + v + '</option>').join('');
    sel.value = meta.defaults[id];
    state[id] = sel.value;
    sel.addEventListener('change', () => { state[id] = sel.value; predict(); });
  }
  state.tenure = +document.getElementById('tenure').value;
  state.MonthlyCharges = +document.getElementById('MonthlyCharges').value;
  predict();
}

async function loadRows() {
  const data = await (await fetch('/api/rows')).json();
  const body = document.getElementById('rows');
  body.innerHTML = data.rows.map((row, i) => {
    const cls = row.proba >= 0.6 ? 'hi' : row.proba >= 0.3 ? 'mid' : '';
    return '<tr><td>' + (i + 1) + '</td><td>' + row.tenure + ' شهر</td>' +
      '<td>' + row.monthly.toFixed(0) + '</td><td>' + row.contract + '</td>' +
      '<td class="p ' + cls + '">' + (row.proba * 100).toFixed(0) + '%</td>' +
      '<td class="' + (row.churn ? 'yes' : 'no') + '">' + (row.churn ? 'أيوة' : 'لأ') + '</td></tr>';
  }).join('');
}

async function predict() {
  const res = await fetch('/api/predict', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(state)
  });
  const data = await res.json();
  const pct = Math.round(data.proba * 100);
  const pctEl = document.getElementById('pct');
  pctEl.textContent = pct;
  pctEl.className = 'pct ' + data.level;
  const meter = document.getElementById('meter');
  meter.style.width = pct + '%';
  meter.className = data.level;
  const verdict = document.getElementById('verdict');
  verdict.textContent = data.label_ar;
  verdict.className = 'verdict ' + data.level;
  document.getElementById('reasons').innerHTML =
    data.reasons.map(r => '<li>' + r.text + '</li>').join('');
}

function wire() {
  const tenure = document.getElementById('tenure');
  const monthly = document.getElementById('MonthlyCharges');
  tenure.addEventListener('input', () => {
    document.getElementById('v-tenure').textContent = tenure.value;
    state.tenure = +tenure.value; predict();
  });
  monthly.addEventListener('input', () => {
    document.getElementById('v-monthly').textContent = (+monthly.value).toFixed(0);
    state.MonthlyCharges = +monthly.value; predict();
  });
  document.getElementById('random').addEventListener('click', async () => {
    const pick = await (await fetch('/api/sample')).json();
    tenure.value = Math.round(pick.tenure);
    monthly.value = pick.MonthlyCharges;
    document.getElementById('v-tenure').textContent = tenure.value;
    document.getElementById('v-monthly').textContent = (+pick.MonthlyCharges).toFixed(0);
    for (const id of ['Contract', 'InternetService', 'TechSupport', 'PaymentMethod']) {
      document.getElementById(id).value = pick[id];
      state[id] = pick[id];
    }
    state.tenure = +tenure.value; state.MonthlyCharges = +pick.MonthlyCharges;
    predict();
  });
}

wire();
loadMeta();
loadRows();
