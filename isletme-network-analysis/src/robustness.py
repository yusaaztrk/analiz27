# -*- coding: utf-8 -*-
"""
robustness.py
-------------
Ağ dayanıklılık analizi modülü.

Senaryo 1: En yüksek degree centrality node'u çıkar → önce/sonra karşılaştır
Senaryo 2: En yüksek betweenness node'u çıkar → parçalanma analizi
Senaryo 3: Rastgele node çıkar → hedefli vs. rastgele karşılaştırma
"""

import os
import copy
import random
import logging

import pandas as pd
import networkx as nx

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Yardımcı: ağ durumu snapshot
# ---------------------------------------------------------------------------

def _snapshot(G: nx.Graph, label: str) -> dict:
    """Grafın anlık metriklerini dict olarak döndürür."""
    n = G.number_of_nodes()
    m = G.number_of_edges()
    density = nx.density(G) if n > 1 else 0.0
    components = list(nx.connected_components(G))
    n_comp = len(components)
    largest = max(components, key=len) if components else set()
    lcc_ratio = len(largest) / n if n > 0 else 0.0

    return {
        "scenario":          label,
        "node_count":        n,
        "edge_count":        m,
        "density":           round(density, 4),
        "n_components":      n_comp,
        "largest_cc_size":   len(largest),
        "largest_cc_ratio":  round(lcc_ratio, 4),
    }


# ---------------------------------------------------------------------------
# Senaryo 1: En yüksek degree centrality
# ---------------------------------------------------------------------------

def scenario_degree(G: nx.Graph) -> tuple:
    """
    En yüksek degree centrality'ye sahip node'u kaldırır.
    Returns: (before_dict, after_dict, removed_node)
    """
    if G.number_of_nodes() == 0:
        return {}, {}, None

    dc = nx.degree_centrality(G)
    target_node = max(dc, key=dc.get)

    before = _snapshot(G, "Senaryo 1 - Önce (Degree)")
    before["removed_node"] = target_node
    before["removed_node_centrality"] = round(dc[target_node], 6)

    G2 = G.copy()
    G2.remove_node(target_node)

    after = _snapshot(G2, "Senaryo 1 - Sonra (Degree Kaldırıldı)")
    after["removed_node"] = target_node
    after["removed_node_centrality"] = round(dc[target_node], 6)

    logger.info(f"Senaryo 1: '{target_node}' kaldırıldı.")
    return before, after, target_node


# ---------------------------------------------------------------------------
# Senaryo 2: En yüksek betweenness centrality
# ---------------------------------------------------------------------------

def scenario_betweenness(G: nx.Graph) -> tuple:
    """
    En yüksek betweenness centrality'ye sahip node'u kaldırır.
    Returns: (before_dict, after_dict, removed_node)
    """
    if G.number_of_nodes() == 0:
        return {}, {}, None

    bc = nx.betweenness_centrality(G, weight="weight", normalized=True)
    target_node = max(bc, key=bc.get)

    before = _snapshot(G, "Senaryo 2 - Önce (Betweenness)")
    before["removed_node"] = target_node
    before["removed_node_centrality"] = round(bc[target_node], 6)

    G2 = G.copy()
    G2.remove_node(target_node)

    after = _snapshot(G2, "Senaryo 2 - Sonra (Betweenness Kaldırıldı)")
    after["removed_node"] = target_node
    after["removed_node_centrality"] = round(bc[target_node], 6)

    fragmented = (
        nx.number_connected_components(G2) > nx.number_connected_components(G)
    )
    after["fragmentation_occurred"] = fragmented

    logger.info(
        f"Senaryo 2: '{target_node}' kaldırıldı. "
        f"Parçalanma: {'EVET' if fragmented else 'HAYIR'}"
    )
    return before, after, target_node


# ---------------------------------------------------------------------------
# Senaryo 3: Rastgele node
# ---------------------------------------------------------------------------

def scenario_random(G: nx.Graph, seed: int = 42) -> tuple:
    """
    Rastgele seçilen bir node'u kaldırır.
    Returns: (before_dict, after_dict, removed_node)
    """
    if G.number_of_nodes() == 0:
        return {}, {}, None

    random.seed(seed)
    nodes = list(G.nodes())
    target_node = random.choice(nodes)

    before = _snapshot(G, "Senaryo 3 - Önce (Rastgele)")
    before["removed_node"] = target_node

    G2 = G.copy()
    G2.remove_node(target_node)

    after = _snapshot(G2, "Senaryo 3 - Sonra (Rastgele Kaldırıldı)")
    after["removed_node"] = target_node

    logger.info(f"Senaryo 3: Rastgele '{target_node}' kaldırıldı.")
    return before, after, target_node


# ---------------------------------------------------------------------------
# Sonuç yorumlama
# ---------------------------------------------------------------------------

def interpret_robustness(rows: list) -> list:
    """
    Senaryo çiftlerini karşılaştırarak yorum satırları üretir.
    """
    comments = []

    pairs = [
        ("Senaryo 1 - Önce (Degree)",        "Senaryo 1 - Sonra (Degree Kaldırıldı)"),
        ("Senaryo 2 - Önce (Betweenness)",    "Senaryo 2 - Sonra (Betweenness Kaldırıldı)"),
        ("Senaryo 3 - Önce (Rastgele)",       "Senaryo 3 - Sonra (Rastgele Kaldırıldı)"),
    ]

    rows_by_label = {r["scenario"]: r for r in rows}

    for label_before, label_after in pairs:
        b = rows_by_label.get(label_before)
        a = rows_by_label.get(label_after)
        if not b or not a:
            continue

        node_change = b["node_count"] - a["node_count"]
        edge_change = b["edge_count"] - a["edge_count"]
        comp_change = a["n_components"] - b["n_components"]
        density_change = a["density"] - b["density"]

        c = (
            f"[{label_after}] "
            f"'{a.get('removed_node', '?')}' kaldırıldı. "
            f"Edge kaybı: {edge_change}, "
            f"Bileşen değişimi: {comp_change:+d}, "
            f"Yoğunluk değişimi: {density_change:+.4f}."
        )
        if comp_change > 0:
            c += " → Ağ parçalandı (bağlantısallık azaldı)."
        else:
            c += " → Ağ bütünlüğünü korudu."

        comments.append(c)

    return comments


# ---------------------------------------------------------------------------
# Ana pipeline
# ---------------------------------------------------------------------------

def run_robustness(G: nx.Graph, output_dir: str) -> pd.DataFrame:
    """
    Tam dayanıklılık analizi pipeline'ı.
    Returns: robustness_df
    """
    os.makedirs(output_dir, exist_ok=True)

    all_rows = []

    b1, a1, _ = scenario_degree(G)
    b2, a2, _ = scenario_betweenness(G)
    b3, a3, _ = scenario_random(G)

    for r in [b1, a1, b2, a2, b3, a3]:
        if r:
            all_rows.append(r)

    df = pd.DataFrame(all_rows)

    # Yorum sütunu ekle
    comments = interpret_robustness(all_rows)
    comment_map = {}
    for c in comments:
        for r in all_rows:
            if r.get("scenario", "") in c:
                comment_map[r["scenario"]] = c

    df["yorum"] = df["scenario"].map(comment_map).fillna("")

    path = os.path.join(output_dir, "robustness_analysis.csv")
    df.to_csv(path, index=False, encoding="utf-8-sig")
    logger.info(f"Dayanıklılık analizi kaydedildi: {path}")

    return df
