"""Figures for the 10/130 standard vs Al/Ge co-doped SBS comparison."""
import json
import math
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

UP = Path(__file__).resolve().parent  # tools/ (reports live here)
OUT = Path(sys.argv[1] if len(sys.argv) > 1 else ".")
OUT.mkdir(parents=True, exist_ok=True)

BLUE, ORANGE, AQUA = "#257de0", "#f47230", "#00b894"
INK, INK2, GRID = "#1f1f1f", "#6b6b6b", "#e7e7e7"
RAMP = ["#84b9f3", "#519ced", "#257de0", "#1b64be", "#0f4a96"]  # ordinal blue (Al fraction)

plt.rcParams.update({
    "font.size": 11, "axes.edgecolor": "#c9c9c9", "axes.labelcolor": INK2, "xtick.color": INK2, "ytick.color": INK2,
    "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.8, "axes.spines.top": False, "axes.spines.right": False,
    "axes.titleweight": "bold", "axes.titlesize": 13, "axes.titlecolor": INK, "figure.dpi": 150, "savefig.bbox": "tight",
    "lines.linewidth": 2, "axes.axisbelow": True,
})

main = json.loads((UP / "sbs_suppression_report.json").read_text())
follow = json.loads((UP / "sbs_followup_report.json").read_text()) if (UP / "sbs_followup_report.json").exists() else {}

rows = []
for exp in ("A_fraction_sweep", "B_truncation"):
    for r in main["experiments"][exp]["rows"]:
        rows.append({**r, "exp": exp})
for r in (follow.get("C_antiguided") or {}).get("rows", []):
    rows.append({**r, "exp": "C"})
done = [r for r in rows if r["status"] == "done"]
# Excluded on purpose (documented in the report):
#  * sweep-A rows for 75 % / 100 % Al: scanned with the old band that stopped at
#    the cladding velocity, so the anti-guided response near the core velocity
#    was never searched (superseded by follow-up C at the same radius);
#  * 45 um solves: the spectrum is so dense that the windows covered < +/-20 MHz
#    around the true peak (under-sampled summed spectrum).
done = [r for r in done if not (r["exp"] == "A_fraction_sweep" and r["core_material"] in ("core10_130_Al075", "core10_130_Al100"))]
done = [r for r in done if float(r["solve_radius"]) != 45.0]


def frac(mat):
    return int(mat[-3:]) / 100.0


def pick(mat, radius, prefer=("C", "B_truncation", "A_fraction_sweep")):
    cands = [r for r in done if r["core_material"] == mat and float(r["solve_radius"]) == float(radius)]
    for p in prefer:
        for r in cands:
            if r["exp"] == p:
                return r
    return None


def db(x, ref):
    return 10 * math.log10(ref / x)


# ---- Figure 1: summed gain spectra, standard vs Al-only core -----------------
std = pick("core10_130_Al000", 25)
al = pick("core10_130_Al100", 25)
fig, ax = plt.subplots(figsize=(9, 4.6))
for r, color, label in ((std, BLUE, "Standard Ge core"), (al, ORANGE, "Al₂O₃ core (anti-guiding)")):
    s = r["summed_spectrum"]
    ax.plot(s["frequency_ghz"], s["total"], color=color, lw=2)
    k = max(range(len(s["total"])), key=lambda i: s["total"][i])
    ax.plot(s["frequency_ghz"][k], s["total"][k], "o", ms=8, color=color, mec="white", mew=2)
    ax.annotate(f"{label}\npeak {s['peak_gain']:.3f} at {s['peak_frequency_ghz']:.3f} GHz",
                (s["frequency_ghz"][k], s["total"][k]), xytext=(12, -4), textcoords="offset points", color=INK, fontsize=10, va="top")
red = db(al["summed_spectrum"]["peak_gain"], std["summed_spectrum"]["peak_gain"])
ax.set_title(f"SBS gain spectrum, 10/130 fibre at 1550 nm: peak reduced {red:.1f} dB")
ax.set_xlabel("Acoustic frequency (GHz)")
ax.set_ylabel("Brillouin gain, 1/(W·m)")
ax.set_ylim(bottom=0)
ax.text(0.99, 0.97, f"Same optical core (NA 0.08). Q = 1000, solve radius {int(std['solve_radius'])} / {int(al['solve_radius'])} µm",
        transform=ax.transAxes, ha="right", va="top", fontsize=9, color=INK2)
fig.savefig(OUT / "1_gain_spectra.png")
plt.close(fig)

# ---- Figure 2: peak gain vs Al fraction ----------------------------------------
fr_rows = []
for f in (0, 25, 50, 75, 100):
    mat = f"core10_130_Al{f:03d}"
    r = pick(mat, 25)
    if r:
        fr_rows.append((f / 100, r["summary"]["spectrum_peak_gain"], main["designs"][mat]))
ref = fr_rows[0][1]
fig, axes = plt.subplots(1, 2, figsize=(11, 4.3), gridspec_kw={"width_ratios": [1.35, 1]})
ax = axes[0]
xs = [x for x, _, _ in fr_rows]
ys = [y for _, y, _ in fr_rows]
ax.plot(xs, ys, color=BLUE, lw=2, zorder=2)
for (x, y, d), c in zip(fr_rows, RAMP):
    ax.plot(x, y, "o", ms=9, color=c, mec="white", mew=2, zorder=3)
    ax.annotate(f"{y:.3f}\n({-db(y, ref):+.1f} dB)" if x else f"{y:.3f}\n(reference)", (x, y), xytext=(0, 10), textcoords="offset points",
                ha="center", fontsize=9, color=INK)
