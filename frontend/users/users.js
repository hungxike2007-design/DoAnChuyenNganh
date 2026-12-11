/**
 * ==============================================================================
 * LOGIC QUẢN TRỊ NGƯỜI DÙNG & PHÂN QUYỀN (CHỈ DÀNH CHO ADMIN)
 * ==============================================================================
 */

let adminUsers = [];
let editingStaffId = null;

document.addEventListener('DOMContentLoaded', async () => {
  // Chỉ tài khoản có Role = admin mới được truy cập!
  if (!checkPageRole(['admin'])) return;

  await loadUsersList();
});

async function loadUsersList() {
  const tbody = document.getElementById('users-tbody');
  const countBadge = document.getElementById('users-count-badge');

  if (tbody) {
    tbody.innerHTML = '<tr><td colspan="7" style="text-align:center; padding:24px; color:var(--text-muted);"><i class="fa-solid fa-spinner fa-spin"></i> Đang tải danh sách người dùng...</td></tr>';
  }

  try {
    const res = await apiRequest('/api/auth/users');
    if (res.success && res.data) {
      adminUsers = res.data;
      if (countBadge) countBadge.textContent = `${res.data.length} Tài Khoản`;
      const canManageStatus = res.status_management_available !== false;
      renderUsersTable(res.data, canManageStatus);
      if (!canManageStatus) {
        showToast('Để khóa hoặc mở tài khoản, hãy chạy migrations/003_add_users_is_active.sql trong SQL Server Management Studio.', 'warning');
      }
    }
  } catch (err) {
    if (countBadge) countBadge.textContent = 'Tải thất bại';
    if (tbody) {
      tbody.innerHTML = `<tr><td colspan="7" style="text-align:center; padding:24px; color:#b91c1c;">Không thể tải danh sách tài khoản. <button type="button" class="btn btn-secondary" onclick="loadUsersList()" style="margin-left:8px; padding:5px 10px;">Thử lại</button></td></tr>`;
    }
    showToast('Lỗi khi tải danh sách người dùng: ' + err.message, 'error');
  }
}

function renderUsersTable(users, canManageStatus = true) {
  const tbody = document.getElementById('users-tbody');
  if (!tbody) return;

  const currentAdmin = getUser();
  const currentAdminId = Number(currentAdmin?.id || currentAdmin?.sub || 0);

  tbody.innerHTML = users.map((u, idx) => {
    const roleColors = {
      'admin': { bg: 'rgba(79, 70, 229, 0.15)', color: '#818cf8', border: 'rgba(79, 70, 229, 0.3)' },
      'manager': { bg: 'rgba(37, 99, 235, 0.15)', color: '#60a5fa', border: 'rgba(37, 99, 235, 0.3)' },
      'sales': { bg: 'rgba(16, 185, 129, 0.15)', color: '#34d399', border: 'rgba(16, 185, 129, 0.3)' },
      'user': { bg: 'rgba(2, 132, 199, 0.15)', color: '#38bdf8', border: 'rgba(2, 132, 199, 0.3)' }
    };
    const rc = roleColors[u.role] || roleColors['user'];
    const isActive = u.is_active !== false && Number(u.is_active) !== 0;
    const isSelf = Number(u.id) === currentAdminId;

    return `
      <tr style="${isActive ? '' : 'opacity:0.68; background:#fef2f2;'}">
        <td style="font-weight:700; color:var(--text-secondary); text-align:center;">#${idx + 1}</td>
        <td>
          <div style="display:flex; align-items:center; gap:10px;">
            <div style="width:34px; height:34px; border-radius:50%; background:${rc.bg}; color:${rc.color}; display:flex; align-items:center; justify-content:center; font-weight:700; border:1px solid ${rc.border};">
              ${escapeHtml((u.full_name || 'U').charAt(0).toUpperCase())}
            </div>
            <div>
              <div style="font-weight:700; color:var(--text-primary);">${escapeHtml(u.full_name)} ${isActive ? '' : '<span style="font-size:10.5px; padding:1px 6px; border-radius:999px; background:#fee2e2; color:#dc2626; margin-left:4px;">Đã khóa</span>'}</div>
              <small style="color:var(--text-muted);">${escapeHtml(u.email)}</small>
            </div>
          </div>
        </td>
        <td>
          <span style="display:inline-block; padding:3px 9px; border-radius:20px; font-size:11.5px; font-weight:700; background:${rc.bg}; color:${rc.color}; border:1px solid ${rc.border};">
            ${u.role.toUpperCase()}
          </span>
        </td>
        <td style="font-weight:700; text-align:center; color:var(--text-primary); font-size:13px;">
          ${u.total_orders || 0} đơn
        </td>
        <td style="font-weight:800; color:var(--accent-emerald); font-size:13.5px;">
          ${formatVND(u.total_revenue || 0)}
        </td>
        <td style="color:var(--text-secondary); font-size:12.5px;">
          ${u.created_at || 'N/A'}
        </td>
        <td>
          <div style="display:flex; align-items:center; gap:8px;">
            <button type="button" class="btn btn-secondary" onclick="editStaffProfile(${Number(u.id)})" style="padding:5px 9px;font-size:12px;" title="Sửa hồ sơ nhân viên"><i class="fa-solid fa-pen"></i> Hồ sơ</button>
            <select onchange="updateUserRole(${u.id}, this.value)" style="background:#ffffff; color:#0f172a; border:1px solid #cbd5e1; padding:6px 10px; border-radius:6px; font-size:12px; cursor:pointer;">
              <option value="admin" ${u.role === 'admin' ? 'selected' : ''}>Quản Trị Viên (Admin)</option>
              <option value="manager" ${u.role === 'manager' ? 'selected' : ''}>Quản Lý (Manager)</option>
              <option value="sales" ${u.role === 'sales' ? 'selected' : ''}>Nhân Viên Bán Hàng (Sales)</option>
              <option value="user" ${u.role === 'user' ? 'selected' : ''}>Người Dùng (User)</option>
            </select>
            ${isSelf || !canManageStatus ? '' : `
              <button type="button" class="btn btn-secondary" onclick="toggleUserStatus(${Number(u.id)}, ${isActive ? 'false' : 'true'})"
                      style="padding:5px 10px; font-size:12px; ${isActive ? 'color:#dc2626; border-color:#fecaca; background:#fef2f2;' : 'color:#16a34a; border-color:#bbf7d0; background:#f0fdf4;'}"
                      title="${isActive ? 'Khóa tài khoản' : 'Mở khóa tài khoản'}">
                <i class="fa-solid ${isActive ? 'fa-lock' : 'fa-unlock'}"></i> ${isActive ? 'Khóa' : 'Mở'}
              </button>
            `}
          </div>
        </td>
      </tr>
    `;
  }).join('');
}

