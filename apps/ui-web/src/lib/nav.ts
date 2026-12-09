export type View = { id: string; label: string; index: string; icon: string }

const ICONS: Record<string, string> = {
  overview: '<rect x="3" y="3" width="7" height="7"/><rect x="14" y="3" width="7" height="7"/><rect x="3" y="14" width="7" height="7"/><rect x="14" y="14" width="7" height="7"/>',
  findings: '<path d="M12 3 3 20h18z"/><path d="M12 10v4M12 17v.5"/>',
  mission: '<circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="4"/>',
  evidence: '<path d="M6 3h9l3 3v15H6z"/><path d="M9 13l2 2 4-4"/>',
  connections: '<circle cx="6" cy="12" r="3"/><circle cx="18" cy="6" r="3"/><circle cx="18" cy="18" r="3"/><path d="M9 11l6-4M9 13l6 4"/>',
  knowledge: '<path d="M4 5a2 2 0 0 1 2-2h13v16H6a2 2 0 0 0-2 2z"/>',
  governance: '<path d="M12 3l8 3v6c0 5-4 8-8 9-4-1-8-4-8-9V6z"/>',
}

const mk = (id: string, label: string, n: number): View => ({ id, label, index: "0" + n, icon: ICONS[id] })

export const SECTIONS: [string, View[]][] = [
  ["Functions", [mk("overview", "Overview", 1), mk("findings", "Findings", 2), mk("mission", "Mission Control", 3), mk("evidence", "Evidence & Tests", 4)]],
  ["System", [mk("connections", "Agents & Connections", 5), mk("knowledge", "Knowledge Health", 6), mk("governance", "Governance Metrics", 7)]],
]

export const DEV: View = { id: "dev", label: "DEV", index: "99", icon: "" }
export const ALL = [...SECTIONS.flatMap(([, v]) => v), DEV]
