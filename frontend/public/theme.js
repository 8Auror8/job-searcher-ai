// Runs before the first paint so that dark mode does not flash in white.
// It is a separate file because the CSP does not allow inline scripts.
(function () {
  var saved = null;
  try {
    saved = localStorage.getItem('theme');
  } catch {
    // Storage blocked: follow the system preference.
  }
  var dark = saved ? saved === 'dark' : matchMedia('(prefers-color-scheme: dark)').matches;
  document.documentElement.classList.toggle('dark', dark);
})();
