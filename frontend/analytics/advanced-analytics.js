/* ==============================================================================
   LOGIC GIAO DIỆN PHÂN TÍCH NÂNG CAO, DỰ BÁO & TỐI ƯU CHIẾN LƯỢC
   ============================================================================== */

let activeAdvTab = 'revenue';
const charts = {};
const cachedContext = {};

function fmtMoney(v) {
  const n = Number(v || 0);
  return Math.round(n).toLocaleString('vi-VN') + ' ₫';
}

function fmtPct(v) {
  if (v === null || v === undefined || Number.isNaN(Number(v))) return '—';
  const n = Number(v);
  return (n > 0 ? '+' : '') + n.toFixed(1) + '%';
}

function esc(str) {
  return String(str ?? '')
    .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
}

function getFilterQuery(extra = {}) {
  const params = new URLSearchParams();
  const map = {
    from_date: document.getElementById('flt-from')?.value,
    to_date: document.getElementById('flt-to')?.value,
    channel: document.getElementById('flt-channel')?.value,
    region: document.getElementById('flt-region')?.value,
    category_id: document.getElementById('flt-category')?.value,
    product_id: document.getElementById('flt-product')?.value,
    employee_id: document.getElementById('flt-employee')?.value,
    ...extra,
  };
  Object.entries(map).forEach(([k, v]) => {
    if (v !== undefined && v !== null && String(v).trim() !== '') {
      params.set(k, String(v));
    }
  });
  return params.toString();
}

function mountChart(canvasId, config) {
  if (charts[canvasId]) {
    charts[canvasId].destroy();
  }
  const el = document.getElementById(canvasId);
  if (!el) return;
  charts[canvasId] = new Chart(el.getContext('2d'), config);
}

function switchAdvTab(tab) {
  activeAdvTab = tab;
  document.querySelectorAll('.adv-tab').forEach(b => b.classList.toggle('active', b.dataset.tab === tab));
  document.querySelectorAll('.adv-panel').forEach(p => p.classList.toggle('active', p.id === `panel-${tab}`));
  refreshActiveTab();
}

function refreshActiveTab() {
  if (activeAdvTab === 'revenue') {
    loadPeriodComparison();
    loadPareto();
  } else if (activeAdvTab === 'customers') {
    loadRfmClv();
    loadMarketBasket();
  } else if (activeAdvTab === 'forecast') {
    loadForecast();
  } else if (activeAdvTab === 'strategy') {
    loadPriceElasticity();
    runWhatIf(Number(document.getElementById('whatif-custom-pct')?.value || 5));
    loadBudgetAllocation();
  } else if (activeAdvTab === 'alerts') {
    loadAlerts();
    loadChannelsTable();
  }
}

async function initFilters() {
  const now = new Date();
  const curY = now.getFullYear();
  const curM = now.getMonth() + 1;
  const curQ = Math.floor((curM - 1) / 3) + 1;

  const yearEl = document.getElementById('cmp-year');
  const monthEl = document.getElementById('cmp-month');
  const quarterEl = document.getElementById('cmp-quarter');
  if (yearEl) {
    yearEl.innerHTML = [curY, curY - 1, curY - 2].map(y => `<option value="${y}">Năm ${y}</option>`).join('');
    yearEl.value = String(curY);
  }
  if (monthEl) {
    monthEl.innerHTML = Array.from({ length: 12 }, (_, i) => `<option value="${i + 1}">Tháng ${i + 1}</option>`).join('');
    monthEl.value = String(curM);
  }
  if (quarterEl) {
    quarterEl.value = String(curQ);
  }
  syncCmpSelectorsVisibility();

  try {
    const res = await apiRequest('/api/analytics/filters');
    if (!res.success || !res.data) return;
    const d = res.data;

    const chSel = document.getElementById('flt-channel');
    d.channels.forEach(c => {
      chSel.innerHTML += `<option value="${esc(c.name)}">${esc(c.name)}</option>`;
    });
    const regSel = document.getElementById('flt-region');
    d.regions.forEach(r => {
      regSel.innerHTML += `<option value="${esc(r)}">${esc(r)}</option>`;
    });
    const catSel = document.getElementById('flt-category');
    d.categories.forEach(c => {
      catSel.innerHTML += `<option value="${c.id}">${esc(c.name)}</option>`;
    });
    const prodSel = document.getElementById('flt-product');
    d.products.forEach(p => {
      prodSel.innerHTML += `<option value="${p.id}">${esc(p.name)} (${esc(p.sku)})</option>`;
    });

    const user = typeof getUser === 'function' ? getUser() : null;
    const role = (user?.role || 'user').toLowerCase();
    if (role === 'admin' || role === 'manager') {
      const empWrap = document.getElementById('flt-employee-wrap');
      const empSel = document.getElementById('flt-employee');
      if (empWrap && empSel && d.employees.length) {
        empWrap.style.display = 'block';
        d.employees.forEach(e => {
          empSel.innerHTML += `<option value="${e.id}">${esc(e.full_name)} (${esc(e.role)})</option>`;
        });
      }
      const chBox = document.getElementById('channel-create-box');
      if (chBox) chBox.style.display = 'block';
    }
  } catch (err) {
    showToast('Không tải được danh mục bộ lọc: ' + err.message, 'error');
  }
}

