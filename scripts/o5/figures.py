"""Figures of chapter 9, drawn only from the JSON results in this folder.

    python scripts/o5/figures.py     # docs/tfg/figuras/o5-*.png
"""
import json
import os

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

HERE, OUT = os.path.dirname(os.path.abspath(__file__)), "docs/tfg/figuras/"
INK, SOFT, GRID, BLUE = "#191919", "#666666", "#e7e7e7", "#257de0"
plt.rcParams.update({"font.family": "sans-serif", "font.size": 10, "text.color": INK, "axes.edgecolor": GRID,
                     "xtick.color": SOFT, "ytick.color": INK, "axes.labelcolor": SOFT})
load = lambda n: json.load(open(os.path.join(HERE, n), encoding="utf-8"))  # noqa: E731
es = lambda v, k=2: f"{v:+.{k}f}".replace(".", ",").replace("-", "−")  # noqa: E731


def intervals(rows, title, name, threshold=True, xlabel="Diferencia de RPS × 1.000 (negativo = mejor)"):
    """rows: (label, n, mean, [lo, hi]); one dot and its 95% interval per row."""
    fig, ax = plt.subplots(figsize=(7.6, 0.62 * len(rows) + 1.5))
    for y, (label, n, m, ci) in enumerate(rows):
        ax.plot([1000 * ci[0], 1000 * ci[1]], [y, y], color=BLUE, lw=2, solid_capstyle="round", zorder=3)
        ax.plot(1000 * m, y, "o", ms=9, color=BLUE, mec="white", mew=2, zorder=4)
        ax.annotate(es(1000 * m), (1000 * m, y), xytext=(0, 9), textcoords="offset points", ha="center",
                    fontsize=9, zorder=6, bbox={"fc": "white", "ec": "none", "pad": 1})
    ax.axvline(0, color=SOFT, lw=1, zorder=2)
    if threshold:
        ax.axvline(-0.5, color=SOFT, lw=1.5, ls=(0, (6, 4)), zorder=2)
        ax.annotate("mínimo exigido −0,50", (-0.5, 1), xycoords=("data", "axes fraction"), xytext=(-4, 4),
                    textcoords="offset points", ha="right", fontsize=8.5, color=SOFT)
    ax.set_yticks(range(len(rows)), [f"{r[0]}\n" + f"{r[1]:,} partidos".replace(",", ".") for r in rows])
    ax.set_ylim(len(rows) - 0.5, -0.7)
    ax.grid(axis="x", color=GRID, lw=1)
    ax.set_axisbelow(True)
    ax.tick_params(length=0)
    for s in ("top", "right", "left"):
        ax.spines[s].set_visible(False)
    ax.set_xlabel(xlabel)
    ax.xaxis.set_major_formatter(lambda v, _: f"{v:g}".replace(".", ",").replace("-", "−"))
    ax.set_title(title, loc="left", fontsize=11.5, pad=22)
    fig.savefig(OUT + name, dpi=200, bbox_inches="tight", facecolor="white")
    plt.close(fig)


os.makedirs(OUT, exist_ok=True)
r = lambda a: load(f"result_{a}.json")  # noqa: E731
v1, v2 = load("validation_second.json"), load("validation_big5_20260801_20261227_age10.json")
pair = lambda v, p: (v["n"], v["pairs"][p]["d_rps"], v["pairs"][p]["ci95"])  # noqa: E731
row = lambda label, x: (label, x["n"], x["d_rps"], x["ci95"])  # noqa: E731
intervals([row("A. Expulsiones", r("reds")), row("Vida media de 730 días", r("hl730")), row("B. Fuerza dinámica", r("dynamic"))],
          "Seis temporadas de las cinco grandes ligas, motor completo", "o5-1-historico.png")
intervals([("B, segundas divisiones\n(solo capa de fuerza)", *pair(v1, "dyn-base")), ("730 días, segundas divisiones\n(solo capa de fuerza)", *pair(v1, "hl730-base")),
           ("B, 2026/27 ya jugado\n(motor completo)", *pair(v2, "dyn-base"))],
          "Validación de B en partidos no vistos", "o5-2-validacion.png")
e = load("explain.json")
q = {"1 least changed": "Clubes que menos han cambiado", "2": "Segundo cuarto", "3": "Tercer cuarto", "4 most changed": "Clubes que más han cambiado"}
intervals([row(lbl, e["by_drift"][k]) for k, lbl in q.items()],
          "Ganancia de B según cuánto se aparta un club de su historia", "o5-3-cambio.png", threshold=False)

fig, ax = plt.subplots(figsize=(7.2, 3.4))
xs, ys = [float(k) for k in e["by_step"]], [1000 * v for v in e["by_step"].values()]
ax.plot(xs, ys, color=BLUE, lw=2, marker="o", ms=7, mec="white", mew=1.5, solid_capstyle="round")
i = xs.index(0.02)
ax.plot(xs[i], ys[i], "o", ms=11, color=BLUE, mec=INK, mew=1.5, zorder=5)
ax.annotate(f"congelado: 0,02 ({es(ys[i])})", (xs[i], ys[i]), xytext=(0, -20), textcoords="offset points", ha="center", fontsize=9)
ax.axhline(0, color=SOFT, lw=1)
ax.set_ylim(min(ys) - 0.2, 0.08)
ax.set_xlabel("Paso de actualización")
ax.set_ylabel("Diferencia de RPS × 1.000")
for a in (ax.xaxis, ax.yaxis):
    a.set_major_formatter(lambda v, _: f"{v:g}".replace(".", ",").replace("-", "−"))
ax.grid(axis="y", color=GRID, lw=1)
ax.set_axisbelow(True)
ax.tick_params(length=0)
for s in ("top", "right", "left"):
    ax.spines[s].set_visible(False)
ax.set_title("La ganancia de B no depende de afinar el paso", loc="left", fontsize=11.5, pad=12)
fig.savefig(OUT + "o5-4-paso.png", dpi=200, bbox_inches="tight", facecolor="white")
