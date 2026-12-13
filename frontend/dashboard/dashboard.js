/**
 * ==============================================================================
 * LOGIC BẢNG ĐIỀU KHIỂN DOANH THU & BẢNG XẾP HẠNG USER (DASHBOARD JS)
 * ==============================================================================
 */

let timelineChart = null;
let channelChart = null;
let currentDays = 180;
let inspectingUserId = null; // null if viewing own data or if Admin is in ranking mode
let allRankingUsers = [];
let forecastEnabled = false;
let latestTimelineData = [];
let forecastCache = null;
let dashboardRevision = 0;

document.addEventListener('DOMContentLoaded', async () => {
  if (!requireAuth()) return;
  const user = getUser();
  const role = (user?.role || 'user').toLowerCase();
  checkSavedRevenueAlert(user);
  window.setInterval(() => checkSavedRevenueAlert(user), 60 * 60 * 1000);

  // Thiết lập sự kiện đổi bộ lọc thời gian
  const filterBtns = document.querySelectorAll('.btn-timeframe');
  filterBtns.forEach(btn => {
    btn.addEventListener('click', async () => {
      filterBtns.forEach(b => b.classList.remove('active'));
      btn.classList.add('active');
      currentDays = parseInt(btn.getAttribute('data-days'));
      await loadDashboardData(currentDays, inspectingUserId);
    });
  });

  if (role === 'admin' || role === 'manager') {
    // 1. DÀNH CHO ADMIN & MANAGER:
    // Mặc định hiện Bảng Xếp Hạng & Danh Sách User, KHÔNG HIỆN CONSOLIDATED VIEW
    setupAdminDashboard();
  } else {
    // 2. DÀNH CHO USER / SALES:
    // Mặc định hiện ngay Dashboard cá nhân của chính User đó
    setupUserDashboard();
  }
});

async function checkSavedRevenueAlert(user) {
  const account = user?.id || user?.user_id || user?.sub || user?.email || 'account';
  for (const period of ['month', 'year']) {
    const threshold = localStorage.getItem(`revenue-alert:${account}:${period}`);
    if (threshold === null || Number(threshold) <= 0) continue;
    try {
      const res = await apiRequest(`/api/analytics/revenue-alert?period=${period}&threshold=${encodeURIComponent(threshold)}`);
      const stateKey = `revenue-alert-state:${account}:${period}`;
      const isBelow = Boolean(res?.data?.below_threshold);
      if (isBelow && localStorage.getItem(stateKey) !== 'below') showToast(`Cảnh báo doanh thu ${period === 'month' ? 'tháng' : 'năm'}: ${formatVND(res.data.revenue)} dưới ngưỡng ${formatVND(res.data.threshold)}.`, 'warning');
      localStorage.setItem(stateKey, isBelow ? 'below' : 'ok');
    } catch (e) { console.warn('Không thể kiểm tra ngưỡng doanh thu:', e.message); }
  }
}

async function setupAdminDashboard() {
  const rankingSection = document.getElementById('admin-user-ranking-section');
  const detailSection = document.getElementById('user-revenue-detail-section');
  const pageTitle = document.getElementById('dashboard-page-title');
  const pageDesc = document.getElementById('dashboard-page-desc');

  if (pageTitle) pageTitle.textContent = 'Tổng quan doanh thu';
  if (pageDesc) pageDesc.textContent = 'Tất cả tài khoản · Toàn bộ thời gian';

  if (rankingSection) rankingSection.style.display = 'block';
  if (detailSection) detailSection.style.display = 'none';

  await loadUserRankings();
}

async function setupUserDashboard() {
  const rankingSection = document.getElementById('admin-user-ranking-section');
  const detailSection = document.getElementById('user-revenue-detail-section');
  const inspectingBanner = document.getElementById('inspecting-banner');
  const pageTitle = document.getElementById('dashboard-page-title');
  const pageDesc = document.getElementById('dashboard-page-desc');

  if (pageTitle) pageTitle.textContent = 'Doanh thu của bạn';
  if (pageDesc) pageDesc.textContent = 'Theo dõi doanh số, số đơn đặt hàng và hiệu suất bán hàng của tài khoản bạn.';

  if (rankingSection) rankingSection.style.display = 'none';
  if (inspectingBanner) inspectingBanner.style.display = 'none';
  if (detailSection) detailSection.style.display = 'block';

  await loadDashboardData(currentDays, null);
}

