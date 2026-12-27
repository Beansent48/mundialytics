"""Figures of chapters 7 and 8, from the live log and the drift simulation.

    python scripts/tfg/figures.py     # docs/tfg/figuras/tfg-*.png and scripts/tfg/figures.json

Every number drawn is also in the JSON, with the last match date it covers.
"""
from __future__ import annotations

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

import score_live_track_record as live  # noqa: E402
from mundialytics.serving.deployments import DEPLOYMENTS  # noqa: E402
from mundialytics.serving.track_record import evaluate_log  # noqa: E402

HERE, OUT = Path(__file__).parent, live.ROOT / "docs/tfg/figuras"
INK, SOFT, GRID, BLUE = "#191919", "#666666", "#e7e7e7", "#257de0"
plt.rcParams.update({"font.family": "sans-serif", "font.size": 10, "text.color": INK, "axes.edgecolor": GRID,
                     "xtick.color": SOFT, "ytick.color": SOFT, "axes.labelcolor": SOFT})


def es(v: float, k: int = 4) -> str:
    return f"{v:.{k}f}".replace(".", ",")


def style(ax, axis="both"):
    ax.grid(axis=axis, color=GRID, lw=1)
    ax.set_axisbelow(True)
    ax.tick_params(length=0)
    for s in ax.spines.values():
        s.set_visible(False)


def save(fig, name):
    fig.savefig(OUT / name, dpi=200, bbox_inches="tight", facecolor="white")
    plt.close(fig)


def reliability(p: np.ndarray, y: np.ndarray, min_n: int = 20) -> tuple[list[dict], float]:
    """Ten bins with a Wilson 95% interval, and the ECE over all of them."""
    d = pd.DataFrame({"p": p, "y": y, "b": np.minimum((p * 10).astype(int), 9)})
    rows, ece = [], 0.0
    for b, g in d.groupby("b"):
        n, q = len(g), g["y"].mean()
        ece += abs(g["p"].mean() - q) * n / len(d)
        z2 = 1.96 ** 2
        mid, w = (q + z2 / (2 * n)) / (1 + z2 / n), 1.96 * np.sqrt(q * (1 - q) / n + z2 / (4 * n * n)) / (1 + z2 / n)
        rows.append({"bin": f"{b / 10:.1f}-{(b + 1) / 10:.1f}", "n": n, "predicho": round(float(g["p"].mean()), 4),
                     "observado": round(float(q), 4), "ic": [round(float(mid - w), 4), round(float(mid + w), 4)],
                     "dibujado": n >= min_n})
    return rows, round(float(ece), 4)


