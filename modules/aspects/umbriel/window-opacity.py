"""window-opacity (Mod+A): the focused app's opacity, round-robin 100 → 90 → 75 → 50%.

Per app (Umbriel's window rules can't single out one window), kept as window rules in
~/.local/state/umbriel/opacity.toml, which config.toml includes (optional) and Umbriel reloads on
change. An app without an entry is at 100%.
"""

import json
import os
import re
import subprocess
import tomllib

STEPS = [1.0, 0.9, 0.75, 0.5]
PATH = os.path.expanduser("~/.local/state/umbriel/opacity.toml")


def focused_app():
    out = subprocess.run(["umbriel", "focused-window", "--json"], capture_output=True, check=True, text=True)
    return json.loads(out.stdout)["app_id"]


def load():
    if not os.path.exists(PATH):
        return {}
    with open(PATH, "rb") as f:
        rules = tomllib.load(f).get("window_rule", [])
    # match.app_id is "^<escaped name>$"
    return {r["match"]["app_id"][1:-1].replace("\\", ""): r["opacity"] for r in rules}


def save(rules):
    lines = ["# Written by window-opacity (Mod+A): per-app opacity, round-robin.", ""]
    for name, opacity in sorted(rules.items()):
        pattern = re.escape(name).replace("\\", "\\\\")  # inside a TOML string
        lines += ["[[window_rule]]", f'match.app_id = "^{pattern}$"', f"opacity = {opacity}", ""]
    os.makedirs(os.path.dirname(PATH), exist_ok=True)
    with open(PATH, "w") as f:  # in place: Umbriel watches the file
        f.write("\n".join(lines))


def main():
    app = focused_app()
    rules = load()
    now = rules.get(app, 1.0)
    after = STEPS[(STEPS.index(now) + 1) % len(STEPS)] if now in STEPS else STEPS[0]
    rules[app] = after
    save(rules)
    subprocess.run(["noctalia", "msg", "osd-show", "contrast", f"{app} {round(after * 100)}%"])


if __name__ == "__main__":
    main()