async function loadUserRankings() {
  const tbody = document.getElementById('user-leaderboard-tbody');
  tbody.innerHTML = '<tr><td colspan="8">Đang tải dữ liệu…</td></tr>';
  try {
    const res = await apiRequest('/api/revenue/user-rankings');
    if (!res.success || !Array.isArray(res.data)) throw new Error('Dữ liệu không hợp lệ.');
    allRankingUsers = res.data.map((user, i) => ({ ...user, rank: i + 1 }));
    const revenue = allRankingUsers.reduce((sum,u) => sum + Number(u.total_revenue), 0);
    const orders = allRankingUsers.reduce((sum,u) => sum + Number(u.total_orders), 0);
    document.getElementById('rank-revenue').textContent = formatVND(revenue);
    document.getElementById('rank-orders').textContent = orders.toLocaleString('vi-VN');
    document.getElementById('rank-average').textContent = orders ? formatVND(revenue / orders) : '—';
    filterUserRankings(document.getElementById('user-search-input').value);
  } catch (err) {
    tbody.innerHTML = '<tr><td colspan="8">Không tải được bảng xếp hạng. <button class="btn btn-secondary" onclick="loadUserRankings()">Thử lại</button></td></tr>';
    showToast(err.message, 'error');
  }
}

function renderUserLeaderboard(users) {
  const tbody = document.getElementById('user-leaderboard-tbody');
  document.getElementById('ranking-users-count').textContent = users.length === allRankingUsers.length
    ? users.length : users.length + ' / ' + allRankingUsers.length;
  if (!users.length) {
    tbody.innerHTML = '<tr><td colspan="8">Không tìm thấy tài khoản phù hợp.</td></tr>';
    return;
  }
  const roles = {admin:'Quản trị',manager:'Quản lý',sales:'Bán hàng',user:'Người dùng'};
  tbody.innerHTML = users.map(u => {
    const name = u.full_name || 'Người dùng ' + u.id;
    const date = u.last_order_date ? u.last_order_date.split('-').reverse().join('/') : '—';
    return `
      <tr data-id="${Number(u.id)}" data-name="${escapeHtml(name)}" data-email="${escapeHtml(u.email)}" onclick="inspectUserFromRow(this)">
        <td>${u.rank}</td>
        <td><strong>${escapeHtml(name)}</strong><small>${escapeHtml(u.email)}</small></td>
        <td>${escapeHtml(roles[u.role] || u.role)}</td>
        <td>${u.total_orders.toLocaleString('vi-VN')}</td>
        <td><strong>${formatVND(u.total_revenue)}</strong></td>
        <td>${u.total_orders ? formatVND(u.avg_order_value) : '—'}</td>
        <td>${escapeHtml(date)}</td>
        <td><button class="report-link" aria-label="Xem báo cáo của ${escapeHtml(name)}">Chi tiết <i class="fa-solid fa-chevron-right"></i></button></td>
      </tr>`;
  }).join('');
}

function inspectUserFromRow(el) {
  inspectUser(Number(el.dataset.id), el.dataset.name, el.dataset.email);
}

function filterUserRankings(query) {
  const q = (query || '').toLowerCase().trim();
  if (!q) {
    renderUserLeaderboard(allRankingUsers);
    return;
  }
  const filtered = allRankingUsers.filter(u => 
    (u.full_name || '').toLowerCase().includes(q) || 
    (u.email || '').toLowerCase().includes(q)
  );
  renderUserLeaderboard(filtered);
}

async function inspectUser(userId, userName, userEmail) {
  inspectingUserId = userId;
  const rankingSection = document.getElementById('admin-user-ranking-section');
  const detailSection = document.getElementById('user-revenue-detail-section');
  const inspectingBanner = document.getElementById('inspecting-banner');
  const nameEl = document.getElementById('inspecting-user-name');
  const emailEl = document.getElementById('inspecting-user-email');

  if (nameEl) nameEl.textContent = userName;
  document.getElementById('dashboard-page-desc').textContent = 'Báo cáo theo tài khoản';
  if (emailEl) emailEl.textContent = userEmail;

  if (rankingSection) rankingSection.style.display = 'none';
  if (detailSection) detailSection.style.display = 'block';
  if (inspectingBanner) inspectingBanner.style.display = 'flex';

  await loadDashboardData(currentDays, userId);

  // Cuộn mượt lên trên
  window.scrollTo({ top: 0, behavior: 'smooth' });
}

