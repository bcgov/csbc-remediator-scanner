    // Tunnel (DEV): start/stop the OpenShift tunnel (bin/projects/csbc_oc_tunnels.sh) and show 'OC live' / 'OC offline'
    const tunnelCard = card("Tunnel", "Starts or stops the local OpenShift tunnel. The click is audited under your name.");
    const tunnelChip = element("strong", "OC ?");
    const tunnelHint = element("p", "", "note");
    const tunnelName = element("input");
    tunnelName.type = "text"; tunnelName.placeholder = "your name"; tunnelName.autocomplete = "off";
    const tunnelOut = output();
    const refreshTunnel = async () => {
      try {
        const state = await call("GET", "/api/dev/tunnel");
        tunnelChip.textContent = state.status;
        tunnelHint.textContent = state.login_expired ? "Login expired: run oc login in WSL" : "";
      } catch (error) { tunnelChip.textContent = "Tunnel status unavailable: " + error.message; }
    };
    const tunnelAction = (action) => async () => {
      await run(tunnelOut, () => call("POST", "/api/dev/tunnel", { action, name: tunnelName.value, confirm: true }));
      setTimeout(refreshTunnel, 3000);
    };
    const tunnelLink = (text, href) => {
      const link = element("a", text); link.href = href; link.target = "_blank"; link.rel = "noopener noreferrer"; return link;
    };
    // The pasted token goes to the engine once and the field is cleared at once; it is never stored or shown
    const tokenInput = element("input");
    tokenInput.type = "password"; tokenInput.placeholder = "Paste your OpenShift token"; tokenInput.autocomplete = "off";
    const loginAction = async () => {
      const token = tokenInput.value; tokenInput.value = "";
      await run(tunnelOut, () => call("POST", "/api/dev/tunnel", { action: "login", token, name: tunnelName.value, confirm: true }));
      setTimeout(refreshTunnel, 3000);
    };
    tunnelCard.append(controls(tunnelChip, tunnelName, button("Activate tunnel", tunnelAction("start")),
      button("Stop tunnel", tunnelAction("stop")), button("Refresh", refreshTunnel)), tunnelHint,
    controls(tunnelLink("Get new token", "https://oauth-openshift.apps.cluster.example.com/oauth/token/request"),
      tunnelLink("OpenShift console", "https://console.apps.cluster.example.com/add/all-namespaces")),
    controls(tokenInput, button("Log in", loginAction)), tunnelOut);
    refreshTunnel();
