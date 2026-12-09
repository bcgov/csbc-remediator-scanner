  // ---- Empty state: shown in place of the live card when no task is active ----
  function readyCard() {
    const box = element("div", undefined, "card"), head = element("div", undefined, "card-title");
    head.append(element("h3", "Ready to go \u00b7 no task running"));
    const labels = ["Steps", "Now", "Decisions", "Approval", "Result"];
    const rows = labels.map((label) => liveRow(label));
    const [steps, now, events, approvals, end] = rows.map((r) => r.body);
    const idleSteps = taskSteps({});
    for (const seg of idleSteps.querySelectorAll(".stepbar-seg")) {
      seg.dataset.state = "waiting";
      seg.removeAttribute("aria-current");
    }
    steps.append(idleSteps);
    now.append(element("span", "Idle"));
    events.append(element("strong", "Decisions 0"), element("div", "", "live-terminal"));
    events.lastChild.append(...terminalLog([], true));
    approvals.append(rowsTable(BLANK_SCOPE), emptyNote("Nothing to approve now"));
    end.append(emptyNote("\u2014"));
    box.append(head, ...rows.map((r) => r.row));
    return box;
  }

  // ---- Approval row with nothing pending: replace the disabled name field + Approve + Deny by a muted note ----
  function hideIdleApproval() {
    const buttons = document.querySelectorAll("button[disabled]");
    buttons.forEach((btn) => {
      if (btn.textContent.trim() !== "Approve this scope") return;
      const bar = btn.parentElement, body = bar && bar.parentElement;
      if (!body || bar.dataset.idle || !body.textContent.includes("No approval pending")) return;
      bar.dataset.idle = "1"; bar.style.display = "none";
      const note = element("p", "Nothing to approve now", "live-empty"); note.dataset.idleNote = "1";
      bar.after(note);
    });
  }
  const idleObserver = new MutationObserver(hideIdleApproval);
  idleObserver.observe(document.body, { childList: true, subtree: true });
  hideIdleApproval();

  // ---- Pending approval: badge in the card title + data-needs-approval on the card ----
  function markPendingApproval() {
    const cards = document.querySelectorAll(".card");
    cards.forEach((card) => {
      const pending = !!card.querySelector('input[aria-label="Approver name"]:not([disabled])');
      const title = card.querySelector(":scope > .card-title");
      const badge = title && title.querySelector("[data-approval-badge]");
      if (pending && title) {
        if (card.dataset.needsApproval !== "true") card.dataset.needsApproval = "true";
        if (!badge) {
          const tag = element("span", "Action needed: approve", "badge");
          tag.dataset.approvalBadge = "1";
          tag.style.cssText = "background:var(--gold);color:#0b1f33;font-weight:700;padding:.15rem .6rem;border-radius:999px;margin-left:.75rem;font-size:.8rem";
          title.append(tag);
        }
      } else {
        if (card.dataset.needsApproval) delete card.dataset.needsApproval;
        if (badge) badge.remove();
      }
    });
  }
  const approvalObserver = new MutationObserver(markPendingApproval);
  approvalObserver.observe(document.body, { childList: true, subtree: true, attributes: true, attributeFilter: ["disabled"] });
  markPendingApproval();
