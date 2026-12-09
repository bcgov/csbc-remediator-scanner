---
type: decision
tags: [judge, local-model, cuda, control]
updated: 2026-10-15
status: proposed (owner approved the idea; runtime not approved or installed)
source: user confirmation (chat, 2026-10-15)
---
# Local judge for the cloud agent
- The owner wants a second, independent check of the cloud agent's decisions. A local model on the NVIDIA GPU (RTX 2000 Ada, 8 GB) would do it.
- The judge is read only. It advises. The owner approves.
- Exact checks come first (tests, git grep, diff paths). The judge covers only what a rule cannot check (see pipeline/06_recheck/references/judge-rubric.md).
- The judge is not used until it passes the calibration (judge-calibration.md). The owner sets the pass number.
- Open: no local runtime is installed. A runtime (Ollama, llama.cpp or vLLM) is a new third-party tool. Do not install it until the owner records acceptance here and the approvers allow it.
- Open: confirm that the model choice for a stage can be set (separate session for that stage).
- Known limit: an 8 GB GPU runs a small model. Your study found a local model weaker on reasoning findings. This is why the judge is advisory.
