/**
 * ==============================================================================
 * LOGIC QUẢN LÝ SẢN PHẨM & TỒN KHO (PRODUCTS JS)
 * ==============================================================================
 */

let allProducts = [];
let displayedProducts = [];
let editingProductId = null;
let stockTargetProductId = null;
let selectNewCategoryInProductModal = false;

document.addEventListener('DOMContentLoaded', async () => {
  // Chỉ Admin, Manager, Sales mới có quyền vào quản lý kho hàng. User (Khách hàng) tuyệt đối bị chặn!
  if (!checkPageRole(['admin', 'manager', 'sales', 'user'])) return;

  const user = getUser();
  const role = (user && user.role ? user.role : 'user').toLowerCase();

  // Nếu là Sales hoặc User/Khách Hàng, ẩn cột chi phí giá vốn (bảo mật tài chính) nhưng vẫn cho quản lý kho riêng
  if (role === 'sales' || role === 'user') {
    const invCard = document.getElementById('kpi-inventory-value-card');
    if (invCard) invCard.style.display = 'none';

    document.querySelectorAll('.cost-col').forEach(el => el.style.display = 'none');
  }

  await loadCategories();
  await loadProducts();

  const searchInput = document.getElementById('search-product');
  const catFilter = document.getElementById('filter-category');

  if (searchInput) {
    searchInput.addEventListener('input', filterAndRenderProducts);
  }
  if (catFilter) {
    catFilter.addEventListener('change', filterAndRenderProducts);
  }

  // Xử lý Form Thêm sản phẩm mới
  const addForm = document.getElementById('add-product-form');
  if (addForm) {
    addForm.addEventListener('submit', async (e) => {
      e.preventDefault();
      await handleAddProduct();
    });
  }

  const catForm = document.getElementById('add-category-form');
  if (catForm) {
    catForm.addEventListener('submit', async (e) => {
      e.preventDefault();
      await handleCreateCategory();
    });
  }

  const stockForm = document.getElementById('add-stock-form');
  if (stockForm) {
    stockForm.addEventListener('submit', async (e) => {
      e.preventDefault();
      await handleAddStock();
    });
  }
});

async function loadCategories() {
  const catSelect = document.getElementById('filter-category');
  const modalCatSelect = document.getElementById('modal-category');

  try {
    const res = await apiRequest('/api/products/categories');
    if (res.success && res.data) {
      const optionsHtml = res.data.map(c => `<option value="${c.id}">${c.name}</option>`).join('');
      
      if (catSelect) {
        catSelect.innerHTML = '<option value="All">Tất cả danh mục</option>' + optionsHtml;
      }
      if (modalCatSelect) {
        modalCatSelect.innerHTML = optionsHtml;
      }
    }
  } catch (err) {
    console.error('Lỗi tải danh mục:', err);
  }
}

async function loadProducts() {
  const tbody = document.getElementById('products-tbody');
  if (tbody) {
    tbody.innerHTML = '<tr><td colspan="7" style="text-align:center; padding:24px; color:var(--text-muted);"><i class="fa-solid fa-spinner fa-spin"></i> Đang tải dữ liệu sản phẩm từ SQL Server...</td></tr>';
  }

  try {
    const res = await apiRequest('/api/products/');
    if (res.success && res.data) {
      allProducts = res.data;
      updateProductSummaryCards(allProducts);
      filterAndRenderProducts();
    }
  } catch (err) {
    showToast('Lỗi khi tải sản phẩm: ' + err.message, 'error');
  }
}

function updateProductSummaryCards(products) {
  const totalCountEl = document.getElementById('summary-total-products');
  const totalStockEl = document.getElementById('summary-total-stock');
  const inventoryValueEl = document.getElementById('summary-inventory-value');

  if (totalCountEl) totalCountEl.textContent = `${products.length} Mặt Hàng`;
  
  const totalUnits = products.reduce((acc, p) => acc + (p.stock_quantity || 0), 0);
  if (totalStockEl) totalStockEl.textContent = `${totalUnits.toLocaleString('vi-VN')} Cái`;

  const totalValue = products.reduce((acc, p) => acc + ((p.cost_price || 0) * (p.stock_quantity || 0)), 0);
  if (inventoryValueEl) inventoryValueEl.textContent = formatVND(totalValue);
}

