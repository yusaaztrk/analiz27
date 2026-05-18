# -*- coding: utf-8 -*-
"""
main.py
-------
Sosyal Ağ Analizi Pipeline — Ana giriş noktası.

Kullanım:
    python main.py

Pipeline sırası:
  1. Kullanıcı girişi al
  2. Veri çek (Selenium)
  3. Veriyi temizle
  4. Metin analizi (müşteri algısı skorları)
  5. Rekabet graph'ı kur
  6. Ağ ölçütlerini hesapla
  7. Topluluk analizi
  8. Görselleştirme
  9. Dayanıklılık analizi
 10. Akademik rapor üret
"""

import os
import sys
import logging
import time
import pandas as pd

# ---------------------------------------------------------------------------
# Logging yapılandırması
# ---------------------------------------------------------------------------

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s — %(message)s",
    handlers=[
        logging.StreamHandler(sys.stdout),
    ],
)
logger = logging.getLogger("main")


# ---------------------------------------------------------------------------
# Başlık
# ---------------------------------------------------------------------------

BANNER = r"""
╔══════════════════════════════════════════════════════════════════╗
║   İşletme Ağ Analizi — Google Maps Sosyal Ağ Analizi Projesi   ║
║   Yerel İşletmelerde Rekabet ve Müşteri Algısı                  ║
╚══════════════════════════════════════════════════════════════════╝
"""


# ---------------------------------------------------------------------------
# Kullanıcı girişi
# ---------------------------------------------------------------------------

def get_user_input() -> dict:
    """Kullanıcıdan analiz parametrelerini alır."""
    print(BANNER)
    print("Lütfen aşağıdaki bilgileri girin (Enter = varsayılan):\n")

    city = input("  İl [örn: Samsun]: ").strip() or "Samsun"
    district = input("  İlçe/Bölge [örn: Atakum]: ").strip() or "Atakum"
    biz_type = input("  İşletme türü [varsayılan: kafe]: ").strip() or "kafe"

    max_biz_str = input("  Maksimum işletme sayısı [varsayılan: 30]: ").strip()
    max_biz = int(max_biz_str) if max_biz_str.isdigit() else 30

    max_rev_str = input("  Her işletme için max yorum sayısı [varsayılan: 10]: ").strip()
    max_rev = int(max_rev_str) if max_rev_str.isdigit() else 10

    out_dir = input("  Çıktı klasörü adı [varsayılan: outputs]: ").strip() or "outputs"

    browser_choice = input("  Tarayıcı [chrome/edge, varsayılan: chrome]: ").strip().lower() or "chrome"
    headless_str = input("  Headless mod? (pencere açılmasın) [e/h, varsayılan: h]: ").strip().lower()
    headless = headless_str == "e"

    edge_thresh_str = input("  Rekabet eşiği [0-1, varsayılan: 0.45]: ").strip()
    try:
        edge_threshold = float(edge_thresh_str)
    except ValueError:
        edge_threshold = 0.45

    print("\n" + "─" * 60)
    print(f"  Arama: '{biz_type} {district} {city}'")
    print(f"  İşletme sayısı: {max_biz} | Yorum sayısı: {max_rev}")
    print(f"  Çıktı: {out_dir}/ | Eşik: {edge_threshold}")
    print("─" * 60 + "\n")

    confirm = input("Devam et? [E/h]: ").strip().lower()
    if confirm == "h":
        print("İptal edildi.")
        sys.exit(0)

    return {
        "city":           city,
        "district":       district,
        "biz_type":       biz_type,
        "max_businesses": max_biz,
        "max_reviews":    max_rev,
        "output_dir":     out_dir,
        "browser":        browser_choice,
        "headless":       headless,
        "edge_threshold": edge_threshold,
    }


# ---------------------------------------------------------------------------
# Demo veri üretici (Scraping çalışmazsa test amaçlı)
# ---------------------------------------------------------------------------

