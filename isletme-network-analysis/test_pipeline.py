# -*- coding: utf-8 -*-
"""
test_pipeline.py
----------------
Projeyi demo veri ile eksiksiz test eder (Selenium olmadan).
Calıştır: python test_pipeline.py
"""

import sys, os, random
import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

os.makedirs("data", exist_ok=True)
os.makedirs("outputs/graphs", exist_ok=True)
os.makedirs("outputs/tables", exist_ok=True)

random.seed(42)
np.random.seed(42)

print("=" * 55)
print("  ISLETME AG ANALIZI - PIPELINE TEST")
print("=" * 55)

# ── ADIM 1: Demo veri ──────────────────────────────────────
sample_reviews = [
    "kahve cok guzeldi fiyatlar uygun ortam sakin calisma icin ideal wifi hizli priz var",
    "garson hizli guleryuzlu servis cok iyi pasta nefisti kahve kaliteli espresso harika",
    "wifi hizli priz var ogrenci dostu mekan sessiz ders calistim laptop kullandim",
    "aile ile geldik cocuklar memnun kaldi ortam ferah dekorasyon sik sohbet guzel",
    "pahali geldi ama kahve kaliteli servis yavas ortam cok kalabalikti bekleme uzun",
    "arkadaslarla bulusma icin ideal sohbet ortami muzik guzel ambiyans mukemmel",
    "latte soguktu garsonlar ilgisizdi bekleme uzun kotu servis hizmet yetersiz",
    "taze malzeme lezzetli yemekler pasta nefis waffle krep manzara muhtesem",
    "uygun fiyatli sabah kahvaltisi cok uygun taze urunler ekonomik hesapli",
    "wifi iyi ogrenci gibi rahat calisabiliriz priz var sakin sessiz konsantre",
    "cok guzel bir mekan arkadas ile geldim kahve lezzetli pasta nefis ortam sik",
    "fiyatlar biraz yuksek ama kalite iyi garson ilgili hizli servis verdiler",
]

n = 18
businesses = []
for i in range(n):
    businesses.append({
        "name":             f"Kafe {i+1} Atakum",
        "address":          f"Atakum Mah. {i+1}. Sokak No:{i+2}, Samsun",
        "phone":            f"03621{i:06d}",
        "rating":           round(random.uniform(3.1, 4.9), 1),
        "review_count":     random.randint(12, 480),
        "category":         "kafe",
        "website":          "",
        "maps_url":         f"https://maps.google.com/?q=kafe+atakum+{i}",
        "latitude":         round(41.28 + random.uniform(-0.045, 0.045), 6),
        "longitude":        round(36.33 + random.uniform(-0.045, 0.045), 6),
        "reviews_combined": " | ".join(random.choices(sample_reviews, k=6)),
        "query":            "kafe Atakum Samsun",
        "city":             "Samsun",
        "district":         "Atakum",
    })

biz_df = pd.DataFrame(businesses)
biz_df.to_csv("data/raw_businesses.csv", index=False, encoding="utf-8-sig")
print(f"[1] Demo veri: {len(biz_df)} isletme")

# ── ADIM 2: Temizleme ──────────────────────────────────────
from src.cleaner import clean_businesses
clean_df = clean_businesses(biz_df)
clean_df.to_csv("data/businesses_clean.csv", index=False, encoding="utf-8-sig")
print(f"[2] Temizleme: {len(clean_df)} kayit")

# ── ADIM 3: Metin analizi ──────────────────────────────────
from src.text_analysis import run_text_analysis
clean_df = run_text_analysis(clean_df)
score_cols = ["price_score", "service_score", "taste_score",
              "atmosphere_score", "study_score", "social_score"]
print(f"[3] Metin analizi tamamlandi")
print(f"    Ornek skor: {clean_df[score_cols].iloc[0].round(4).to_dict()}")

# ── ADIM 4: Graph ──────────────────────────────────────────
from src.graph_builder import run_graph_builder
G, edges_df = run_graph_builder(clean_df, output_dir="data", threshold=0.35)
print(f"[4] Graf: {G.number_of_nodes()} node, {G.number_of_edges()} edge")

if G.number_of_nodes() == 0:
    print("    UYARI: Graf bos! Esik dusuruldu: 0.20")
    G, edges_df = run_graph_builder(clean_df, output_dir="data", threshold=0.20)
    print(f"    Yeni graf: {G.number_of_nodes()} node, {G.number_of_edges()} edge")

# ── ADIM 5: Ag metrikleri ──────────────────────────────────
from src.network_metrics import run_network_metrics
basic, centrality_df = run_network_metrics(G, output_dir="outputs/tables")
print(f"[5] Metrikler OK | Yogunluk: {basic['density']} | Ort.Derece: {basic['avg_degree']}")

# ── ADIM 6: Topluluk analizi ───────────────────────────────
from src.community_analysis import run_community_analysis
G, partition, summary_df, modularity = run_community_analysis(G, output_dir="outputs/tables")
n_comm = len(set(partition.values())) if partition else 0
print(f"[6] Topluluk: {n_comm} | Modularity: {modularity}")

# ── ADIM 7: Gorseller ─────────────────────────────────────
from src.visualization import run_visualization
run_visualization(G, centrality_df, graphs_dir="outputs/graphs")
pngs = [f for f in os.listdir("outputs/graphs") if f.endswith(".png")]
print(f"[7] Gorseller: {len(pngs)} PNG")
for p in sorted(pngs):
    size_kb = os.path.getsize(f"outputs/graphs/{p}") // 1024
    print(f"    - {p} ({size_kb} KB)")

# ── ADIM 8: Dayaniklilik ───────────────────────────────────
from src.robustness import run_robustness
rob_df = run_robustness(G, output_dir="outputs/tables")
print(f"[8] Dayaniklilik: {len(rob_df)} senaryo satiri")

# ── ADIM 9: Rapor ──────────────────────────────────────────
from src.report_generator import run_report
run_report(
    G=G,
    metrics=basic,
    centrality_df=centrality_df,
    summary_df=summary_df,
    modularity=modularity,
    robustness_df=rob_df,
    output_dir="outputs",
    city="Samsun",
    district="Atakum",
    biz_type="kafe",
    graphs_dir="outputs/graphs",
)
report_size = os.path.getsize("outputs/report.md")
print(f"[9] Rapor: {report_size} byte")

# ── OZET ───────────────────────────────────────────────────
print()
print("=" * 55)
print("  TUM PIPELINE BASARIYLA TAMAMLANDI!")
print("=" * 55)
print(f"  Graf        : {G.number_of_nodes()} node, {G.number_of_edges()} edge")
print(f"  Yogunluk    : {basic['density']}")
print(f"  Topluluk    : {n_comm}")
print(f"  Modularity  : {modularity}")
print(f"  Gorseller   : {len(pngs)} PNG")
print(f"  Rapor boyutu: {report_size} byte")

if not centrality_df.empty:
    top_degree = centrality_df.nlargest(1, "degree_centrality")["node"].values[0]
    top_between = centrality_df.nlargest(1, "betweenness_centrality")["node"].values[0]
    top_pr = centrality_df.nlargest(1, "pagerank")["node"].values[0]
    print(f"  En merkezi  : {top_degree}")
    print(f"  Kopru node  : {top_between}")
    print(f"  PageRank lid: {top_pr}")

print()
print("  Cikti dosyalari:")
for root, dirs, files in os.walk("outputs"):
    for f in files:
        fpath = os.path.join(root, f)
        print(f"    {fpath} ({os.path.getsize(fpath)} B)")
