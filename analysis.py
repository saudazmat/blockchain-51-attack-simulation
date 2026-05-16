"""
╔══════════════════════════════════════════════════════════════════════════════╗
║        FUNCTIONAL REQUIREMENT 4 — COMPLETE IMPLEMENTATION                  ║
║        Blockchain 51% Attack Simulation — Results Analysis                 ║
╠══════════════════════════════════════════════════════════════════════════════╣
║  Generates and presents:                                                   ║
║   1. Attack success rate analysis   (Matplotlib line + error bars)         ║
║   2. Blockchain structure diagram   (Matplotlib patches)                   ║
║   3. LPC defence rejections heatmap (Seaborn heatmap)                      ║
║   4. Miner block-ownership pie charts (Matplotlib pie)                     ║
║   5. Mining performance boxplot     (Seaborn boxplot / violin)             ║
║   6. Comparative metrics dashboard  (Matplotlib bar + subplots)            ║
║   7. Defence effectiveness summary  (Seaborn + Matplotlib)                 ║
║   8. Pandas summary report          (DataFrame -> CSV + console table)     ║
╚══════════════════════════════════════════════════════════════════════════════╝
"""

# ── Standard library ─────────────────────────────────────────────────────────
import os, sys, time, json, warnings
warnings.filterwarnings("ignore")

# ── Third-party ───────────────────────────────────────────────────────────────
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import matplotlib.gridspec as gridspec
from matplotlib.patches import FancyBboxPatch
import seaborn as sns
import pandas as pd
import numpy as np

# ── Project modules ───────────────────────────────────────────────────────────
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from blockchain_51_attack import (
    Blockchain, MaliciousMiner, Transaction, MinerType, EventLogger, EventType
)
from simulation_framework import NetworkConfig, AttackerConfig, SimulationController

# ── Output directory ──────────────────────────────────────────────────────────
OUTPUT_DIR = "fr4_results"
os.makedirs(OUTPUT_DIR, exist_ok=True)

# ══════════════════════════════════════════════════════════════════════════════
#  GLOBAL STYLE
# ══════════════════════════════════════════════════════════════════════════════
sns.set_theme(style="whitegrid", palette="muted", font_scale=1.05)
plt.rcParams.update({
    "figure.facecolor":  "#0F172A",
    "axes.facecolor":    "#1E293B",
    "axes.edgecolor":    "#334155",
    "axes.labelcolor":   "#E2E8F0",
    "axes.titlecolor":   "#F8FAFC",
    "xtick.color":       "#94A3B8",
    "ytick.color":       "#94A3B8",
    "grid.color":        "#334155",
    "grid.alpha":        0.5,
    "text.color":        "#E2E8F0",
    "legend.facecolor":  "#1E293B",
    "legend.edgecolor":  "#334155",
    "font.family":       "DejaVu Sans",
})

C = {
    "honest":     "#22C55E",
    "malicious":  "#EF4444",
    "defense":    "#3B82F6",
    "no_defense": "#F97316",
    "genesis":    "#A78BFA",
    "warning":    "#FBBF24",
    "success":    "#34D399",
    "muted":      "#64748B",
    "bg_dark":    "#0F172A",
    "bg_mid":     "#1E293B",
    "bg_light":   "#334155",
    "white":      "#F8FAFC",
}

HASH_POWERS    = [0.51, 0.55, 0.60, 0.65]
NUM_TRIALS     = 5
HONEST_BLOCKS  = 6
PRIVATE_BLOCKS = 6


# ══════════════════════════════════════════════════════════════════════════════
#  HELPERS
# ══════════════════════════════════════════════════════════════════════════════

def _save(fig, name, dpi=150):
    path = os.path.join(OUTPUT_DIR, name)
    fig.savefig(path, dpi=dpi, bbox_inches="tight",
                facecolor=fig.get_facecolor())
    plt.close(fig)
    print(f"  Saved -> {path}")
    return path

def _section(label):
    print(f"\n{'='*70}\n  {label}\n{'='*70}")

def _title(ax, title, subtitle=""):
    ax.set_title(title, fontsize=12, fontweight="bold",
                 color=C["white"], pad=12)
    if subtitle:
        ax.text(0.5, 1.01, subtitle, transform=ax.transAxes,
                ha="center", va="bottom", fontsize=8.5,
                color=C["muted"], style="italic")


# ══════════════════════════════════════════════════════════════════════════════
#  STEP 1 — RUN ALL SCENARIOS  (Pandas DataFrame)
# ══════════════════════════════════════════════════════════════════════════════