async function toggleUserStatus(userId, nextActive) {
  const ok = await showConfirmModal({
    title: nextActive ? 'Mở Khóa Tài Khoản' : 'Khóa Tài Khoản',
    message: nextActive ? 'Cho phép tài khoản này đăng nhập trở lại?' : 'Tài khoản bị khóa sẽ không thể đăng nhập cho đến khi được mở lại.',
    confirmText: nextActive ? 'Mở Khóa' : 'Khóa Tài Khoản',
    type: nextActive ? 'info' : 'danger'
  });
  if (!ok) return;
  try {
    const res = await apiRequest(`/api/auth/users/${userId}/status`, {
      method: 'PUT',
      body: JSON.stringify({ isActive: Boolean(nextActive) })
    });
    if (res.success) {
      showToast(res.message, 'success');
      await loadUsersList();
    }
  } catch (err) {
    showToast('Lỗi cập nhật trạng thái: ' + err.message, 'error');
  }
}

async function updateUserRole(userId, newRole) {
  try {
    const res = await apiRequest(`/api/auth/users/${userId}/role`, {
      method: 'PUT',
      body: JSON.stringify({ role: newRole })
    });

    if (res.success) {
      showToast(res.message, 'success');
      await loadUsersList();
    }
  } catch (err) {
    showToast('Lỗi cập nhật vai trò: ' + err.message, 'error');
  }
}

function switchAdminTab(tab) {
  const showingAudit = tab === 'audit';
  document.getElementById('users-panel').style.display = showingAudit ? 'none' : '';
  document.getElementById('audit-panel').style.display = showingAudit ? '' : 'none';
  document.getElementById('tab-users').className = `btn ${showingAudit ? 'btn-secondary' : 'btn-primary'}`;
  document.getElementById('tab-audit').className = `btn ${showingAudit ? 'btn-primary' : 'btn-secondary'}`;
  if (showingAudit) loadAuditLogs();
}

function auditEscape(value) {
  return String(value ?? '').replace(/[&<>"']/g, char => ({
    '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'
  })[char]);
}

async function loadAuditLogs() {
  const tbody = document.getElementById('audit-tbody');
  const params = new URLSearchParams({ limit: '100' });
  const action = document.getElementById('audit-action').value;
  const search = document.getElementById('audit-search').value.trim();
  const fromDate = document.getElementById('audit-from').value;
  const toDate = document.getElementById('audit-to').value;
  if (action !== 'ALL') params.set('action', action);
  if (search) params.set('search', search);
  if (fromDate) params.set('from_date', fromDate);
  if (toDate) params.set('to_date', toDate);

  tbody.innerHTML = '<tr><td colspan="5">Đang tải nhật ký...</td></tr>';
  try {
    const res = await apiRequest(`/api/audit/logs?${params}`);
    const actions = { UPDATE_PRICE: 'Sửa giá B2B', UPDATE_OPEX: 'Sửa chi phí P&L', CHANGE_ROLE: 'Phân quyền', IMPORT_EXCEL: 'Import Excel' };
    if (!res.success || !res.data.length) {
      tbody.innerHTML = '<tr><td colspan="5" style="text-align:center;padding:24px;">Không có nhật ký phù hợp.</td></tr>';
      return;
    }
    tbody.innerHTML = res.data.map(log => `
      <tr>
        <td>${auditEscape(new Date(log.created_at).toLocaleString('vi-VN'))}</td>
        <td>${auditEscape(log.user_email)} <small>${auditEscape(log.user_role)}</small></td>
        <td>${auditEscape(actions[log.action] || log.action)}</td>
        <td>${auditEscape(log.target_table)}: ${auditEscape(log.target_id)}</td>
        <td><button class="btn btn-secondary" type="button" onclick="openAuditDetail(${Number(log.id)})">Xem chi tiết</button></td>
      </tr>`).join('');
  } catch (err) {
    tbody.innerHTML = `<tr><td colspan="5" style="color:#dc2626;">${auditEscape(err.message)}</td></tr>`;
  }
}

