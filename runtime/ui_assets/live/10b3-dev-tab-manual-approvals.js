    // Manual approvals (testing only): the user screen never shows Approve; pre-approvals come from Admin.
    const manualCard = card("Manual approvals (testing only)",
      "Approve or deny a waiting scan by hand while the Admin pre-approval flow is not built. " +
      "Not for normal use.");
    const manualBody = element("div");
    const refreshManual = async () => {
      manualBody.replaceChildren();
      const pending = await api("/api/approvals?status=pending");
      if (!pending.length) manualBody.append(element("p", "Nothing is waiting.", "note"));
      for (const item of pending) {
        manualBody.append(element("strong", item.tool + " (task " + String(item.task_id).slice(0, 8) + ")"),
          approvalControls(item, refreshManual));
      }
    };
    manualCard.append(button("Refresh", refreshManual), manualBody);
    refreshManual();

    // DEV lab auto-approval: in the engine's memory only, OFF at every start.
    const labBanner = element("p", "LAB AUTO-APPROVAL ACTIVE: verifications for csbc-lab-synthetic are approved " +
      "automatically as dev-lab-auto. Nothing else is.");
    labBanner.style.cssText = "background:#b00020;color:#fff;font-weight:bold;padding:8px;border-radius:4px";
    labBanner.hidden = true;
    const autoOut = output();
    let labOn = null;  // set only from the server answer; null = could not be read
    const labToggle = button("Turn lab auto-approval ON", async () => {
      await run(autoOut, () => call("POST", "/api/dev/lab-auto", { enabled: !labOn }));
      refreshLabAuto();
    });
    const refreshLabAuto = async () => {
      try {
        labOn = (await call("GET", "/api/dev/info")).lab_auto === true;
        labToggle.disabled = false;
      } catch (error) { labOn = null; }
      labBanner.hidden = labOn !== true;
      labToggle.disabled = labOn === null;
      labToggle.textContent = labOn ? "Turn lab auto-approval OFF" : "Turn lab auto-approval ON";
    };
    manualCard.prepend(labBanner);
    manualCard.append(element("p", "Lab auto-approval (DEV): approves verify_candidate for csbc-lab-synthetic " +
      "when it is created. Off until you turn it on; resets to off when the engine restarts."), labToggle, autoOut);
    refreshLabAuto();

