/**
 * ==============================================================================
 * LOGIC PHÂN KHÚC KHÁCH HÀNG RFM (CUSTOMER RFM JS)
 * CỤ THỂ HÓA TỪNG KHÁCH HÀNG THEO PHÂN KHÚC & CHIẾN LƯỢC HÀNH ĐỘNG
 * ==============================================================================
 */
let allCustomers = [];
let allSegments = [];
let activeSegment = 'All';
const segmentConfig = {
  'VIP': {
    color: '#d97706', // amber
    border: '#d97706',
    bg: '#fffbeb',
    badgeClass: 'badge-admin',
    icon: 'fa-crown',
    title: 'Phân Khúc VIP (Khách Hàng Đặc Quyền)',
    desc: 'Khách hàng chi tiêu cao nhất, tần suất mua đều đặn',
    goal: 'Mục tiêu: Duy trì sự hài lòng tuyệt đối và chăm sóc đặc quyền 1-1',
    strategy: '👑 <b>Chiến lược VIP:</b> Nhóm khách này đóng góp tới 30-50% tổng doanh thu của doanh nghiệp. Cần cử nhân viên chăm sóc riêng, gọi điện chúc mừng ngày sinh nhật/dịp lễ, gửi quà tri ân đặc quyền và ưu tiên xử lý mọi thắc mắc ngay lập tức để không bao giờ để mất họ sang đối thủ!',
    actionText: 'Tặng Quà VIP',
    actionToast: 'Đã tạo mã quà tặng đặc quyền VIP gửi tới'
  },
  'Loyal': {
    color: '#16a34a', // emerald
    border: '#16a34a',
    bg: '#f0fdf4',
    badgeClass: 'badge-chat',
    icon: 'fa-heart',
    title: 'Phân Khúc Trung Thành (Loyal)',
    desc: 'Khách hàng trung thành, gắn bó lâu năm',
    goal: 'Mục tiêu: Tối ưu giá trị trọn đời (LTV) và bán thêm sản phẩm mới (Cross-sell)',
    strategy: '💚 <b>Chiến lược Trung Thành:</b> Khách hàng có độ tin tưởng thương hiệu rất cao. Hãy áp dụng cơ chế tích điểm nâng hạng hội viên, gửi trải nghiệm trước các sản phẩm mới và tặng voucher độc quyền khi họ giới thiệu thêm khách hàng mới.',
    actionText: 'Tặng Điểm Thưởng',
    actionToast: 'Đã cộng điểm thưởng hội viên thân thiết cho'
  },
  'Potential': {
    color: '#0284c7', // cyan
    border: '#0284c7',
    bg: '#f0f9ff',
    badgeClass: 'badge-dss',
    icon: 'fa-arrow-trend-up',
    title: 'Phân Khúc Tiềm Năng (Potential)',
    desc: 'Khách hàng tiềm năng, cần tiếp thị thêm',
    goal: 'Mục tiêu: Thúc đẩy tần suất mua hàng để chuyển hóa thành khách Trung Thành',
    strategy: '📈 <b>Chiến lược Tiềm Năng:</b> Khách hàng có năng lực tài chính tốt nhưng chu kỳ mua hàng còn ngắt quãng. Hãy gửi các gợi ý Combo tiết kiệm, gợi ý sản phẩm phù hợp sở thích kèm thông báo Flash Sale có giới hạn thời gian để kích cầu mua sắm.',
    actionText: 'Gợi Ý Combo',
    actionToast: 'Đã gửi danh mục Combo ưu đãi tới'
  },
  'At-Risk': {
    color: '#dc2626', // rose
    border: '#dc2626',
    bg: '#fef2f2',
    badgeClass: 'badge-status cancelled',
    icon: 'fa-triangle-exclamation',
    title: 'Phân Khúc Nguy Cơ Rời Bỏ (At-Risk)',
    desc: 'Đã rất lâu chưa quay lại, nguy cơ rời bỏ cao',
    goal: 'Mục tiêu: CỨU VỚT KHÁCH HÀNG NGAY TRƯỚC KHI MẤT HẲN VÀO TAY ĐỐI THỦ',
    strategy: '🚨 <b>Chiến lược Cứu Vớt Khách Hàng (Win-back Strategy):</b> Đây là nhóm khách hàng đã từng chi tiêu rất nhiều tiền nhưng đã rất lâu (hơn 60-90 ngày) không phát sinh đơn mới. CẦN GỌI ĐIỆN HỎI THĂM TRỰC TIẾP xem họ có gặp vấn đề gì về dịch vụ không, sau đó tặng ngay voucher "Tri Ân Khách Hàng Cũ" giảm 15-20% để kéo họ quay trở lại mua sắm ngay hôm nay!',
    actionText: 'Cứu Vớt / Tặng Mã',
    actionToast: 'Đã kích hoạt chiến dịch giải cứu khách hàng & gửi Voucher 20% cho'
  },
  'New': {
    color: '#2563eb', // blue
    border: '#2563eb',
    bg: '#eff6ff',
    badgeClass: 'badge-dss',
    icon: 'fa-sparkles',
    title: 'Phân Khúc Khách Hàng Mới (New)',
    desc: 'Khách hàng mới phát sinh đơn đầu tiên',
    goal: 'Mục tiêu: Tạo thiện cảm dịch vụ và thúc đẩy phát sinh đơn hàng thứ 2',
    strategy: '✨ <b>Chiến lược Khách Mới:</b> Khách hàng mới có lần trải nghiệm đầu tiên. Hãy gọi điện hoặc nhắn tin hỏi thăm xem họ đã nhận được hàng chưa, hướng dẫn sử dụng chi tiết và tặng mã giảm giá 10% có thời hạn 7 ngày cho đơn hàng kế tiếp để hình thành thói quen mua sắm.',
    actionText: 'Tặng Mã Đơn 2',
    actionToast: 'Đã gửi mã giảm giá 10% cho đơn hàng tiếp theo tới'
  },
  'Lost': {
    color: '#64748b', border: '#64748b', bg: '#f8fafc', badgeClass: 'badge-status cancelled', icon: 'fa-user-xmark',
    title: 'Khách Hàng Đã Rời Bỏ (Lost)', desc: 'Lâu chưa quay lại và tần suất mua thấp',
    goal: 'Mục tiêu: Xác định nguyên nhân và thử chiến dịch win-back có kiểm soát',
    strategy: 'Ưu tiên khảo sát ngắn hoặc ưu đãi quay lại có giới hạn; theo dõi tỷ lệ phản hồi trước khi tăng ngân sách.',
    actionText: 'Gửi Ưu Đãi', actionToast: 'Đã chuẩn bị ưu đãi quay lại cho'
  },
  'Need Attention': {
    color: '#7c3aed', border: '#7c3aed', bg: '#f5f3ff', badgeClass: 'badge-dss', icon: 'fa-bell',
    title: 'Cần Chăm Sóc (Need Attention)', desc: 'Hành vi mua chưa ổn định theo điểm RFM',
    goal: 'Mục tiêu: Theo dõi thêm hành vi và tăng trải nghiệm khách hàng',
    strategy: 'Gửi nội dung chăm sóc phù hợp và theo dõi giao dịch tiếp theo để cập nhật phân khúc.',
    actionText: 'Chăm Sóc', actionToast: 'Đã ghi nhận khách hàng cần chăm sóc'
  }
};
document.addEventListener('DOMContentLoaded', async () => {
  if (!checkPageRole(['admin', 'manager'])) return;
  try {
    const res = await apiRequest('/api/revenue/rfm');
    if (res.success && res.data) {
      allSegments = res.data.segments || [];
      allCustomers = res.data.customers || res.data.topCustomers || [];
      renderSegmentCards(allSegments);
      applyCustomerFilter();
    }
  } catch (err) {
    showToast('Lỗi khi tải dữ liệu phân khúc: ' + err.message, 'error');
  }
});
let customerSearchQuery = '';

