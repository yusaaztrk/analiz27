# -*- coding: utf-8 -*-
"""
community_analysis.py
---------------------
Louvain (python-louvain) veya NetworkX greedy_modularity_communities
ile topluluk tespiti yapar.

Çıktılar:
  - Her node'a community_id atanır
  - community_summary.csv üretilir
  - Modularity değeri hesaplanır
"""

import os
import logging
from collections import defaultdict

import pandas as pd
import networkx as nx

logger = logging.getLogger(__name__)


def detect_communities(G: nx.Graph) -> tuple:
    """
    Topluluk tespiti yapar.

    Önce python-louvain dener, başarısız olursa
    NetworkX greedy_modularity_communities kullanır.

    Returns:
        partition (dict): {node: community_id}
        modularity (float)
        method (str): kullanılan yöntem
    """
    if G.number_of_nodes() == 0:
        return {}, 0.0, "none"

    # ----- Louvain denemesi -----
    try:
        import community as community_louvain  # python-louvain paketi
        partition = community_louvain.best_partition(G, weight="weight")
        modularity = community_louvain.modularity(partition, G, weight="weight")
        logger.info(f"Louvain topluluğu tespiti tamamlandı. Modularity: {modularity:.4f}")
        return partition, round(modularity, 4), "Louvain"

    except ImportError:
        logger.warning("python-louvain bulunamadı, NetworkX greedy fallback kullanılıyor.")

    except Exception as e:
        logger.warning(f"Louvain hatası: {e} — fallback kullanılıyor.")

    # ----- NetworkX Greedy Modularity fallback -----
    try:
        communities = list(nx.algorithms.community.greedy_modularity_communities(G, weight="weight"))
        partition = {}
        for cid, comm in enumerate(communities):
            for node in comm:
                partition[node] = cid
        modularity = nx.algorithms.community.modularity(G, communities, weight="weight")
        logger.info(f"Greedy modularity tespiti tamamlandı. Modularity: {modularity:.4f}")
        return partition, round(modularity, 4), "Greedy Modularity"

    except Exception as e:
        logger.error(f"Topluluk tespiti tamamen başarısız: {e}")
        # Her node kendi topluluğu olsun
        partition = {n: i for i, n in enumerate(G.nodes())}
        return partition, 0.0, "None (fallback)"


def add_community_to_graph(G: nx.Graph, partition: dict) -> nx.Graph:
    """Her node'a community_id attribute'u ekler."""
    nx.set_node_attributes(G, partition, "community_id")
    return G


def build_community_summary(G: nx.Graph, partition: dict, modularity: float, method: str) -> pd.DataFrame:
    """
    community_summary.csv için DataFrame üretir.
    Her satır bir topluluk: id, üye sayısı, üye isimleri, ort. puan vb.
    """
    if not partition:
        return pd.DataFrame()

    communities = defaultdict(list)
    for node, cid in partition.items():
        communities[cid].append(node)

    rows = []
    for cid, members in sorted(communities.items(), key=lambda x: -len(x[1])):
        ratings = []
        for m in members:
            r = G.nodes[m].get("rating")
            try:
                ratings.append(float(r))
            except (TypeError, ValueError):
                pass

        rows.append({
            "community_id":    cid,
            "member_count":    len(members),
            "members":         "; ".join(str(m) for m in members),
            "avg_rating":      round(sum(ratings) / len(ratings), 2) if ratings else "",
            "modularity":      modularity,
            "method":          method,
        })

    return pd.DataFrame(rows)


def run_community_analysis(G: nx.Graph, output_dir: str) -> tuple:
    """
    Tam topluluk analizi pipeline'ı.

    Returns:
        G: community_id attribute'u eklenmiş graf
        partition: {node: community_id}
        summary_df: community_summary DataFrame
        modularity: float
    """
    os.makedirs(output_dir, exist_ok=True)

    partition, modularity, method = detect_communities(G)
    G = add_community_to_graph(G, partition)

    summary_df = build_community_summary(G, partition, modularity, method)

    summary_path = os.path.join(output_dir, "community_summary.csv")
    summary_df.to_csv(summary_path, index=False, encoding="utf-8-sig")
    logger.info(f"Community özeti kaydedildi: {summary_path}")

    n_communities = len(set(partition.values())) if partition else 0
    logger.info(
        f"Topluluk sayısı: {n_communities} | "
        f"Modularity: {modularity} | Yöntem: {method}"
    )

    return G, partition, summary_df, modularity
