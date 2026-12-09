(() => {
  // Shared by the connection cards: the token is in sessionStorage or still in the URL hash; wait for either.
  const read = () => {
    try { const stored = sessionStorage.getItem("csbc-token"); if (stored) return stored; } catch (error) { /* ignore */ }
    const match = /(?:^|[#&])token=([0-9a-f]+)/.exec(location.hash);
    return match ? match[1] : null;
  };
  window.ccToken = (waitMs) => new Promise((resolve) => {
    const end = Date.now() + waitMs;
    const tick = () => { const token = read(); if (token || Date.now() >= end) resolve(token); else setTimeout(tick, 250); };
    tick();
  });
})();
