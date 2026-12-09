const STORAGE_KEY = "csbc-admin-theme";
const THEMES = Object.freeze({ LIGHT: "light", DARK: "dark" });
const LABELS = Object.freeze({ [THEMES.LIGHT]: "Dark mode", [THEMES.DARK]: "Light mode" });

function readSaved() {
  try { return localStorage.getItem(STORAGE_KEY); } catch (e) { return null; }
}

function save(theme) {
  try { localStorage.setItem(STORAGE_KEY, theme); } catch (e) { /* storage may be blocked */ }
}

export function initTheme(button) {
  const apply = (theme) => {
    document.documentElement.dataset.theme = theme;
    button.textContent = LABELS[theme];
  };
  apply(readSaved() === THEMES.LIGHT ? THEMES.LIGHT : THEMES.DARK);
  button.addEventListener("click", () => {
    const next = document.documentElement.dataset.theme === THEMES.DARK ? THEMES.LIGHT : THEMES.DARK;
    apply(next);
    save(next);
  });
}
