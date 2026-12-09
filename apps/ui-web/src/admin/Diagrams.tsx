import { Note } from "./Ui"

const DIAGRAMS: Record<string, string[]> = {
  Overview: ["architecture", "layer-database"], Verifications: ["layer-governance"], Identity: ["layer-identity"],
  Workflow: ["layer-workflow"], Knowledge: ["layer-knowledge"], Capabilities: ["layer-capabilities"], Governance: ["layer-governance"],
}

export const Diagrams = ({ tab }: { tab: string }) => (
  <div>
    {(DIAGRAMS[tab] || []).map((name) => (
      <div key={name}>
        <h3 className="font-bold">{name}</h3>
        <Note>Interactive: drag the background to pan, scroll to zoom.</Note>
        <iframe src={`/admin/diagrams/${name}.html?theme=dark`} sandbox="allow-scripts" loading="lazy" title={name}
          className="h-[70vh] min-h-[360px] w-full rounded border border-border bg-white" />
      </div>
    ))}
  </div>
)
