# -*- coding: utf-8 -*-
"""
visualization.py
----------------
Ağ grafiklerini ve istatistiksel grafikleri üreten modül.

Üretilen görseller:
  1. general_network.png         - Genel ağ
  2. degree_centrality_network.png
  3. betweenness_network.png
  4. community_network.png
  5. degree_distribution.png
  6. top10_degree_centrality.png
  7. top10_betweenness_centrality.png
  8. top10_pagerank.png
"""

import os
import logging
import warnings

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")  # GUI olmayan ortamlar için
import matplotlib.pyplot as plt
import matplotlib.cm as cm
import matplotlib.colors as mcolors
import networkx as nx

warnings.filterwarnings("ignore")
logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Genel ayarlar
# ---------------------------------------------------------------------------

plt.rcParams.update({
    "font.family":     "DejaVu Sans",
    "figure.dpi":      150,
    "axes.titlesize":  13,
    "axes.labelsize":  11,
    "xtick.labelsize": 9,
    "ytick.labelsize": 9,
})

PALETTE = [
    "#4C72B0", "#DD8452", "#55A868", "#C44E52",
    "#8172B3", "#937860", "#DA8BC3", "#8C8C8C",
    "#CCB974", "#64B5CD",
]


# ---------------------------------------------------------------------------
# Layout yardımcısı
# ---------------------------------------------------------------------------

def _layout(G: nx.Graph, seed: int = 42):
    """Graf için uygun layout döndürür."""
    n = G.number_of_nodes()
    if n == 0:
        return {}
    if n <= 30:
        try:
            return nx.kamada_kawai_layout(G, weight="weight")
        except Exception:
            pass
    try:
        return nx.spring_layout(G, weight="weight", seed=seed, k=2.5 / max(np.sqrt(n), 1))
    except Exception:
        return nx.random_layout(G, seed=seed)


def _truncate_label(name: str, max_len: int = 16) -> str:
    """Uzun isimleri kısaltır."""
    return name if len(name) <= max_len else name[:max_len - 1] + "…"


def _top_nodes_by_degree(G: nx.Graph, n: int = 10) -> set:
    """Degree'ye göre en yüksek n node'u döndürür."""
    return {node for node, _ in sorted(G.degree(), key=lambda x: -x[1])[:n]}


def _draw_labels_on_nodes(ax, G, pos, labels, font_size=7):
    """
    Node'ların tam üzerine, siyah arka planlı label çizer.
    nx.draw_networkx_labels'ın bbox parametresiyle daha okunabilir.
    """
    nx.draw_networkx_labels(
        G, pos, labels=labels, ax=ax,
        font_size=font_size,
        font_color="white",
        font_weight="bold",
        bbox=dict(
            boxstyle="round,pad=0.15",
            facecolor="black",
            edgecolor="none",
            alpha=0.55,
        ),
    )


def _label_dict(G: nx.Graph, max_shown: int = 12) -> dict:
    """Küçük graflarda herkesi, büyüklerde top-N'i etiketler."""
    if G.number_of_nodes() <= 20:
        return {n: _truncate_label(str(n)) for n in G.nodes()}
    top = _top_nodes_by_degree(G, max_shown)
    return {n: _truncate_label(str(n)) for n in G.nodes() if n in top}


def _font_size(G: nx.Graph) -> int:
    n = G.number_of_nodes()
    if n <= 15: return 8
    if n <= 30: return 7
    return 6