def run_all_scenarios():
    _section("STEP 1 — Running simulation scenarios")
    records = []
    total = len(HASH_POWERS) * 2 * NUM_TRIALS
    done  = 0

    for hp in HASH_POWERS:
        for defense in [False, True]:
            for trial in range(NUM_TRIALS):
                done += 1
                tag = f"{'LPC ON ' if defense else 'LPC OFF'} | {int(hp*100)}% | trial {trial+1}"
                print(f"  [{done:>3}/{total}]  {tag}", end=" ... ", flush=True)

                net_cfg = NetworkConfig(num_miners=5, difficulty=2, simulation_duration=20)
                att_cfg = AttackerConfig(attacker_hash_power=hp,
                                         behavior_model="51_attack",
                                         attacker_id="Mallory")
                t0  = time.perf_counter()
                sim = SimulationController(net_cfg, att_cfg, enable_lpc_defense=defense)
                sim.initialize_network()
                sim.run_honest_mining_phase(HONEST_BLOCKS)

                if defense:
                    sim.run_lpc_defense_test()
                else:
                    sim.execute_attack_scenario(private_blocks=PRIVATE_BLOCKS)

                res     = sim.analyze_results()
                elapsed = time.perf_counter() - t0

                mine_times = [
                    e.details.get("mining_duration", 0.0)
                    for e in sim.logger.events
                    if e.event_type == EventType.BLOCK_MINED
                    and e.details.get("mining_duration", 0.0) > 0
                ]

                records.append({
                    "hash_power":      hp,
                    "hash_power_pct":  f"{int(hp*100)}%",
                    "defense_enabled": defense,
                    "scenario":        "LPC ON" if defense else "LPC OFF",
                    "trial":           trial,
                    "attack_success":  res.get("attack_success_rate", 0.0),
                    "lpc_rejections":  res.get("lpc_rejections", 0),
                    "chain_length":    res.get("chain_length", 0),
                    "utxo_mismatches": res.get("utxo_mismatches", 0),
                    "double_spends":   res.get("double_spend_attempts", 0),
                    "total_events":    res.get("total_events", 0),
                    "elapsed_sec":     round(elapsed, 4),
                    "mean_mine_time":  round(float(np.mean(mine_times)), 5) if mine_times else 0.0,
                    "total_attacks":   res.get("total_attacks", 0),
                    "successful_atk":  res.get("successful_attacks", 0),
                })
                print(f"success={res.get('attack_success_rate',0)*100:.0f}%  t={elapsed:.2f}s")

    df = pd.DataFrame(records)
    df.to_csv(os.path.join(OUTPUT_DIR, "simulation_raw_data.csv"), index=False)
    print(f"\n  Raw data saved ({len(df)} rows)")
    return df


def run_detailed_pair():
    _section("STEP 2 — Detailed scenario pair for chain diagrams")
    net_cfg = NetworkConfig(num_miners=5, difficulty=2, simulation_duration=20)
    att_cfg = AttackerConfig(attacker_hash_power=0.55,
                              behavior_model="51_attack", attacker_id="Mallory")

    print("  WITHOUT LPC ...")
    sim_no = SimulationController(net_cfg, att_cfg, enable_lpc_defense=False)
    sim_no.initialize_network()
    sim_no.run_honest_mining_phase(HONEST_BLOCKS)
    sim_no.execute_attack_scenario(private_blocks=PRIVATE_BLOCKS)
    sim_no.analyze_results()

    print("  WITH LPC ...")
    sim_lpc = SimulationController(net_cfg, att_cfg, enable_lpc_defense=True)
    sim_lpc.initialize_network()
    sim_lpc.run_honest_mining_phase(HONEST_BLOCKS)
    sim_lpc.run_lpc_defense_test()
    sim_lpc.analyze_results()

    return sim_no, sim_lpc


# ══════════════════════════════════════════════════════════════════════════════
#  FIGURE 1 — ATTACK SUCCESS RATE  (Matplotlib)
# ══════════════════════════════════════════════════════════════════════════════

def fig1_attack_success_rate(df):
    _section("FIGURE 1 — Attack success rate vs hash power")
    agg = (df.groupby(["hash_power", "defense_enabled"])["attack_success"]
             .agg(mean="mean", std="std").reset_index())

    fig, (ax, ax2) = plt.subplots(1, 2, figsize=(14, 6),
                                   gridspec_kw={"width_ratios": [2, 1]})
    fig.patch.set_facecolor(C["bg_dark"])

    # Line chart with fill
    for defense, label, color, ls in [
        (False, "Without LPC Defence", C["no_defense"], "--"),
        (True,  "With LPC Defence",    C["defense"],    "-"),
    ]:
        sub = agg[agg.defense_enabled == defense]
        x, y, e = sub["hash_power"]*100, sub["mean"]*100, sub["std"]*100
        ax.plot(x, y, color=color, linestyle=ls, linewidth=2.5,
                marker="o", markersize=9, label=label, zorder=3)
        ax.fill_between(x, (y-e).clip(0,100), (y+e).clip(0,100),
                        alpha=0.16, color=color)
        for _, row in sub.iterrows():
            ax.annotate(f"{row['mean']*100:.0f}%",
                        (row["hash_power"]*100, row["mean"]*100),
                        textcoords="offset points", xytext=(0, 12),
                        ha="center", fontsize=9, color=color, fontweight="bold")

    ax.axhline(50, color=C["warning"], linestyle=":", linewidth=1.4,
               alpha=0.7, label="50% threshold")
    ax.set_xlabel("Attacker Hash Power (%)", fontsize=12)
    ax.set_ylabel("Attack Success Rate (%)", fontsize=12)
    ax.set_ylim(-5, 115)
    ax.set_xticks([51, 55, 60, 65])
    ax.legend(loc="lower right", fontsize=10)
    ax.set_facecolor(C["bg_mid"])
    _title(ax, "51% Attack Success Rate vs Hash Power",
           f"Mean +/- Std over {NUM_TRIALS} trials")

    # Bar chart: mean overall
    bar_data = (df.groupby("scenario")["attack_success"]
                  .mean().reset_index())
    bar_data["pct"] = bar_data["attack_success"] * 100
    bar_cols = [C["defense"] if s == "LPC ON" else C["no_defense"]
                for s in bar_data["scenario"]]
    ax2.set_facecolor(C["bg_mid"])
    bars = ax2.bar(bar_data["scenario"], bar_data["pct"],
                   color=bar_cols, width=0.5,
                   edgecolor=C["bg_light"], linewidth=1.2)
    for bar, val in zip(bars, bar_data["pct"]):
        ax2.text(bar.get_x() + bar.get_width()/2,
                 bar.get_height() + 2, f"{val:.1f}%",
                 ha="center", fontsize=12, fontweight="bold", color=C["white"])
    ax2.set_ylabel("Mean Success Rate (%)", fontsize=11)
    ax2.set_ylim(0, 115)
    _title(ax2, "Average Success\nby Scenario")

    fig.tight_layout(pad=2)
    return _save(fig, "fig1_attack_success_rate.png")


