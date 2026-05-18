# -*- coding: utf-8 -*-
"""
graph_builder.py
----------------
İşletmeler arasındaki rekabet/benzerlik skorlarını hesaplayarak
NetworkX grafiğini ve edge listesini oluşturan modül.

Rekabet skoru formülü:
  competition_score =
      0.30 * location_similarity +
      0.20 * rating_similarity +
      0.15 * review_count_similarity +
      0.30 * text_similarity +
      0.05 * category_similarity

Edge eşiği: competition_score >= 0.45
"""

import os
import logging
import math

import numpy as np
import pandas as pd
import networkx as nx
from sklearn.metrics.pairwise import cosine_similarity

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Ağırlık katsayıları
# ---------------------------------------------------------------------------

WEIGHTS = {
    "location":     0.30,
    "rating":       0.20,
    "review_count": 0.15,
    "text":         0.30,
    "category":     0.05,
}

EDGE_THRESHOLD = 0.40   # Bu değerin üzerindeki çiftler edge alır

# ---------------------------------------------------------------------------
# Benzerlik fonksiyonları
# ---------------------------------------------------------------------------

def haversine_km(lat1, lon1, lat2, lon2) -> float:
    """İki koordinat arasındaki Haversine mesafesini km cinsinden döndürür."""
    R = 6371.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lambda = math.radians(lon2 - lon1)
    a = math.sin(d_phi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2) ** 2
    return R * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def location_similarity(lat1, lon1, lat2, lon2,
                        addr1: str = "", addr2: str = "",
                        max_km: float = 5.0) -> float:
    """
    Konum benzerliği skoru (0–1).
    Koordinat varsa Haversine kullanır, yoksa adres benzerliğine bakılır.
    """
    has_coord = (
        _is_valid_coord(lat1) and _is_valid_coord(lon1) and
        _is_valid_coord(lat2) and _is_valid_coord(lon2)
    )
    if has_coord:
        dist = haversine_km(lat1, lon1, lat2, lon2)
        # max_km üzerinde 0, 0'da 1 olacak şekilde üstel azalış
        return float(np.exp(-dist / (max_km / 3)))
    else:
        # Adres benzerliği (ortak kelime yüzdesi)
        return _address_similarity(addr1, addr2)


def _is_valid_coord(val) -> bool:
    try:
        return not math.isnan(float(val))
    except (TypeError, ValueError):
        return False


def _address_similarity(a1: str, a2: str) -> float:
    """İki adres metni arasındaki Jaccard benzerliği."""
    s1 = set(str(a1).lower().split())
    s2 = set(str(a2).lower().split())
    if not s1 or not s2:
        return 0.0
    intersection = len(s1 & s2)
    union = len(s1 | s2)
    return intersection / union if union > 0 else 0.0


def rating_similarity(r1, r2) -> float:
    """Puan benzerliği: fark azsa yüksek skor (0–1)."""
    try:
        r1, r2 = float(r1), float(r2)
        diff = abs(r1 - r2)
        return max(0.0, 1.0 - diff / 5.0)
    except (TypeError, ValueError):
        return 0.5   # Bilinmiyorsa nötr değer


def review_count_similarity(rc1, rc2) -> float:
    """
    Yorum sayısı benzerliği.
    Log normalize edilerek karşılaştırılır.
    """
    try:
        rc1 = max(float(rc1), 1)
        rc2 = max(float(rc2), 1)
        log1 = math.log1p(rc1)
        log2 = math.log1p(rc2)
        diff = abs(log1 - log2)
        max_log = max(log1, log2, 1.0)
        return max(0.0, 1.0 - diff / max_log)
    except (TypeError, ValueError):
        return 0.5


def text_similarity_cosine(vec1: list, vec2: list) -> float:
    """
    Kategori skor vektörleri arasında cosine similarity hesaplar.
    vec: [price, service, taste, atmosphere, study, social]
    """
    a = np.array(vec1, dtype=float).reshape(1, -1)
    b = np.array(vec2, dtype=float).reshape(1, -1)
    if np.linalg.norm(a) == 0 or np.linalg.norm(b) == 0:
        return 0.0
    return float(cosine_similarity(a, b)[0][0])


def category_similarity(cat1: str, cat2: str) -> float:
    """Kategori aynıysa 1, değilse 0."""
    if not cat1 or not cat2:
        return 0.5
    return 1.0 if str(cat1).strip().lower() == str(cat2).strip().lower() else 0.0


# ---------------------------------------------------------------------------
# Rekabet skoru
# ---------------------------------------------------------------------------

SCORE_COLS = ["price_score", "service_score", "taste_score",
              "atmosphere_score", "study_score", "social_score"]