async function openAuditDetail(id) {
  try {
    const res = await apiRequest(`/api/audit/logs/${id}`);
    if (!res.success) return;
    const log = res.data;
    const pretty = value => {
      try { return JSON.stringify(value ? JSON.parse(value) : null, null, 2); }
      catch { return value || '—'; }
    };
    document.getElementById('audit-detail-body').innerHTML = `
      <p><strong>${auditEscape(log.action)}</strong> · ${auditEscape(log.target_table)}: ${auditEscape(log.target_id)}</p>
      <p>Người thực hiện: ${auditEscape(log.user_email)} (${auditEscape(log.user_role)})<br>Thời gian: ${auditEscape(new Date(log.created_at).toLocaleString('vi-VN'))}</p>
      <div style="display:grid;grid-template-columns:1fr 1fr;gap:12px;">
        <section><h4>Giá trị cũ</h4><pre style="white-space:pre-wrap;background:#fff1f2;padding:12px;">${auditEscape(pretty(log.old_value))}</pre></section>
        <section><h4>Giá trị mới</h4><pre style="white-space:pre-wrap;background:#f0fdf4;padding:12px;">${auditEscape(pretty(log.new_value))}</pre></section>
      </div>
      <p>IP: ${auditEscape(log.ip_address || '—')}<br>Thiết bị: ${auditEscape(log.user_agent || '—')}</p>`;
    document.getElementById('audit-detail-modal').style.display = 'flex';
  } catch (err) {
    showToast('Không thể tải chi tiết audit: ' + err.message, 'error');
  }
}

function closeAuditDetail() {
  document.getElementById('audit-detail-modal').style.display = 'none';
}

function openCreateUserModal() {
  editingStaffId = null;
  ['new-user-name', 'new-user-email', 'new-user-password'].forEach(id => {
    const el = document.getElementById(id);
    if (el) el.value = '';
  });
  document.getElementById('user-modal-title').textContent = 'Tạo Tài Khoản Nội Bộ';
  document.getElementById('new-user-password-wrap').style.display = '';
  document.getElementById('new-user-password').required = true;
  document.getElementById('new-user-role-wrap').style.display = '';
  document.getElementById('user-modal-submit').textContent = 'Tạo Tài Khoản';
  document.getElementById('new-user-role').value = 'sales';
  document.getElementById('create-user-modal').style.display = 'flex';
}

function editStaffProfile(userId) {
  const user=adminUsers.find(u=>Number(u.id)===Number(userId));
  if(!user)return;
  editingStaffId=Number(user.id);
  document.getElementById('new-user-name').value=user.full_name||'';
  document.getElementById('new-user-email').value=user.email||'';
  document.getElementById('new-user-password').value='';
  document.getElementById('new-user-password').required=false;
  document.getElementById('new-user-password-wrap').style.display='none';
  document.getElementById('new-user-role-wrap').style.display='none';
  document.getElementById('user-modal-title').textContent='Cập nhật hồ sơ nhân viên';
  document.getElementById('user-modal-submit').textContent='Lưu hồ sơ';
  document.getElementById('create-user-modal').style.display='flex';
}

function closeCreateUserModal() {
  document.getElementById('create-user-modal').style.display = 'none';
}

async function handleCreateUser() {
  const fullName = document.getElementById('new-user-name').value.trim();
  const email = document.getElementById('new-user-email').value.trim();
  const password = document.getElementById('new-user-password').value;
  const role = document.getElementById('new-user-role').value;
  try {
    if(editingStaffId){
      const res=await apiRequest(`/api/auth/users/${editingStaffId}`,{method:'PUT',body:JSON.stringify({fullName,email})});
      if(res.success){showToast(res.message,'success');closeCreateUserModal();await loadUsersList();}
      return;
    }
    const res = await apiRequest('/api/auth/users', {
      method: 'POST',
      body: JSON.stringify({ fullName, email, password, role })
    });
    if (res.success) {
      showToast(res.message, 'success');
      closeCreateUserModal();
      await loadUsersList();
    }
  } catch (err) {
    showToast('Lỗi tạo tài khoản: ' + err.message, 'error');
  }
}
