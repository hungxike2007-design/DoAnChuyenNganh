(() => {
  const toolPages = {
    copilot: '/frontend/ai/ai-copilot.html',
    planner: '/frontend/ai/revenue-planner.html',
    strategy: '/frontend/ai/ai-strategy.html',
    marketing: '/frontend/ai/marketing-studio.html'
  };
  const frame = document.getElementById('ai-tool-frame');
  const buttons = [...document.querySelectorAll('.ai-tool')];
  let currentTool = 'copilot';

  let role = 'user';
  try { role = (getUser()?.role || 'user').toLowerCase(); } catch (_) {}
  const canUseStrategy = role === 'admin' || role === 'manager';
  const strategyButton = buttons.find(button => button.dataset.tool === 'strategy');
  if (strategyButton && !canUseStrategy) strategyButton.hidden = true;

  function activate(tool, updateUrl = true) {
    if (!toolPages[tool] || (tool === 'strategy' && !canUseStrategy)) tool = 'copilot';
    currentTool = tool;
    buttons.forEach(button => {
      const selected = button.dataset.tool === tool;
      button.classList.toggle('active', selected);
      button.setAttribute('aria-selected', String(selected));
    });
    frame.src = toolPages[tool];
    if (updateUrl) history.replaceState(null, '', `#${tool}`);
  }

  buttons.forEach(button => button.addEventListener('click', () => activate(button.dataset.tool)));
  frame.addEventListener('load', () => {
    try {
      const doc = frame.contentDocument;
      if (!doc || doc.getElementById('revenue-ai-embed-style')) return;
      const style = doc.createElement('style');
      style.id = 'revenue-ai-embed-style';
      style.textContent = '.sidebar{display:none!important}.main-wrapper{margin-left:0!important;width:100%!important;min-width:0!important;min-height:100vh!important}.app-layout{display:block!important;min-height:0!important}body{overflow-x:hidden!important}.top-navbar{padding-left:22px!important;padding-right:22px!important}';
      doc.head.appendChild(style);
      doc.addEventListener('click', event => {
        const link = event.target.closest('a[href]');
        if (!link) return;
        const match = Object.entries(toolPages).find(([, path]) => new URL(link.href).pathname === path);
        if (match) { event.preventDefault(); activate(match[0]); }
      });
    } catch (error) {
      console.warn('Không thể áp dụng chế độ nhúng cho công cụ AI.', error);
    }
  });

  const initialTool = location.hash.slice(1);
  activate(toolPages[initialTool] ? initialTool : currentTool, false);
})();
