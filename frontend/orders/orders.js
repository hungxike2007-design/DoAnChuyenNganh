/**
 * ==============================================================================
 * LOGIC QUẢN LÝ ĐƠN HÀNG ĐA KÊNH (ORDERS JS)
 * ==============================================================================
 */

let currentOrdersList = [];
let selectedOrderIds = new Set();
let warehouseProducts = [];

document.addEventListener('DOMContentLoaded', async () => {
  // Remove the panel if an older cached orders page still contains it.
  document.getElementById('order-profit-section')?.remove();
  if (!requireAuth()) return;

  const user = getUser();
  const role = (user && user.role ? user.role : 'user').toLowerCase();
  const scopeLabel = document.getElementById('orders-scope-label');
  if (scopeLabel) {
    scopeLabel.textContent = ['admin', 'manager'].includes(role)
      ? 'Tất cả đơn hàng'
      : 'Đơn hàng của bạn';
  }

  if (role === 'user') {
    const pageTitle = document.querySelector('.page-title h1');
    if (pageTitle) pageTitle.textContent = 'Lịch Sử & Danh Sách Đơn Hàng';
    const pageSub = document.querySelector('.page-title p');
    if (pageSub) pageSub.textContent = 'Danh sách đơn hàng và trạng thái giao dịch cá nhân của bạn';
    const aiBtn = document.getElementById('btn-orders-ai');
    if (aiBtn) aiBtn.innerHTML = '<i class="fa-solid fa-comments"></i> AI Tư Vấn Mua Hàng';
  }

  await Promise.all([loadOrders(), loadCustomersSelect(), loadProductsSelect()]);

  const channelFilter = document.getElementById('filter-channel');
  const statusFilter = document.getElementById('filter-status');

  if (channelFilter) {
    channelFilter.addEventListener('change', loadOrders);
  }
  if (statusFilter) {
    statusFilter.addEventListener('change', loadOrders);
  }

  // Bắt sự kiện submit form tạo đơn hàng
  const form = document.getElementById('create-order-form');
  if (form) {
    form.addEventListener('submit', async (e) => {
      e.preventDefault();
      await handleCreateOrderSubmit();
    });
  }
});

async function loadCustomersSelect() {
  const selectEl = document.getElementById('modal-order-customer');
  if (!selectEl) return;
  try {
    const res = await apiRequest('/api/revenue/customers');
    if (res.success && Array.isArray(res.data) && res.data.length > 0) {
      selectEl.innerHTML = res.data.map(c =>
        `<option value="${Number(c.id)}">${escapeHtml(c.name)}${c.phone ? ' (' + escapeHtml(c.phone) + ')' : ''}</option>`
      ).join('');
    }
  } catch (err) {
    console.warn('Không tải được danh sách khách hàng:', err);
  }
}

async function loadProductsSelect() {
  const selectEl = document.getElementById('modal-order-product-select');
  if (!selectEl) return;
  try {
    const res = await apiRequest('/api/products/');
    if (res.success && Array.isArray(res.data)) {
      warehouseProducts = res.data;
      selectEl.innerHTML = '<option value="">-- Tự nhập sản phẩm mới --</option>' +
        warehouseProducts.map(p =>
          `<option value="${Number(p.id)}">${escapeHtml(p.name)} (${escapeHtml(p.sku)}) - ${formatVND(p.selling_price)} (Tồn: ${Number(p.stock_quantity || 0)})</option>`
        ).join('');
    }
  } catch (err) {
    console.warn('Không tải được sản phẩm kho:', err);
  }
}

function onOrderProductSelectChange() {
  const selectEl = document.getElementById('modal-order-product-select');
  const nameInput = document.getElementById('modal-order-product-name');
  const priceInput = document.getElementById('modal-order-price');
  if (!selectEl || !nameInput || !priceInput) return;

  const pid = parseInt(selectEl.value || '0', 10);
  if (pid > 0) {
    const prod = warehouseProducts.find(p => Number(p.id) === pid);
    if (prod) {
      nameInput.value = prod.name || '';
      nameInput.readOnly = true;
      priceInput.value = Number(prod.selling_price || 0);
      updateModalProductPrice();
      return;
    }
  }
  nameInput.readOnly = false;
  nameInput.value = '';
  priceInput.value = '';
  updateModalProductPrice();
}