function syncCmpSelectorsVisibility() {
  const period = document.getElementById('cmp-period')?.value || 'month';
  const monthEl = document.getElementById('cmp-month');
  const quarterEl = document.getElementById('cmp-quarter');
  if (monthEl) monthEl.style.display = period === 'month' ? 'inline-block' : 'none';
  if (quarterEl) quarterEl.style.display = period === 'quarter' ? 'inline-block' : 'none';
}

function onCmpPeriodChange() {
  syncCmpSelectorsVisibility();
  loadPeriodComparison();
}

/* ========================= TAB 1: SO SÁNH KỲ & PARETO ========================= */
async function loadPeriodComparison() {
  const grid = document.getElementById('cmp-kpi-grid');
  grid.innerHTML = '<div style="grid-column:1/-1;color:var(--text-muted);font-size:13px;">Đang tính toán so sánh doanh thu...</div>';
  try {
    const period = document.getElementById('cmp-period').value;
    const year = document.getElementById('cmp-year').value;
    const quarter = Number(document.getElementById('cmp-quarter').value || 1);
    const month = period === 'year' ? 12 : (period === 'quarter' ? quarter * 3 : document.getElementById('cmp-month').value);
    const q = getFilterQuery({ period, year, month, quarter });
    const res = await apiRequest(`/api/analytics/period-comparison?${q}`);
    const d = res.data;
    cachedContext.comparison = d;

    grid.innerHTML = `
      <div class="kpi-card">
        <div class="kpi-top"><span class="kpi-title">Doanh Thu Thuần (${esc(d.labels.current)})</span><span class="kpi-icon-badge"><i class="fa-solid fa-coins"></i></span></div>
        <div class="kpi-value">${fmtMoney(d.current.net_revenue)}</div>
        <div class="kpi-trend">Kỳ trước (${esc(d.labels.previous)}): <b>${fmtPct(d.vs_previous.revenue.growth_pct)}</b> | YoY: <b>${fmtPct(d.vs_yoy.revenue.growth_pct)}</b></div>
      </div>
      <div class="kpi-card">
        <div class="kpi-top"><span class="kpi-title">Lợi Nhuận Gộp (DT Thuần - Giá Vốn)</span><span class="kpi-icon-badge"><i class="fa-solid fa-sack-dollar"></i></span></div>
        <div class="kpi-value">${fmtMoney(d.current.gross_profit)}</div>
        <div class="kpi-trend">Biên LN: <b>${d.current.gross_margin_pct}%</b> | Kỳ trước: <b>${fmtPct(d.vs_previous.gross_profit.growth_pct)}</b></div>
      </div>
      <div class="kpi-card">
        <div class="kpi-top"><span class="kpi-title">Số Đơn Hoàn Thành</span><span class="kpi-icon-badge"><i class="fa-solid fa-bag-shopping"></i></span></div>
        <div class="kpi-value">${d.current.orders_count}</div>
        <div class="kpi-trend">AOV: <b>${fmtMoney(d.current.aov)}</b> | YoY: <b>${fmtPct(d.vs_yoy.orders.growth_pct)}</b></div>
      </div>
      <div class="kpi-card">
        <div class="kpi-top"><span class="kpi-title">Chênh Lệch So Với Kỳ Trước</span><span class="kpi-icon-badge"><i class="fa-solid fa-arrow-trend-up"></i></span></div>
        <div class="kpi-value">${fmtMoney(d.vs_previous.revenue.diff)}</div>
        <div class="kpi-trend">Cùng kỳ năm trước (${esc(d.labels.yoy)}): <b>${fmtMoney(d.vs_yoy.revenue.diff)}</b></div>
      </div>
    `;

    mountChart('chart-monthly-trend', {
      type: 'bar',
      data: {
        labels: d.monthly_trend.map(x => x.label),
        datasets: [
          { label: 'Doanh thu thuần (VNĐ)', data: d.monthly_trend.map(x => x.net_revenue), backgroundColor: 'rgba(37,99,235,0.78)', borderRadius: 6 },
          { label: 'Lợi nhuận gộp (VNĐ)', data: d.monthly_trend.map(x => x.gross_profit), backgroundColor: 'rgba(16,185,129,0.78)', borderRadius: 6 },
        ],
      },
      options: { responsive: true, maintainAspectRatio: false, plugins: { legend: { position: 'top' } } },
    });
  } catch (err) {
    grid.innerHTML = `<div class="adv-banner-danger" style="grid-column:1/-1;">Lỗi tải so sánh kỳ: ${esc(err.message)}</div>`;
  }
}