function filterAndRenderProducts() {
  const keyword = (document.getElementById('search-product')?.value || '').toLowerCase().trim();
  const catId = document.getElementById('filter-category')?.value || 'All';

  let filtered = allProducts.filter(p => {
    const matchName = p.name.toLowerCase().includes(keyword) || p.sku.toLowerCase().includes(keyword);
    const matchCat = catId === 'All' || p.category_id == catId;
    return matchName && matchCat;
  });

  renderProductsTable(filtered);
}

function renderProductsTable(products) {
  displayedProducts = products || [];
  const tbody = document.getElementById('products-tbody');
  if (!tbody) return;

  const user = getUser();
  const role = (user && user.role ? user.role : 'user').toLowerCase();
  const isStaff = (role === 'sales' || role === 'user');

  if (products.length === 0) {
    tbody.innerHTML = `<tr><td colspan="${isStaff ? 5 : 7}" style="text-align:center; padding:30px; color:var(--text-muted);">Không tìm thấy sản phẩm nào phù hợp.</td></tr>`;
    return;
  }

  tbody.innerHTML = products.map(p => {
    const isLowStock = p.stock_quantity <= 40;

    if (isStaff) {
      // Giao diện Nhân Viên / User: CHỈ THẤY GIÁ BÁN NIÊM YẾT VÀ TỒN KHO (Giá vốn & Biên lãi được bảo mật)
      return `
        <tr>
          <td style="font-weight:700; color:#2563eb !important; font-family:var(--font-body); font-size:13px;">
            ${escapeHtml(p.sku)}
          </td>
          <td>
            <div style="font-weight:700; color:#0f172a !important; font-size:14px; margin-bottom:2px;">${escapeHtml(p.name)}</div>
            <small style="color:#64748b !important; font-size:12px; font-weight:500;">${escapeHtml(p.category_name || 'Khác')}</small>
          </td>
          <td style="font-weight:700; color:#0f172a !important; font-size:14px;">${formatVND(p.selling_price)}</td>
          <td>
            <span class="badge-tag ${isLowStock ? 'badge-warning' : 'badge-success'}">
              ${p.stock_quantity} tồn kho
            </span>
          </td>
          <td>
            <div style="display:inline-flex; gap:6px; align-items:center;">
              <button type="button" class="btn btn-secondary" onclick="openAddStockModal(${Number(p.id)})" style="padding:4px 8px; font-size:11.5px;" title="Nhập thêm tồn kho">
                <i class="fa-solid fa-boxes-stacked" style="color:#16a34a;"></i> +Kho
              </button>
              <button type="button" class="btn btn-secondary" onclick="handleDeleteProduct(${Number(p.id)})" style="padding:4px 8px; font-size:11.5px;" title="Ngừng bán / Xóa">
                <i class="fa-solid fa-trash-can" style="color:#dc2626;"></i>
              </button>
              <a href="/frontend/ai/ai-copilot.html" class="link-highlight" style="font-size:12px; font-weight:600; color:#2563eb !important; margin-left:4px;">
                <i class="fa-solid fa-comments" style="color:#2563eb; margin-right:4px;"></i> ${role === 'sales' ? 'Tư vấn' : 'Hỏi AI'}
              </a>
            </div>
          </td>
        </tr>
      `;
    }

    // Giao diện Admin / Manager: Thấy toàn bộ Giá vốn (COGS), Biên lợi nhuận & Thao tác Sửa/Ẩn
    const margin = p.selling_price > 0 ? (((p.selling_price - p.cost_price) / p.selling_price) * 100).toFixed(1) : 0;
    return `
      <tr>
        <td style="font-weight:700; color:#2563eb !important; font-family:var(--font-body); font-size:13px;">
          ${escapeHtml(p.sku)}
        </td>
        <td>
          <div style="font-weight:700; color:#0f172a !important; font-size:14px; margin-bottom:2px;">${escapeHtml(p.name)}</div>
          <small style="color:#64748b !important; font-size:12px; font-weight:500;">${escapeHtml(p.category_name || 'Khác')}</small>
        </td>
        <td class="cost-col" style="font-weight:600; color:#334155 !important;">${formatVND(p.cost_price)}</td>
        <td style="font-weight:700; color:#0f172a !important; font-size:14px;">${formatVND(p.selling_price)}</td>
        <td class="cost-col">
          <span class="badge-tag ${margin > 50 ? 'badge-success' : 'badge-tag'}" style="font-weight:700;">
            ${margin}%
          </span>
        </td>
        <td>
          <span class="badge-tag ${isLowStock ? 'badge-warning' : 'badge-success'}">
            ${p.stock_quantity} tồn kho
          </span>
        </td>
        <td>
          <div style="display:inline-flex; gap:6px; align-items:center;">
            <button type="button" class="btn btn-secondary" onclick="openAddStockModal(${Number(p.id)})" style="padding:4px 8px; font-size:11.5px;" title="Nhập thêm tồn kho">
              <i class="fa-solid fa-boxes-stacked" style="color:#16a34a;"></i> +Kho
            </button>
            <button type="button" class="btn btn-secondary" onclick="openEditProductModal(${Number(p.id)})" style="padding:4px 8px; font-size:11.5px;" title="Sửa sản phẩm">
              <i class="fa-solid fa-pen-to-square" style="color:#2563eb;"></i>
            </button>
            <button type="button" class="btn btn-secondary" onclick="handleDeleteProduct(${Number(p.id)})" style="padding:4px 8px; font-size:11.5px;" title="Ngừng bán / Xóa">
              <i class="fa-solid fa-trash-can" style="color:#dc2626;"></i>
            </button>
            <a href="/frontend/ai/ai-strategy.html" class="link-highlight" style="font-size:12px; font-weight:600; color:#2563eb !important; margin-left:4px;">
              AI <i class="fa-solid fa-chart-simple"></i>
            </a>
          </div>
        </td>
      </tr>
    `;
  }).join('');
}

