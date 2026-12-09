(() => {
  const sections = [...document.querySelectorAll("main > section")];
  const links = [...document.querySelectorAll("nav a[data-view]")];
  const theme = document.getElementById("theme");
  document.documentElement.classList.add("enhanced");

  function showView(focus = false) {
    const id = location.hash.slice(1);
    if (id === "main" && focus) {
      document.getElementById("main").focus();
      return;
    }
    const current = sections.find((section) => section.id === id) || sections[0];
    for (const section of sections) section.hidden = section !== current;
    for (const link of links) {
      if (link.dataset.view === current.id) link.setAttribute("aria-current", "page");
      else link.removeAttribute("aria-current");
    }
    if (focus) {
      current.querySelector("h2").focus({ preventScroll: true });
      window.scrollTo(0, 0);
    }
  }

  window.addEventListener("hashchange", () => showView(true));
  showView();

  for (const section of sections.filter((item) => item.querySelector(".filters"))) {
    const search = section.querySelector('input[type="search"]');
    const app = section.querySelector("[data-app-filter]");
    const result = section.querySelector("[data-result-filter]");
    const rows = [...section.querySelectorAll("tr[data-record]")];
    const count = section.querySelector("[data-count]");
    const empty = section.querySelector(".filter-empty");
    function filter() {
      const query = search.value.trim().toLowerCase();
      let visible = 0;
      for (const row of rows) {
        row.hidden = !(row.textContent.toLowerCase().includes(query) &&
          (!app || !app.value || row.dataset.app === app.value) &&
          (!result || !result.value || row.dataset.result === result.value));
        if (!row.hidden) visible++;
      }
      count.textContent = `${visible} of ${rows.length} records shown`;
      empty.hidden = visible !== 0 || rows.length === 0;
    }
    for (const input of section.querySelectorAll(".filters input, .filters select")) {
      input.addEventListener("input", filter);
      input.addEventListener("change", filter);
    }
    section.querySelector("[data-clear]").addEventListener("click", () => {
      search.value = "";
      if (app) app.value = "";
      if (result) result.value = "";
      filter();
      search.focus();
    });
    filter();
  }

  function setTheme(light) {
    document.documentElement.dataset.theme = light ? "light" : "dark";
    theme.textContent = light ? "Dark theme" : "Light theme";
    theme.setAttribute("aria-label", `Switch to ${light ? "dark" : "light"} theme`);
  }
  setTheme(false);
  theme.addEventListener("click", () => setTheme(document.documentElement.dataset.theme !== "light"));

  let printState = null;
  window.addEventListener("beforeprint", () => {
    if (printState) return;
    printState = [...document.querySelectorAll("details")].map((detail) => [detail, detail.open]);
    for (const [detail] of printState) detail.open = true;
  });
  window.addEventListener("afterprint", () => {
    for (const [detail, wasOpen] of printState || []) detail.open = wasOpen;
    printState = null;
  });
  document.getElementById("print").addEventListener("click", () => window.print());
})();
