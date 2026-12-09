"""DEV: the first successful live run of a tool is its live validation (audit event)."""

from tools.toolbox import dev_parser
from tools.toolbox.catalog import load_catalog


def record_first_live(tool_id):
    try:
        from . import admin_write  # lazy: avoids an import cycle via health
        have = load_catalog().require(tool_id).parser_validation
        if dev_parser.promote(tool_id, have):
            admin_write.audit("parser_live_validated", "dev", {
                "tool": tool_id, "from": have, "to": "live_validated",
                "note": "first live run = live validation"})
    except Exception:  # promotion must never fail a finished scan
        pass