function backToUserRanking() {
  document.getElementById('dashboard-page-desc').textContent = 'Tất cả tài khoản · Toàn bộ thời gian';
  ++dashboardRevision;
  inspectingUserId = null;
  const rankingSection = document.getElementById('admin-user-ranking-section');
  const detailSection = document.getElementById('user-revenue-detail-section');
  const inspectingBanner = document.getElementById('inspecting-banner');

  if (rankingSection) rankingSection.style.display = 'block';
  if (detailSection) detailSection.style.display = 'none';
  if (inspectingBanner) inspectingBanner.style.display = 'none';

  window.scrollTo({ top: 0, behavior: 'smooth' });
}

async function loadDashboardData(days, targetUserId = null) {
  const revision = ++dashboardRevision;
  const queryParam = targetUserId ? `&view_user_id=${targetUserId}` : '';
  forecastCache = null;

  try {
    // 1. KPIs
    const kpiRes = await apiRequest(`/api/revenue/kpis?days=${days}${queryParam}`);
    if (revision !== dashboardRevision) return;
    if (kpiRes.success && kpiRes.data) updateKpis(kpiRes.data);

    // 2. Timeline
    const timelineRes = await apiRequest(`/api/revenue/timeline?days=${days}${queryParam}`);
    if (revision !== dashboardRevision) return;
    if (timelineRes.success && timelineRes.data) {
      latestTimelineData = timelineRes.data;
      if (forecastEnabled) {
        await loadAndRenderForecast(targetUserId);
      } else {
        renderTimelineChart(latestTimelineData);
      }
    }

    // 3. Channels
    const channelRes = await apiRequest(`/api/revenue/channels?days=${days}${queryParam}`);
    if (revision !== dashboardRevision) return;
    if (channelRes.success && channelRes.data) renderChannelChart(channelRes.data);

    // 4. Top Products
    const topProdRes = await apiRequest(`/api/revenue/top-products?limit=6&days=${days}${queryParam}`);
    if (revision !== dashboardRevision) return;
    if (topProdRes.success && topProdRes.data) renderTopProductsTable(topProdRes.data);

    // 5. Inventory Alerts
    const alertRes = await apiRequest(`/api/revenue/inventory-alerts?threshold=45${queryParam}`);
    if (revision !== dashboardRevision) return;
    if (alertRes.success && alertRes.data) renderInventoryAlerts(alertRes.data);
  } catch (err) {
    showToast('Lỗi khi tải dữ liệu thống kê: ' + err.message, 'error');
  }
}

function updateKpis(kpis) {
  document.getElementById('kpi-revenue').textContent = formatVND(kpis.totalRevenue);
  document.getElementById('kpi-profit').textContent = formatVND(kpis.grossProfit);
  document.getElementById('kpi-margin').textContent = `Tỷ suất lợi nhuận: ${kpis.profitMargin}%`;
  document.getElementById('kpi-orders').textContent = kpis.totalOrders.toLocaleString('vi-VN');
  document.getElementById('kpi-completed-rate').textContent = `${kpis.completedOrders} đơn thành công`;
  document.getElementById('kpi-aov').textContent = formatVND(kpis.aov);
  document.getElementById('kpi-cancel-rate').textContent = `Tỷ lệ hủy: ${kpis.cancelRate}%`;
}

