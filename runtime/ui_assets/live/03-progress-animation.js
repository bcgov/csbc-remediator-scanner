  const REDUCED = Boolean(window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches);
  const lastPct = new Map();  // task id -> last drawn width, so a change grows smoothly

  // Motion, all through the Web Animations API (allowed by the CSP) and off for reduced motion:
  // the fill glides to its new width, stripes slide while waiting for a human, and a running task
  // breathes. Loops start at time 0 so a redraw never restarts them (no visible jump).
  function animateBar(fill, task, fraction) {
    if (REDUCED || !fill.animate) return;
    const now = Math.round(fraction * 100);
    const prev = lastPct.get(task.id);
    if (TERMINAL_STATES.has(task.status)) lastPct.delete(task.id);
    else lastPct.set(task.id, now);
    if (prev !== undefined && prev !== now) {
      fill.animate([{ width: prev + "%" }, { width: now + "%" }],
        { duration: 700, easing: "cubic-bezier(.2,.8,.2,1)" });
    }
    let loop = null;
    if (task.status === "awaiting_approval") {
      loop = fill.animate([{ backgroundPosition: "0 0" }, { backgroundPosition: "24px 0" }],
        { duration: 900, iterations: Infinity });
    } else if (task.status === "running") {
      loop = fill.animate([{ opacity: 0.6 }, { opacity: 1 }, { opacity: 0.6 }],
        { duration: 1600, iterations: Infinity, easing: "ease-in-out" });
    }
    if (loop) loop.startTime = 0;
  }

  function ratio(used, max) {
    return max > 0 ? Math.min(1, Math.max(0, used / max)) : 0;
  }

  function track(fraction, color, height, striped) {
    const outer = document.createElement("div");
    outer.style.height = height + "px";
    outer.style.borderRadius = "999px";
    outer.style.background = "var(--raised)";
    outer.style.border = "1px solid var(--line)";
    outer.style.overflow = "hidden";
    const fill = document.createElement("div");
    fill.style.height = "100%";
    fill.style.width = Math.round(fraction * 100) + "%";
    fill.style.background = color;
    if (striped) {
      const dark = "rgba(12,20,34,.45)";
      fill.style.backgroundImage = "linear-gradient(135deg, " + dark + " 25%, transparent 25%, transparent 50%, " +
        dark + " 50%, " + dark + " 75%, transparent 75%, transparent)";
      fill.style.backgroundSize = "24px 24px";
    }
    outer.append(fill);
    return outer;
  }

  function seconds(total) {
    const whole = Math.max(0, Math.round(total));
    return Math.floor(whole / 60) + ":" + String(whole % 60).padStart(2, "0");
  }

  function cap(used, max) {  // cap 0 = unlimited (pending to limit): used count over the infinity sign
    return used + "/" + (max > 0 ? max : "\u221e");
  }

  function summary(task) {
    const pct = Math.round(Math.max(ratio(task.used_steps, task.max_steps),
      ratio(task.used_rounds, task.max_rounds)) * 100);
    const unlimited = !(task.max_steps > 0) && !(task.max_rounds > 0);
    return {
      pct,
      unlimited,
      text: "Round " + cap(task.used_rounds, task.max_rounds) + " \u00b7 Step " +
        cap(task.used_steps, task.max_steps),
    };
  }

  // One bar element with the progressbar semantics. A finished or waiting task fills the whole
  // bar in its own colour; a live task fills in proportion to the budget used.
  function budgetBar(task, height) {
    const state = STATE[task.status] || [task.status, "var(--muted)", "\u2022"];
    const { pct, text, unlimited } = summary(task);
    const terminal = TERMINAL_STATES.has(task.status);
    const waiting = task.status === "awaiting_approval";
    const fraction = terminal || waiting ? 1 : pct / 100;
    const bar = track(fraction, state[1], height, waiting);
    animateBar(bar.firstChild, task, fraction);
    bar.setAttribute("role", "progressbar");
    bar.setAttribute("aria-label", "Task progress");
    bar.setAttribute("aria-valuemin", "0");
    bar.setAttribute("aria-valuemax", "100");
    bar.setAttribute("aria-valuenow", String(terminal ? 100 : pct));
    bar.setAttribute("aria-valuetext", state[0] + ". " + text + ". " +
      (unlimited ? "No budget cap set (recorded for pattern analysis)." : pct + " percent of the budget used."));
    return bar;
  }

  function stateBadge(task) {
    const state = STATE[task.status] || [task.status, "var(--muted)", "\u2022"];
    const badge = element("span", state[2] + " " + state[0], "badge");
    badge.style.color = state[1];
    return badge;
  }