# ══════════════════════════════════════════════════════════════════════════════
#  FIGURE 2 — BLOCKCHAIN STRUCTURE  (Matplotlib patches)
# ══════════════════════════════════════════════════════════════════════════════

def fig2_blockchain_structure(sim_no, sim_lpc):
    _section("FIGURE 2 — Blockchain structure diagram")
    fig, axes = plt.subplots(2, 1, figsize=(16, 7))
    fig.patch.set_facecolor(C["bg_dark"])

    def draw_chain(ax, blockchain, title):
        ax.set_facecolor(C["bg_mid"])
        chain = blockchain.chain
        n = len(chain)
        ax.set_xlim(-0.5, max(n, 1) + 0.5)
        ax.set_ylim(-0.5, 1.6)
        ax.axis("off")

        for i, block in enumerate(chain):
            if block.miner_id == "genesis":
                fc = C["genesis"]
            elif "Mallory" in block.miner_id or "LPC" in block.miner_id:
                fc = C["malicious"]
            else:
                fc = C["honest"]

            box = FancyBboxPatch(
                (i + 0.06, 0.2), 0.80, 0.60,
                boxstyle="round,pad=0.04",
                facecolor=fc, edgecolor=C["bg_dark"], linewidth=2,
                zorder=3
            )
            ax.add_patch(box)
            ax.text(i + 0.46, 0.57, f"#{block.index}",
                    ha="center", va="center", fontsize=8.5,
                    fontweight="bold", color="white", zorder=4)
            ax.text(i + 0.46, 0.32, block.miner_id[:8],
                    ha="center", va="center", fontsize=6,
                    color="#CBD5E1", zorder=4)
            if i > 0:
                ax.annotate("",
                    xy=(i + 0.06, 0.50), xytext=(i - 0.06 + 0.86, 0.50),
                    arrowprops=dict(arrowstyle="->", color="#94A3B8",
                                   lw=1.5, mutation_scale=14), zorder=2)

        ax.set_title(title, fontsize=11, fontweight="bold",
                     color=C["white"], pad=10)
        handles = [
            mpatches.Patch(color=C["genesis"],  label="Genesis"),
            mpatches.Patch(color=C["honest"],   label="Honest Miner"),
            mpatches.Patch(color=C["malicious"],label="Malicious (Mallory)"),
        ]
        ax.legend(handles=handles, loc="upper right", fontsize=9, framealpha=0.85)

    draw_chain(axes[0], sim_no.blockchain,
               f"WITHOUT LPC Defence  ({len(sim_no.blockchain.chain)} blocks)")
    draw_chain(axes[1], sim_lpc.blockchain,
               f"WITH LPC Defence  ({len(sim_lpc.blockchain.chain)} blocks)")

    fig.suptitle("Final Blockchain Structure — Side by Side Comparison",
                 fontsize=13, fontweight="bold", color=C["white"], y=1.01)
    fig.tight_layout(pad=2)
    return _save(fig, "fig2_blockchain_structure.png")


# ══════════════════════════════════════════════════════════════════════════════
#  FIGURE 3 — LPC REJECTIONS HEATMAP  (Seaborn)
# ══════════════════════════════════════════════════════════════════════════════