async function loadPareto() {
  const tbody = document.getElementById('pareto-tbody');
  const summaryEl = document.getElementById('pareto-summary');
  tbody.innerHTML = '<tr><td colspan="9" style="text-align:center;color:var(--text-muted);">Đang phân tích Pareto 80/20...</td></tr>';
  try {
    const entity = document.getElementById('pareto-entity').value;
    const q = getFilterQuery({ entity });
    const res = await apiRequest(`/api/analytics/pareto?${q}`);
    const d = res.data;
    cachedContext.pareto = d;

    if (!d.items.length) {
      summaryEl.textContent = 'Không có dữ liệu doanh thu hoàn thành trong phạm vi bộ lọc.';
      tbody.innerHTML = '<tr><td colspan="9" style="text-align:center;color:var(--text-muted);">Không có dữ liệu.</td></tr>';
      return;
    }

    const labelEnt = entity === 'product' ? 'sản phẩm' : 'khách hàng';
    summaryEl.innerHTML = `<b>${d.core_80_count}/${d.total_entities}</b> ${labelEnt} (${d.core_80_entity_pct}%) đóng góp <b>80%</b> tổng doanh thu thuần (<b>${fmtMoney(d.total_revenue)}</b>).`;

    const topItems = d.items.slice(0, 15);
    mountChart('chart-pareto', {
      type: 'bar',
      data: {
        labels: topItems.map(i => i.name.length > 22 ? i.name.slice(0, 22) + '…' : i.name),
        datasets: [
          {
            type: 'bar',
            label: 'Doanh thu thuần (VNĐ)',
            data: topItems.map(i => i.net_revenue),
            backgroundColor: topItems.map(i => i.is_core_80 ? 'rgba(37,99,235,0.82)' : 'rgba(148,163,184,0.55)'),
            borderRadius: 6,
            yAxisID: 'y',
          },
          {
            type: 'line',
            label: 'Tỷ lệ lũy kế (%)',
            data: topItems.map(i => i.cumulative_pct),
            borderColor: '#dc2626',
            backgroundColor: '#dc2626',
            borderWidth: 2.5,
            tension: 0.25,
            yAxisID: 'y1',
          },
          {
            type: 'line',
            label: 'Ngưỡng 80%',
            data: topItems.map(() => 80),
            borderColor: '#f59e0b',
            borderDash: [6, 4],
            pointRadius: 0,
            borderWidth: 1.8,
            yAxisID: 'y1',
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        scales: {
          y: { beginAtZero: true, position: 'left' },
          y1: { beginAtZero: true, max: 100, position: 'right', grid: { drawOnChartArea: false }, ticks: { callback: v => v + '%' } },
        },
      },
    });

    tbody.innerHTML = d.items.map(it => `
      <tr>
        <td>#${it.rank}</td>
        <td><code>${esc(it.code || '—')}</code></td>
        <td><b>${esc(it.name)}</b></td>
        <td>${esc(it.group_name)}</td>
        <td><b>${fmtMoney(it.net_revenue)}</b></td>
        <td>${fmtMoney(it.gross_profit)}</td>
        <td>${it.revenue_share_pct}%</td>
        <td><b>${it.cumulative_pct}%</b></td>
        <td>${it.is_core_80 ? '<span class="adv-badge-core">Nhóm 80% chủ lực</span>' : '<span class="adv-badge-tail">Nhóm 20%</span>'}</td>
      </tr>
    `).join('');
  } catch (err) {
    tbody.innerHTML = `<tr><td colspan="9" style="color:#dc2626;">Lỗi: ${esc(err.message)}</td></tr>`;
  }
}

/* ========================= TAB 2: RFM 1-5, CLV & APRIORI ========================= */
async function loadRfmClv() {
  const kpiEl = document.getElementById('rfm-clv-kpis');
  const tbody = document.getElementById('rfm-clv-tbody');
  tbody.innerHTML = '<tr><td colspan="8" style="text-align:center;color:var(--text-muted);">Đang tính RFM 1–5 & Historical CLV...</td></tr>';
  try {
    const q = getFilterQuery();
    const res = await apiRequest(`/api/analytics/customers-rfm-clv?${q}`);
    const d = res.data;
    const s = d.summary;
    cachedContext.rfm = d;

    kpiEl.innerHTML = `
      <div class="kpi-card"><div class="kpi-top"><span class="kpi-title">Tổng Khách Hàng Có Đơn</span><span class="kpi-icon-badge"><i class="fa-solid fa-users"></i></span></div><div class="kpi-value">${s.total_customers}</div><div class="kpi-trend">Khách mua lại: <b>${s.repeat_customers}</b></div></div>
      <div class="kpi-card"><div class="kpi-top"><span class="kpi-title">Tỷ Lệ Khách Quay Lại (Repeat Rate)</span><span class="kpi-icon-badge"><i class="fa-solid fa-repeat"></i></span></div><div class="kpi-value">${s.repeat_customer_rate_pct}%</div><div class="kpi-trend">Khách có từ 2 đơn hoàn tất trở lên</div></div>
      <div class="kpi-card"><div class="kpi-top"><span class="kpi-title">Historical CLV Trung Bình</span><span class="kpi-icon-badge"><i class="fa-solid fa-gem"></i></span></div><div class="kpi-value">${fmtMoney(s.avg_historical_clv)}</div><div class="kpi-trend">Lợi nhuận CLV TB: <b>${fmtMoney(s.avg_gross_profit_clv)}</b></div></div>
      <div class="kpi-card"><div class="kpi-top"><span class="kpi-title">Tổng Giá Trị Vòng Đời (CLV)</span><span class="kpi-icon-badge"><i class="fa-solid fa-vault"></i></span></div><div class="kpi-value">${fmtMoney(s.total_clv)}</div><div class="kpi-trend">Tổng doanh thu thuần tích lũy</div></div>
    `;

    mountChart('chart-rfm-segments', {
      type: 'doughnut',
      data: {
        labels: d.segment_distribution.map(x => `${x.segment} (${x.count})`),
        datasets: [{ data: d.segment_distribution.map(x => x.count), backgroundColor: ['#2563eb', '#10b981', '#0ea5e9', '#f59e0b', '#ef4444', '#64748b'] }],
      },
      options: { responsive: true, maintainAspectRatio: false, plugins: { legend: { position: 'right' } } },
    });

    const recSel = document.getElementById('rec-customer-select');
    recSel.innerHTML = d.customers.map(c => `<option value="${c.customer_id}">${esc(c.name)} (${esc(c.segment)} - ${fmtMoney(c.historical_clv)})</option>`).join('');

    if (!d.customers.length) {
      tbody.innerHTML = '<tr><td colspan="8" style="text-align:center;color:var(--text-muted);">Chưa có dữ liệu khách hàng.</td></tr>';
      return;
    }

    tbody.innerHTML = d.customers.slice(0, 30).map(c => `
      <tr>
        <td><b>${esc(c.name)}</b><br><small style="color:var(--text-muted);">${esc(c.phone || c.email)}</small></td>
        <td>${esc(c.city)}</td>
        <td>${c.recency_days} ngày</td>
        <td><b>${c.frequency}</b> đơn</td>
        <td><b>${fmtMoney(c.historical_clv)}</b></td>
        <td>${fmtMoney(c.gross_profit_clv)}</td>
        <td><code>R:${c.r_score} F:${c.f_score} M:${c.m_score}</code></td>
        <td><span class="adv-badge-core">${esc(c.segment)}</span></td>
      </tr>
    `).join('');
  } catch (err) {
    tbody.innerHTML = `<tr><td colspan="8" style="color:#dc2626;">Lỗi: ${esc(err.message)}</td></tr>`;
  }
}

async function loadMarketBasket() {
  const tbody = document.getElementById('apriori-tbody');
  const statusEl = document.getElementById('apriori-status');
  tbody.innerHTML = '<tr><td colspan="6" style="text-align:center;color:var(--text-muted);">Đang khai phá luật kết hợp Apriori...</td></tr>';
  try {
    const q = getFilterQuery({
      min_support: document.getElementById('apr-support').value,
      min_confidence: document.getElementById('apr-confidence').value,
    });
    const res = await apiRequest(`/api/analytics/market-basket?${q}`);
    const d = res.data;
    statusEl.textContent = `Tổng ${d.total_transactions} đơn hoàn tất (${d.multi_item_transactions} giỏ >= 2 sản phẩm). ${d.message || ''}`;

    if (!d.rules.length) {
      tbody.innerHTML = '<tr><td colspan="6" style="text-align:center;color:var(--text-muted);">Chưa tìm thấy luật kết hợp đạt ngưỡng lọc.</td></tr>';
      return;
    }
    tbody.innerHTML = d.rules.map(r => `
      <tr>
        <td><b>${esc(r.antecedent_name)}</b> <small>(${esc(r.antecedent_sku)})</small></td>
        <td><b>${esc(r.consequent_name)}</b> <small>(${esc(r.consequent_sku)})</small></td>
        <td>${r.co_occurrence}</td>
        <td>${r.support_pct}%</td>
        <td><b>${r.confidence_pct}%</b></td>
        <td><span class="${r.lift >= 1.2 ? 'adv-badge-core' : 'adv-badge-tail'}">${r.lift}x</span></td>
      </tr>
    `).join('');
  } catch (err) {
    tbody.innerHTML = `<tr><td colspan="6" style="color:#dc2626;">Lỗi: ${esc(err.message)}</td></tr>`;
  }
}

async function loadCustomerRecommendations() {
  const cid = document.getElementById('rec-customer-select').value;
  const out = document.getElementById('rec-output');
  if (!cid) return;
  out.textContent = 'Đang tính gợi ý sản phẩm...';
  try {
    const res = await apiRequest(`/api/analytics/recommendations/${cid}`);
    const d = res.data;
    if (!d.recommendations.length) {
      out.textContent = 'Khách hàng này đã mua hầu hết các sản phẩm hiện có.';
      return;
    }
    out.innerHTML = d.recommendations.map(r => `
      <div style="padding:9px 12px;border:1px solid var(--border-card);border-radius:8px;margin-bottom:8px;background:#f8fafc;">
        <b>${esc(r.name)}</b> <small>(${esc(r.sku)})</small>
        <div style="font-size:12px;color:var(--text-muted);margin-top:2px;">${esc(r.reason)}</div>
      </div>
    `).join('');
  } catch (err) {
    out.innerHTML = `<span style="color:#dc2626;">Lỗi: ${esc(err.message)}</span>`;
  }
}

/* ========================= TAB 3: DỰ BÁO DOANH THU ========================= */
async function loadForecast() {
  const kpiEl = document.getElementById('fc-kpis');
  const warnEl = document.getElementById('fc-warning');
  const tbody = document.getElementById('fc-tbody');
  tbody.innerHTML = '<tr><td colspan="6" style="text-align:center;color:var(--text-muted);">Đang huấn luyện Linear Regression & MA7...</td></tr>';
  try {
    const q = getFilterQuery({
      horizon: document.getElementById('fc-horizon').value,
      history_days: document.getElementById('fc-history').value,
    });
    const res = await apiRequest(`/api/analytics/forecast?${q}`);
    const d = res.data;
    cachedContext.forecast = d;

    if (d.warning) {
      warnEl.style.display = 'block';
      warnEl.textContent = d.warning;
    } else {
      warnEl.style.display = 'none';
    }

    if (!d.has_sufficient_data) {
      kpiEl.innerHTML = '';
      tbody.innerHTML = '<tr><td colspan="6" style="text-align:center;color:var(--text-muted);">Thiếu dữ liệu lịch sử để dự báo.</td></tr>';
      return;
    }

    const lr = d.models.linear_regression;
    const ma = d.models.moving_average_7;
    kpiEl.innerHTML = `
      <div class="kpi-card"><div class="kpi-top"><span class="kpi-title">Mô Hình Đề Xuất (Sai Số Thấp Hơn)</span><span class="kpi-icon-badge"><i class="fa-solid fa-award"></i></span></div><div class="kpi-value" style="font-size:18px;">${esc(d.recommended_label)}</div><div class="kpi-trend">Train: ${d.train_size} ngày | Test: ${d.test_size} ngày</div></div>
      <div class="kpi-card"><div class="kpi-top"><span class="kpi-title">Tổng Dự Báo ${d.horizon} Ngày Tới</span><span class="kpi-icon-badge"><i class="fa-solid fa-chart-line"></i></span></div><div class="kpi-value">${fmtMoney(d.total_forecast_revenue)}</div><div class="kpi-trend">Độ bao phủ thực tế CI 95%: <b>${d.prediction_interval_95.empirical_coverage_pct}%</b></div></div>
      <div class="kpi-card"><div class="kpi-top"><span class="kpi-title">Linear Regression (Backtest)</span><span class="kpi-icon-badge"><i class="fa-solid fa-ruler"></i></span></div><div class="kpi-value">${lr.mape !== null ? lr.mape + '%' : 'N/A'}</div><div class="kpi-trend">MAPE | MAE: <b>${fmtMoney(lr.mae)}</b></div></div>
      <div class="kpi-card"><div class="kpi-top"><span class="kpi-title">Moving Average 7d (Backtest)</span><span class="kpi-icon-badge"><i class="fa-solid fa-wave-square"></i></span></div><div class="kpi-value">${ma.mape !== null ? ma.mape + '%' : 'N/A'}</div><div class="kpi-trend">MAPE | MAE: <b>${fmtMoney(ma.mae)}</b></div></div>
    `;

    const hist = d.history_series;
    const fcs = d.forecast_series;
    const labels = [...hist.map(x => x.date), ...fcs.map(x => x.date)];
    const actualData = [...hist.map(x => x.actual), ...fcs.map(() => null)];
    const predData = [...hist.map((_, i) => i === hist.length - 1 ? hist[i].actual : null), ...fcs.map(x => x.predicted)];
    const upperData = [...hist.map(() => null), ...fcs.map(x => x.upper_95)];
    const lowerData = [...hist.map(() => null), ...fcs.map(x => x.lower_95)];

    mountChart('chart-forecast', {
      type: 'line',
      data: {
        labels,
        datasets: [
          { label: 'Doanh thu thực tế', data: actualData, borderColor: '#0f172a', backgroundColor: '#0f172a', borderWidth: 2, pointRadius: 1.5, tension: 0.2 },
          { label: 'Dự báo đề xuất', data: predData, borderColor: '#2563eb', backgroundColor: '#2563eb', borderWidth: 2.5, borderDash: [5, 3], pointRadius: 2.5, tension: 0.2 },
          { label: 'Cận trên 95%', data: upperData, borderColor: 'rgba(37,99,235,0.35)', backgroundColor: 'rgba(37,99,235,0.12)', fill: '+1', pointRadius: 0, borderWidth: 1 },
          { label: 'Cận dưới 95%', data: lowerData, borderColor: 'rgba(37,99,235,0.35)', backgroundColor: 'transparent', pointRadius: 0, borderWidth: 1 },
        ],
      },
      options: { responsive: true, maintainAspectRatio: false, interaction: { mode: 'index', intersect: false } },
    });

    tbody.innerHTML = fcs.map(x => `
      <tr>
        <td><b>${x.date}</b></td>
        <td><b>${fmtMoney(x.predicted)}</b></td>
        <td>${fmtMoney(x.linear_regression)}</td>
        <td>${fmtMoney(x.moving_average_7)}</td>
        <td>${fmtMoney(x.lower_95)}</td>
        <td>${fmtMoney(x.upper_95)}</td>
      </tr>
    `).join('');
  } catch (err) {
    tbody.innerHTML = `<tr><td colspan="6" style="color:#dc2626;">Lỗi: ${esc(err.message)}</td></tr>`;
  }
}

/* ========================= TAB 4: ELASTICITY, WHAT-IF & ADS ========================= */
async function loadPriceElasticity() {
  const el = document.getElementById('elasticity-content');
  el.textContent = 'Đang ước lượng độ co giãn cầu theo giá...';
  try {
    const q = getFilterQuery();
    const res = await apiRequest(`/api/analytics/price-elasticity?${q}`);
    const d = res.data;
    cachedContext.elasticity = d;

    if (!d.has_sufficient_data) {
      el.innerHTML = `<div class="adv-banner-warn">${esc(d.warning)}</div><p>${esc(d.recommendation.detail)}</p>`;
      return;
    }
    el.innerHTML = `
      <div style="display:flex;gap:16px;flex-wrap:wrap;margin-bottom:12px;">
        <div style="padding:12px 16px;background:#f8fafc;border:1px solid var(--border-card);border-radius:10px;">
          <div style="font-size:11px;color:var(--text-muted);text-transform:uppercase;">Hệ Số Co Giãn (ε)</div>
          <div style="font-size:24px;font-weight:800;color:var(--accent-primary);">${d.elasticity}</div>
        </div>
        <div style="padding:12px 16px;background:#f8fafc;border:1px solid var(--border-card);border-radius:10px;">
          <div style="font-size:11px;color:var(--text-muted);text-transform:uppercase;">Độ Phù Hợp R²</div>
          <div style="font-size:24px;font-weight:800;color:#0f172a;">${d.r_squared}</div>
        </div>
        <div style="padding:12px 16px;background:#f8fafc;border:1px solid var(--border-card);border-radius:10px;">
          <div style="font-size:11px;color:var(--text-muted);text-transform:uppercase;">Số Mức Giá / Quan Sát</div>
          <div style="font-size:24px;font-weight:800;color:#0f172a;">${d.distinct_price_points} / ${d.observations}</div>
        </div>
      </div>
      <div style="padding:12px 14px;background:#eff6ff;border:1px solid #bfdbfe;border-radius:10px;">
        <b style="color:#1d4ed8;">${esc(d.recommendation.title)}</b>
        <p style="margin-top:4px;">${esc(d.recommendation.detail)}</p>
      </div>
    `;
  } catch (err) {
    el.innerHTML = `<div class="adv-banner-danger">Lỗi: ${esc(err.message)}</div>`;
  }
}

async function runWhatIf(pct) {
  const pctInput = document.getElementById('whatif-custom-pct');
  if (pctInput) pctInput.value = pct;
  const noteEl = document.getElementById('whatif-note');
  const tbody = document.getElementById('whatif-tbody');
  tbody.innerHTML = '<tr><td colspan="4" style="text-align:center;color:var(--text-muted);">Đang mô phỏng What-if...</td></tr>';
  try {
    const body = {
      price_change_pct: Number(pct),
      product_id: document.getElementById('flt-product').value ? Number(document.getElementById('flt-product').value) : null,
      channel: document.getElementById('flt-channel').value || null,
      region: document.getElementById('flt-region').value || null,
      category_id: document.getElementById('flt-category').value ? Number(document.getElementById('flt-category').value) : null,
      from_date: document.getElementById('flt-from').value || null,
      to_date: document.getElementById('flt-to').value || null,
    };
    const res = await apiRequest('/api/analytics/what-if', { method: 'POST', body: JSON.stringify(body) });
    const d = res.data;
    cachedContext.what_if = d;

    if (!d.has_sufficient_data) {
      noteEl.textContent = d.warning || 'Không đủ dữ liệu mô phỏng.';
      tbody.innerHTML = '<tr><td colspan="4" style="text-align:center;color:var(--text-muted);">Không có dữ liệu.</td></tr>';
      return;
    }
    noteEl.innerHTML = `Kịch bản <b>${pct > 0 ? '+' : ''}${pct}% giá bán</b> — ${esc(d.elasticity_note)}`;
    const b = d.baseline, s = d.simulated;
    tbody.innerHTML = `
      <tr><td>Giá bán TB</td><td>${fmtMoney(b.avg_unit_price)}</td><td><b>${fmtMoney(s.avg_unit_price)}</b></td><td>${fmtPct(pct)}</td></tr>
      <tr><td>Sản lượng bán</td><td>${b.units}</td><td><b>${s.units}</b></td><td>${s.units_diff > 0 ? '+' : ''}${s.units_diff} (${fmtPct(s.units_change_pct)})</td></tr>
      <tr><td>Doanh thu thuần</td><td>${fmtMoney(b.net_revenue)}</td><td><b>${fmtMoney(s.net_revenue)}</b></td><td><b>${fmtMoney(s.revenue_diff)} (${fmtPct(s.revenue_change_pct)})</b></td></tr>
      <tr><td>Lợi nhuận gộp</td><td>${fmtMoney(b.gross_profit)}</td><td><b>${fmtMoney(s.gross_profit)}</b></td><td><b>${fmtMoney(s.gross_profit_diff)} (${fmtPct(s.gross_profit_change_pct)})</b></td></tr>
    `;
  } catch (err) {
    tbody.innerHTML = `<tr><td colspan="4" style="color:#dc2626;">Lỗi: ${esc(err.message)}</td></tr>`;
  }
}

async function loadBudgetAllocation() {
  const tbody = document.getElementById('budget-tbody');
  tbody.innerHTML = '<tr><td colspan="8" style="text-align:center;color:var(--text-muted);">Đang tính phân bổ ngân sách...</td></tr>';
  try {
    const body = {
      total_budget: Number(document.getElementById('ads-budget').value || 0),
      target_revenue: Number(document.getElementById('ads-target').value || 0),
      months: Number(document.getElementById('ads-months').value || 6),
    };
    const res = await apiRequest('/api/analytics/budget-allocation', { method: 'POST', body: JSON.stringify(body) });
    const d = res.data;
    cachedContext.budget = d;

    if (!d.has_sufficient_data) {
      tbody.innerHTML = `<tr><td colspan="8" style="text-align:center;color:var(--text-muted);">${esc(d.warning || 'Không có dữ liệu.')}</td></tr>`;
      return;
    }

    mountChart('chart-budget', {
      type: 'bar',
      data: {
        labels: d.channels.map(c => c.channel),
        datasets: [
          { label: 'Ngân sách đề xuất (VNĐ)', data: d.channels.map(c => c.allocated_budget), backgroundColor: 'rgba(37,99,235,0.8)', borderRadius: 6 },
          { label: 'Chỉ tiêu doanh thu (VNĐ)', data: d.channels.map(c => c.allocated_target_revenue), backgroundColor: 'rgba(16,185,129,0.75)', borderRadius: 6 },
        ],
      },
      options: { responsive: true, maintainAspectRatio: false },
    });

    tbody.innerHTML = d.channels.map(c => `
      <tr>
        <td><b>${esc(c.channel)}</b></td>
        <td>${fmtMoney(c.historical_revenue)}</td>
        <td>${fmtMoney(c.historical_gross_profit)} (${c.gross_margin_pct}%)</td>
        <td>${fmtMoney(c.historical_ads_spend)}</td>
        <td><b>${c.roas !== null ? c.roas + 'x' : '—'}</b></td>
        <td><b>${c.allocation_weight_pct}%</b></td>
        <td><b>${fmtMoney(c.allocated_budget)}</b></td>
        <td><b>${fmtMoney(c.allocated_target_revenue)}</b></td>
      </tr>
    `).join('') + `
      <tr style="background:#f8fafc;font-weight:700;">
        <td>TỔNG CỘNG (100%)</td><td>—</td><td>—</td><td>—</td><td>—</td><td>100%</td>
        <td>${fmtMoney(d.allocated_budget_total)}</td>
        <td>${fmtMoney(d.allocated_target_total)}</td>
      </tr>
    `;
  } catch (err) {
    tbody.innerHTML = `<tr><td colspan="8" style="color:#dc2626;">Lỗi: ${esc(err.message)}</td></tr>`;
  }
}

async function askNovaAi(topic) {
  const box = document.getElementById(`ai-box-${topic}`);
  if (!box) return;
  box.style.display = 'block';
  box.innerHTML = '<i class="fa-solid fa-spinner fa-spin"></i> Nova AI đang diễn giải số liệu và đề xuất chiến lược...';
  try {
    const payload = topic === 'strategy'
      ? { elasticity: cachedContext.elasticity, what_if: cachedContext.what_if, budget: cachedContext.budget }
      : (cachedContext[topic] || {});
    const res = await apiRequest('/api/analytics/ai-advice', {
      method: 'POST',
      body: JSON.stringify({ topic, context_data: payload }),
    });
    const text = (res.data?.advice || '')
      .replace(/^### (.*$)/gim, '<h4 style="margin:8px 0 4px;">$1</h4>')
      .replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>')
      .replace(/\n/g, '<br>');
    box.innerHTML = `<div style="font-weight:700;color:#1d4ed8;margin-bottom:6px;"><i class="fa-solid fa-brain"></i> Nova AI Tư Vấn</div>${text}`;
  } catch (err) {
    box.innerHTML = `<span style="color:#dc2626;">Không thể gọi Nova AI: ${esc(err.message)}</span>`;
  }
}

/* ========================= TAB 5: CẢNH BÁO & KÊNH BÁN ========================= */
async function loadAlerts() {
  const listEl = document.getElementById('alerts-list');
  const stockBody = document.getElementById('low-stock-tbody');
  try {
    const pt = document.getElementById('alert-period').value;
    const res = await apiRequest(`/api/analytics/alerts?period_type=${pt}`);
    const d = res.data;
    document.getElementById('alert-min-rev').value = d.config.min_revenue_threshold || '';
    document.getElementById('alert-low-stock').value = d.config.low_stock_threshold;

    if (!d.alerts.length) {
      listEl.innerHTML = `<div style="padding:12px 14px;background:#f0fdf4;border:1px solid #bbf7d0;color:#166534;border-radius:10px;font-size:13px;">
        <i class="fa-solid fa-circle-check"></i> Tình trạng ổn định! Doanh thu kỳ hiện tại: <b>${fmtMoney(d.current_revenue)}</b>.
      </div>`;
    } else {
      listEl.innerHTML = d.alerts.map(a => `
        <div class="${a.severity === 'danger' ? 'adv-banner-danger' : 'adv-banner-warn'}">
          <b>${esc(a.title)}</b><div style="margin-top:3px;">${esc(a.message)}</div>
        </div>
      `).join('');
    }

    if (!d.low_stock_items.length) {
      stockBody.innerHTML = '<tr><td colspan="4" style="text-align:center;color:var(--text-muted);">Không có sản phẩm nào dưới ngưỡng tồn kho an toàn.</td></tr>';
    } else {
      stockBody.innerHTML = d.low_stock_items.map(it => `
        <tr><td><code>${esc(it.sku)}</code></td><td><b>${esc(it.name)}</b></td><td><span style="color:#dc2626;font-weight:700;">${it.stock_quantity}</span></td><td>${fmtMoney(it.selling_price)}</td></tr>
      `).join('');
    }
  } catch (err) {
    listEl.innerHTML = `<div class="adv-banner-danger">Lỗi tải cảnh báo: ${esc(err.message)}</div>`;
  }
}

async function saveAlertConfig() {
  try {
    const body = {
      period_type: document.getElementById('alert-period').value,
      min_revenue_threshold: Number(document.getElementById('alert-min-rev').value || 0),
      low_stock_threshold: Number(document.getElementById('alert-low-stock').value || 10),
    };
    const res = await apiRequest('/api/analytics/alerts/config', { method: 'POST', body: JSON.stringify(body) });
    if (res.success) {
      showToast(res.message, 'success');
      loadAlerts();
    }
  } catch (err) {
    showToast('Lỗi lưu ngưỡng cảnh báo: ' + err.message, 'error');
  }
}

async function loadChannelsTable() {
  const tbody = document.getElementById('channels-tbody');
  try {
    const res = await apiRequest('/api/analytics/channels?include_inactive=true');
    const typeLabel = { store: 'Cửa hàng', online: 'Online', agency: 'Đại lý' };
    tbody.innerHTML = res.data.map(c => `
      <tr>
        <td><code>${esc(c.code)}</code></td>
        <td><b>${esc(c.name)}</b></td>
        <td>${typeLabel[c.channel_type] || esc(c.channel_type)}</td>
        <td>${c.commission_rate}%</td>
      </tr>
    `).join('');
  } catch (err) {
    tbody.innerHTML = `<tr><td colspan="4" style="color:#dc2626;">Lỗi: ${esc(err.message)}</td></tr>`;
  }
}

async function createNewChannel() {
  try {
    const body = {
      code: document.getElementById('ch-code').value.trim(),
      name: document.getElementById('ch-name').value.trim(),
      channel_type: document.getElementById('ch-type').value,
      commission_rate: Number(document.getElementById('ch-comm').value || 0),
    };
    const res = await apiRequest('/api/analytics/channels', { method: 'POST', body: JSON.stringify(body) });
    if (res.success) {
      showToast(res.message, 'success');
      document.getElementById('ch-code').value = '';
      document.getElementById('ch-name').value = '';
      loadChannelsTable();
    }
  } catch (err) {
    showToast('Không thể thêm kênh: ' + err.message, 'error');
  }
}

function exportReport(format) {
  const q = getFilterQuery();
  const url = `/api/analytics/export/${format}${q ? '?' + q : ''}`;
  window.open(url, '_blank');
}

document.addEventListener('DOMContentLoaded', async () => {
  await initFilters();
  refreshActiveTab();
});
