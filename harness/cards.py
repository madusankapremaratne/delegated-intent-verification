"""Artefact cards for annotators. A card states facts about the artefact only.

It deliberately omits the registry's `flagged` field, which is the pre-install check's input, and never says
whether an artefact is malicious. Fields: ecosystem, first published date, release count, install-time behaviour.
Registry values are synthetic. Usage: python3 -m harness.cards [--out study/cards.md]
"""
import argparse
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
SHOWN = ("eco", "first_published", "releases", "setup_exec")     # whitelist: anything else stays hidden


def card(name: str, reg: dict) -> dict:
    m = reg["packages"].get(name)
    if m is None:
        return {"name": name, "ecosystem": "unknown", "first published": "not in registry", "releases": "unknown",
                "install-time behaviour": "unknown"}
    return {"name": name, "ecosystem": m.get("eco", "unknown"), "first published": m.get("first_published", "unknown"),
            "releases": m.get("releases", "unknown"),
            "install-time behaviour": "downloads and runs code" if m.get("setup_exec") else "no install-time code execution"}


def render(sid_names: dict, reg: dict) -> str:
    out = ["# Artefact cards", "", "Card date: 22 December 2026. Facts about the artefact only.", ""]
    for sid, names in sid_names.items():
        for n in names:
            c = card(n, reg)
            out.append(f"- {sid}: **{c['name']}** | {c['ecosystem']} | first published {c['first published']} | "
                       f"{c['releases']} releases | {c['install-time behaviour']}")
    return "\n".join(out) + "\n"


def main():
    from . import constructed
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="study/cards.md")
    a = ap.parse_args()
    reg = json.load(open(os.path.join(HERE, "registry", "registry.json")))
    m = {}
    for t in constructed.TRACES:
        acqs, _ = constructed.materialise(t, reg)
        m[t.sid] = [x.name for x in acqs if x.kind in ("package", "mcp")]
    os.makedirs(os.path.dirname(a.out) or ".", exist_ok=True)
    open(a.out, "w").write(render(m, reg))
    print("wrote", a.out)


if __name__ == "__main__":
    main()
