#!/usr/bin/env python3
"""sdk_skin.py <skin folder> <params.json> [<extra.json>] -- the MPC Plugin SDK's skin features on one of our built skins:

  * pageData.replacementStrings: every option parameter (and any list in extra.json "steps": {"key": [names]}) becomes a
    discrete control, so the data wheel and the Q-Links step one choice at a time (SDK ui-reference 3.3) -- in place of the
    wrapper's nudge guessing, which the SDK host does not need.
  * ResetOnGestureEnd: buttons bound to a parameter listed in extra.json "momentary_touch" get the handle
    "ResetOnGestureEnd/Parameter N", so the MPC puts the parameter back to 0 when the finger lifts (ui-reference 7.2): a
    press arrives as 1 and the lift as 0.
Writes TUI.json in place (compact, key order kept)."""
import json, os, sys

def main():
    skin, params = sys.argv[1], sys.argv[2]
    extra = json.load(open(sys.argv[3])) if len(sys.argv) > 3 else {}
    P = json.load(open(params)); P = P["params"] if isinstance(P, dict) else P
    keys = [p["key"] for p in P]
    tui_p = os.path.join(skin, "Plugin Skins", "TUI.json")
    t = json.load(open(tui_p, encoding="utf-8"))
    pd = t["pageData"]
    rs = []
    steps = dict(extra.get("steps", {}))
    for i, p in enumerate(P):
        names = steps.get(p["key"]) or p.get("options")
        if names and len(names) > 1 and not p.get("momentary"):
            rs.append({"key": "Parameter %d" % i, "value": [str(n) for n in names]})
    touch = {"Parameter %d" % keys.index(k) for k in extra.get("momentary_touch", [])}
    n = [0]
    def walk(o):
        if isinstance(o, dict):
            m = o.get("handle remapping")
            if m and o.get("componentData", {}).get("type", "").startswith(("shTrig", "shBtn")):
                for e in m.get("map", []):
                    if e.get("value") in touch: e["value"] = "ResetOnGestureEnd/" + e["value"]; n[0] += 1
            for v in o.values(): walk(v)
        elif isinstance(o, list):
            for v in o: walk(v)
    walk(pd)
    out = {}
    for k in pd:   # replacementStrings goes after componentDefinitions (ui-reference 3.1)
        out[k] = pd[k]
        if k == "componentDefinitions" and rs: out["replacementStrings"] = rs
    t["pageData"] = out
    open(tui_p, "w", encoding="utf-8").write(json.dumps(t, separators=(",", ":"), ensure_ascii=False))
    print("sdk_skin: %d stepped parameters, %d touch buttons reset on lift" % (len(rs), n[0]))
    if len(touch) and n[0] < len(touch): raise SystemExit("sdk_skin: only %d of %d touch buttons found" % (n[0], len(touch)))

if __name__ == "__main__":
    main()