def compute_competition_score(row1: pd.Series, row2: pd.Series) -> dict:
    """
    İki işletme arasındaki rekabet skorunu ve bileşen skorlarını hesaplar.
    """
    loc_sim = location_similarity(
        row1.get("latitude"), row1.get("longitude"),
        row2.get("latitude"), row2.get("longitude"),
        addr1=str(row1.get("address", "")),
        addr2=str(row2.get("address", "")),
    )

    rat_sim = rating_similarity(row1.get("rating"), row2.get("rating"))

    rev_sim = review_count_similarity(
        row1.get("review_count", 0), row2.get("review_count", 0)
    )

    vec1 = [row1.get(c, 0) or 0 for c in SCORE_COLS]
    vec2 = [row2.get(c, 0) or 0 for c in SCORE_COLS]
    txt_sim = text_similarity_cosine(vec1, vec2)

    cat_sim = category_similarity(
        str(row1.get("category", "")), str(row2.get("category", ""))
    )

    total = (
        WEIGHTS["location"]     * loc_sim +
        WEIGHTS["rating"]       * rat_sim +
        WEIGHTS["review_count"] * rev_sim +
        WEIGHTS["text"]         * txt_sim +
        WEIGHTS["category"]     * cat_sim
    )

    return {
        "competition_score":   round(total, 4),
        "location_similarity": round(loc_sim, 4),
        "rating_similarity":   round(rat_sim, 4),
        "review_similarity":   round(rev_sim, 4),
        "text_similarity":     round(txt_sim, 4),
        "category_similarity": round(cat_sim, 4),
    }


# ---------------------------------------------------------------------------
# Grafik oluşturma
# ---------------------------------------------------------------------------

def build_graph(df: pd.DataFrame, threshold: float = EDGE_THRESHOLD) -> tuple:
    """
    İşletme DataFrame'inden NetworkX grafik ve edge listesi oluşturur.

    Returns:
        G (nx.Graph): Ağırlıklı, yönsüz graf
        edges_df (pd.DataFrame): Edge listesi DataFrame'i
    """
    G = nx.Graph()
    edges = []

    # Node'ları ekle
    for idx, row in df.iterrows():
        node_id = row.get("name", f"node_{idx}")
        attrs = {
            "name":           str(row.get("name", "")),
            "rating":         row.get("rating", np.nan),
            "review_count":   row.get("review_count", 0),
            "category":       str(row.get("category", "")),
            "address":        str(row.get("address", "")),
            "latitude":       row.get("latitude", np.nan),
            "longitude":      row.get("longitude", np.nan),
            "price_score":    row.get("price_score", 0),
            "service_score":  row.get("service_score", 0),
            "taste_score":    row.get("taste_score", 0),
            "atmosphere_score": row.get("atmosphere_score", 0),
            "study_score":    row.get("study_score", 0),
            "social_score":   row.get("social_score", 0),
            "maps_url":       str(row.get("maps_url", "")),
        }
        G.add_node(node_id, **attrs)

    # Edge'leri hesapla (O(n²) — küçük veri setleri için uygun)
    node_list = list(df.iterrows())
    n = len(node_list)

    logger.info(f"Edge hesaplama başlıyor: {n} işletme → maks {n*(n-1)//2} çift")

    for i in range(n):
        for j in range(i + 1, n):
            idx_i, row_i = node_list[i]
            idx_j, row_j = node_list[j]

            name_i = row_i.get("name", f"node_{idx_i}")
            name_j = row_j.get("name", f"node_{idx_j}")

            scores = compute_competition_score(row_i, row_j)
            comp_score = scores["competition_score"]

            if comp_score >= threshold:
                G.add_edge(name_i, name_j, weight=comp_score, **scores)
                edges.append({
                    "source": name_i,
                    "target": name_j,
                    "weight": comp_score,
                    **scores,
                })

    edges_df = pd.DataFrame(edges)
    logger.info(f"Graf oluşturuldu: {G.number_of_nodes()} node, {G.number_of_edges()} edge")

    return G, edges_df


def save_edges(edges_df: pd.DataFrame, output_dir: str) -> str:
    """Edge listesini CSV olarak kaydeder."""
    os.makedirs(output_dir, exist_ok=True)
    path = os.path.join(output_dir, "edges_competition.csv")
    edges_df.to_csv(path, index=False, encoding="utf-8-sig")
    logger.info(f"Edge listesi kaydedildi: {path}")
    return path


def run_graph_builder(df: pd.DataFrame, output_dir: str, threshold: float = EDGE_THRESHOLD) -> tuple:
    """
    Tam graph builder pipeline'ı.
    Eğer ilk eşik değeri hiç edge üretmezse eşiği otomatik olarak
    0.15'e kadar yarıya düşürerek yeniden dener.
    Returns: (G, edges_df)
    """
    current_thresh = threshold
    G, edges_df = build_graph(df, threshold=current_thresh)

    # Otomatik eşik düşürme: edge yoksa tekrar dene
    while edges_df.empty and current_thresh > 0.15:
        current_thresh = round(current_thresh * 0.7, 3)
        logger.warning(
            f"Hiç edge oluşturulamadı — eşik {current_thresh:.3f}'e düşürülerek yeniden deneniyor."
        )
        G, edges_df = build_graph(df, threshold=current_thresh)

    if not edges_df.empty:
        save_edges(edges_df, output_dir)
        if current_thresh != threshold:
            logger.info(f"Kullanılan nihai eşik: {current_thresh} (orijinal: {threshold})")
    else:
        logger.warning("Minimum eşikte bile edge üretilemedi. İşletme sayısı çok az olabilir.")
        pd.DataFrame(columns=["source", "target", "weight"]).to_csv(
            os.path.join(output_dir, "edges_competition.csv"),
            index=False, encoding="utf-8-sig"
        )
    return G, edges_df