def fig3_lpc_rejections_heatmap(df):
    _section("FIGURE 3 — LPC rejections heatmap (Seaborn)")
    fig, (ax, ax2) = plt.subplots(1, 2, figsize=(14, 5))
    fig.patch.set_facecolor(C["bg_dark"])

    # Heatmap: rejections per (hash_power x trial)
    pivot = (df[df.defense_enabled]
               .pivot_table(index="hash_power_pct", columns="trial",
                            values="lpc_rejections", aggfunc="mean"))
    ax.set_facecolor(C["bg_mid"])
    sns.heatmap(pivot, annot=True, fmt=".1f",
                cmap="rocket_r", linewidths=0.5,
                linecolor=C["bg_dark"], ax=ax,
                cbar_kws={"label": "LPC Rejections", "shrink": 0.85})
    ax.set_xlabel("Trial Number", fontsize=11)
    ax.set_ylabel("Attacker Hash Power", fontsize=11)
    _title(ax, "LPC Rejections per Trial (Seaborn Heatmap)",
           "Colour intensity = number of rejected blocks")

    # Bar: mean rejections per hash power
    ax2.set_facecolor(C["bg_mid"])
    rej = (df[df.defense_enabled]
             .groupby("hash_power_pct")["lpc_rejections"]
             .agg(["mean","std"]).reset_index())
    bars = ax2.bar(rej["hash_power_pct"], rej["mean"],
                   yerr=rej["std"], color=C["defense"],
                   edgecolor=C["bg_dark"], linewidth=1.2,
                   capsize=7, error_kw={"elinewidth":2,"ecolor":C["warning"]})
    for bar, v in zip(bars, rej["mean"]):
        ax2.text(bar.get_x()+bar.get_width()/2, bar.get_height()+0.05,
                 f"{v:.2f}", ha="center", fontsize=10,
                 fontweight="bold", color=C["white"])
    ax2.set_xlabel("Attacker Hash Power", fontsize=11)
    ax2.set_ylabel("Mean LPC Rejections", fontsize=11)
    _title(ax2, "Mean Rejections by Hash Power",
           f"Mean +/- Std over {NUM_TRIALS} trials")

    fig.tight_layout(pad=2)
    return _save(fig, "fig3_lpc_rejections_heatmap.png")


# ══════════════════════════════════════════════════════════════════════════════
#  FIGURE 4 — MINER BLOCK OWNERSHIP PIE CHARTS  (Matplotlib)
# ══════════════════════════════════════════════════════════════════════════════

def fig4_miner_distribution_pies(sim_no, sim_lpc):
    _section("FIGURE 4 — Miner block-ownership pie charts")
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13, 6))
    fig.patch.set_facecolor(C["bg_dark"])

    def draw_pie(ax, blockchain, title):
        ax.set_facecolor(C["bg_dark"])
        counts = {}
        for b in blockchain.chain:
            counts[b.miner_id] = counts.get(b.miner_id, 0) + 1
        labels, sizes = list(counts.keys()), list(counts.values())
        total = sum(sizes)
        colors = []
        for l in labels:
            if l == "genesis": colors.append(C["genesis"])
            elif "Mallory" in l or "LPC" in l: colors.append(C["malicious"])
            else: colors.append(C["honest"])

        wedges, _, autotexts = ax.pie(
            sizes, labels=None, colors=colors,
            autopct="%1.1f%%", startangle=140,
            wedgeprops=dict(edgecolor=C["bg_dark"], linewidth=2.5),
            pctdistance=0.78
        )
        for at in autotexts:
            at.set_color("white"); at.set_fontsize(9); at.set_fontweight("bold")
        legend_labels = [f"{l} ({s} blks, {s/total*100:.1f}%)"
                         for l, s in zip(labels, sizes)]
        ax.legend(wedges, legend_labels, loc="lower center",
                  bbox_to_anchor=(0.5, -0.22), fontsize=8.5,
                  framealpha=0.85, ncol=2)
        ax.set_title(title, fontsize=11, fontweight="bold",
                     color=C["white"], pad=12)

    draw_pie(ax1, sim_no.blockchain,  "Block Ownership — WITHOUT LPC Defence")
    draw_pie(ax2, sim_lpc.blockchain, "Block Ownership — WITH LPC Defence")
    fig.suptitle("Miner Block Distribution on Final Chain",
                 fontsize=13, fontweight="bold", color=C["white"], y=1.03)
    fig.tight_layout(pad=2)
    return _save(fig, "fig4_miner_distribution_pies.png")


# ══════════════════════════════════════════════════════════════════════════════
#  FIGURE 5 — COMPUTATIONAL PERFORMANCE  (Seaborn violin + boxplot)
# ══════════════════════════════════════════════════════════════════════════════

