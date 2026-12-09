"""DEV auto-approval switches: lab auto-approval (T-044) and standing accept (T-100). In memory, OFF at every start."""

from . import admin_write


class DevAutoRoutes:
    def _dev_auto(self, path, data):
        lab_auto = getattr(self.server.engine, "lab_auto", None)
        standing = path.endswith("standing-accept")
        if lab_auto is None or (standing and not lab_auto.standing_allowed):
            self._reject(404, "Not found.")
        elif type(data.get("enabled")) is not bool:
            self._reject(400, "enabled must be true or false.")
        elif standing:
            lab_auto.set_standing(data["enabled"])
            admin_write.audit("dev_standing_accept", "dev", {"enabled": lab_auto.standing})
            self._send_json(200, {"enabled": lab_auto.standing})
        else:
            lab_auto.set(data["enabled"])
            admin_write.audit("dev_lab_auto", "dev", {"enabled": lab_auto.enabled})
            self._send_json(200, {"enabled": lab_auto.enabled})