function renderSegmentCards(segments) {
  const container = document.getElementById('rfm-cards-grid');
  if (!container) return;
  if (!segments || segments.length === 0) {
    container.innerHTML = `
      <div class="glass-card" style="grid-column: 1 / -1; padding: 28px; text-align: center; color: var(--text-muted); background:#fff; border:1px solid var(--border-card);">
        <i class="fa-solid fa-users" style="font-size: 32px; margin-bottom: 12px; color: var(--accent-primary);"></i>
        <div style="font-size: 15px; font-weight: 600; color: var(--text-primary);">Chưa có dữ liệu phân khúc khách hàng</div>
        <div style="font-size: 13px; margin-top: 4px;">Dữ liệu sẽ tự động tính toán khi cửa hàng của bạn phát sinh giao dịch.</div>
      </div>
    `;
    return;
  }
  container.innerHTML = segments.map(s => {
    const cfg = segmentConfig[s.segment] || {
      color: '#2563eb',
      border: '#cbd5e1',
      bg: '#ffffff',
      icon: 'fa-user',
      title: s.segment,
      desc: 'Phân khúc khách hàng'
    };
    const isActive = activeSegment === s.segment;
    const cardBorder = isActive ? `2px solid ${cfg.color}` : '1px solid var(--border-card)';
    const cardShadow = isActive 
      ? `0 10px 20px -3px rgba(0, 0, 0, 0.08), 0 0 0 3px ${cfg.color}33` 
      : 'var(--shadow-sm)';
    const activeBadge = isActive 
      ? `<span style="font-size:11px; background:${cfg.color}; color:#fff; padding:3px 10px; border-radius:20px; font-weight:700; box-shadow:0 2px 4px ${cfg.color}40;"><i class="fa-solid fa-check"></i> Đang Lọc</span>` 
      : `<span style="font-size:11px; background:#f1f5f9; color:var(--text-secondary); padding:2px 8px; border-radius:10px; font-weight:600;">${s.customer_count} khách</span>`;
    return `
      <div class="kpi-card rfm-segment-card" 
           onclick="toggleSegmentFilter('${s.segment}')"
           style="cursor: pointer; border: ${cardBorder}; box-shadow: ${cardShadow}; transition: transform 0.2s cubic-bezier(0.16, 1, 0.3, 1), box-shadow 0.2s cubic-bezier(0.16, 1, 0.3, 1), border-color 0.2s ease; position: relative; background: ${isActive ? cfg.bg : '#ffffff'}; padding: 18px 20px; border-radius:var(--radius-md); transform: ${isActive ? 'translateY(-2px)' : 'none'};">
        <div style="position: absolute; top:0; left:0; right:0; height:${isActive ? '4px' : '3px'}; background:${cfg.color}; border-top-left-radius:var(--radius-md); border-top-right-radius:var(--radius-md);"></div>
        <div style="display:flex; justify-content:space-between; align-items:flex-start; margin-bottom:10px;">
          <div style="display:flex; align-items:center; gap:8px;">
            <div style="width:34px; height:34px; border-radius:6px; background:${cfg.color}15; display:flex; align-items:center; justify-content:center; color:${cfg.color}; font-size:14px;">
              <i class="fa-solid ${cfg.icon}"></i>
            </div>
            <div>
              <div style="font-size:14px; font-weight:700; color:var(--text-primary);">
                ${s.segment}
              </div>
              <div style="font-size:11px; color:var(--text-muted);">${s.customer_count} khách hàng</div>
            </div>
          </div>
          <div>${activeBadge}</div>
        </div>
        <p style="font-size:12px; color:var(--text-secondary); line-height:1.4; margin-bottom:12px; min-height:34px;">
          ${cfg.desc}
        </p>
        <div style="font-family:var(--font-mono, 'JetBrains Mono', monospace); font-variant-numeric:tabular-nums; font-size:21px; font-weight:800; color:${cfg.color}; margin-bottom:2px; letter-spacing:-0.03em;">
          ${formatVND(s.total_revenue)}
        </div>
        <div style="display:flex; justify-content:space-between; align-items:center; font-size:11px; color:var(--text-muted); padding-top:6px; border-top:1px dashed var(--border-card);">
          <span>TB/khách: <b style="font-family:var(--font-mono); font-variant-numeric:tabular-nums;">${formatVND(s.avg_spent)}</b></span>
          <span style="color:${cfg.color}; font-weight:600;"><i class="fa-solid fa-arrow-pointer"></i> ${isActive ? 'Hủy chọn' : 'Bấm để lọc'}</span>
        </div>
      </div>
    `;
  }).join('');
}

