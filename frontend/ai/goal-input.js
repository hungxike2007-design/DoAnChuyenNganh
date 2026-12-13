// Cả hai biểu mẫu dùng doanh thu của kỳ có cùng độ dài làm mốc.
function setupGoalInput(endpoint, revenueId, averageId, ordersId) {
  const input = document.getElementById('target-revenue-input');
  const period = document.getElementById('target-period-select');
  const revenue = document.getElementById(revenueId);
  const average = document.getElementById(averageId);
  const orders = document.getElementById(ordersId);
  const buttons = [...document.querySelectorAll('[data-growth]')];
  const format = new Intl.NumberFormat('vi-VN');
  let selected = 20;
  let base = 0;
  let revision = 0;

  function setGrowth(percent) {
    selected = percent;
    buttons.forEach(button => {
      const active = selected === Number(button.dataset.growth) && base > 0;
      button.classList.toggle('active', active);
      button.setAttribute('aria-pressed', String(active));
    });
    if (selected !== null) input.value = base > 0 ? format.format(Math.round(base * (100 + selected) / 100)) : '';
  }

  async function refresh() {
    const current = ++revision;
    base = 0;
    setGrowth(selected);
    buttons.forEach(button => button.disabled = true);
    document.getElementById('baseline-days').textContent = period.value;
    const stats = [revenue, average, orders].filter(Boolean);
    stats.forEach(el => el.textContent = '…');
    try {
      const res = await apiRequest(endpoint + '?days=' + period.value);
      if (current !== revision) return;
      if (!res.success || !res.data) throw new Error('Thiếu số liệu');
      base = Number(res.data.baselineRevenue) || 0;
      revenue.textContent = formatVND(base);
      average.textContent = formatVND(res.data.baselineAov);
      if (orders) orders.textContent = format.format(res.data.baselineOrders || 0);
      buttons.forEach(button => button.disabled = base <= 0);
      setGrowth(selected);
    } catch {
      if (current !== revision) return;
      stats.forEach(el => el.textContent = '—');
      showToast('Không tải được doanh thu kỳ trước. Bạn có thể nhập mục tiêu trực tiếp.', 'warning');
    }
  }

  buttons.forEach(button => button.onclick = () => setGrowth(Number(button.dataset.growth)));
  period.onchange = refresh;
  input.oninput = () => {
    setGrowth(null);
    const digits = input.value.replace(/\D/g, '').slice(0, 15);
    input.value = digits ? format.format(Number(digits)) : '';
  };
  refresh();
}

function bindAnalysis(id, action) {
  const button = document.getElementById(id);
  button.addEventListener('click', async () => {
    const actions = document.querySelectorAll('#btn-ai-summary, #btn-ai-pricing, #btn-run-goal-plan, #btn-run-planner');
    actions.forEach(el => el.disabled = true);
    try { await action(); }
    finally { actions.forEach(el => el.disabled = false); }
  });
}
