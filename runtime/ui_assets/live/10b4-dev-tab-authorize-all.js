    // Authorize all (DEV shortcut): the Admin web's approvals in one click, so nobody goes page to page.
    const authCard = card("Authorize all",
      "One click for the owner. Type your name, press the button, and it pre-approves tools for the " +
      "scannable applications (7 days). It writes the same records and audit log as the Admin web. " +
      "It does not accept layer files: accept them one by one in the Admin web.");
    const authName = element("input");
    authName.type = "text"; authName.placeholder = "your name"; authName.autocomplete = "off";
    authName.maxLength = 64;
    const authOut = output();
    (async () => {  // prefill with the last approver on record, so the owner only presses the button
      try {
        const known = (await call("GET", "/api/admin/preapprovals")).entries || [];
        const last = known.map((entry) => entry.approver).filter(Boolean).pop();
        if (last && !authName.value) authName.value = last;
      } catch (error) { /* the name can still be typed by hand */ }
    })();
    authCard.append(controls(authName, button("Authorize all", async () => {
      await run(authOut, () => call("POST", "/api/dev/authorize-all", { name: authName.value.trim(), confirm: true }));
      refreshHealth();
    })), authOut);

