# -*- coding: utf-8 -*-
"""
network_metrics.py
------------------
NetworkX ile ağ ölçütleri ve merkezilik analizleri hesaplayan modül.

Temel ölçütler:
  - Düğüm/kenar sayısı, yoğunluk, derece dağılımı
  - Çap, ortalama en kısa yol (en büyük bağlı bileşen üzerinde)
  - Kümeleme katsayısı, bağlı bileşen sayısı

Merkezilik analizleri:
  - Degree, Betweenness, Closeness, Eigenvector, PageRank
"""

import os
import logging
import warnings

import numpy as np
import pandas as pd
import networkx as nx

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Temel ağ ölçütleri
# ---------------------------------------------------------------------------

def compute_basic_metrics(G: nx.Graph) -> dict:
    """
    Grafın temel ölçütlerini hesaplar.
    Kopuk ağlarda çap ve ort. yol en büyük bileşen üzerinden hesaplanır.
    """
    n = G.number_of_nodes()
    m = G.number_of_edges()
    density = nx.density(G)

    degrees = [d for _, d in G.degree()]
    avg_degree = np.mean(degrees) if degrees else 0.0
    max_degree = max(degrees) if degrees else 0
    min_degree = min(degrees) if degrees else 0

    clustering = nx.average_clustering(G, weight="weight") if n > 0 else 0.0

    components = list(nx.connected_components(G))
    n_components = len(components)
    largest_cc = max(components, key=len) if components else set()
    largest_cc_ratio = len(largest_cc) / n if n > 0 else 0.0

    # Çap ve ort. yol sadece en büyük bileşen üzerinde
    diameter = None
    avg_shortest_path = None

    if n_components > 0:
        subG = G.subgraph(largest_cc).copy()
        if nx.is_connected(subG) and subG.number_of_nodes() > 1:
            try:
                diameter = nx.diameter(subG)
                avg_shortest_path = nx.average_shortest_path_length(subG)
            except Exception as e:
                logger.warning(f"Çap/ort. yol hesaplanamadı: {e}")

    metrics = {
        "node_count":           n,
        "edge_count":           m,
        "density":              round(density, 4),
        "avg_degree":           round(avg_degree, 4),
        "max_degree":           max_degree,
        "min_degree":           min_degree,
        "diameter":             diameter if diameter is not None else "N/A",
        "avg_shortest_path":    round(avg_shortest_path, 4) if avg_shortest_path else "N/A",
        "avg_clustering":       round(clustering, 4),
        "n_components":         n_components,
        "largest_cc_size":      len(largest_cc),
        "largest_cc_ratio":     round(largest_cc_ratio, 4),
    }

    return metrics


def get_degree_distribution(G: nx.Graph) -> pd.DataFrame:
    """Derece dağılımını DataFrame olarak döndürür."""
    deg_seq = sorted([d for _, d in G.degree()])
    from collections import Counter
    cnt = Counter(deg_seq)
    df = pd.DataFrame(list(cnt.items()), columns=["degree", "count"]).sort_values("degree")
    return df


# ---------------------------------------------------------------------------
# Merkezilik hesaplama
# ---------------------------------------------------------------------------

def compute_centralities(G: nx.Graph) -> pd.DataFrame:
    """
    5 merkezilik ölçütünü hesaplar ve node başına tek bir DataFrame döndürür.
    """
    if G.number_of_nodes() == 0:
        return pd.DataFrame()

    # Degree centrality
    dc = nx.degree_centrality(G)

    # Betweenness centrality
    try:
        bc = nx.betweenness_centrality(G, weight="weight", normalized=True)
    except Exception as e:
        logger.warning(f"Betweenness hesaplanamadı: {e}")
        bc = {n: 0.0 for n in G.nodes()}

    # Closeness centrality
    try:
        cc = nx.closeness_centrality(G)
    except Exception as e:
        logger.warning(f"Closeness hesaplanamadı: {e}")
        cc = {n: 0.0 for n in G.nodes()}

    # Eigenvector centrality
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            ec = nx.eigenvector_centrality(G, weight="weight", max_iter=1000)
    except Exception as e:
        logger.warning(f"Eigenvector hesaplanamadı: {e}")
        ec = {n: 0.0 for n in G.nodes()}

    # PageRank
    try:
        pr = nx.pagerank(G, weight="weight")
    except Exception as e:
        logger.warning(f"PageRank hesaplanamadı: {e}")
        pr = {n: 0.0 for n in G.nodes()}

    rows = []
    for node in G.nodes():
        rows.append({
            "node":                  node,
            "degree":                G.degree(node),
            "degree_centrality":     round(dc.get(node, 0), 6),
            "betweenness_centrality": round(bc.get(node, 0), 6),
            "closeness_centrality":  round(cc.get(node, 0), 6),
            "eigenvector_centrality": round(ec.get(node, 0), 6),
            "pagerank":              round(pr.get(node, 0), 6),
        })

    df = pd.DataFrame(rows).sort_values("degree_centrality", ascending=False)
    return df


# ---------------------------------------------------------------------------
# Top-N tabloları
# ---------------------------------------------------------------------------

def get_top_n(centrality_df: pd.DataFrame, metric: str, n: int = 5) -> pd.DataFrame:
    """Belirli bir merkezilik ölçütüne göre ilk N node'u döndürür."""
    if centrality_df.empty or metric not in centrality_df.columns:
        return pd.DataFrame()
    return centrality_df[["node", metric]].nlargest(n, metric).reset_index(drop=True)


# ---------------------------------------------------------------------------
# Ana pipeline
# ---------------------------------------------------------------------------

def run_network_metrics(G: nx.Graph, output_dir: str) -> tuple:
    """
    Tam ağ metrikleri pipeline'ı.
    Sonuçları CSV olarak kaydeder.

    Returns: (basic_metrics_dict, centrality_df)
    """
    tables_dir = output_dir
    os.makedirs(tables_dir, exist_ok=True)

    logger.info("Temel ağ ölçütleri hesaplanıyor...")
    basic = compute_basic_metrics(G)

    # Temel ölçütler CSV
    basic_df = pd.DataFrame([basic]).T.reset_index()
    basic_df.columns = ["metric", "value"]
    basic_df.to_csv(os.path.join(tables_dir, "basic_metrics.csv"), index=False, encoding="utf-8-sig")

    logger.info("Merkezilik analizleri hesaplanıyor...")
    centrality_df = compute_centralities(G)

    if not centrality_df.empty:
        # Tüm merkezilik değerleri
        centrality_df.to_csv(
            os.path.join(tables_dir, "all_node_centralities.csv"),
            index=False, encoding="utf-8-sig"
        )

        # Top 5'ler
        metrics_map = {
            "centrality_degree_top5":      "degree_centrality",
            "centrality_betweenness_top5": "betweenness_centrality",
            "centrality_closeness_top5":   "closeness_centrality",
            "centrality_eigenvector_top5": "eigenvector_centrality",
            "pagerank_top5":               "pagerank",
        }
        for fname, col in metrics_map.items():
            top = get_top_n(centrality_df, col)
            top.to_csv(os.path.join(tables_dir, f"{fname}.csv"), index=False, encoding="utf-8-sig")

    # Derece dağılımı
    deg_dist = get_degree_distribution(G)
    deg_dist.to_csv(os.path.join(tables_dir, "degree_distribution.csv"), index=False, encoding="utf-8-sig")

    logger.info(f"Tüm metrik tabloları kaydedildi: {tables_dir}")

    return basic, centrality_df