async function loadOrders() {
  const channel = document.getElementById('filter-channel') ? document.getElementById('filter-channel').value : 'All';
  const status = document.getElementById('filter-status') ? document.getElementById('filter-status').value : 'All';
  const tbody = document.getElementById('orders-tbody');
  const countBadge = document.getElementById('orders-count-badge');

  if (tbody) {
    tbody.innerHTML = '<tr><td colspan="10" style="text-align:center; padding:24px; color:var(--text-muted);"><i class="fa-solid fa-spinner fa-spin"></i> Đang tải dữ liệu đơn hàng từ SQL Server...</td></tr>';
  }

  try {
    selectedOrderIds.clear();
    updateBulkDeleteToolbar();
    const res = await apiRequest(`/api/revenue/orders?limit=100&channel=${encodeURIComponent(channel)}&status=${encodeURIComponent(status)}`);
    if (res.success && res.data) {
      currentOrdersList = res.data;
      if (countBadge) countBadge.textContent = `${res.data.length} Đơn Hàng`;
      renderOrdersTable(res.data);
    }
  } catch (err) {
    showToast('Lỗi khi tải danh sách đơn hàng: ' + err.message, 'error');
  }
}

function renderOrdersTable(orders) {
  const tbody = document.getElementById('orders-tbody');
  if (!tbody) return;

  if (orders.length === 0) {
    tbody.innerHTML = '<tr><td colspan="10" style="text-align:center; padding:30px; color:var(--text-muted);">Không tìm thấy đơn hàng nào phù hợp với bộ lọc.</td></tr>';
    return;
  }

  const statusMap = {
    'completed': { label: 'Hoàn thành', class: 'badge-success' },
    'shipping': { label: 'Đang giao', class: 'badge-warning' },
    'processing': { label: 'Đang xử lý', class: 'badge-tag' },
    'cancelled': { label: 'Đã hủy', class: 'badge-danger' },
    'refunded': { label: 'Hoàn tiền', class: 'badge-danger' }
  };

  const channelMap = {
    'Shopee': { color: '#ee4d2d', icon: 'fa-bag-shopping' },
    'TikTok Shop': { color: '#fe2c55', icon: 'fa-video' },
    'Cửa hàng trực tiếp': { color: '#10b981', icon: 'fa-store' },
    'Website': { color: '#3b82f6', icon: 'fa-globe' }
  };

  tbody.innerHTML = orders.map(o => {
    const st = statusMap[o.status] || { label: o.status, class: 'badge-tag' };
    const ch = channelMap[o.channel] || { color: '#2563eb', icon: 'fa-cart-shopping' };
    const prodDesc = o.product_summary || 'Sản phẩm đặt hàng';

    const oid = Number(o.id);
    return `
      <tr>
        <td style="text-align:center;">
          <input type="checkbox" class="order-row-checkbox" value="${oid}" ${selectedOrderIds.has(oid) ? 'checked' : ''} onchange="toggleOrderSelection(${oid}, this.checked)" style="cursor:pointer;">
        </td>
        <td style="font-weight:700; color:var(--accent-primary); font-family:monospace; font-size:13.5px; white-space:nowrap;">
          ${escapeHtml(o.order_code)}
        </td>
        <td style="max-width:260px;">
          <div style="font-weight:600; color:#0f172a; font-size:13px; display:-webkit-box; -webkit-line-clamp:2; -webkit-box-orient:vertical; overflow:hidden;" title="${escapeHtml(prodDesc)}">
            <i class="fa-solid fa-box-open" style="color:#2563eb; margin-right:6px; font-size:12px;"></i>
            <span>${escapeHtml(prodDesc)}</span>
          </div>
        </td>
        <td>
          <div style="font-weight:600; color:var(--text-primary); font-size:13px;">${escapeHtml(o.customer_name || 'Khách vãng lai')}</div>
          <small style="color:var(--text-muted); font-size:11px;">${escapeHtml(o.customer_phone || '')}</small>
        </td>
        <td>
          <span style="display:inline-flex; align-items:center; gap:6px; color:${ch.color}; font-weight:600; font-size:12.5px;">
            <i class="fa-solid ${ch.icon}"></i> ${escapeHtml(o.channel)}
          </span>
        </td>
        <td style="color:var(--text-muted); font-size:12px;">
          ${escapeHtml(o.payment_method || 'COD')}
        </td>
        <td style="color:var(--text-secondary); font-size:12px; white-space:nowrap;">
          ${escapeHtml(o.order_date || 'N/A')}
        </td>
        <td>
          <span class="badge-tag ${st.class}">${escapeHtml(st.label)}</span>
        </td>
        <td style="font-weight:700; color:#16a34a; text-align:right; font-family:var(--font-mono); font-size:14px; white-space:nowrap;">
          ${formatVND(o.net_amount)}
        </td>
        <td style="text-align:center; white-space:nowrap;">
          <div style="display:inline-flex; align-items:center; gap:6px;">
            <button type="button" class="btn btn-secondary" onclick="openOrderDetail(${Number(o.id)})" style="padding:4px 8px; font-size:11.5px;" title="Xem chi tiết">
              <i class="fa-solid fa-eye"></i>
            </button>
            <select onchange="changeOrderStatus(${Number(o.id)}, '${escapeHtml(o.status)}', this)" style="padding:4px 6px; font-size:11.5px; border:1px solid #cbd5e1; border-radius:6px; background:#fff; color:#0f172a;">
              <option value="processing" ${o.status === 'processing' ? 'selected' : ''}>Đang xử lý</option>
              <option value="shipping" ${o.status === 'shipping' ? 'selected' : ''}>Đang giao</option>
              <option value="completed" ${o.status === 'completed' ? 'selected' : ''}>Hoàn thành</option>
              <option value="cancelled" ${o.status === 'cancelled' ? 'selected' : ''}>Đã hủy</option>
              <option value="refunded" ${o.status === 'refunded' ? 'selected' : ''}>Hoàn tiền</option>
            </select>
          </div>
        </td>
      </tr>
    `;
  }).join('');
}

