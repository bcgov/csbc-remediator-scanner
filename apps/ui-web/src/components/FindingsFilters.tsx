import { Button } from "@/components/ui/button"

const sel = "h-9 rounded-md border border-border bg-field px-3 text-sm text-field-foreground"
type P = { q: string; setQ: (v: string) => void; app: string; setApp: (v: string) => void; res: string; setRes: (v: string) => void
  apps: string[]; results: string[]; clear: () => void }

export function FindingsFilters({ q, setQ, app, setApp, res, setRes, apps, results, clear }: P) {
  return (
    <div className="flex flex-wrap items-end gap-3">
      <label className="flex flex-col gap-1 text-sm font-bold">Search records
        <input type="search" value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search this view" autoComplete="off" className={sel + " w-64 font-normal"} />
      </label>
      <label className="flex flex-col gap-1 text-sm font-bold">Application
        <select value={app} onChange={(e) => setApp(e.target.value)} className={sel + " font-normal"}>
          <option value="">All applications</option>{apps.map((a) => <option key={a}>{a}</option>)}
        </select>
      </label>
      <label className="flex flex-col gap-1 text-sm font-bold">Recorded result
        <select value={res} onChange={(e) => setRes(e.target.value)} className={sel + " font-normal"}>
          <option value="">All results</option>{results.map((a) => <option key={a}>{a}</option>)}
        </select>
      </label>
      <Button variant="outline" size="sm" onClick={clear}>Clear filters</Button>
    </div>
  )
}