ax.set_xticks(xs, [f"{int(x*100)}%" for x in xs])
ax.set_xlabel("Share of the core index step made with Al₂O₃ (rest GeO₂)")
ax.set_ylabel("Peak SBS gain, 1/(W·m)")
ax.set_ylim(0, max(ys) * 1.3)
ax.set_title("Peak gain vs Al/Ge co-doping")
ax = axes[1]
dv = [100 * (d["v_longitudinal_m_s"] / d["v_cladding_m_s"] - 1) for _, _, d in fr_rows]
bars = ax.bar([f"{int(x*100)}%" for x in xs], dv, color=RAMP[: len(xs)], width=0.6, edgecolor="white", linewidth=2)
ax.axhline(0, color=INK2, lw=1)
for b, v in zip(bars, dv):
    ax.annotate(f"{v:+.2f}%", (b.get_x() + b.get_width() / 2, v), xytext=(0, 4 if v >= 0 else -14), textcoords="offset points",
                ha="center", fontsize=9, color=INK)
ax.set_ylabel("Core − cladding sound speed (%)")
ax.set_title("Acoustic contrast of the core")
ax.text(0.02, 0.97, "below 0: core guides sound\nabove 0: anti-guiding", transform=ax.transAxes, va="top", fontsize=9, color=INK2)
fig.tight_layout()
fig.savefig(OUT / "2_gain_vs_al_fraction.png")
plt.close(fig)

# ---- Figure 3: truncation check -------------------------------------------------
fig, ax = plt.subplots(figsize=(8.5, 4.4))
for mat, color, label in (("core10_130_Al000", BLUE, "Standard Ge core"), ("core10_130_Al100", ORANGE, "Al₂O₃ core")):
    pts = sorted({float(r["solve_radius"]): r for r in done if r["core_material"] == mat}.items())
    xs = [p for p, _ in pts]
    ax.plot(xs, [r["summary"]["spectrum_peak_gain"] for _, r in pts], "-o", color=color, ms=8, mec="white", mew=2)
    ax.plot(xs, [r["summary"]["peak_gain_total"] for _, r in pts], "--", color=color, lw=1.5, alpha=0.8)
    ax.annotate(f"{label}: summed spectrum", (xs[-1], pts[-1][1]["summary"]["spectrum_peak_gain"]), xytext=(8, 0),
                textcoords="offset points", va="center", fontsize=9, color=INK)
    ax.annotate("strongest single mode", (xs[-1], pts[-1][1]["summary"]["peak_gain_total"]), xytext=(8, 0),
                textcoords="offset points", va="center", fontsize=9, color=INK2)
ax.set_xlabel("Cladding radius kept in the solve (µm)")
ax.set_ylabel("Peak SBS gain, 1/(W·m)")
ax.set_ylim(bottom=0)
ax.set_title("Check: result vs how much cladding is simulated")
ax.margins(x=0.25)
fig.savefig(OUT / "3_truncation_check.png")
plt.close(fig)

# ---- Figure 4: profiles -----------------------------------------------------------
r = [i * 0.05 for i in range(0, 401)]
fig, axes = plt.subplots(1, 2, figsize=(10, 3.6))
n_core = main["designs"]["core10_130_Al000"]["index"]
axes[0].plot(r, [n_core if x < 5 else 1.444 for x in r], color=BLUE, lw=2.5)
axes[0].plot(r, [n_core if x < 5 else 1.444 for x in r], color=ORANGE, lw=1.5, ls=(0, (4, 3)))
axes[0].set_title("Refractive index: identical")
axes[0].set_xlabel("Radius (µm)")
axes[0].set_ylabel("n at 1550 nm")
axes[0].text(6, n_core - 0.0004, "both designs (NA 0.08)", fontsize=9, color=INK)
vs = main["designs"]["core10_130_Al000"]["v_longitudinal_m_s"]
va = main["designs"]["core10_130_Al100"]["v_longitudinal_m_s"]
vc = main["designs"]["core10_130_Al000"]["v_cladding_m_s"]
axes[1].plot(r, [vs if x < 5 else vc for x in r], color=BLUE, lw=2)
axes[1].plot(r, [va if x < 5 else vc for x in r], color=ORANGE, lw=2)
axes[1].text(0.3, vs - 12, "Ge core: slower → traps sound", fontsize=9, color=INK, va="top")
axes[1].text(0.3, va + 8, "Al core: faster → pushes sound out", fontsize=9, color=INK)
axes[1].set_title("Longitudinal sound speed: opposite")
axes[1].set_xlabel("Radius (µm)")
axes[1].set_ylabel("V_L (m/s)")
axes[1].set_ylim(vs - 60, va + 50)
fig.tight_layout()
fig.savefig(OUT / "4_profiles.png")
plt.close(fig)

summary = {"std": std["summary"], "al": al["summary"], "reduction_db": red, "fraction_rows": [(x, y) for x, y, _ in fr_rows],
           "truncation": [(r["core_material"], r["solve_radius"], r["summary"].get("spectrum_peak_gain"), r["summary"].get("peak_gain_total"), r["exp"]) for r in done]}
(OUT / "summary.json").write_text(json.dumps(summary, indent=2, default=str))
print(json.dumps(summary, indent=1, default=str)[:3000])