function renderTimelineChart(data, forecastData = null) {
  const ctx = document.getElementById('timelineChart');
  if (!ctx) return;

  const actualLabels = data.map(d => d.date);
  const actualRevs = data.map(d => d.revenue);
  const fPoints = (forecastData && Array.isArray(forecastData.forecast)) ? forecastData.forecast : [];

  const labels = [...actualLabels, ...fPoints.map(f => f.date)];
  const actualSeries = fPoints.length > 0 ? [...actualRevs, ...fPoints.map(() => null)] : actualRevs;

  if (timelineChart) timelineChart.destroy();

  const chartCanvas = ctx.getContext('2d');
  const gradient = chartCanvas.createLinearGradient(0, 0, 0, 280);
  gradient.addColorStop(0, 'rgba(37, 99, 235, 0.18)');
  gradient.addColorStop(1, 'rgba(37, 99, 235, 0.00)');

  const datasets = [{
    label: 'Doanh thu thực tế',
    data: actualSeries,
    borderColor: '#2563eb',
    backgroundColor: gradient,
    borderWidth: 2.5,
    fill: true,
    tension: 0.35,
    pointBackgroundColor: '#2563eb',
    pointBorderColor: '#ffffff',
    pointBorderWidth: 2,
    pointRadius: 3.5,
    pointHoverRadius: 6
  }];

  if (fPoints.length > 0) {
    const bridge = actualRevs.length > 0
      ? [...actualRevs.slice(0, -1).map(() => null), actualRevs[actualRevs.length - 1], ...fPoints.map(f => f.predicted)]
      : fPoints.map(f => f.predicted);
    datasets.push({
      label: 'Dự báo 14 ngày',
      data: bridge,
      borderColor: '#7c3aed',
      backgroundColor: 'rgba(124, 58, 237, 0.06)',
      borderDash: [6, 4],
      borderWidth: 2.5,
      fill: false,
      tension: 0.3,
      pointBackgroundColor: '#7c3aed',
      pointRadius: 3
    });
  }

  timelineChart = new Chart(ctx, {
    type: 'line',
    data: { labels, datasets },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      interaction: {
        mode: 'index',
        intersect: false
      },
      plugins: {
        legend: { display: fPoints.length > 0, position: 'bottom' },
        tooltip: {
          backgroundColor: '#0f172a',
          titleFont: { size: 13, weight: 'bold' },
          bodyFont: { size: 12 },
          padding: 12,
          cornerRadius: 8,
          callbacks: {
            label: (ctx) => `${ctx.dataset.label}: ${formatVND(ctx.parsed.y)}`
          }
        }
      },
      scales: {
        x: {
          grid: { display: false },
          ticks: { color: '#64748b', font: { size: 11 } }
        },
        y: {
          grid: { color: '#f1f5f9', borderDash: [4, 4] },
          ticks: {
            color: '#64748b',
            font: { size: 11 },
            callback: (val) => val >= 1000000 ? `${(val / 1000000).toFixed(1)} tr` : val
          }
        }
      }
    }
  });
}

async function toggleRevenueForecast() {
  forecastEnabled = !forecastEnabled;
  const btn = document.getElementById('btn-toggle-forecast');
  const summaryBar = document.getElementById('forecast-summary-bar');
  if (btn) {
    btn.className = forecastEnabled ? 'btn btn-primary' : 'btn btn-secondary';
    btn.innerHTML = forecastEnabled
      ? '<i class="fa-solid fa-eye-slash"></i> Ẩn dự báo'
      : '<i class="fa-solid fa-chart-line" style="color:#7c3aed;"></i> Dự báo 14 ngày tới';
  }
  if (!forecastEnabled) {
    if (summaryBar) summaryBar.style.display = 'none';
    renderTimelineChart(latestTimelineData, null);
    return;
  }
  await loadAndRenderForecast(inspectingUserId);
}

async function loadAndRenderForecast(targetUserId = null) {
  const revision = dashboardRevision;
  const summaryBar = document.getElementById('forecast-summary-bar');
  try {
    if (!forecastCache) {
      const q = targetUserId ? `&view_user_id=${targetUserId}` : '';
      const res = await apiRequest(`/api/revenue/forecast?history_days=90&forecast_days=14${q}`);
      if (revision !== dashboardRevision || !forecastEnabled) return;
      if (res.success && res.data) forecastCache = res.data;
    }
    if (forecastCache) {
      renderTimelineChart(latestTimelineData, forecastCache);
      if (summaryBar && forecastCache.summary) {
        const s = forecastCache.summary;
        const dirText = s.trend_direction === 'up' ? 'Xu hướng tăng' : (s.trend_direction === 'down' ? 'Xu hướng giảm' : 'Xu hướng ổn định');
        summaryBar.style.display = 'block';
        summaryBar.textContent = `Dự báo 14 ngày tới: ${formatVND(s.predicted_total)} (~${formatVND(s.avg_daily)}/ngày) • ${dirText} (${s.growth_vs_recent_pct >= 0 ? '+' : ''}${s.growth_vs_recent_pct}% so với TB 14 ngày gần nhất).`;
      }
    }
  } catch (err) {
    showToast('Không thể tải dự báo doanh thu: ' + err.message, 'error');
  }
}