def fig5_computational_performance(df):
    _section("FIGURE 5 — Computational performance")
    fig, (ax1, ax2, ax3) = plt.subplots(1, 3, figsize=(16, 6))
    fig.patch.set_facecolor(C["bg_dark"])
    pal = {"LPC OFF": C["no_defense"], "LPC ON": C["defense"]}

    # Violin: total elapsed time
    ax1.set_facecolor(C["bg_mid"])
    sns.violinplot(data=df, x="scenario", y="elapsed_sec",
                   palette=pal, inner="box",
                   order=["LPC OFF","LPC ON"], ax=ax1, linewidth=1.2)
    ax1.set_xlabel(""); ax1.set_ylabel("Total Simulation Time (s)", fontsize=11)
    _title(ax1, "Runtime Distribution",
           "Violin plot of total elapsed time per trial")

    # Boxplot: elapsed by hash power
    ax2.set_facecolor(C["bg_mid"])
    hp_order = sorted(df["hash_power_pct"].unique(), key=lambda x: float(x[:-1]))
    for i, hp in enumerate(hp_order):
        for j, (sc, color) in enumerate([("LPC OFF", C["no_defense"]),
                                          ("LPC ON",  C["defense"])]):
            vals = df[(df.hash_power_pct == hp) & (df.scenario == sc)]["elapsed_sec"].values
            if len(vals):
                bp = ax2.boxplot(vals, positions=[i*2.5 + j*1.1],
                                  widths=0.8, patch_artist=True,
                                  medianprops=dict(color=C["warning"], linewidth=2))
                bp["boxes"][0].set_facecolor(color)
                bp["boxes"][0].set_alpha(0.75)
                for w in bp["whiskers"] + bp["caps"]:
                    w.set_color(C["muted"])

    ax2.set_xticks([0.55 + i*2.5 for i in range(len(hp_order))])
    ax2.set_xticklabels(hp_order)
    ax2.set_xlabel("Hash Power", fontsize=11)
    ax2.set_ylabel("Elapsed Time (s)", fontsize=11)
    handles = [mpatches.Patch(color=C["no_defense"], label="LPC OFF"),
               mpatches.Patch(color=C["defense"],    label="LPC ON")]
    ax2.legend(handles=handles, fontsize=9)
    _title(ax2, "Runtime by Hash Power & Defence")

    # Bar: mean mining time per block
    ax3.set_facecolor(C["bg_mid"])
    perf = (df.groupby(["hash_power_pct","scenario"])["mean_mine_time"]
              .mean().reset_index())
    x = np.arange(len(hp_order)); w = 0.35
    for offset, sc, color in [(-w/2, "LPC OFF", C["no_defense"]),
                                ( w/2, "LPC ON",  C["defense"])]:
        vals = [perf[(perf.hash_power_pct == hp) & (perf.scenario == sc)]
                ["mean_mine_time"].values for hp in hp_order]
        vals = [float(v[0]) if len(v) else 0.0 for v in vals]
        ax3.bar(x + offset, vals, width=w, color=color,
                label=sc, edgecolor=C["bg_dark"], linewidth=1)
    ax3.set_xticks(x); ax3.set_xticklabels(hp_order)
    ax3.set_xlabel("Attacker Hash Power", fontsize=11)
    ax3.set_ylabel("Mean Block Mine Time (s)", fontsize=11)
    ax3.legend(fontsize=9)
    _title(ax3, "Mean Mining Time per Block")

    fig.tight_layout(pad=2)
    return _save(fig, "fig5_computational_performance.png")


# ══════════════════════════════════════════════════════════════════════════════
#  FIGURE 6 — FULL RESULTS DASHBOARD  (multi-panel)
# ══════════════════════════════════════════════════════════════════════════════

