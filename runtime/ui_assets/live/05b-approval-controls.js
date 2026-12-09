  const APPROVER_OK = /^[A-Za-z0-9@_. -]{1,64}$/;

  // Manual decision controls. Used by the 99 DEV tab and, in DEV only, by the Mission Control approval card:
  // outside DEV the user screen shows pre-approvals made in Admin and never an Approve button.
  function approvalControls(item, onDone) {
    const box = element("div");
    const who = element("input");
    who.type = "text";
    who.placeholder = "Your name";
    who.style.minWidth = "16rem";
    who.autocomplete = "off";
    who.maxLength = 64;
    who.setAttribute("aria-label", "Approver name");
    try { who.value = sessionStorage.getItem("csbc-approver") || ""; } catch (error) { /* optional */ }
    const result = element("p", "", "note");
    const decide = async (decision) => {
      approve.disabled = deny.disabled = true;
      try {
        await call("POST", "/api/approvals/" + encodeURIComponent(item.id),
          { decision, approver: who.value.trim() });
        try { sessionStorage.setItem("csbc-approver", who.value.trim()); } catch (error) { /* optional */ }
        result.textContent = decision === "approve" ? "Approved. The scan will start." : "Denied. The task is blocked.";
      } catch (error) {
        result.textContent = "Not recorded: " + error.message;
        sync();
      }
      refresh();
      if (onDone) onDone();
    };
    const approve = button("Approve this scope", () => decide("approve"));
    const deny = button("Deny", () => decide("deny"));
    const sync = () => { approve.disabled = deny.disabled = !APPROVER_OK.test(who.value.trim()); };
    who.addEventListener("input", sync);
    sync();
    box.append(controls(who, approve, deny), result);
    return box;
  }