def main() -> None:
    settled, diag = live.load_settled()
    data = {"until": settled["fecha"].max(), "matches": len(settled)}

    y = np.concatenate([(settled["real"] == k).to_numpy(float) for k in ("1", "X", "2")])
    p = settled[["p_home", "p_draw", "p_away"]].to_numpy(float).T.ravel()
    ev = evaluate_log(pd.read_csv(live.FOUND, low_memory=False))
    ou = ev[(ev["season"] == diag["season"]) & (ev["mercado_id"] == "Goles") & (ev["ambito"] == "Total")
            & (pd.to_numeric(ev["linea"], errors="coerce") == 2.5)]
    happened = np.where(ou["lado"] == "OVER", ou["acierto"], 1 - ou["acierto"])
    fig, axes = plt.subplots(1, 2, figsize=(8.6, 4.3), sharey=True)
    for ax, key, title, (rows, ece), n in (
            (axes[0], "1x2", "Resultado (1X2)", reliability(p, y), len(settled)),
            (axes[1], "over25", "Más de 2,5 goles", reliability(ou["prob"].to_numpy(float), happened), len(ou))):
        data[key] = {"matches": n, "ece": ece, "bins": rows}
        style(ax)
        ax.plot([0, 1], [0, 1], color=SOFT, lw=1.2, ls=(0, (5, 4)), zorder=2)
        for r in rows:
            if r["dibujado"]:
                ax.plot([r["predicho"]] * 2, r["ic"], color=BLUE, lw=2, solid_capstyle="round", zorder=3)
                ax.plot(r["predicho"], r["observado"], "o", ms=8, color=BLUE, mec="white", mew=1.5, zorder=4)
        ax.set(xlim=(0, 1), ylim=(0, 1), xlabel="Probabilidad publicada", aspect="equal")
        ax.set_title(f"{title}\n{n} partidos, error de calibración {es(ece, 3)}", loc="left", fontsize=10.5)
        for f in (ax.xaxis, ax.yaxis):
            f.set_major_formatter(lambda v, _: f"{100 * v:.0f} %")
    axes[0].set_ylabel("Frecuencia observada")
    axes[1].annotate("calibración\nperfecta", (0.17, 0.17), xytext=(10, 0), textcoords="offset points", va="center",
                     fontsize=8.5, color=SOFT)
    save(fig, "tfg-1-calibracion-en-vivo.png")

    dom, eu = settled[~settled["is_europe"]], settled[settled["is_europe"]]
    dep = live.deployment_of(dom)
    names = ["Hasta v0.62", "v0.63: nivel de goles\ny afilado", "v0.75: peso del xG 0,70"]
    assert len(names) == len(DEPLOYMENTS), "a deployment was added: name it here"
    groups = [(n, dom[dep == i]) for i, n in enumerate(names)] + [("Todas las ligas", dom), ("Europa (otro motor)", eu)]
    fig, ax = plt.subplots(figsize=(8.2, 4.2))
    data["rps"] = []
    for i, (name, d) in enumerate(groups):
        r, (lo, hi) = d["rps"].mean(), live.bootstrap_ci(d["rps"].to_numpy())
        base = live.base_rate_reference(d)
        data["rps"].append({"grupo": name.replace("\n", " "), "n": len(d), "rps": round(r, 4), "ic": [round(lo, 4), round(hi, 4)],
                            "tasas_base": round(base, 4)})
        ax.plot([lo, hi], [i, i], color=BLUE, lw=2, solid_capstyle="round", zorder=3)
        ax.plot(r, i, "o", ms=9, color=BLUE, mec="white", mew=2, zorder=4)
        ax.annotate(es(r), (r, i), xytext=(0, 9), textcoords="offset points", ha="center", fontsize=9, zorder=6,
                    bbox={"fc": "white", "ec": "none", "pad": 1})
        ax.plot(base, i, "|", ms=15, mew=2, color=SOFT, zorder=5)
    ax.annotate("tasas base de\nesa muestra", (data["rps"][0]["tasas_base"], 0), xytext=(9, 0),
                textcoords="offset points", va="center", fontsize=8.5, color=SOFT)
    ax.axvline(live.BACKTEST_ENGINE, color=SOFT, lw=1.3, ls=(0, (6, 4)), zorder=2)
    ax.annotate(f"backtest {es(live.BACKTEST_ENGINE)}", (live.BACKTEST_ENGINE, 1), xycoords=("data", "axes fraction"),
                xytext=(0, 4), textcoords="offset points", ha="center", fontsize=8.5, color=SOFT)
    ax.set_yticks(range(len(groups)), [f"{n}\n{len(d)} partidos" for n, d in groups], color=INK)
    ax.set_ylim(len(groups) - 0.5, -0.6)
    style(ax, "x")
    ax.set_xlabel("RPS en vivo (menos es mejor) con intervalo del 95 %")
    ax.xaxis.set_major_formatter(lambda v, _: es(v, 2 if round(v, 2) == round(v, 4) else 3))
    save(fig, "tfg-2-rps-en-vivo.png")

    rule = json.loads((HERE / "drift_rule.json").read_text(encoding="utf-8"))
    seen = rule["detected_by_matches"]
    xs, ys = [0] + [int(k) for k in seen], [0.0] + list(seen.values())
    fig, ax = plt.subplots(figsize=(7.2, 3.4))
    style(ax)
    ax.plot(xs, ys, color=BLUE, lw=2, marker="o", ms=7, mec="white", mew=1.5, clip_on=False, zorder=4)
    ax.axhline(0.8, color=SOFT, lw=1.3, ls=(0, (6, 4)))
    ax.annotate("objetivo: 80 %", (xs[-1], 0.8), xytext=(0, -5), textcoords="offset points", ha="right", va="top",
                fontsize=8.5, color=SOFT)
    ax.annotate(f"{100 * seen['250']:.0f} % a los 250", (250, seen["250"]), xytext=(4, -14),
                textcoords="offset points", fontsize=9)
    ax.set(xlim=(0, xs[-1]), ylim=(0, 1.02), xlabel="Partidos jugados con el sesgo", ylabel="Veces que se detecta")
    ax.yaxis.set_major_formatter(lambda v, _: f"{100 * v:.0f} %")
    save(fig, "tfg-3-deteccion-deriva.png")
    (HERE / "figures.json").write_text(json.dumps(data, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(data, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
