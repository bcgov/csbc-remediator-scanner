
  // "View report": fetch the report with the Bearer token and open it as a text/html blob. A plain
  // navigation cannot send the token, so the server returns one self-contained page (no script, no
  // sub-request); finding links are anchors inside it. The blob inherits this page's CSP, which
  // allows only the report's fixed stylesheet (see tools/task_report_html.py).
  async function openReport(taskId) {
    try {
      const data = await api("/api/reports/" + encodeURIComponent(taskId));
      if (data.state !== "ready") throw new Error("report is " + data.state + (data.error ? ": " + data.error : ""));
      const body = data.html || data.markdown || JSON.stringify(data.report || data, null, 2);
      const type = data.html ? "text/html;charset=utf-8" : "text/plain;charset=utf-8";
      window.open(URL.createObjectURL(new Blob([body], { type })), "_blank", "noopener");
    } catch (reportError) { window.alert("Could not open the report: " + reportError.message); }
  }