def fig6_results_dashboard(df, sim_no, sim_lpc):
    _section("FIGURE 6 — Comprehensive results dashboard")
    fig = plt.figure(figsize=(18, 12))
    fig.patch.set_facecolor(C["bg_dark"])
    gs = gridspec.GridSpec(3, 3, figure=fig, hspace=0.55, wspace=0.38)

    # A: Success rate line
    ax_a = fig.add_subplot(gs[0, :2])
    ax_a.set_facecolor(C["bg_mid"])
    agg = (df.groupby(["hash_power","defense_enabled"])["attack_success"]
             .agg(mean="mean", std="std").reset_index())
    for defense, label, color, ls in [
        (False,"No LPC Defence",C["no_defense"],"--"),
        (True, "LPC Defence",   C["defense"],   "-"),
    ]:
        sub = agg[agg.defense_enabled == defense]
        x, y, e = sub["hash_power"]*100, sub["mean"]*100, sub["std"]*100
        ax_a.plot(x, y, color=color, linestyle=ls, linewidth=2.5,
                  marker="o", markersize=8, label=label)
        ax_a.fill_between(x, (y-e).clip(0,100), (y+e).clip(0,100),
                          alpha=0.15, color=color)
    ax_a.axhline(50, color=C["warning"], linestyle=":", linewidth=1.2, alpha=0.7)
    ax_a.set_ylim(-5, 115); ax_a.set_xticks([51,55,60,65])
    ax_a.set_xlabel("Attacker Hash Power (%)", fontsize=10)
    ax_a.set_ylabel("Attack Success Rate (%)", fontsize=10)
    ax_a.legend(fontsize=9)
    _title(ax_a, "Attack Success Rate vs Hash Power")

    # B: Metrics table
    ax_b = fig.add_subplot(gs[0, 2])
    ax_b.set_facecolor(C["bg_mid"]); ax_b.axis("off")
    r_no, r_lpc = sim_no.results, sim_lpc.results
    tdata = [
        ["Metric",          "LPC OFF", "LPC ON"],
        ["Chain Length",    str(r_no.get("chain_length","-")),
                            str(r_lpc.get("chain_length","-"))],
        ["LPC Rejections",  str(r_no.get("lpc_rejections",0)),
                            str(r_lpc.get("lpc_rejections",0))],
        ["UTXO Mismatches", str(r_no.get("utxo_mismatches",0)),
                            str(r_lpc.get("utxo_mismatches",0))],
        ["Atk Attempts",    str(r_no.get("total_attacks",0)),
                            str(r_lpc.get("total_attacks",0))],
        ["Atk Successes",   str(r_no.get("successful_attacks",0)),
                            str(r_lpc.get("successful_attacks",0))],
        ["Success Rate",
         f"{r_no.get('attack_success_rate',0)*100:.0f}%",
         f"{r_lpc.get('attack_success_rate',0)*100:.0f}%"],
    ]
    t = ax_b.table(cellText=tdata[1:], colLabels=tdata[0],
                   loc="center", cellLoc="center")
    t.auto_set_font_size(False); t.set_fontsize(8); t.scale(1.05, 1.7)
    for (r,c), cell in t.get_celld().items():
        cell.set_facecolor("#1E3A5F" if r==0 else ("#2D1B1B" if c==1 else "#1B2D1B"))
        cell.set_text_props(color=C["white"]); cell.set_edgecolor("#334155")
    _title(ax_b, "Scenario Comparison", "Single run at 55% hash power")

    # C: LPC rejections bar
    ax_c = fig.add_subplot(gs[1, 0]); ax_c.set_facecolor(C["bg_mid"])
    rej = (df[df.defense_enabled].groupby("hash_power_pct")["lpc_rejections"]
             .mean().reset_index())
    bars = ax_c.bar(rej["hash_power_pct"], rej["lpc_rejections"],
                    color=C["defense"], edgecolor=C["bg_dark"], linewidth=1.2)
    for bar, v in zip(bars, rej["lpc_rejections"]):
        ax_c.text(bar.get_x()+bar.get_width()/2, bar.get_height()+0.05,
                  f"{v:.1f}", ha="center", fontsize=9,
                  fontweight="bold", color=C["white"])
    ax_c.set_xlabel("Hash Power", fontsize=10)
    ax_c.set_ylabel("Mean Rejections", fontsize=10)
    _title(ax_c, "LPC Rejections (Defence ON)")

    # D: UTXO mismatches
    ax_d = fig.add_subplot(gs[1, 1]); ax_d.set_facecolor(C["bg_mid"])
    utxo = df.groupby("scenario")["utxo_mismatches"].mean().reset_index()
    bar_cols = [C["defense"] if s=="LPC ON" else C["no_defense"]
                for s in utxo["scenario"]]
    bars = ax_d.bar(utxo["scenario"], utxo["utxo_mismatches"],
                    color=bar_cols, edgecolor=C["bg_dark"], linewidth=1.2, width=0.5)
    for bar, v in zip(bars, utxo["utxo_mismatches"]):
        ax_d.text(bar.get_x()+bar.get_width()/2, bar.get_height()+0.01,
                  f"{v:.2f}", ha="center", fontsize=9,
                  fontweight="bold", color=C["white"])
    ax_d.set_ylabel("Mean UTXO Mismatches", fontsize=10)
    _title(ax_d, "UTXO Mismatches Detected")

    # E: Runtime violin
    ax_e = fig.add_subplot(gs[1, 2]); ax_e.set_facecolor(C["bg_mid"])
    pal = {"LPC OFF": C["no_defense"], "LPC ON": C["defense"]}
    sns.violinplot(data=df, x="scenario", y="elapsed_sec",
                   palette=pal, inner="quartile",
                   order=["LPC OFF","LPC ON"], ax=ax_e, linewidth=1)
    ax_e.set_xlabel(""); ax_e.set_ylabel("Elapsed Time (s)", fontsize=10)
    _title(ax_e, "Runtime Distribution")

    # F: Chain length scatter (full bottom row)
    ax_f = fig.add_subplot(gs[2, :])
    ax_f.set_facecolor(C["bg_mid"])
    for defense, label, color, marker in [
        (False,"LPC OFF",C["no_defense"],"o"),
        (True, "LPC ON", C["defense"],   "s"),
    ]:
        sub = df[df.defense_enabled == defense]
        jitter = np.random.uniform(-0.3, 0.3, size=len(sub))
        ax_f.scatter(sub["hash_power"]*100 + jitter, sub["chain_length"],
                     color=color, alpha=0.65, s=70, marker=marker,
                     label=label, edgecolors=C["bg_dark"], linewidths=0.8)
        x_v, y_v = sub["hash_power"].values*100, sub["chain_length"].values
        if len(np.unique(x_v)) > 1:
            z = np.polyfit(x_v, y_v, 1)
            xl = np.linspace(x_v.min(), x_v.max(), 100)
            ax_f.plot(xl, np.poly1d(z)(xl), color=color,
                      linestyle="--", linewidth=1.5, alpha=0.6)
    ax_f.set_xlabel("Attacker Hash Power (%)", fontsize=11)
    ax_f.set_ylabel("Final Chain Length (blocks)", fontsize=11)
    ax_f.legend(fontsize=10); ax_f.set_xticks([51,55,60,65])
    _title(ax_f, "Final Chain Length by Hash Power & Defence",
           "Each point = 1 trial; dashed line = trend")

    fig.suptitle("Blockchain 51% Attack Simulation — Complete Results Dashboard",
                 fontsize=14, fontweight="bold", color=C["white"], y=1.01)
    return _save(fig, "fig6_results_dashboard.png", dpi=160)


