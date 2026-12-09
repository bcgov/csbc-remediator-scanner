    // DEV standing accept (director order 2026-11-25): in the engine's memory only, OFF at every start.
    const standingBanner = element("p", "DEV STANDING ACCEPT ACTIVE: every scan and verification approval is automatic, also OpenShift passive scans in DEV " +
      "(dev-standing-accept). Layer changes are accepted in memory only. Admin acceptance is still the real one.");
    standingBanner.style.cssText = "background:#b00020;color:#fff;font-weight:bold;padding:8px;margin:0;text-align:center;" +
      "position:sticky;top:0;z-index:99";
    standingBanner.hidden = true;
    const standingDevSection = document.getElementById("dev");
    if (standingDevSection) standingDevSection.prepend(standingBanner);
    const standingOut = output();
    let standingOn = null;  // set only from the server answer; null = could not be read
    let standingAllowed = false;
    const standingToggle = button("Turn standing accept ON", async () => {
      await run(standingOut, () => call("POST", "/api/dev/standing-accept", { enabled: !standingOn }));
      refreshStanding();
    });
    const refreshStanding = async () => {
      try {
        const info = await call("GET", "/api/dev/info");
        standingOn = info.standing_accept === true;
        standingAllowed = info.standing_accept_allowed === true;
      } catch (error) { standingOn = null; }
      standingBanner.hidden = standingOn !== true || !standingDevSection;
      standingToggle.disabled = standingOn === null || !standingAllowed;
      standingToggle.textContent = standingOn ? "Turn standing accept OFF" : "Turn standing accept ON";
    };
    manualCard.append(element("p", "Standing accept (DEV only): approves every scan and verification for DEV-scannable " +
      "apps (also OpenShift passive scans in DEV) and accepts changed layers in memory. Off until you turn it on; resets to off when the engine restarts. " +
      "Only works with the default DEV data directory."), standingToggle, standingOut);
    refreshStanding();
    setInterval(refreshStanding, 15000);