def _save(fig, path: str):
    """Figürü kaydeder ve kapatır."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    fig.savefig(path, bbox_inches="tight", facecolor=fig.get_facecolor())
    plt.close(fig)
    logger.info(f"Grafik kaydedildi: {path}")


# ---------------------------------------------------------------------------
# 1. Genel ağ grafiği
# ---------------------------------------------------------------------------

def plot_general_network(G: nx.Graph, output_path: str):
    if G.number_of_nodes() == 0:
        logger.warning("Boş graf — general_network atlanıyor.")
        return

    pos = _layout(G)
    degrees = dict(G.degree())
    weights = [G[u][v].get("weight", 0.3) for u, v in G.edges()]

    node_sizes = [300 + degrees.get(n, 0) * 120 for n in G.nodes()]
    node_colors = [PALETTE[degrees.get(n, 0) % len(PALETTE)] for n in G.nodes()]
    edge_widths = [0.5 + w * 2.5 for w in weights]

    labels = _label_dict(G)
    fs = _font_size(G)

    fig, ax = plt.subplots(figsize=(14, 10), facecolor="#0f1117")
    ax.set_facecolor("#0f1117")

    nx.draw_networkx_edges(G, pos, ax=ax, width=edge_widths,
                           edge_color="#aaaaaa", alpha=0.4)
    nx.draw_networkx_nodes(G, pos, ax=ax, node_size=node_sizes,
                           node_color=node_colors, alpha=0.90)
    _draw_labels_on_nodes(ax, G, pos, labels, font_size=fs)

    ax.set_title("Genel Rekabet Ağı", color="white", pad=15, fontsize=14, fontweight="bold")
    ax.axis("off")

    # Legend: derece → boyut
    for deg, lbl in [(0, "Düşük Derece"), (3, "Orta"), (6, "Yüksek Derece")]:
        ax.scatter([], [], s=300 + deg * 120, c=PALETTE[deg % len(PALETTE)],
                   label=lbl, alpha=0.85)
    ax.legend(loc="upper left", facecolor="#1a1d27", labelcolor="white",
              framealpha=0.7, fontsize=8)

    _save(fig, output_path)


# ---------------------------------------------------------------------------
# 2. Degree Centrality Ağı
# ---------------------------------------------------------------------------

def plot_degree_centrality(G: nx.Graph, centrality_df: pd.DataFrame, output_path: str):
    if G.number_of_nodes() == 0:
        return

    pos = _layout(G)
    dc = dict(zip(centrality_df["node"], centrality_df["degree_centrality"])) \
        if not centrality_df.empty else nx.degree_centrality(G)

    sizes = [200 + dc.get(n, 0) * 3000 for n in G.nodes()]
    cmap = cm.plasma
    norm = mcolors.Normalize(vmin=0, vmax=max(dc.values()) if dc else 1)
    colors = [cmap(norm(dc.get(n, 0))) for n in G.nodes()]

    labels = _label_dict(G)
    fs = _font_size(G)

    fig, ax = plt.subplots(figsize=(13, 9), facecolor="#0f1117")
    ax.set_facecolor("#0f1117")

    nx.draw_networkx_edges(G, pos, ax=ax, alpha=0.3,
                           edge_color="#888888", width=0.8)
    nx.draw_networkx_nodes(G, pos, ax=ax, node_size=sizes,
                           node_color=colors, alpha=0.9)
    _draw_labels_on_nodes(ax, G, pos, labels, font_size=fs)

    sm = plt.cm.ScalarMappable(cmap=cmap, norm=norm)
    sm.set_array([])
    cbar = fig.colorbar(sm, ax=ax, shrink=0.6, pad=0.02)
    cbar.set_label("Degree Centrality", color="white", fontsize=9)
    cbar.ax.yaxis.set_tick_params(color="white")
    plt.setp(plt.getp(cbar.ax.axes, "yticklabels"), color="white")

    ax.set_title("Degree Centrality Ağı", color="white", pad=15,
                 fontsize=14, fontweight="bold")
    ax.axis("off")
    _save(fig, output_path)


# ---------------------------------------------------------------------------
# 3. Betweenness Ağı
# ---------------------------------------------------------------------------

def plot_betweenness_network(G: nx.Graph, centrality_df: pd.DataFrame, output_path: str):
    if G.number_of_nodes() == 0:
        return

    pos = _layout(G)
    bc = dict(zip(centrality_df["node"], centrality_df["betweenness_centrality"])) \
        if not centrality_df.empty else nx.betweenness_centrality(G, weight="weight")

    sizes = [150 + bc.get(n, 0) * 5000 for n in G.nodes()]
    cmap = cm.YlOrRd
    norm = mcolors.Normalize(vmin=0, vmax=max(bc.values()) if bc else 1)
    colors = [cmap(norm(bc.get(n, 0))) for n in G.nodes()]

    labels = _label_dict(G)
    fs = _font_size(G)

    fig, ax = plt.subplots(figsize=(13, 9), facecolor="#0f1117")
    ax.set_facecolor("#0f1117")

    nx.draw_networkx_edges(G, pos, ax=ax, alpha=0.3,
                           edge_color="#888888", width=0.8)
    nx.draw_networkx_nodes(G, pos, ax=ax, node_size=sizes,
                           node_color=colors, alpha=0.9)
    _draw_labels_on_nodes(ax, G, pos, labels, font_size=fs)

    sm = plt.cm.ScalarMappable(cmap=cmap, norm=norm)
    sm.set_array([])
    cbar = fig.colorbar(sm, ax=ax, shrink=0.6, pad=0.02)
    cbar.set_label("Betweenness Centrality", color="white", fontsize=9)
    cbar.ax.yaxis.set_tick_params(color="white")
    plt.setp(plt.getp(cbar.ax.axes, "yticklabels"), color="white")

    ax.set_title("Betweenness Centrality (Köprü Kafeler)", color="white",
                 pad=15, fontsize=14, fontweight="bold")
    ax.axis("off")
    _save(fig, output_path)


# ---------------------------------------------------------------------------
# 4. Community Ağı
# ---------------------------------------------------------------------------

def plot_community_network(G: nx.Graph, output_path: str):
    if G.number_of_nodes() == 0:
        return

    pos = _layout(G)
    communities = nx.get_node_attributes(G, "community_id")
    unique_cids = sorted(set(communities.values())) if communities else [0]

    cmap = plt.get_cmap("tab10", max(len(unique_cids), 1))
    color_map = {cid: cmap(i) for i, cid in enumerate(unique_cids)}
    colors = [color_map.get(communities.get(n, 0), "#888888") for n in G.nodes()]

    degrees = dict(G.degree())
    sizes = [200 + degrees.get(n, 0) * 100 for n in G.nodes()]

    labels = _label_dict(G)
    fs = _font_size(G)

    fig, ax = plt.subplots(figsize=(14, 10), facecolor="#0f1117")
    ax.set_facecolor("#0f1117")

    nx.draw_networkx_edges(G, pos, ax=ax, alpha=0.25,
                           edge_color="#aaaaaa", width=0.6)
    nx.draw_networkx_nodes(G, pos, ax=ax, node_size=sizes,
                           node_color=colors, alpha=0.88)
    _draw_labels_on_nodes(ax, G, pos, labels, font_size=fs)

    # Topluluk legend
    for cid in unique_cids[:10]:
        ax.scatter([], [], color=color_map[cid], label=f"Topluluk {cid}", s=80, alpha=0.9)
    ax.legend(loc="upper left", facecolor="#1a1d27", labelcolor="white",
              framealpha=0.7, fontsize=8, title="Topluluklar",
              title_fontsize=9)
    ax.set_title("Topluluk Analizi (Community Detection)", color="white",
                 pad=15, fontsize=14, fontweight="bold")
    ax.axis("off")
    _save(fig, output_path)


# ---------------------------------------------------------------------------
# 5. Derece Dağılımı
# ---------------------------------------------------------------------------

def plot_degree_distribution(G: nx.Graph, output_path: str):
    if G.number_of_nodes() == 0:
        return

    from collections import Counter
    degrees = [d for _, d in G.degree()]
    cnt = Counter(degrees)
    x = sorted(cnt.keys())
    y = [cnt[k] for k in x]

    fig, axes = plt.subplots(1, 2, figsize=(14, 5), facecolor="#0f1117")
    fig.suptitle("Derece Dağılımı", color="white", fontsize=14, fontweight="bold")

    # Bar chart
    ax = axes[0]
    ax.set_facecolor("#1a1d27")
    bars = ax.bar(x, y, color=PALETTE[0], edgecolor="#555555", width=0.7, alpha=0.85)
    ax.set_xlabel("Derece (k)", color="white")
    ax.set_ylabel("Node Sayısı", color="white")
    ax.set_title("Frekans Dağılımı", color="white")
    ax.tick_params(colors="white")
    for spine in ax.spines.values():
        spine.set_edgecolor("#444444")

    # Log-log scatter
    ax2 = axes[1]
    ax2.set_facecolor("#1a1d27")
    if len(x) > 1:
        ax2.loglog(x, y, "o-", color=PALETTE[2], markersize=6, linewidth=1.5, alpha=0.85)
    else:
        ax2.plot(x, y, "o", color=PALETTE[2], markersize=8)
    ax2.set_xlabel("Derece (k) — log", color="white")
    ax2.set_ylabel("Node Sayısı — log", color="white")
    ax2.set_title("Log-Log Dağılım", color="white")
    ax2.tick_params(colors="white")
    for spine in ax2.spines.values():
        spine.set_edgecolor("#444444")

    fig.tight_layout()
    _save(fig, output_path)


# ---------------------------------------------------------------------------
# 6-8. Top 10 Merkezilik Bar Chart
# ---------------------------------------------------------------------------

def _plot_top10_bar(centrality_df: pd.DataFrame, metric: str,
                    title: str, output_path: str, color: str = "#4C72B0"):
    if centrality_df.empty or metric not in centrality_df.columns:
        logger.warning(f"'{metric}' sütunu bulunamadı, grafik atlanıyor.")
        return

    top10 = centrality_df[["node", metric]].nlargest(10, metric).sort_values(metric)

    fig, ax = plt.subplots(figsize=(11, 6), facecolor="#0f1117")
    ax.set_facecolor("#1a1d27")

    labels = [_truncate_label(str(n), 22) for n in top10["node"]]
    values = top10[metric].values

    bars = ax.barh(labels, values, color=color, edgecolor="#555555",
                   alpha=0.87, height=0.65)
    for bar, val in zip(bars, values):
        ax.text(bar.get_width() + max(values) * 0.01, bar.get_y() + bar.get_height() / 2,
                f"{val:.4f}", va="center", ha="left", color="white", fontsize=8)

    ax.set_xlabel(metric.replace("_", " ").title(), color="white")
    ax.set_title(title, color="white", pad=12, fontsize=13, fontweight="bold")
    ax.tick_params(colors="white")
    ax.set_xlim(0, max(values) * 1.18 if len(values) > 0 else 1)
    for spine in ax.spines.values():
        spine.set_edgecolor("#444444")

    fig.tight_layout()
    _save(fig, output_path)


# ---------------------------------------------------------------------------
# Ana pipeline
# ---------------------------------------------------------------------------

def run_visualization(G: nx.Graph, centrality_df: pd.DataFrame, graphs_dir: str):
    """
    Tüm grafikleri üretir ve outputs/graphs/ altına kaydeder.
    """
    os.makedirs(graphs_dir, exist_ok=True)

    def p(fname): return os.path.join(graphs_dir, fname)

    logger.info("Görseller üretiliyor...")

    plot_general_network(G, p("general_network.png"))
    plot_degree_centrality(G, centrality_df, p("degree_centrality_network.png"))
    plot_betweenness_network(G, centrality_df, p("betweenness_network.png"))
    plot_community_network(G, p("community_network.png"))
    plot_degree_distribution(G, p("degree_distribution.png"))

    _plot_top10_bar(centrality_df, "degree_centrality",
                    "Top 10 — Degree Centrality", p("top10_degree_centrality.png"),
                    color="#4C72B0")
    _plot_top10_bar(centrality_df, "betweenness_centrality",
                    "Top 10 — Betweenness Centrality", p("top10_betweenness_centrality.png"),
                    color="#DD8452")
    _plot_top10_bar(centrality_df, "pagerank",
                    "Top 10 — PageRank", p("top10_pagerank.png"),
                    color="#55A868")

    logger.info(f"Tüm görseller kaydedildi: {graphs_dir}")
