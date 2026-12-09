---
type: decision
tags: [terminal, agent-runtime, model-provider]
updated: 2026-10-29
source: user confirmation
---
# Terminal agent provider selection
Use an interactive terminal launcher for CSBC Remediator Scanner.

At startup, offer GitHub Copilot's hosted models and a local OpenAI-compatible model endpoint. Use Copilot CLI for both options so the existing agent instructions and interactive tool approvals remain in effect.

For the local demo, use the Qwen model served by vLLM over the user's Tailscale network. Keep the endpoint and model in an ignored local configuration file. Do not commit credentials or automatically approve tool actions. Because Tailscale runs only in WSL, the launcher bridges Windows to the endpoint through a local WSL TCP forwarder (`qwen-bridge.py`, bound to 127.0.0.1:18000) when Windows cannot reach it directly.

The user may add LibreChat as a separate interface later. It is not part of this terminal change.

Related: [[../index.md]]