function toggleSegmentFilter(segmentName) {
  if (activeSegment === segmentName) {
    activeSegment = 'All';
  } else {
    activeSegment = segmentName;
  }
  renderSegmentCards(allSegments);
  applyCustomerFilter();
}

function filterCustomerSearch(query) {
  customerSearchQuery = (query || '').toLowerCase().trim();
  applyCustomerFilter();
}

function applyCustomerFilter() {
  let filtered = (activeSegment === 'All') 
    ? allCustomers 
    : allCustomers.filter(c => c.segment === activeSegment);

  if (customerSearchQuery) {
    filtered = filtered.filter(c => 
      (c.name || '').toLowerCase().includes(customerSearchQuery) ||
      (c.phone || '').toLowerCase().includes(customerSearchQuery) ||
      (c.city || '').toLowerCase().includes(customerSearchQuery) ||
      (c.email || '').toLowerCase().includes(customerSearchQuery)
    );
  }

  const headline = document.getElementById('table-headline');
  const subline = document.getElementById('table-subline');
  const countBadge = document.getElementById('table-count-badge');
  const strategyBanner = document.getElementById('segment-strategy-banner');
  const btnShowAll = document.getElementById('btn-show-all');

  if (activeSegment === 'All') {
    if (headline) headline.innerHTML = `<i class="fa-solid fa-users" style="color:var(--accent-primary);"></i> Danh Sách Toàn Bộ Khách Hàng (Tất Cả Phân Khúc)`;
    if (subline) subline.textContent = `Hiển thị danh sách ${filtered.length} / ${allCustomers.length} khách hàng trong hệ thống. Bấm vào từng thẻ phân khúc bên trên để lọc và hành động cụ thể.`;
    if (countBadge) {
      countBadge.className = 'badge-tag badge-dss';
      countBadge.style.background = '';
      countBadge.style.color = '';
      countBadge.style.border = '';
      countBadge.textContent = `${filtered.length} Khách Hàng`;
    }
    if (strategyBanner) strategyBanner.style.display = 'none';
    if (btnShowAll) btnShowAll.style.display = 'none';
  } else {
    const cfg = segmentConfig[activeSegment] || {};
    if (headline) headline.innerHTML = `<i class="fa-solid ${cfg.icon || 'fa-users'}" style="color:${cfg.color || 'var(--accent-primary)'};"></i> ${cfg.title || 'Phân khúc ' + activeSegment}`;
    if (subline) subline.textContent = `Danh sách ${filtered.length} khách hàng thuộc nhóm ${activeSegment}. Hãy sử dụng thông tin liên hệ và hành động CSKH bên dưới để tối ưu doanh thu.`;
    if (countBadge) {
      countBadge.className = `badge-tag`;
      countBadge.style.background = cfg.bg;
      countBadge.style.color = cfg.color;
      countBadge.style.border = `1px solid ${cfg.color}40`;
      countBadge.textContent = `${filtered.length} Khách Nhóm ${activeSegment}`;
    }
    if (btnShowAll) {
      btnShowAll.style.display = 'inline-flex';
      btnShowAll.innerHTML = `<i class="fa-solid fa-rotate-left"></i> Xem Tất Cả (${allCustomers.length} khách)`;
    }
    if (strategyBanner) {
      strategyBanner.style.display = 'block';
      strategyBanner.style.borderLeftColor = cfg.color;
      strategyBanner.innerHTML = `
        <div style="display:flex; align-items:flex-start; justify-content:space-between; flex-wrap:wrap; gap:16px;">
          <div style="display:flex; align-items:flex-start; gap:14px; flex:1; min-width:280px;">
            <div style="font-size:24px; color:${cfg.color}; line-height:1; margin-top:2px;">
              <i class="fa-solid ${cfg.icon}"></i>
            </div>
            <div style="flex:1;">
              <div style="font-size:14.5px; font-weight:700; color:var(--text-primary); margin-bottom:4px;">
                ${cfg.goal}
              </div>
              <div style="font-size:13px; color:var(--text-secondary); line-height:1.5;">
                ${cfg.strategy}
              </div>
            </div>
          </div>
          <div>
            <button class="btn btn-primary" onclick="actionBulkCampaign('${activeSegment}')" 
                    style="background:${cfg.color}; border:none; padding:8px 16px; border-radius:6px; font-weight:600; font-size:12.5px; display:inline-flex; align-items:center; gap:8px; cursor:pointer; box-shadow:0 2px 6px ${cfg.color}40;">
              <i class="fa-solid fa-paper-plane"></i> Gửi Chiến Dịch Toàn Bộ Nhóm (${filtered.length} khách)
            </button>
          </div>
        </div>
      `;
    }
  }
  renderCustomersTable(filtered);
}

