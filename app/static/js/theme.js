(() => {
  const btn = document.getElementById('theme-toggle');
  if (!btn) return;
  btn.onclick = () => {
    const root = document.documentElement;
    root.dataset.theme = root.dataset.theme === 'light' ? '' : 'light';
    try { localStorage.setItem('lg_theme', root.dataset.theme); } catch (e) {}
  };
})();