async function handleAddProduct() {
  const sku = document.getElementById('modal-sku').value.trim();
  const name = document.getElementById('modal-name').value.trim();
  const categoryId = parseInt(document.getElementById('modal-category').value);
  const costPrice = parseFloat(document.getElementById('modal-cost').value);
  const sellingPrice = parseFloat(document.getElementById('modal-price').value);
  const stockQuantity = parseInt(document.getElementById('modal-stock').value);

  if ((!editingProductId && !sku) || !name || isNaN(costPrice) || isNaN(sellingPrice) || isNaN(stockQuantity)) {
    showToast('Vui lòng điền đầy đủ và chính xác các trường thông tin!', 'warning');
    return;
  }

  try {
    const isEdit = editingProductId !== null;
    const url = isEdit ? `/api/products/${editingProductId}` : '/api/products/';
    const method = isEdit ? 'PUT' : 'POST';
    const body = isEdit
      ? { name, categoryId, costPrice, sellingPrice, stockQuantity, isActive: 1 }
      : { sku, name, categoryId, costPrice, sellingPrice, stockQuantity };

    const res = await apiRequest(url, { method, body: JSON.stringify(body) });

    if (res.success) {
      showToast(res.message || 'Lưu sản phẩm thành công!', 'success');
      closeAddModal();
      await loadProducts();
    }
  } catch (err) {
    showToast('Lỗi khi lưu sản phẩm: ' + err.message, 'error');
  }
}

