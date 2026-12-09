# CSBC Remediator Scanner: basic user guide

This guide tells you how to start the app, run a security scan, approve its steps and read the report. It also describes the Dev tab.

## 1. Start the engine

Run this command from the repository root:

```bash
CSBC_GARAGE=2 CSBC_REPOSITORY=<owner>/<repository> CSBC_ISSUE=1 python3 -u -m runtime serve --dev
```

- The engine prints a URL such as `http://127.0.0.1:43527/#token=...`. Open this URL in your browser.
- The token in the URL is your key to the API. Do not share it.
- Each restart gives a new port and a new token. After a restart, always open the new URL. The old page does not work.
- Only one engine can use the data directory at a time.
- To stop the engine, press `Ctrl+C` in its terminal.

Python changes need an engine restart. JavaScript changes in `runtime/ui_assets/live/` need only a browser refresh.

## 2. Run a scan (Mission tab)

1. Open the **Mission** tab.
2. Find the **Launch a task** card.
3. Set these fields:
   - **Source**: Local Docker.
   - **Application**: for example, Example API. The default is Synthetic lab.
   - **Planner**: Copilot or Local model. The default is Demo.
4. Select the check box "I confirm I am authorized to assess this application".
5. If you use Copilot, also select the consent check box. The task goal and graph go to GitHub Copilot.
6. Type your name.
7. Press **Launch**.

If the launch works, the card shows `Started task xxxxxxxx`. A new row appears in the task table.

If the card shows `Not started: ...`, read the message. Usually a check box or your name is missing.

## 3. Approve steps (human gate)

The agent chooses which checks to run. Nothing runs against a target without a human decision.

- **Scans (scan_zap, scan_nmap)** need a pre-approval. Press **Authorize all** in the Dev tab one time (see section 5). It pre-approves the scan tools for 7 days.
- **Verifications (verify_candidate)** need the owner to approve the exact request. The task stops with the status `awaiting_approval`. To approve it, use one of these:
  - **Dev → Manual approvals**: press **Approve this scope** or **Deny**.
  - **Admin web → Verifications tab**.

The Mission tab shows the waiting request, but it cannot approve it.

## 4. Read the report

1. Wait until the task status is `completed`.
2. In the task row, press **View report**.
3. The report opens in a new browser tab.

The report has these sections:

- **Summary**
- **Target and scope**
- **Findings**: one row for each finding, with the standard reference `CWE → CVE → CVSS → KEV`.
- **Detailed evidence and limitations**: one card for each confirmed finding.
- **Recommendations** (suggested, not applied)
- **Observations**
- **Other recorded checks**
- **Coverage limits**
- **Evidence and next review**
- **Verifiable pending work**
- **Own path**

The link on a finding ID (for example **F-01**) goes to the finding card in the same page. "Back to findings" goes back to the table.

The CVSS score comes from the CVSS v3.1 vector. The score and the rating (Low, Medium, High, Critical) are calculated by the `cvss` library, not by the agent.

The report files are also on disk in `ops/reports/<task_id>/`: `report.md`, `report.json` and `discovered/`. The canonical finding cards are in `knowledge/apps/<app>/discovered/<slug>.md`.

## 5. Dev tab

The Dev tab is available only when the engine starts with `--dev`. It is for the owner and for testing.

| Card | What it does |
|---|---|
| **Engine info** | Shows where the engine keeps its data and how much it holds. **Refresh info** reads it again. |
| **Seed demo tasks** | Runs the demo planner on a fixture. Local only. Nothing leaves the machine. |
| **Check connection** | Shows the status of the local pieces. Read-only. It restarts nothing. |
| **Verification subject** | Shows the repository and issue from `CSBC_REPOSITORY` and `CSBC_ISSUE`. |
| **Launch with a lab container** | Raw launch for development: a goal, a fixture and a lab container name. |
| **Admin web** | Opens the Admin web in a new tab, with one panel for each layer. The owner pre-accepts what the engine can use. |
| **Health** | One dot for each layer: healthy, not connected or a problem. **Refresh health** checks again. |
| **Manual approvals (testing only)** | Approve or deny a waiting step by hand. |
| **Lab auto-approval (DEV)** | When ON, it approves `verify_candidate` for the synthetic lab only. It does not cover other apps, such as Example API. |
| **Authorize all** | Type your name and press the button. It pre-approves the scan tools for the scannable apps for 7 days. It writes the same records and audit log as the Admin web. It does not accept layer files. |
| **Settings (DEV)** | Saves the settings in `settings.json` beside the data directory. |
| **Task budgets (DEV)** | Rounds (`max_rounds`), steps (`max_steps`) and seconds (`max_seconds`) for each task. |
| **Reset app state** | Restarts the lab container of the selected app (synthetic data only). Type `RESET` to enable the button. Not available while a task runs. |
| **Raw task JSON** | Paste a task ID to see the task and its graph as JSON. |
| **Reset runtime data** | Deletes all tasks, nodes, evidence and events in this engine. You cannot undo this. |
| **Reload** | Reads the dashboard and the live script from disk again. |

## 6. Common problems

| Problem | Solution |
|---|---|
| The page does not respond after a restart. | Open the new URL that the engine printed. The port and token changed. |
| Launch does nothing. | Read the text under the **Launch** button. Select the check box and type your name. |
| The task stays in `awaiting_approval`. | Approve the step in **Dev → Manual approvals** or in **Admin web → Verifications**. |
| The task is `blocked`. | Open **Raw task JSON** with the task ID and read the last event. A blocked task does not continue. Launch a new task. |
| An old report has no CWE or CVSS. | The report was made before this feature. Only new tasks have it. |