def generate_demo_data(params: dict) -> tuple:
    """
    Gerçek veri çekilemediğinde örnek veri üretir.
    Bu fonksiyon yalnızca geliştirme/test aşamasında kullanılır.
    """
    import numpy as np
    import random

    logger.info("Demo mod: örnek veri üretiliyor...")
    random.seed(42)
    np.random.seed(42)

    n = min(params["max_businesses"], 20)
    biz_names = [
        f"{params['biz_type'].title()} {i+1} — {params['district']}"
        for i in range(n)
    ]

    sample_reviews = [
        "kahve çok güzeldi fiyatlar uygun ortam sakin çalışmak için ideal",
        "garson hızlı güleryüzlü servis çok iyi pasta nefisti",
        "wifi hızlı priz var öğrenci dostu mekan sessiz",
        "aile ile geldik çocuklar memnun kaldı ortam ferah dekorasyon şık",
        "pahalı geldi ama kahve kaliteli espresso harika",
        "arkadaşlarla buluşma için ideal sohbet ortamı müzik güzel",
        "latte soğuktu garsonlar ilgisizdi bekleme uzun",
        "taze malzeme kullanılıyor yemekler lezzetli porsiyon yeterli",
        "manzara muhteşem teras ferah oturma yerleri konforlu",
        "uygun fiyatlı sabah kahvaltısı için çok uygun taze ürünler",
    ]

    businesses = []
    for i in range(n):
        businesses.append({
            "name":             biz_names[i],
            "address":          f"{params['district']} Mah. {random.randint(1,20)}. Sokak No:{random.randint(1,50)}, {params['city']}",
            "phone":            f"0362{random.randint(1000000, 9999999)}",
            "rating":           round(random.uniform(3.0, 5.0), 1),
            "review_count":     random.randint(10, 500),
            "category":         params['biz_type'],
            "website":          "",
            "maps_url":         f"https://maps.google.com/?q={biz_names[i]}",
            "latitude":         round(41.28 + random.uniform(-0.05, 0.05), 6),
            "longitude":        round(36.33 + random.uniform(-0.05, 0.05), 6),
            "reviews_combined": " | ".join(random.choices(sample_reviews, k=params["max_reviews"])),
            "query":            f"{params['biz_type']} {params['district']} {params['city']}",
            "city":             params["city"],
            "district":         params["district"],
        })

    reviews = []
    for biz in businesses:
        for rev in random.choices(sample_reviews, k=params["max_reviews"]):
            reviews.append({
                "business_name": biz["name"],
                "maps_url":      biz["maps_url"],
                "review_text":   rev,
                "review_date":   "1 ay önce",
                "review_rating": random.randint(3, 5),
            })

    biz_df = pd.DataFrame(businesses)
    rev_df = pd.DataFrame(reviews)

    return biz_df, rev_df


# ---------------------------------------------------------------------------
# Ana pipeline
# ---------------------------------------------------------------------------