function toggleOrderSelection(orderId, checked) {
  if (checked) selectedOrderIds.add(Number(orderId));
  else selectedOrderIds.delete(Number(orderId));
  updateBulkDeleteToolbar();
}

function toggleSelectAllOrders(checked) {
  selectedOrderIds.clear();
  if (checked) {
    currentOrdersList.forEach(o => selectedOrderIds.add(Number(o.id)));
  }
  document.querySelectorAll('.order-row-checkbox').forEach(cb => {
    cb.checked = checked;
  });
  updateBulkDeleteToolbar();
}

function updateBulkDeleteToolbar() {
  const btn = document.getElementById('btn-bulk-delete-orders');
  const countEl = document.getElementById('bulk-delete-count');
  const selectAllEl = document.getElementById('select-all-orders');
  const count = selectedOrderIds.size;
  if (countEl) countEl.textContent = String(count);
  if (btn) btn.style.display = count > 0 ? 'inline-flex' : 'none';
  if (selectAllEl) {
    const total = currentOrdersList.length;
    selectAllEl.checked = total > 0 && count === total;
    selectAllEl.indeterminate = count > 0 && count < total;
  }
}

async function handleBulkDeleteOrders() {
  const ids = Array.from(selectedOrderIds);
  if (ids.length === 0) {
    showToast('Vui lòng chọn ít nhất 1 đơn hàng để xóa!', 'warning');
    return;
  }
  const ok = await showConfirmModal({
    title: 'Xác Nhận Xóa Nhiều Đơn Hàng',
    message: `Bạn có chắc muốn xóa vĩnh viễn ${ids.length} đơn hàng đã chọn? Tồn kho sản phẩm (nếu đơn chưa hủy/hoàn) sẽ được hoàn lại tự động.`,
    confirmText: `Xóa ${ids.length} Đơn`,
    type: 'danger'
  });
  if (!ok) return;

  try {
    const res = await apiRequest('/api/revenue/orders/bulk-delete', {
      method: 'POST',
      body: JSON.stringify({ orderIds: ids })
    });
    if (res.success) {
      showToast(res.message || `Đã xóa ${ids.length} đơn hàng!`, 'success');
      await loadOrders();
    }
  } catch (err) {
    showToast('Không thể xóa đơn hàng: ' + err.message, 'error');
  }
}

