"""The "Own path" section: shown only when the task used a custom_path grant to go beyond
catalog tools. Every own-path task carries a non-empty closing summary (custom_path_grant
enforces that); this module only renders what is already there."""


def section(own_path, clean, cell):
    """own_path is None (never used) or {"steps": [str, ...], "summary": str}."""
    if not own_path:
        return ["This task used only catalog tools (scan_nmap, scan_zap, verify_candidate)."]
    lines = [f"- {cell(step)}" for step in own_path["steps"]]
    lines.append("")
    lines.append(f"Closing summary: {cell(own_path['summary'])}" if own_path["summary"]
                 else "Closing summary: not recorded (the task never reached its own close).")
    return lines
