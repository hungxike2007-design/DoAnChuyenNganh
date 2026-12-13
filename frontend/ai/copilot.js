/**
 * ==============================================================================
 * LOGIC KHUNG CHAT TRỢ LÝ AI COPILOT (COPILOT CHAT JS)
 * ==============================================================================
 */

let chatHistory = [];
let busy = false;

function setBusy(value) {
  busy = value;
  document.querySelectorAll('#btn-clear-chat, #btn-send-message, .suggestion-pill').forEach(button => {
    button.disabled = value;
  });
}

function getStorageKey() {
  const user = getUser();
  const id = user ? (user.id || user.user_id || user.sub || user.email) : 'default';
  return `dacn_chat_history_${id}`;
}

function saveChatLocally() {
  try {
    localStorage.setItem(getStorageKey(), JSON.stringify(chatHistory));
  } catch (e) {
    console.warn('Không thể lưu localStorage:', e);
  }
}

function renderAllHistory(messages) {
  const messagesArea = document.getElementById('chat-messages');
  if (!messagesArea) return;

  messagesArea.replaceChildren();
  if (!messages?.length) {
    const intro = document.createElement('div');
    intro.className = 'chat-intro';
    intro.innerHTML = '<h2>Hỏi về dữ liệu kinh doanh</h2><p>Bạn có thể so sánh doanh thu giữa các kênh, tìm sản phẩm bán chạy hoặc kiểm tra hàng tồn kho.</p>';
    messagesArea.appendChild(intro);
  }

  chatHistory = [];
  if (Array.isArray(messages)) {
    messages.forEach(item => {
      appendMessage(item.sender, item.message);
      chatHistory.push({ sender: item.sender, message: item.message });
    });
  }
  messagesArea.scrollTop = messagesArea.scrollHeight;
}

document.addEventListener('DOMContentLoaded', async () => {
  if (!requireAuth()) return;

  renderAllHistory([]);
  setBusy(true);
  // 1. Phục hồi ngay lịch sử từ LocalStorage để không bị trễ khi chuyển tab
  try {
    const cached = localStorage.getItem(getStorageKey());
    if (cached) {
      const parsed = JSON.parse(cached);
      if (Array.isArray(parsed) && parsed.length > 0) {
        renderAllHistory(parsed);
      }
    }
  } catch (e) {
    console.warn('Lỗi đọc cache chat:', e);
  }

  // 2. Đồng bộ dữ liệu lịch sử chuẩn xác từ CSDL SQL Server theo tài khoản
  try {
    const res = await apiRequest('/api/ai/copilot/history');
    if (res.success && Array.isArray(res.data)) {
      renderAllHistory(res.data);
      saveChatLocally();
    }
  } catch (e) {
    console.warn('Chưa nạp được lịch sử từ máy chủ:', e);
  }

  setBusy(false);
  const chatInput = document.getElementById('chat-input');
  const sendBtn = document.getElementById('btn-send-message');
  const clearBtn = document.getElementById('btn-clear-chat');
  const suggestionPills = document.querySelectorAll('.suggestion-pill');

  if (sendBtn && chatInput) {
    sendBtn.addEventListener('click', sendMessage);
    chatInput.addEventListener('keydown', (e) => {
      if (e.key === 'Enter' && !e.isComposing) {
        sendMessage();
      }
    });
  }

  if (clearBtn) {
    clearBtn.addEventListener('click', async () => {
      const confirmed = await showConfirmModal({
        title: 'Xóa Lịch Sử Trò Chuyện',
        message: 'Bạn có chắc chắn muốn xóa toàn bộ lịch sử trò chuyện của tài khoản này không? Dữ liệu trò chuyện sẽ bị xóa hoàn toàn.',
        confirmText: 'Xác Nhận Xóa',
        cancelText: 'Hủy Bỏ',
        type: 'danger'
      });
      if (!confirmed || busy) return;
      setBusy(true);
      try {
        const res = await apiRequest('/api/ai/copilot/history', { method: 'DELETE' });
        if (!res.success) throw new Error('Không thể xóa lịch sử.');
        localStorage.removeItem(getStorageKey());
        renderAllHistory([]);
        showToast('Đã xóa lịch sử trò chuyện.', 'info');
      } catch (err) {
        showToast(err.message, 'error');
      } finally {
        setBusy(false);
      }
    });
  }

  suggestionPills.forEach(pill => {
    pill.addEventListener('click', () => {
      if (chatInput) {
        chatInput.value = pill.dataset.query;
        sendMessage();
      }
    });
  });

  // Tự động nhận câu hỏi từ tham số URL ?q=
  const urlParams = new URLSearchParams(window.location.search);
  const initialQ = urlParams.get('q');
  if (initialQ && chatInput) {
    chatInput.value = initialQ;
    setTimeout(() => {
      sendMessage();
    }, 350);
  }
});