async function openOrderDetail(orderId) {
  const modal = document.getElementById('order-detail-modal');
  const titleEl = document.getElementById('order-detail-title');
  const bodyEl = document.getElementById('order-detail-body');
  if (!modal || !bodyEl) return;

  bodyEl.innerHTML = '<p style="color:#64748b;">Đang tải chi tiết đơn hàng...</p>';
  modal.style.display = 'flex';
  try {
    const res = await apiRequest(`/api/revenue/orders/${orderId}`);
    if (!res.success || !res.data) return;
    const o = res.data;
    if (titleEl) titleEl.textContent = `Chi Tiết Đơn Hàng ${o.order_code}`;
    const itemsHtml = (o.items || []).map(it => `
      <tr>
        <td>${escapeHtml(it.product_name || 'Sản phẩm')} <small style="color:#64748b;">(${escapeHtml(it.sku || '')})</small></td>
        <td style="text-align:center;">${Number(it.quantity)}</td>
        <td style="text-align:right;">${formatVND(it.unit_price)}</td>
        <td style="text-align:right; font-weight:700;">${formatVND(it.total_price)}</td>
      </tr>
    `).join('');
    bodyEl.innerHTML = `
      <div style="display:grid; grid-template-columns:1fr 1fr; gap:10px; font-size:13px; margin-bottom:14px; background:#f8fafc; padding:12px; border-radius:8px;">
        <div><strong>Khách hàng:</strong> ${escapeHtml(o.customer_name || 'Khách lẻ')}</div>
        <div><strong>Kênh bán:</strong> ${escapeHtml(o.channel)}</div>
        <div><strong>Thanh toán:</strong> ${escapeHtml(o.payment_method)}</div>
        <div><strong>Ngày đặt:</strong> ${escapeHtml(o.order_date)}</div>
      </div>
      <table class="custom-table" style="margin-bottom:14px;">
        <thead><tr><th>Sản phẩm</th><th style="text-align:center;">SL</th><th style="text-align:right;">Đơn giá</th><th style="text-align:right;">Thành tiền</th></tr></thead>
        <tbody>${itemsHtml}</tbody>
      </table>
      <div style="text-align:right; font-size:13.5px; line-height:1.8;">
        <div>Tạm tính: <strong>${formatVND(o.total_amount)}</strong></div>
        <div>Giảm giá: <strong>-${formatVND(o.discount_amount)}</strong></div>
        <div style="font-size:15px; color:#16a34a;">Khách thanh toán: <strong>${formatVND(o.net_amount)}</strong></div>
      </div>
    `;
  } catch (err) {
    bodyEl.innerHTML = `<p style="color:#dc2626;">${escapeHtml(err.message)}</p>`;
  }
}

function closeOrderDetailModal() {
  const modal = document.getElementById('order-detail-modal');
  if (modal) modal.style.display = 'none';
}

async function changeOrderStatus(orderId, oldStatus, selectEl) {
  const newStatus = selectEl.value;
  if (newStatus === oldStatus) return;
  if (newStatus === 'cancelled' || newStatus === 'refunded') {
    const ok = await showConfirmModal({
      title: 'Xác Nhận Hủy / Hoàn Đơn',
      message: 'Đơn chuyển sang Hủy/Hoàn sẽ tự động cộng lại tồn kho sản phẩm và cập nhật chi tiêu khách hàng. Tiếp tục?',
      confirmText: 'Xác Nhận',
      type: 'danger'
    });
    if (!ok) {
      selectEl.value = oldStatus;
      return;
    }
  }
  try {
    const res = await apiRequest(`/api/revenue/orders/${orderId}/status`, {
      method: 'PATCH',
      body: JSON.stringify({ status: newStatus })
    });
    if (res.success) {
      showToast(res.message, 'success');
      await loadOrders();
    }
  } catch (err) {
    selectEl.value = oldStatus;
    showToast('Không thể cập nhật trạng thái: ' + err.message, 'error');
  }
}

