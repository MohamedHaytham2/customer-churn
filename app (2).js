const AR = new Intl.NumberFormat('en-US', { maximumFractionDigits: 0 });
const state = {};
let lang = 'en';
let lastPredict = null;

const T = {
  en: {
    title: 'Stay · customer churn dashboard',
    brand: 'Stay',
    tagline: 'Who leaves next month, and how much it costs',
    chip: 'IBM Telco data · 7,043 customers',
    kicker: 'One month, from the test set',
    currency: 'EGP',
    sub_a: 'Monthly revenue inside the riskiest 10% of customers, out of',
    sub_b: 'in the set.',
    sub_c: 'of the monthly revenue is exposed.',
    editor_title: 'Try a customer',
    f_tenure: 'Tenure', u_months: 'months', f_monthly: 'Monthly bill',
    f_contract: 'Contract', f_internet: 'Internet service', f_support: 'Tech support', f_payment: 'Payment method',
    random: 'Random real customer',
    result_title: 'Churn probability',
    table_title: 'Top 12 customers at risk',
    table_hint: "The last column is the truth from the data, not the model's guess.",
    th_tenure: 'tenure', th_bill: 'bill', th_contract: 'contract', th_proba: 'probability', th_churned: 'actually churned',
    model_title: 'The model', m_lift: 'lift in the top 10%', m_caught: 'churners caught',
    footer: 'Code from scratch · IBM Telco Customer Churn data · MH©2027',
    yes: 'yes', no: 'no', months: 'months'
  },
  ar: {
    title: 'ابقَ · لوحة توقع انسحاب العملاء',
    brand: 'ابقَ',
    tagline: 'مين هيسيبنا الشهر الجاي، وقبلها بكام',
    chip: 'بيانات IBM Telco · ٧٠٤٣ عميل',
    kicker: 'الشهر الواحد، من مجموعة الاختبار',
    currency: 'ج.م',
    sub_a: 'فلوس شهرية جوه أعلى 10% عملاء خطر، من أصل',
    sub_b: 'في المجموعة.',
    sub_c: 'من الإيراد الشهري معرّض.',
    editor_title: 'جرّب عميل',
    f_tenure: 'مدة الاشتراك', u_months: 'شهر', f_monthly: 'الفاتورة الشهرية',
    f_contract: 'نوع العقد', f_internet: 'خدمة الإنترنت', f_support: 'الدعم الفني', f_payment: 'طريقة الدفع',
    random: 'عميل حقيقي عشوائي',
    result_title: 'احتمال الانسحاب',
    table_title: 'أعلى 12 عميل خطرًا',
    table_hint: 'آخر عمود هو الحقيقة من البيانات، مش توقع الموديل.',
    th_tenure: 'مدة الاشتراك', th_bill: 'الفاتورة', th_contract: 'العقد', th_proba: 'الاحتمال', th_churned: 'انسحب فعلاً',
    model_title: 'الموديل', m_lift: 'lift في أعلى 10%', m_caught: 'من اللي انسحبوا اتلقوا',
    footer: 'الكود من الصفر · بيانات IBM Telco Customer Churn · MH©2027',
    yes: 'أيوة', no: 'لأ', months: 'شهر'
  }
};

function t(key) { return (T[lang] && T[lang][key]) || T.en[key] || key; }

let lastRows = null;

function applyLang(next) {
  lang = next === 'ar' ? 'ar' : 'en';
  document.documentElement.lang = lang;
  document.documentElement.dir = lang === 'ar' ? 'rtl' : 'ltr';
  document.title = t('title');
  document.querySelectorAll('[data-i18n]').forEach((el) => { el.textContent = t(el.getAttribute('data-i18n')); });
  document.querySelectorAll('.langs button').forEach((b) => b.classList.toggle('on', b.dataset.lang === lang));
  if (lastPredict) paintResult(lastPredict);
  if (lastRows) paintRows(lastRows);
}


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

function paintRows(data) {
  const body = document.getElementById('rows');
  body.innerHTML = data.rows.map((row, i) => {
    const cls = row.proba >= 0.6 ? 'hi' : row.proba >= 0.3 ? 'mid' : '';
    return '<tr><td>' + (i + 1) + '</td><td>' + row.tenure + ' ' + t('months') + '</td>' +
      '<td>' + row.monthly.toFixed(0) + '</td><td>' + row.contract + '</td>' +
      '<td class="p ' + cls + '">' + (row.proba * 100).toFixed(0) + '%</td>' +
      '<td class="' + (row.churn ? 'yes' : 'no') + '">' + (row.churn ? t('yes') : t('no')) + '</td></tr>';
  }).join('');
}

async function loadRows() {
  const data = await (await fetch('/api/rows')).json();
  lastRows = data;
  paintRows(data);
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
  lastPredict = data;
  paintResult(data);
}

function paintResult(data) {
  const verdict = document.getElementById('verdict');
  verdict.textContent = lang === 'en' ? (data.label_en || data.label_ar) : data.label_ar;
  verdict.className = 'verdict ' + data.level;
  document.getElementById('reasons').innerHTML =
    data.reasons.map(r => '<li>' + (lang === 'en' ? (r.text_en || r.text) : r.text) + '</li>').join('');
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

document.querySelectorAll('.langs button').forEach((b) => b.addEventListener('click', () => applyLang(b.dataset.lang)));

applyLang('en');
wire();
loadMeta();
loadRows();