function renderCustomersTable(customers) {
  const tbody = document.getElementById('top-customers-tbody');
  if (!tbody) return;
  if (!customers || customers.length === 0) {
    tbody.innerHTML = `
      <tr>
        <td colspan="8" style="text-align:center; padding:36px; color:var(--text-muted);">
          <i class="fa-solid fa-user-slash" style="font-size:28px; display:block; margin-bottom:10px; color:#cbd5e1;"></i>
          Không tìm thấy khách hàng nào phù hợp với bộ lọc.
        </td>
      </tr>
    `;
    return;
  }
  tbody.innerHTML = customers.map((c, idx) => {
    const cfg = segmentConfig[c.segment] || { color: '#2563eb', badgeClass: 'badge-dss', actionText: 'Chăm Sóc' };
    const hasOrder = c.last_order_date && c.last_order_date !== 'Chưa có đơn';
    const dateHtml = hasOrder 
      ? `<div style="font-weight:600; color:var(--text-primary); font-size:12.5px;"><i class="fa-regular fa-calendar-days" style="color:#64748b; margin-right:5px;"></i>${c.last_order_date}</div>`
      : `<span class="badge-tag" style="background:#f1f5f9; color:#64748b; border:1px solid #e2e8f0; font-size:11px; padding:3px 8px;"><i class="fa-regular fa-clock" style="margin-right:3px;"></i>Chưa có đơn</span>`;

    return `
      <tr>
        <td style="font-weight:700; color:var(--text-secondary); text-align:center;">#${idx + 1}</td>
        <td>
          <div style="font-weight:700; color:var(--text-primary); font-size:13.5px;">${escapeHtml(c.name)}</div>
          <div style="font-size:12px; color:var(--text-muted); margin-top:2px; display:flex; align-items:center; gap:8px;">
            <span><i class="fa-solid fa-phone" style="font-size:10px; color:var(--accent-primary);"></i> ${escapeHtml(c.phone || 'N/A')}</span>
            <span>•</span>
            <span><i class="fa-solid fa-envelope" style="font-size:10px;"></i> ${escapeHtml(c.email || 'N/A')}</span>
          </div>
        </td>
        <td>
          <span style="font-weight:500; color:var(--text-secondary);"><i class="fa-solid fa-location-dot" style="font-size:11px; color:#94a3b8; margin-right:4px;"></i>${escapeHtml(c.city || 'Toàn quốc')}</span>
        </td>
        <td>
          <span class="badge-tag" style="background:${cfg.color}15; color:${cfg.color}; border:1px solid ${cfg.color}40; font-weight:700; font-size:11px; padding:3px 9px;">
            <i class="fa-solid ${cfg.icon}" style="margin-right:4px;"></i>${escapeHtml(c.segment)}
          </span>
        </td>
        <td>
          ${dateHtml}
        </td>
        <td style="font-weight:700; text-align:center; color:var(--text-primary); font-size:13px; font-family:var(--font-mono); font-variant-numeric:tabular-nums;">
          ${c.orders_count} đơn
        </td>
        <td style="font-weight:800; color:var(--accent-emerald); font-size:14px; font-family:var(--font-mono); font-variant-numeric:tabular-nums;">
          ${formatVND(c.total_spent)}
        </td>
        <td style="text-align:center;">
          <div style="display:inline-flex; gap:6px;">
            <button class="btn btn-secondary" style="padding:6px 10px; min-height:34px; font-size:12px; border-radius:6px; font-weight:600; display:inline-flex; align-items:center; gap:5px;" 
                    onclick="openCustomerModal(${Number(c.id)})" title="Sửa thông tin khách hàng">
              <i class="fa-solid fa-pen" style="color:#2563eb;"></i> Sửa
            </button>
            <button class="btn btn-secondary" style="padding:6px 10px; min-height:34px; font-size:12px; border-radius:6px; font-weight:600; display:inline-flex; align-items:center; gap:5px;" 
                    data-name="${escapeHtml(c.name || '')}" data-phone="${escapeHtml(c.phone || '')}"
                    onclick="actionCallCustomer(this.dataset.name, this.dataset.phone)" title="Sao chép SĐT gọi CSKH">
              <i class="fa-solid fa-phone" style="color:var(--accent-primary);"></i> Gọi
            </button>
            <button class="btn btn-secondary" style="padding:6px 10px; min-height:34px; font-size:12px; border-radius:6px; font-weight:600; display:inline-flex; align-items:center; gap:5px;" 
                    data-name="${escapeHtml(c.name || '')}" data-seg="${escapeHtml(c.segment || '')}"
                    onclick="actionSendOffer(this.dataset.name, this.dataset.seg)" title="Gửi mã ưu đãi / voucher">
              <i class="fa-solid fa-gift" style="color:${cfg.color};"></i> ${cfg.actionText}
            </button>
          </div>
        </td>
      </tr>
    `;
  }).join('');
}

