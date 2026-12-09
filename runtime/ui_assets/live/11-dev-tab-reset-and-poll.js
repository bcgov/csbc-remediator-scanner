    // Reset
    const resetCard = card("Reset runtime data",
      "Deletes every task, node, edge, asset, anchor, evidence row and event in this engine's " +
      "data directory. It cannot be undone. Type RESET to enable the button.");
    const confirm = element("input");
    confirm.type = "text";
    confirm.placeholder = "RESET";
    confirm.autocomplete = "off";
    const resetOut = output();
    const resetButton = button("Reset now", async () => {
      await run(resetOut, () => call("POST", "/api/dev/reset", { confirm: confirm.value }));
      confirm.value = "";
      resetButton.disabled = true;
      openTask = null;
      detail.hidden = true;
      refresh();
      refreshInfo();
    });
    resetButton.disabled = true;
    confirm.addEventListener("input", () => { resetButton.disabled = confirm.value !== "RESET"; });
    resetCard.append(controls(confirm, resetButton), resetOut);

    // Reload
    const reloadCard = card("Reload page", "Re-reads the dashboard snapshot and this script from disk.");
    reloadCard.append(button("Reload", () => location.reload()));

    for (const item of [authCard, infoCard, healthCard, seedCard, connCard, subjectCard, labCard, sparkCard, tunnelCard, telemetryCard, manualCard, adminCard, rawCard, resetCard, reloadCard]) {
      item.classList.add("card-full");
      dev.append(item);
    }
    document.getElementById("main").append(dev);
    refreshInfo();

    // dashboard.js built its section list before this tab existed, so the tab switches itself.
    const show = () => {
      const active = location.hash === "#dev";
      dev.hidden = !active;
      if (!active) { link.removeAttribute("aria-current"); return; }
      for (const other of document.querySelectorAll("main > section")) {
        if (other !== dev) other.hidden = true;
      }
      for (const nav of document.querySelectorAll("nav a[data-view]")) {
        if (nav === link) nav.setAttribute("aria-current", "page");
        else nav.removeAttribute("aria-current");
      }
      h2.focus({ preventScroll: true });
    };
    window.addEventListener("hashchange", show);
    show();
  }

  let anyActive = false;
  let pendingKey = "";
  let refreshSeq = 0;
  async function poll() {
    await refresh();
    setTimeout(poll, anyActive ? 2000 : 5000);
  }
  if (token) { buildLaunchForm(); poll(); } else refresh();
  startDev();
})();