async function exportOrdersCsv() {
  if (!currentOrdersList || currentOrdersList.length === 0) {
    showToast('Không có dữ liệu đơn hàng để xuất!', 'warning');
    return;
  }
  const rows = [
    ['Mã Đơn', 'Sản Phẩm', 'Khách Hàng', 'SĐT', 'Kênh Bán', 'Thanh Toán', 'Thời Gian', 'Trạng Thái', 'Doanh Thu Thuần (VNĐ)'],
    ...currentOrdersList.map(o => [
      o.order_code || '',
      o.product_summary || '',
      o.customer_name || '',
      o.customer_phone || '',
      o.channel || '',
      o.payment_method || '',
      o.order_date || '',
      o.status || '',
      Number(o.net_amount || 0)
    ])
  ];
  try {
    await exportRowsToExcel('danh_sach_don_hang', 'Don Hang', rows);
    showToast('Đã xuất danh sách đơn hàng Excel (.xlsx)!', 'success');
  } catch (err) {
    showToast('Lỗi xuất Excel: ' + err.message, 'error');
  }
}

/* ==============================================================================
   MODAL TẠO ĐƠN HÀNG MỚI (TỰ NHẬP TINH GỌN, TRỰC TIẾP)
   ============================================================================== */

function openCreateOrderModal() {
  const modal = document.getElementById('create-order-modal');
  const nameInput = document.getElementById('modal-order-product-name');
  const priceInput = document.getElementById('modal-order-price');
  const qtyInput = document.getElementById('modal-order-qty');
  const discountInput = document.getElementById('modal-order-discount');
  const totalPreview = document.getElementById('modal-order-total-preview');

  if (!modal) return;

  // Reset form sạch sẽ để user tự nhập hoặc chọn từ kho
  const prodSelect = document.getElementById('modal-order-product-select');
  if (prodSelect) prodSelect.value = '';
  if (nameInput) { nameInput.readOnly = false; nameInput.value = ''; }
  if (priceInput) priceInput.value = '';
  if (qtyInput) qtyInput.value = '1';
  if (discountInput) discountInput.value = '0';
  if (totalPreview) totalPreview.textContent = '0 ₫';

  modal.style.display = 'flex';
  if (nameInput) nameInput.focus();
}

function closeCreateOrderModal() {
  const modal = document.getElementById('create-order-modal');
  if (modal) modal.style.display = 'none';
}

function updateModalProductPrice() {
  const priceInput = document.getElementById('modal-order-price');
  const qtyInput = document.getElementById('modal-order-qty');
  const discountInput = document.getElementById('modal-order-discount');
  const totalPreview = document.getElementById('modal-order-total-preview');
  if (!priceInput || !qtyInput || !totalPreview) return;

  const price = parseFloat(priceInput.value) || 0;
  const qty = parseInt(qtyInput.value) || 1;
  const discount = parseFloat(discountInput?.value) || 0;
  totalPreview.textContent = formatVND(Math.max(0, price * qty - discount));
}

async function handleCreateOrderSubmit() {
  const channel = document.getElementById('modal-order-channel').value;
  const customerId = parseInt(document.getElementById('modal-order-customer')?.value || '1', 10) || 1;
  const selectedProdId = parseInt(document.getElementById('modal-order-product-select')?.value || '0', 10);
  const productName = (document.getElementById('modal-order-product-name').value || '').trim();
  const unitPrice = parseFloat(document.getElementById('modal-order-price').value) || 0;
  const quantity = parseInt(document.getElementById('modal-order-qty').value) || 1;
  const discountAmount = parseFloat(document.getElementById('modal-order-discount')?.value) || 0;
  const paymentMethod = document.getElementById('modal-order-payment').value;

  if (!selectedProdId && !productName) {
    showToast('Vui lòng chọn sản phẩm trong kho hoặc nhập tên sản phẩm!', 'error');
    return;
  }

  if (unitPrice <= 0) {
    showToast('Vui lòng nhập đơn giá bán hợp lệ (> 0 VNĐ)!', 'error');
    return;
  }

  try {
    const itemPayload = selectedProdId > 0
      ? { productId: selectedProdId, unitPrice, quantity }
      : { productName, unitPrice, quantity };

    const payload = {
      channel,
      customerId,
      paymentMethod,
      discountAmount,
      items: [itemPayload]
    };

    const res = await apiRequest('/api/revenue/orders', {
      method: 'POST',
      body: JSON.stringify(payload)
    });

    if (res.success) {
      showToast(res.message, 'success');
      closeCreateOrderModal();
      await Promise.all([loadOrders(), loadProductsSelect()]);
    }
  } catch (err) {
    showToast('Lỗi khi tạo đơn hàng: ' + err.message, 'error');
  }
}
