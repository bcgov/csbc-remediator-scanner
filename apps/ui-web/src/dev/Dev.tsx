import { motion } from "motion/react"
import { useCallback } from "react"
import { call } from "@/lib/api"
import { Authorize, Admin, Lab, Raw, Reload, ResetAll } from "./Tools"
import { Connection, Info, Seed, Subject } from "./Basics"
import { Health } from "./Health"
import { Banner, usePoll } from "./Kit"
import { Manual } from "./Manual"
import { Telemetry } from "./Telemetry"
import { Spark, Tunnel } from "./Tunnels"

export function Dev() {
  const { v: info, reload } = usePoll(useCallback(() => call("GET", "/api/dev/info"), []), 15000)
  let health = () => {}
  const fx: string[] = info?.fixtures || []
  return (
    <section aria-labelledby="dev-title" className="space-y-4">
      <Banner show={info?.standing_accept === true}>DEV STANDING ACCEPT ACTIVE: every scan and verification approval is automatic, also OpenShift passive scans in DEV (dev-standing-accept). Layer changes are accepted in memory only. Admin acceptance is still the real one.</Banner>
      <div><h2 id="dev-title" className="text-xl font-bold">99 DEV</h2>
        <p className="text-sm text-muted-foreground">Developer tools for the local engine. Server started with --dev. Every action works only on this engine's own data directory. Nothing here touches git, GitHub, the lab container or any target.</p></div>
      {info && (
        <motion.div initial="hidden" animate="show" transition={{ staggerChildren: 0.06 }} className="space-y-4">
          <Authorize after={() => health()} />
          <Info out={JSON.stringify(info, null, 2)} reload={reload} />
          <Health reloadRef={(f) => { health = f }} />
          <Seed fixtures={fx} after={reload} />
          <Connection />
          <Subject />
          <Lab fixtures={fx} />
          <Spark />
          <Tunnel />
          <Telemetry />
          <Manual info={info} reload={reload} />
          <Admin />
          <Raw />
          <ResetAll after={reload} />
          <Reload />
        </motion.div>
      )}
    </section>
  )
}