let editingCustomerId = null;

function openCustomerModal(customerId = null) {
  editingCustomerId = customerId ? Number(customerId) : null;
  const modal = document.getElementById('customer-modal');
  const titleEl = document.getElementById('customer-modal-title');
  if (!modal) return;

  if (editingCustomerId) {
    const cust = allCustomers.find(x => Number(x.id) === editingCustomerId);
    if (!cust) return;
    if (titleEl) titleEl.innerHTML = '<i class="fa-solid fa-user-pen" style="color:#2563eb; margin-right:8px;"></i>Cập Nhật Khách Hàng';
    document.getElementById('cust-name').value = cust.name || '';
    document.getElementById('cust-email').value = cust.email || '';
    document.getElementById('cust-phone').value = cust.phone || '';
    document.getElementById('cust-city').value = cust.city || '';
  } else {
    if (titleEl) titleEl.innerHTML = '<i class="fa-solid fa-user-plus" style="color:#2563eb; margin-right:8px;"></i>Thêm Khách Hàng Mới';
    document.getElementById('cust-name').value = '';
    document.getElementById('cust-email').value = '';
    document.getElementById('cust-phone').value = '';
    document.getElementById('cust-city').value = '';
  }
  modal.style.display = 'flex';
}

function closeCustomerModal() {
  editingCustomerId = null;
  const modal = document.getElementById('customer-modal');
  if (modal) modal.style.display = 'none';
}