function renderChannelChart(data) {
  const ctx = document.getElementById('channelChart');
  if (!ctx) return;

  const labels = data.map(d => d.channel);
  const revenues = data.map(d => Number(d.total_revenue) || 0);

  if (channelChart) channelChart.destroy();
  const empty = document.getElementById('channel-empty');
  const hasRevenue = revenues.some(value => value > 0);
  empty.hidden = hasRevenue;
  ctx.hidden = !hasRevenue;
  if (!hasRevenue) {
    channelChart = null;
    return;
  }

  channelChart = new Chart(ctx, {
    type: 'doughnut',
    data: {
      labels,
      datasets: [{
        data: revenues,
        backgroundColor: ['#2563eb', '#06b6d4', '#10b981', '#f59e0b', '#dc2626'],
        borderWidth: 2,
        borderColor: '#ffffff',
        hoverOffset: 6
      }]
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: {
        legend: {
          position: 'bottom',
          labels: {
            color: '#475569',
            font: { size: 12 },
            padding: 14,
            usePointStyle: true,
            pointStyle: 'circle'
          }
        },
        tooltip: {
          backgroundColor: '#0f172a',
          cornerRadius: 8,
          padding: 10,
          callbacks: {
            label: (ctx) => `${ctx.label}: ${formatVND(ctx.parsed)}`
          }
        }
      },
      cutout: '72%'
    }
  });
}

function renderTopProductsTable(products) {
  const tbody = document.getElementById('top-products-tbody');
  if (!tbody) return;

  if (!products || products.length === 0) {
    tbody.innerHTML = '<tr><td colspan="6" style="text-align:center; padding:24px; color:var(--text-muted);"><i class="fa-solid fa-box-open" style="font-size:20px; display:block; margin-bottom:8px;"></i>Chưa có sản phẩm nào phát sinh doanh thu.</td></tr>';
    return;
  }

  tbody.innerHTML = products.map((p, idx) => `
    <tr>
      <td style="font-weight:700; color:var(--accent-cyan);">#${idx + 1}</td>
      <td>
        <div style="font-weight:700; color:var(--text-primary);">${escapeHtml(p.name)}</div>
        <small style="color:var(--text-muted);">${escapeHtml(p.sku)} • ${escapeHtml(p.category_name || 'Khác')}</small>
      </td>
      <td style="font-weight:700; text-align:center;">${p.total_sold}</td>
      <td style="font-weight:700; color:var(--accent-emerald);">${formatVND(p.total_revenue)}</td>
      <td>
        <span class="badge-tag badge-success">${p.total_profit == null ? '—' : formatVND(p.total_profit)}</span>
      </td>
      <td><a class="report-link" href="/frontend/ai/marketing-studio.html?product_id=${Number(p.id)}&amp;product_name=${encodeURIComponent(p.name)}&amp;price=${Number(p.selling_price)}">Tạo nội dung</a></td>
    </tr>
  `).join('');
}

function renderInventoryAlerts(alerts) {
  const tbody = document.getElementById('alerts-tbody');
  if (!tbody) return;

  if (!alerts || alerts.length === 0) {
    tbody.innerHTML = '<tr><td colspan="3" style="text-align:center; padding:20px; color:var(--text-muted);">Tất cả sản phẩm đều đủ tồn kho an toàn!</td></tr>';
    return;
  }

  tbody.innerHTML = alerts.map(a => `
    <tr>
      <td>
        <div style="font-weight:700; color:var(--text-primary);">${escapeHtml(a.name)}</div>
        <small style="color:var(--text-muted);">${escapeHtml(a.sku)}</small>
      </td>
      <td>
        <span class="badge-tag ${a.stock_quantity < 25 ? 'badge-danger' : 'badge-warning'}">
          ${a.stock_quantity} cái tồn
        </span>
      </td>
      <td style="font-weight:700; color:var(--accent-emerald);">${formatVND(a.selling_price)}</td>
    </tr>
  `).join('');
}
