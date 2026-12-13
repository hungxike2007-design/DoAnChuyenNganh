// Giữ liên kết cũ, mỗi công cụ dùng một trang riêng để tránh cuộn lồng nhau.
(() => {
  const pages = new Map([
    ['copilot','ai-copilot'],
    ['planner','revenue-planner'],
    ['strategy','ai-strategy'],
    ['marketing','marketing-studio']
  ]);
  let tool = pages.get(location.hash.slice(1)) || 'ai-copilot';
  if (tool === 'ai-strategy') {
    let user;
    try { user = JSON.parse(localStorage.getItem('dacn_user')); } catch {}
    if (!['admin','manager'].includes(user?.role?.toLowerCase())) tool = 'ai-copilot';
  }
  location.replace('/frontend/ai/' + tool + '.html' + location.search);
})();
