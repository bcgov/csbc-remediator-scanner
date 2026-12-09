# Stage 01: Triage

## Inputs
| Layer | File | Why |
|---|---|---|
| 3 | ../../governance/rules.md | Global rules |
| 3 | ../../governance/prompts/ste.md | Writing style |
| 3 | references/ | Notes on the envelope schema |
| 4 | ../00_discover/output/<app>/<run>/<discover-revision>/brief.md | Verified discovery for the selected run |
| 4 | ../00_discover/output/<app>/<run>/<discover-revision>/evidence/<finding-id>-original.md | Exact originals confirmed in that discovery |
| 4 | ../../knowledge/apps/<app>/discovered/<finding-id>.md | Durable provenance; not proof of a new scan |
| 3 | ../../knowledge/apps/<app>/index.md | Owner, residuals |

## Process
1. Read the available scope, evidence, and owner records. Ask only for missing
   facts that cannot be discovered, a conflict, a material decision, or a required
   permission (see governance/rules.md). Do not ask routine stage-acceptance questions.
2. Stop if the selected run's discovery is missing or unverified. The existence
   of `discovered/` does not prove this run was scanned. Existing-finding review
   may describe history, but cannot claim new confirmation or authorize remediation.
3. Read `data/github-dependency.json` if it exists. If it says the GitHub integration was unavailable, write "dependency counts unverified" in the brief.
4. List every finding: id, severity, component, location, title. Use
   only the confirmed originals from this run's discovery. Keep historical
   findings separate from new scan results.
5. Mark duplicates, informational, and optional findings. Do not drop them silently.
6. Order the remaining findings: severity first, then findings with the strongest available
   evidence and clearest scope.
7. Confirm the owner in memory. If none exists, stop and ask the user.
## Outputs
- output/<app>/<run>/<revision>/brief.md (finding table, dependency caveat, owner, source column)
- output/<app>/<run>/<revision>/summary.md (max 15 lines, excluding Handoff)
- Use ../../tools/stage-outputs.md for exclusive writes and exact input digests.
  Select the discovery revision explicitly. Do not write or fall back to legacy paths.

## Verify
- Every confirmed original in the selected discovery delivery appears in
  the table or in the skipped list with a reason.
- The owner is named. The finding order and its evidence-based reasons are recorded.
- Hand off per ../../CONTEXT.md. Stop if choosing a finding needs a material scope decision.