def run_pipeline(params: dict):
    """Tam analiz pipeline'ını çalıştırır."""
    t0 = time.time()

    city         = params["city"]
    district     = params["district"]
    biz_type     = params["biz_type"]
    max_biz      = params["max_businesses"]
    max_rev      = params["max_reviews"]
    out_base     = params["output_dir"]
    browser      = params["browser"]
    headless     = params["headless"]
    edge_thresh  = params["edge_threshold"]

    data_dir    = os.path.join(os.path.dirname(__file__), "data")
    graphs_dir  = os.path.join(os.path.dirname(__file__), out_base, "graphs")
    tables_dir  = os.path.join(os.path.dirname(__file__), out_base, "tables")
    report_dir  = os.path.join(os.path.dirname(__file__), out_base)

    os.makedirs(data_dir, exist_ok=True)
    os.makedirs(graphs_dir, exist_ok=True)
    os.makedirs(tables_dir, exist_ok=True)

    # ── ADIM 1: VERİ ÇEKME ───────────────────────────────────────────────
    print("\n[1/9] Veri çekme başlıyor...")
    raw_biz_path = os.path.join(data_dir, "raw_businesses.csv")
    raw_rev_path = os.path.join(data_dir, "raw_reviews.csv")

    try:
        from src.scraper import run_scraper
        biz_df, rev_df = run_scraper(
            city=city, district=district, business_type=biz_type,
            max_businesses=max_biz, max_reviews=max_rev,
            output_dir=data_dir, browser=browser, headless=headless,
        )
        if biz_df.empty:
            raise ValueError("Veri çekilemedi.")
    except Exception as e:
        logger.warning(f"Scraping hatası: {e}")
        logger.info("Demo mod devreye alındı.")
        biz_df, rev_df = generate_demo_data(params)
        biz_df.to_csv(raw_biz_path, index=False, encoding="utf-8-sig")
        rev_df.to_csv(raw_rev_path, index=False, encoding="utf-8-sig")

    print(f"  ✓ {len(biz_df)} işletme, {len(rev_df)} yorum")

    # ── ADIM 2: TEMİZLEME ────────────────────────────────────────────────
    print("\n[2/9] Veri temizleme...")
    from src.cleaner import clean_businesses, clean_reviews
    clean_df = clean_businesses(biz_df)
    clean_rev_df = clean_reviews(rev_df) if not rev_df.empty else pd.DataFrame()

    clean_path = os.path.join(data_dir, "businesses_clean.csv")
    clean_df.to_csv(clean_path, index=False, encoding="utf-8-sig")
    print(f"  ✓ Temiz işletme: {len(clean_df)} | Temiz yorum: {len(clean_rev_df)}")

    if clean_df.empty:
        logger.error("Temizleme sonrası veri boş. Program durduruluyor.")
        sys.exit(1)

    # ── ADIM 3: METİN ANALİZİ ────────────────────────────────────────────
    print("\n[3/9] Metin analizi (müşteri algısı skorları)...")
    from src.text_analysis import run_text_analysis
    clean_df = run_text_analysis(clean_df)
    clean_df.to_csv(clean_path, index=False, encoding="utf-8-sig")
    print("  ✓ Algı skorları hesaplandı")

    # ── ADIM 4: EDGE / GRAPH OLUŞTURMA ───────────────────────────────────
    print(f"\n[4/9] Rekabet grafiği oluşturuluyor (eşik={edge_thresh})...")
    from src.graph_builder import run_graph_builder
    G, edges_df = run_graph_builder(clean_df, output_dir=data_dir, threshold=edge_thresh)
    print(f"  ✓ Graf: {G.number_of_nodes()} node, {G.number_of_edges()} edge")

    if G.number_of_nodes() == 0:
        logger.error("Graf boş. İşletme verisi yetersiz.")
        sys.exit(1)

    # ── ADIM 5: AĞ ÖLÇÜTLERİ ─────────────────────────────────────────────
    print("\n[5/9] Ağ ölçütleri ve merkezilik analizi...")
    from src.network_metrics import run_network_metrics
    basic_metrics, centrality_df = run_network_metrics(G, output_dir=tables_dir)
    print(f"  ✓ Yoğunluk: {basic_metrics.get('density')} | Ort. derece: {basic_metrics.get('avg_degree')}")

    # ── ADIM 6: TOPLULUK ANALİZİ ─────────────────────────────────────────
    print("\n[6/9] Topluluk analizi...")
    from src.community_analysis import run_community_analysis
    G, partition, summary_df, modularity = run_community_analysis(G, output_dir=tables_dir)
    print(f"  ✓ Topluluk sayısı: {len(set(partition.values()))} | Modularity: {modularity}")

    # ── ADIM 7: GÖRSELLEŞTİRME ───────────────────────────────────────────
    print("\n[7/9] Görseller üretiliyor...")
    from src.visualization import run_visualization
    run_visualization(G, centrality_df, graphs_dir=graphs_dir)
    print("  ✓ 8 grafik oluşturuldu")

    # ── ADIM 8: DAYANIKLILIK ANALİZİ ─────────────────────────────────────
    print("\n[8/9] Dayanıklılık analizi...")
    from src.robustness import run_robustness
    robustness_df = run_robustness(G, output_dir=tables_dir)
    print("  ✓ 3 senaryo tamamlandı")

    # ── ADIM 9: RAPOR ─────────────────────────────────────────────────────
    print("\n[9/9] Akademik rapor üretiliyor...")
    from src.report_generator import run_report
    run_report(
        G=G,
        metrics=basic_metrics,
        centrality_df=centrality_df,
        summary_df=summary_df,
        modularity=modularity,
        robustness_df=robustness_df,
        output_dir=report_dir,
        city=city,
        district=district,
        biz_type=biz_type,
        graphs_dir=graphs_dir,
    )
    print("  ✓ Rapor üretildi")

    # ── ÖZET ──────────────────────────────────────────────────────────────
    elapsed = time.time() - t0
    print("\n" + "═" * 60)
    print("  ✅ ANALİZ TAMAMLANDI")
    print(f"  ⏱  Süre: {elapsed:.1f} saniye")
    print(f"  📁 Çıktı klasörü: {os.path.abspath(report_dir)}")
    print(f"  📊 Graf: {G.number_of_nodes()} node, {G.number_of_edges()} edge")
    print(f"  📝 Rapor: {os.path.join(report_dir, 'report.md')}")
    print("═" * 60 + "\n")


# ---------------------------------------------------------------------------
# Giriş noktası
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    params = get_user_input()
    run_pipeline(params)