# ══════════════════════════════════════════════════════════════════════════════
#  FIGURE 7 — DEFENCE EFFECTIVENESS  (Seaborn + Matplotlib)
# ══════════════════════════════════════════════════════════════════════════════

def fig7_defence_effectiveness(df):
    _section("FIGURE 7 — Defence effectiveness summary")
    fig, (ax1, ax2, ax3) = plt.subplots(1, 3, figsize=(16, 5))
    fig.patch.set_facecolor(C["bg_dark"])

    # A: Reduction in success rate
    ax1.set_facecolor(C["bg_mid"])
    pivot = (df.groupby(["hash_power_pct","scenario"])["attack_success"]
               .mean().unstack())
    if "LPC ON" in pivot.columns and "LPC OFF" in pivot.columns:
        reduction = (pivot["LPC OFF"] - pivot["LPC ON"]) * 100
    else:
        reduction = pd.Series([0]*len(pivot), index=pivot.index)

    hp_order = sorted(reduction.index, key=lambda x: float(x[:-1]))
    bars = ax1.bar(hp_order, [reduction[h] for h in hp_order],
                   color=[C["success"] if reduction[h] >= 0 else C["malicious"]
                          for h in hp_order],
                   edgecolor=C["bg_dark"], linewidth=1.2)
    for bar, hp in zip(bars, hp_order):
        v = reduction[hp]
        ax1.text(bar.get_x()+bar.get_width()/2,
                 bar.get_height() + 0.5,
                 f"↓{v:.1f}%", ha="center", fontsize=10,
                 fontweight="bold", color=C["success"])
    ax1.axhline(0, color=C["muted"], linewidth=0.8)
    ax1.set_xlabel("Attacker Hash Power", fontsize=11)
    ax1.set_ylabel("Attack Success Reduction (%)", fontsize=11)
    _title(ax1, "LPC Attack Success Reduction",
           "Positive = defence lowered attack success")

    # B: Double-spend prevention grouped bar
    ax2.set_facecolor(C["bg_mid"])
    ds_data = df.groupby("scenario")[["double_spends","utxo_mismatches"]].mean()
    x = np.arange(len(ds_data)); w = 0.35
    ax2.bar(x-w/2, ds_data["double_spends"],
            width=w, label="Double Spends",
            color=C["malicious"], edgecolor=C["bg_dark"], alpha=0.85)
    ax2.bar(x+w/2, ds_data["utxo_mismatches"],
            width=w, label="UTXO Mismatches",
            color=C["warning"], edgecolor=C["bg_dark"], alpha=0.85)
    ax2.set_xticks(x); ax2.set_xticklabels(ds_data.index)
    ax2.set_ylabel("Mean Count", fontsize=11)
    ax2.legend(fontsize=9)
    _title(ax2, "Double-Spend & UTXO\nMismatch by Scenario")

    # C: Events logged heatmap
    ax3.set_facecolor(C["bg_mid"])
    pivot_ev = (df.groupby(["hash_power_pct","scenario"])["total_events"]
                  .mean().unstack())
    sns.heatmap(pivot_ev, annot=True, fmt=".0f",
                cmap="YlOrRd", linewidths=0.5,
                linecolor=C["bg_dark"], ax=ax3,
                cbar_kws={"label":"Events Logged","shrink":0.8})
    ax3.set_xlabel("Scenario", fontsize=11)
    ax3.set_ylabel("Attacker Hash Power", fontsize=11)
    _title(ax3, "Total Events Logged\n(Seaborn Heatmap)")

    fig.suptitle("LPC Defence Effectiveness Analysis",
                 fontsize=13, fontweight="bold", color=C["white"], y=1.02)
    fig.tight_layout(pad=2)
    return _save(fig, "fig7_defence_effectiveness.png")


# ══════════════════════════════════════════════════════════════════════════════
#  STEP 3 — PANDAS SUMMARY REPORT
# ══════════════════════════════════════════════════════════════════════════════

