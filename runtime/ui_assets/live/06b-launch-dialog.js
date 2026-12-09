
  // The launch form lives in a dialog opened by the "+ New task" button (id new-task-button).
  const launchDialog = document.createElement("dialog");
  launchDialog.className = "launch-dialog";
  launchDialog.setAttribute("aria-label", "Launch a task");
  const launchClose = button("Close", () => launchDialog.close());
  launchClose.className = "launch-dialog-close";
  launchDialog.append(launchClose, launch);
  document.body.append(launchDialog);
  launchDialog.addEventListener("click", (event) => { if (event.target === launchDialog) launchDialog.close(); });
  // Close once the form reports a started task.
  new MutationObserver(() => {
    const note = launch.querySelector("p.note:last-child");
    if (launchDialog.open && note && note.textContent.startsWith("Started task")) launchDialog.close();
  }).observe(launch, {childList: true, subtree: true, characterData: true});

  // Delegated: the button is recreated on every table redraw.
  document.addEventListener("click", (event) => {
    if (event.target.closest && event.target.closest("#new-task-button") && !launchDialog.open) launchDialog.showModal();
  });