function openAddModal() {
  editingProductId = null;
  const titleEl = document.getElementById('product-modal-title');
  if (titleEl) titleEl.innerHTML = '<i class="fa-solid fa-plus-circle" style="color:var(--accent-primary); margin-right:8px;"></i> Thêm Sản Phẩm Mới';
  const skuEl = document.getElementById('modal-sku');
  if (skuEl) { skuEl.value = ''; skuEl.disabled = false; }
  ['modal-name', 'modal-cost', 'modal-price', 'modal-stock'].forEach(id => {
    const el = document.getElementById(id);
    if (el) el.value = '';
  });
  const modal = document.getElementById('add-product-modal');
  if (modal) modal.style.display = 'flex';
}

function openEditProductModal(productId) {
  const prod = allProducts.find(p => Number(p.id) === Number(productId));
  if (!prod) return;
  editingProductId = Number(productId);
  const titleEl = document.getElementById('product-modal-title');
  if (titleEl) titleEl.innerHTML = `<i class="fa-solid fa-pen-to-square" style="color:var(--accent-primary); margin-right:8px;"></i> Sửa Sản Phẩm (${escapeHtml(prod.sku)})`;

  const skuEl = document.getElementById('modal-sku');
  if (skuEl) { skuEl.value = prod.sku || ''; skuEl.disabled = true; }
  document.getElementById('modal-name').value = prod.name || '';
  if (prod.category_id) document.getElementById('modal-category').value = String(prod.category_id);
  document.getElementById('modal-cost').value = prod.cost_price ?? 0;
  document.getElementById('modal-price').value = prod.base_price ?? prod.selling_price ?? 0;
  document.getElementById('modal-stock').value = prod.stock_quantity ?? 0;

  const modal = document.getElementById('add-product-modal');
  if (modal) modal.style.display = 'flex';
}

async function handleDeleteProduct(productId) {
  const prod = allProducts.find(p => Number(p.id) === Number(productId));
  const ok = await showConfirmModal({
    title: 'Xác Nhận Ngừng Kinh Doanh / Xóa',
    message: `Bạn có chắc muốn xóa/ẩn sản phẩm "${prod ? prod.name : '#' + productId}"? (Nếu đã có đơn hàng, sản phẩm sẽ chuyển sang trạng thái Ngừng bán để bảo toàn lịch sử đơn.)`,
    confirmText: 'Xác Nhận',
    type: 'danger'
  });
  if (!ok) return;

  try {
    const res = await apiRequest(`/api/products/${productId}`, { method: 'DELETE' });
    if (res.success) {
      showToast(res.message, 'success');
      await loadProducts();
    }
  } catch (err) {
    showToast('Lỗi khi xóa sản phẩm: ' + err.message, 'error');
  }
}

function closeAddModal() {
  editingProductId = null;
  const modal = document.getElementById('add-product-modal');
  if (modal) modal.style.display = 'none';
}

function openAddCategoryModal(fromProductModal = false) {
  selectNewCategoryInProductModal = !!fromProductModal;
  const nameEl = document.getElementById('cat-modal-name');
  const descEl = document.getElementById('cat-modal-desc');
  if (nameEl) nameEl.value = '';
  if (descEl) descEl.value = '';
  const modal = document.getElementById('add-category-modal');
  if (modal) modal.style.display = 'flex';
  if (nameEl) nameEl.focus();
}

function closeAddCategoryModal() {
  const modal = document.getElementById('add-category-modal');
  if (modal) modal.style.display = 'none';
}

async function handleCreateCategory() {
  const name = (document.getElementById('cat-modal-name')?.value || '').trim();
  const description = (document.getElementById('cat-modal-desc')?.value || '').trim();
  if (!name) {
    showToast('Vui lòng nhập tên danh mục!', 'warning');
    return;
  }
  try {
    const res = await apiRequest('/api/products/categories', {
      method: 'POST',
      body: JSON.stringify({ name, description })
    });
    if (res.success) {
      showToast(res.message || 'Đã thêm danh mục!', 'success');
      closeAddCategoryModal();
      await loadCategories();
      if (selectNewCategoryInProductModal && res.data && res.data.id) {
        const modalCat = document.getElementById('modal-category');
        if (modalCat) modalCat.value = String(res.data.id);
      }
    }
  } catch (err) {
    showToast('Lỗi thêm danh mục: ' + err.message, 'error');
  }
}