def generate_pandas_report(df):
    _section("STEP 3 — Pandas summary report")

    summary = (df.groupby(["hash_power_pct","scenario"])
                 .agg(
                     Trials             = ("trial",          "count"),
                     Success_Rate_Pct   = ("attack_success", lambda x: round(x.mean()*100, 1)),
                     Std_Dev            = ("attack_success", lambda x: round(x.std()*100, 1)),
                     LPC_Rejections     = ("lpc_rejections", "mean"),
                     UTXO_Mismatches    = ("utxo_mismatches","mean"),
                     Double_Spends      = ("double_spends",  "mean"),
                     Chain_Length       = ("chain_length",   "mean"),
                     Runtime_s          = ("elapsed_sec",    lambda x: round(x.mean(), 3)),
                     Events_Logged      = ("total_events",   "mean"),
                 )
                 .reset_index()
                 .rename(columns={
                     "hash_power_pct": "Hash Power",
                     "scenario":       "Scenario",
                 }))

    csv_path = os.path.join(OUTPUT_DIR, "pandas_summary_report.csv")
    summary.to_csv(csv_path, index=False)
    print(f"  Summary CSV saved -> {csv_path}")

    pd.set_option("display.max_columns", 20)
    pd.set_option("display.width",       140)
    pd.set_option("display.float_format", "{:.2f}".format)

    print("\n" + "="*110)
    print("  PANDAS SIMULATION RESULTS — SUMMARY TABLE")
    print("="*110)
    print(summary.to_string(index=False))
    print("="*110)

    # Derived insights
    print("\n  KEY INSIGHTS (computed by Pandas)")
    print("  " + "-"*60)
    off = df[~df.defense_enabled]["attack_success"].mean() * 100
    on  = df[ df.defense_enabled]["attack_success"].mean() * 100
    print(f"  Mean attack success WITHOUT LPC : {off:.1f}%")
    print(f"  Mean attack success WITH    LPC : {on:.1f}%")
    if off > 0:
        print(f"  Relative reduction              : {(off-on)/off*100:.0f}%  ({off-on:.1f} percentage points)")

    best = df[~df.defense_enabled].groupby("hash_power_pct")["attack_success"].mean()
    print(f"\n  Highest success without defence : {best.max()*100:.0f}% at {best.idxmax()}")

    total_rej = int(df[df.defense_enabled]["lpc_rejections"].sum())
    print(f"  Total LPC rejections logged    : {total_rej}")

    rt = df.groupby("scenario")["elapsed_sec"].mean()
    overhead = rt.get("LPC ON", 0) - rt.get("LPC OFF", 0)
    print(f"\n  Mean runtime – LPC OFF         : {rt.get('LPC OFF',0):.3f}s")
    print(f"  Mean runtime – LPC ON          : {rt.get('LPC ON',0):.3f}s")
    print(f"  LPC overhead                   : {overhead:+.3f}s  "
          f"({'minimal' if abs(overhead) < 0.5 else 'noticeable'})")
    print("  " + "-"*60)

    return csv_path


# ══════════════════════════════════════════════════════════════════════════════
#  MAIN
# ══════════════════════════════════════════════════════════════════════════════

def main():
    print("\n" + "="*70)
    print("  FUNCTIONAL REQUIREMENT 4 — COMPLETE IMPLEMENTATION")
    print("  Blockchain 51% Attack Simulation — Results Analysis")
    print("="*70)

    t0 = time.perf_counter()

    # 1. Run all scenarios -> Pandas DataFrame
    df = run_all_scenarios()

    # 2. Detailed pair for chain structure figures
    sim_no, sim_lpc = run_detailed_pair()

    # 3. Generate all 7 figures
    _section("GENERATING ALL FIGURES")
    p1 = fig1_attack_success_rate(df)
    p2 = fig2_blockchain_structure(sim_no, sim_lpc)
    p3 = fig3_lpc_rejections_heatmap(df)
    p4 = fig4_miner_distribution_pies(sim_no, sim_lpc)
    p5 = fig5_computational_performance(df)
    p6 = fig6_results_dashboard(df, sim_no, sim_lpc)
    p7 = fig7_defence_effectiveness(df)

    # 4. Pandas report + CSV
    csv = generate_pandas_report(df)

    # 5. Final summary
    elapsed = time.perf_counter() - t0
    print("\n" + "="*70)
    print("  FR-4 COMPLETE — ALL OUTPUTS GENERATED")
    print("="*70)
    for tag, desc, path in [
        ("Figure 1", "Attack success rate vs hash power    (Matplotlib)", p1),
        ("Figure 2", "Blockchain structure diagram          (Matplotlib)", p2),
        ("Figure 3", "LPC rejections heatmap               (Seaborn)",    p3),
        ("Figure 4", "Miner block-ownership pie charts      (Matplotlib)", p4),
        ("Figure 5", "Computational performance             (Seaborn)",    p5),
        ("Figure 6", "Full results dashboard                (Multi-panel)",p6),
        ("Figure 7", "Defence effectiveness summary         (Seaborn)",    p7),
        ("CSV Raw",  "Raw simulation data                   (Pandas)",
         os.path.join(OUTPUT_DIR,"simulation_raw_data.csv")),
        ("CSV Report","Aggregated summary report             (Pandas)",    csv),
    ]:
        print(f"  [{tag:<11}]  {desc:<52}  {path}")
    print(f"\n  Total time: {elapsed:.1f}s")
    print("="*70 + "\n")


if __name__ == "__main__":
    main()