async function saveCustomer() {
  const name = document.getElementById('cust-name').value.trim();
  const email = document.getElementById('cust-email').value.trim();
  const phone = document.getElementById('cust-phone').value.trim();
  const city = document.getElementById('cust-city').value.trim();
  try {
    const isEdit = editingCustomerId !== null;
    const url = isEdit ? `/api/revenue/customers/${editingCustomerId}` : '/api/revenue/customers';
    const method = isEdit ? 'PUT' : 'POST';
    const res = await apiRequest(url, { method, body: JSON.stringify({ name, email, phone, city }) });
    if (res.success) {
      showToast(res.message, 'success');
      closeCustomerModal();
      const refresh = await apiRequest('/api/revenue/rfm');
      if (refresh.success && refresh.data) {
        allSegments = refresh.data.segments || [];
        allCustomers = refresh.data.customers || refresh.data.topCustomers || [];
        renderSegmentCards(allSegments);
        applyCustomerFilter();
      }
    }
  } catch (err) {
    showToast('Không thể lưu khách hàng: ' + err.message, 'error');
  }
}

function actionCallCustomer(name, phone) {
  if (!phone || phone === 'N/A') {
    showToast(`Khách hàng ${name} chưa có số điện thoại!`, 'warning');
    return;
  }
  if (navigator.clipboard) {
    navigator.clipboard.writeText(phone);
  }
  showToast(`Đã sao chép SĐT ${phone} (${name}) để CSKH gọi điện hỗ trợ!`, 'success');
}

function actionSendOffer(name, segment) {
  const cfg = segmentConfig[segment] || { actionToast: 'Đã gửi ưu đãi tới' };
  showToast(`🎁 ${cfg.actionToast} ${name} thành công!`, 'success');
}

function actionBulkCampaign(segmentName) {
  const cfg = segmentConfig[segmentName] || {};
  const filtered = (segmentName === 'All') ? allCustomers : allCustomers.filter(c => c.segment === segmentName);
  showToast(`✨ Đã kích hoạt chiến dịch CSKH hàng loạt: "${cfg.actionText || 'Chăm sóc'}" thành công tới ${filtered.length} khách hàng nhóm ${segmentName}!`, 'success');
}