function openAddStockModal(productId) {
  const prod = allProducts.find(p => Number(p.id) === Number(productId));
  if (!prod) return;
  stockTargetProductId = Number(productId);
  const nameEl = document.getElementById('stock-modal-prod-name');
  const curEl = document.getElementById('stock-modal-current');
  const qtyEl = document.getElementById('stock-modal-qty');
  if (nameEl) nameEl.textContent = `${prod.name} (${prod.sku})`;
  if (curEl) curEl.textContent = `Tồn kho hiện tại: ${Number(prod.stock_quantity || 0).toLocaleString('vi-VN')}`;
  if (qtyEl) qtyEl.value = '';
  const modal = document.getElementById('add-stock-modal');
  if (modal) modal.style.display = 'flex';
  if (qtyEl) qtyEl.focus();
}

function closeAddStockModal() {
  stockTargetProductId = null;
  const modal = document.getElementById('add-stock-modal');
  if (modal) modal.style.display = 'none';
}

async function handleAddStock() {
  if (!stockTargetProductId) return;
  const addQuantity = parseInt(document.getElementById('stock-modal-qty')?.value || '0', 10);
  if (!Number.isInteger(addQuantity) || addQuantity <= 0) {
    showToast('Số lượng nhập thêm phải lớn hơn 0!', 'warning');
    return;
  }
  try {
    const res = await apiRequest(`/api/products/${stockTargetProductId}/stock`, {
      method: 'PATCH',
      body: JSON.stringify({ addQuantity })
    });
    if (res.success) {
      showToast(res.message || 'Đã nhập kho thành công!', 'success');
      closeAddStockModal();
      await loadProducts();
    }
  } catch (err) {
    showToast('Lỗi nhập kho: ' + err.message, 'error');
  }
}

async function exportProductsExcel() {
  const list = displayedProducts.length > 0 ? displayedProducts : allProducts;
  if (!list || list.length === 0) {
    showToast('Không có dữ liệu sản phẩm để xuất!', 'warning');
    return;
  }
  const user = getUser();
  const role = (user && user.role ? user.role : 'user').toLowerCase();
  const isStaff = (role === 'sales' || role === 'user');

  const rows = isStaff
    ? [
        ['Mã SKU', 'Tên Sản Phẩm', 'Danh Mục', 'Giá Bán (VNĐ)', 'Số Lượng Tồn'],
        ...list.map(p => [p.sku || '', p.name || '', p.category_name || 'Khác', Number(p.selling_price || 0), Number(p.stock_quantity || 0)])
      ]
    : [
        ['Mã SKU', 'Tên Sản Phẩm', 'Danh Mục', 'Giá Vốn (VNĐ)', 'Giá Bán (VNĐ)', 'Biên Lợi Nhuận (%)', 'Số Lượng Tồn'],
        ...list.map(p => {
          const margin = p.selling_price > 0 ? Number((((p.selling_price - p.cost_price) / p.selling_price) * 100).toFixed(1)) : 0;
          return [p.sku || '', p.name || '', p.category_name || 'Khác', Number(p.cost_price || 0), Number(p.selling_price || 0), margin, Number(p.stock_quantity || 0)];
        })
      ];

  try {
    await exportRowsToExcel('danh_sach_san_pham', 'Kho Hang', rows);
    showToast('Đã xuất danh sách sản phẩm Excel (.xlsx)!', 'success');
  } catch (err) {
    showToast('Lỗi xuất Excel: ' + err.message, 'error');
  }
}
