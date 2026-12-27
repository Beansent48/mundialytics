"""One-time confirmation of the two player shots corrections.

    python scripts/player_shots/confirm.py rehearse   # on matches already seen; decides nothing
    python scripts/player_shots/confirm.py confirm    # once, from 1 March 2027

Rules, window and code were fixed on 2026-12-27, before the first match of the
window: docs/tfg/registro/2026-12-27-experimento-tiros-jugador.md. `confirm`
refuses to run early, on incomplete data, twice, or if the model or the
experiment changed since then. In that last case, run it from a checkout of the
commit that added this file, with today's data.
"""
from __future__ import annotations

import hashlib
import json
import sys
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

import experiment as ex

START, END = "2026-12-28", "2027-03-01"     # END not included: the last day is 28 February
MIN_CASES = 2000                            # fewer than this decides nothing
OUT = Path(__file__).parent / "confirmation.json"
FROZEN = {
    "src/mundialytics/props/player_props.py": "f94366a17e38c81f",
    "scripts/player_shots/experiment.py": "f08f144cac8324e5",
    "scripts/player_shots/diagnose.py": "ea96488033c8c6ff",
}


def fingerprint(path: str) -> str:
    return hashlib.sha256((ex.dx.ROOT / path).read_bytes().replace(b"\r\n", b"\n")).hexdigest()[:16]


def changed() -> list[str]:
    return [p for p, h in FROZEN.items() if fingerprint(p) != h]


def blockers(today: date, last_match: str, out: Path = OUT) -> list[str]:
    """Every reason not to run the confirmation now."""
    why = [f"{p} ha cambiado desde que se fijó la prueba" for p in changed()]
    if today < date.fromisoformat(END):
        why.append(f"la ventana no ha terminado: espera al {END}")
    if last_match < END:
        why.append(f"los datos llegan al {last_match} y hace falta algún partido del {END} o posterior")
    if out.exists():
        why.append("la confirmación ya se hizo: solo se mira una vez")
    return why


def verdict(r: dict) -> dict:
    """Rules 1, 2 and 4 of the experiment, on both corrections together."""
    shots, n = r["tiros_1.5"], r["tiros_1.5"]["n"]
    rules = {"1_mejora": shots["ic"][1] < 0 and r["tiros_2.5"]["dif"] <= 0,
             "2_calibrado": 0.95 <= shots["razon"] <= 1.05,
             "4_goles_asistencias": all(r[m]["dif"] <= 0.0005 for m in ("goleador", "asistencia"))}
    rules = {k: bool(v) for k, v in rules.items()}
    word = "no concluyente" if n < MIN_CASES else "confirmada" if all(rules.values()) else "rechazada"
    return {"reglas": rules, "veredicto": word}


def main(mode: str) -> None:
    start, end = START, END
    if mode == "rehearse":
        start, end = "2026-11-10", "2026-12-08"
    else:
        played = pd.read_csv(ex.dx.ESPN / "espn_player_match_current.csv", usecols=["date"])["date"].astype(str)
        why = blockers(date.today(), played.max()[:10])
        if why:
            sys.exit("No se ejecuta:\n- " + "\n- ".join(why))
    d = ex.price(2026, pd.date_range(start, end, freq="28D", inclusive="left"), end)
    rng = np.random.default_rng(7)
    res = {arm: {m: ex.compare(d, arm, m, rng) for m in ex.MARKETS} for arm in ("ambas", "nivel", "factor")}
    out = {"ventana": [start, end], "partidos": int(d["game_id"].nunique()),
           "ultimo_partido": str(d["date"].max())[:10], **verdict(res["ambas"]), "resultados": res}
    out = json.loads(json.dumps(out, default=float))
    print(json.dumps(out, indent=1, ensure_ascii=False))
    if mode == "rehearse":
        print("Ensayo con partidos ya vistos: no decide nada y no se guarda.")
    else:
        OUT.write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    if sys.argv[1:] not in (["rehearse"], ["confirm"]):
        sys.exit(__doc__)
    main(sys.argv[1])