async function sendMessage() {
  const chatInput = document.getElementById('chat-input');
  const messagesArea = document.getElementById('chat-messages');
  const query = chatInput.value.trim();

  if (!query || busy) return;
  setBusy(true);
  messagesArea.querySelector('.chat-intro')?.remove();

  // 1. Thêm tin nhắn của User
  appendMessage('user', query);
  chatInput.value = '';

  // 2. Thêm bong bóng loading của AI
  const loadingBubble = appendLoadingBubble();
  messagesArea.scrollTop = messagesArea.scrollHeight;

  try {
    const res = await apiRequest('/api/ai/copilot', {
      method: 'POST',
      body: JSON.stringify({
        message: query,
        history: chatHistory
      })
    });

    loadingBubble.remove();

    if (!res.success || !res.data?.reply) throw new Error('Không có nội dung trả lời.');
    if (res.data) {
      appendMessage('assistant', res.data.reply);
      chatHistory.push({ sender: 'user', message: query });
      chatHistory.push({ sender: 'assistant', message: res.data.reply });
      saveChatLocally();
    }
  } catch (err) {
    loadingBubble.remove();
    appendMessage('assistant', 'Không nhận được câu trả lời. ' + err.message);
    if (!chatInput.value) chatInput.value = query;
  } finally {
    setBusy(false);
  }

  messagesArea.scrollTop = messagesArea.scrollHeight;
}

function appendMessage(sender, text) {
  const messagesArea = document.getElementById('chat-messages');
  const bubble = document.createElement('div');
  bubble.className = `chat-bubble ${sender}`;

  const avatar = sender === 'user' ? '<i class="fa-solid fa-user"></i>' : '<i class="fa-solid fa-chart-simple"></i>';

  bubble.innerHTML = `
    <div class="chat-avatar">${avatar}</div>
    <div class="chat-content">${formatChatContent(text)}</div>
  `;

  messagesArea.appendChild(bubble);
  messagesArea.scrollTop = messagesArea.scrollHeight;
  return bubble;
}

function appendLoadingBubble() {
  const messagesArea = document.getElementById('chat-messages');
  const bubble = document.createElement('div');
  bubble.className = 'chat-bubble assistant';
  bubble.innerHTML = `
    <div class="chat-avatar"><i class="fa-solid fa-chart-simple"></i></div>
    <div class="chat-content" style="display:flex; align-items:center; gap:8px;">
      <i class="fa-solid fa-spinner fa-spin"></i>
      <span>Đang tra cứu dữ liệu…</span>
    </div>
  `;
  messagesArea.appendChild(bubble);
  return bubble;
}

function formatChatContent(text) {
  if (!text) return '';
  const escapeHTML = value => String(value).replace(/[&<>\"']/g, ch => ({
    '&': '&amp;', '<': '&lt;', '>': '&gt;', '\"': '&quot;', "'": '&#39;'
  }[ch]));
  return escapeHTML(text)
    .replace(/^#{1,6}[ \t]+/gm, '')
    .replace(/^---\s*$/gm, '')
    .replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>')
    .replace(/\*(.*?)\*/g, '<em>$1</em>')
    .replace(/(?:\r?\n){3,}/g, '\n\n').replace(/\n/g, '<br>');
}
