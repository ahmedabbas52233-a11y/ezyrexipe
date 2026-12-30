// Runs before first paint to avoid a flash of the wrong theme or text size. Kept as a separate file
// (not inline) so the Content-Security-Policy can stay strict.
(function () {
  try {
    var prefs = JSON.parse(localStorage.getItem('ezyrexipe:v1:prefs') || '{}');
    var theme = prefs.theme || (window.matchMedia('(prefers-color-scheme: light)').matches ? 'light' : 'dark');
    var root = document.documentElement;
    root.setAttribute('data-theme', theme);
    root.setAttribute('data-text', prefs.textSize || 'standard');
    var colors = { light: '#fbf8f4', contrast: '#000000', dark: '#101018' };
    var meta = document.querySelector('meta[name="theme-color"]');
    if (meta) meta.setAttribute('content', colors[theme] || colors.dark);
  } catch (e) {
    /* defaults (dark, standard text) stay */
  }
})();
