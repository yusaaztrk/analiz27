# -*- coding: utf-8 -*-
"""
report_generator.py
-------------------
Analiz sonuçlarından otomatik akademik rapor üreten modül.
Çıktılar: outputs/report.md  ve  outputs/report_sections.txt
"""

import os
import logging
from datetime import datetime

import pandas as pd
import networkx as nx

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Yardımcı: tablo → markdown
# ---------------------------------------------------------------------------

def _df_to_md(df: pd.DataFrame, max_rows: int = 10) -> str:
    """DataFrame'i markdown tablo formatına çevirir."""
    if df is None or df.empty:
        return "_Veri yok_\n"
    df = df.head(max_rows).copy()
    cols = list(df.columns)
    header = "| " + " | ".join(str(c) for c in cols) + " |"
    sep    = "|" + "|".join([":---:" for _ in cols]) + "|"
    rows   = []
    for _, row in df.iterrows():
        rows.append("| " + " | ".join(str(row[c]) for c in cols) + " |")
    return "\n".join([header, sep] + rows) + "\n"


def _top5_table(centrality_df: pd.DataFrame, metric: str, n: int = 5) -> str:
    """Belirli merkezilik metriğinin top-N tablosunu markdown olarak döndürür."""
    if centrality_df is None or centrality_df.empty:
        return "_Veri yok_\n"
    top = centrality_df[["node", metric]].nlargest(n, metric).reset_index(drop=True)
    top.columns = ["İşletme", metric.replace("_", " ").title()]
    return _df_to_md(top)


# ---------------------------------------------------------------------------
# Bölüm üreticiler
# ---------------------------------------------------------------------------

def _section_title(metrics: dict, city: str, district: str, biz_type: str) -> str:
    n = metrics.get("node_count", "?")
    m = metrics.get("edge_count", "?")
    return f"""# Yerel İşletmelerde Rekabet ve Müşteri Algısının Ağ Analizi ile İncelenmesi

**Alt Başlık:** {biz_type.title()} Sektörü Üzerine Bir Uygulama — {district}, {city}
**Tarih:** {datetime.now().strftime("%d.%m.%Y")}
**Analiz Dili:** Python 3 | NetworkX | Selenium

---

"""


def _section_problem(biz_type: str) -> str:
    return f"""## 1. Proje Başlığı ve Problem Tanımı

Bu proje, yerel **{biz_type}** sektöründe faaliyet gösteren işletmeler arasındaki rekabet
ilişkilerini ve müşteri algısına dayalı benzerlikleri **Sosyal Ağ Analizi (SNA)** yöntemiyle
incelemeyi amaçlamaktadır.

Çalışmada {biz_type} işletmeleri **düğüm (node)**, işletmeler arasındaki rekabet/benzerlik
ilişkileri ise **ağırlıklı kenar (weighted edge)** olarak modellenmiştir.
İlişkiler; konum yakınlığı, Google puanı, yorum sayısı, kategori ve yorum metinlerinden
çıkarılan müşteri algısı skorlarına göre oluşturulmuştur.

**Temel araştırma soruları:**
- Yerel rekabet ağında en merkezi konumda yer alan işletme hangisidir?
- Farklı müşteri grupları arasında köprü işlevi gören işletmeler var mı?
- Benzer müşteri algısına sahip işletmeler belirgin kümeler oluşturuyor mu?
- Ağın kritik düğümlere karşı dayanıklılığı nasıldır?

"""


def _section_dataset(metrics: dict, city: str, district: str, biz_type: str) -> str:
    n = metrics.get("node_count", "?")
    m = metrics.get("edge_count", "?")
    return f"""## 2. Veri Seti

| Özellik | Değer |
|:---|:---|
| Veri Kaynağı | Google Maps |
| Bölge | {district}, {city} |
| İşletme Türü | {biz_type.title()} |
| Düğüm Türü | İşletme işletmeleri |
| Kenar Türü | Rekabet / Müşteri algısı benzerliği |
| Veri Formatı | CSV (UTF-8-SIG) |
| Toplam İşletme | {n} |
| Toplam Kenar | {m} |
| Toplama Yöntemi | Selenium tabanlı Google Maps veri çekme |

> **Etik Not:** Veriler halka açık işletme bilgilerinden ve herkese açık yorumlardan
> yalnızca akademik analiz amacıyla toplanmıştır. Kişisel veri işlenmemiştir.

"""


def _section_model() -> str:
    return """## 3. Ağ Modelleme

Ağ, **G = (V, E)** formülüyle tanımlanmıştır:

- **V** (Düğüm Kümesi): Analiz bölgesindeki işletme işletmeleri
- **E** (Kenar Kümesi): İki işletme arasındaki rekabet/benzerlik ilişkileri

Ağ **yönsüz (undirected)** ve **ağırlıklı (weighted)** olarak kurulmuştur.

### Rekabet Skoru Formülü

```
competition_score =
    0.30 × location_similarity    (Haversine mesafesi)
  + 0.20 × rating_similarity      (Puan farkı)
  + 0.15 × review_count_similarity (Log-normalize yorum sayısı)
  + 0.30 × text_similarity        (Cosine benzerlik — algı vektörü)
  + 0.05 × category_similarity    (Kategori eşleşmesi)
```

**Eşik değeri:** `competition_score ≥ 0.45` olan çiftler arasında kenar oluşturulmuştur.

### Müşteri Algısı Vektörü

Her işletme için 6 boyutlu bir algı vektörü hesaplanmıştır:

| Boyut | Açıklama |
|:---|:---|
| `price_score` | Fiyat algısı (ucuz, pahalı, uygun…) |
| `service_score` | Hizmet algısı (servis, garson, hızlı…) |
| `taste_score` | Lezzet algısı (kahve, tatlı, lezzetli…) |
| `atmosphere_score` | Mekan/atmosfer (ortam, dekorasyon, sessiz…) |
| `study_score` | Çalışma ortamı (ders, wifi, laptop, priz…) |
| `social_score` | Sosyal/aile ortamı (arkadaş, buluşma, çocuk…) |

"""


def _section_basic_metrics(metrics: dict) -> str:
    rows = []
    labels = {
        "node_count":        "Düğüm Sayısı",
        "edge_count":        "Kenar Sayısı",
        "density":           "Yoğunluk",
        "avg_degree":        "Ortalama Derece",
        "max_degree":        "Maksimum Derece",
        "min_degree":        "Minimum Derece",
        "diameter":          "Çap (En Büyük Bileşen)",
        "avg_shortest_path": "Ort. En Kısa Yol",
        "avg_clustering":    "Ort. Kümeleme Katsayısı",
        "n_components":      "Bağlı Bileşen Sayısı",
        "largest_cc_size":   "En Büyük Bileşen Büyüklüğü",
        "largest_cc_ratio":  "En Büyük Bileşen Oranı",
    }
    for key, lbl in labels.items():
        rows.append(f"| {lbl} | {metrics.get(key, 'N/A')} |")

    table = "| Ölçüt | Değer |\n|:---|:---|\n" + "\n".join(rows) + "\n"

    density = metrics.get("density", 0)
    clustering = metrics.get("avg_clustering", 0)
    diameter = metrics.get("diameter", "N/A")
    n_comp = metrics.get("n_components", 1)

    # Otomatik yorumlar
    yorum = "\n### Yorum\n\n"
    if isinstance(density, float):
        if density < 0.2:
            yorum += (
                f"- Ağ **seyrek** bir yapıya sahiptir (yoğunluk = {density:.4f}). "
                "Bu, işletmelerin büyük bölümünün doğrudan rekabet ilişkisi içinde olmadığına işaret etmektedir.\n"
            )
        elif density > 0.5:
            yorum += (
                f"- Ağ **yoğun** bir rekabet ilişkileri ağıdır (yoğunluk = {density:.4f}). "
                "İşletmeler arasında yaygın benzerlik ilişkileri mevcuttur.\n"
            )
        else:
            yorum += (
                f"- Ağ **orta yoğunlukta** bir yapıya sahiptir (yoğunluk = {density:.4f}).\n"
            )

    if isinstance(clustering, float) and clustering > 0.5:
        yorum += (
            "- Yüksek kümeleme katsayısı, benzer müşteri profiline sahip işletmelerin "
            "kendi aralarında sıkı rekabet kümeleri oluşturduğunu göstermektedir.\n"
        )

    if diameter not in ("N/A", None) and isinstance(diameter, int) and diameter <= 4:
        yorum += (
            f"- Ağın çapı **{diameter}** olup ağ oldukça kompakt bir yapıdadır; "
            "herhangi bir işletmeden diğerine kısa rekabet yollarıyla ulaşılabilmektedir.\n"
        )

    if n_comp > 1:
        yorum += (
            f"- Ağda **{n_comp} bağlı bileşen** bulunmaktadır. "
            "Bu, bazı işletmelerin birbirinden bağımsız rekabet kümelerinde yer aldığını gösterir.\n"
        )

    return f"""## 4. Temel Ağ Ölçütleri

{table}
{yorum}
"""


def _section_centrality(centrality_df: pd.DataFrame) -> str:
    def best_node(metric):
        if centrality_df is None or centrality_df.empty:
            return "?"
        row = centrality_df.nlargest(1, metric)
        return str(row["node"].values[0]) if not row.empty else "?"

    dc_node = best_node("degree_centrality")
    bc_node = best_node("betweenness_centrality")
    cc_node = best_node("closeness_centrality")
    ec_node = best_node("eigenvector_centrality")
    pr_node = best_node("pagerank")

    return f"""## 5. Merkezilik Analizi

### 5.1 Degree Centrality (Derece Merkeziliği)

{_top5_table(centrality_df, "degree_centrality")}

**Yorum:** `{dc_node}`, en fazla doğrudan rekabet ilişkisine sahip işletmedir.
Bu işletme, bölgedeki *ana rekabet aktörü* olarak konumlanmaktadır.
Yüksek degree değeri; geniş bir müşteri kesimiyle örtüşen ve birçok rakibin ilgilendiği
bir pazar segmentinde faaliyet gösterildiğine işaret eder.

---

### 5.2 Betweenness Centrality (Arasallık Merkeziliği)

{_top5_table(centrality_df, "betweenness_centrality")}

**Yorum:** `{bc_node}`, farklı işletme grupları arasında **köprü** işlevi gören işletmedir.
Bu işletmenin ağdan çıkarılması, rekabet ağının parçalanma riskini artırabilir.
Köprü konumundaki işletmeler, farklı müşteri profillerini bir arada çeken karma kimliklere sahip olabilir.

---

### 5.3 Closeness Centrality (Yakınlık Merkeziliği)

{_top5_table(centrality_df, "closeness_centrality")}

**Yorum:** `{cc_node}`, rekabet ağı içinde diğer tüm işletmelere **en hızlı erişen** aktördür.
Bu işletme hem konum hem müşteri profili açısından yerel pazarın merkezinde yer almaktadır.

---

### 5.4 Eigenvector Centrality (Özvektör Merkeziliği)

{_top5_table(centrality_df, "eigenvector_centrality")}

**Yorum:** `{ec_node}`, **önemli rakiplerle bağlantılı, etkili** bir işletmedir.
Özvektör merkeziliği, yalnızca bağlantı sayısını değil; bağlantıların kalitesini de ölçer.
Bu işletme, güçlü rakiplerle komşu olduğundan pazar içi etkisi yüksektir.

---

### 5.5 PageRank

{_top5_table(centrality_df, "pagerank")}

**Yorum:** `{pr_node}`, ağ içinde **algısal ve rekabet otoritesi** en yüksek işletmedir.
Güçlü rakipler tarafından tanınan bu işletme, bölgede referans noktası konumundadır.

"""


def _section_community(summary_df: pd.DataFrame, modularity: float) -> str:
    if summary_df is None or summary_df.empty:
        return "## 6. Topluluk Analizi\n\n_Topluluk verisi üretilemedi._\n\n"

    n_comm = len(summary_df)
    largest = summary_df.nlargest(1, "member_count")
    largest_size = int(largest["member_count"].values[0]) if not largest.empty else "?"
    largest_members = str(largest["members"].values[0]) if not largest.empty else "?"

    return f"""## 6. Topluluk Analizi

| Ölçüt | Değer |
|:---|:---|
| Topluluk Sayısı | {n_comm} |
| En Büyük Topluluk (üye) | {largest_size} |
| Modularity Değeri | {modularity} |

### Topluluk Özeti

{_df_to_md(summary_df[["community_id", "member_count", "avg_rating", "members"]], max_rows=10)}

### Yorum

- **Modularity = {modularity}:** {"Güçlü topluluk yapısı mevcuttur (> 0.4)" if isinstance(modularity, float) and modularity > 0.4 else "Zayıf-orta düzey topluluk ayrışması gözlemlenmiştir."}
- Aynı toplulukta yer alan işletmeler, müşteri algısı, konum veya rekabet benzerliği açısından birbirine yakındır.
- En büyük topluluk ({largest_size} üye) yerel pazardaki **ana rekabet kümesini** temsil etmektedir.
- Farklı topluluklar arasında kenar kuran, yüksek betweenness değerine sahip düğümler **köprü işletmeler** olarak öne çıkmaktadır.

"""


def _section_visualization(graphs_dir: str) -> str:
    graphs = [
        ("general_network.png",           "Genel Rekabet Ağı",          "Tüm işletmelerin ağ görünümü; düğüm boyutu derece, kenar kalınlığı ağırlıkla orantılıdır."),
        ("degree_centrality_network.png", "Degree Centrality Ağı",      "Düğüm boyutu ve rengi degree centrality değeriyle orantılıdır."),
        ("betweenness_network.png",       "Betweenness Centrality Ağı", "Köprü işletmeler daha büyük düğümlerle temsil edilmiştir."),
        ("community_network.png",         "Topluluk Analizi Ağı",       "Düğüm renkleri community_id'ye göre ayrılmıştır."),
        ("degree_distribution.png",       "Derece Dağılımı",            "Frekans ve log-log dağılım grafikleri."),
        ("top10_degree_centrality.png",   "Top 10 Degree Centrality",   "Yatay bar grafik."),
        ("top10_betweenness_centrality.png", "Top 10 Betweenness",      "Yatay bar grafik."),
        ("top10_pagerank.png",            "Top 10 PageRank",            "Yatay bar grafik."),
    ]

    lines = ["## 7. Görselleştirme\n"]
    for fname, title, desc in graphs:
        rel = f"graphs/{fname}"
        lines.append(f"### {title}\n\n**Dosya:** `{rel}`  \n**Açıklama:** {desc}\n")
    return "\n".join(lines) + "\n"


def _section_robustness(robustness_df: pd.DataFrame) -> str:
    if robustness_df is None or robustness_df.empty:
        return "## 8. Dayanıklılık Analizi\n\n_Dayanıklılık verisi üretilemedi._\n\n"

    return f"""## 8. Dayanıklılık Analizi

{_df_to_md(robustness_df[["scenario", "node_count", "edge_count", "density", "n_components", "removed_node"]], max_rows=6)}

### Yorum

- **Senaryo 1 (Degree):** En yüksek bağlantılı işletmenin kaldırılması, kenar sayısında ve
  ağırlıklı yoğunluğunda en belirgin düşüşe neden olmaktadır. Bu, söz konusu işletmenin
  pazar genelinde bağlayıcı bir rol üstlendiğini gösterir.

- **Senaryo 2 (Betweenness):** Köprü işletmenin çıkarılması bileşen sayısını artırarak
  ağı parçalayabilir. Bu bulgu, yerel rekabet ağının köprü işletmelere karşı kırılganlığını ortaya koymaktadır.

- **Senaryo 3 (Rastgele):** Rastgele node kaldırma, hedefli çıkarmaya kıyasla ağa daha
  az zarar vermektedir. Bu, ağın **ölçeksiz (scale-free)** benzeri bir yapıya sahip olabileceğine işaret eder:
  rastgele arızalara dayanıklı, hedefli saldırılara kırılgan.

"""


def _section_conclusion(metrics: dict, centrality_df: pd.DataFrame, summary_df: pd.DataFrame) -> str:
    def best_node(metric):
        if centrality_df is None or centrality_df.empty:
            return "?"
        row = centrality_df.nlargest(1, metric)
        return str(row["node"].values[0]) if not row.empty else "?"

    n_comm = len(summary_df) if summary_df is not None and not summary_df.empty else "?"
    n = metrics.get("node_count", "?")
    m = metrics.get("edge_count", "?")
    density = metrics.get("density", "?")

    return f"""## 9. Sonuç

Bu çalışmada {n} işletme düğüm, {m} rekabet ilişkisi kenar olarak modellenmiş;
yoğunluk {density} olarak hesaplanmıştır.

**Temel bulgular:**

- En önemli rekabet aktörü (Degree): **{best_node("degree_centrality")}**
- Köprü işletme (Betweenness): **{best_node("betweenness_centrality")}**
- Ağa en hızlı erişen (Closeness): **{best_node("closeness_centrality")}**
- Etki sahibi rakiplerle bağlı (Eigenvector): **{best_node("eigenvector_centrality")}**
- PageRank lideri: **{best_node("pagerank")}**
- Ağda **{n_comm} farklı topluluk** tespit edilmiştir.

Ağın seyrek/yoğun yapısı ve köprü işletmelerin varlığı, bölgedeki rekabetin tek bir
monolitik kümede değil, birbirinden kısmen ayrışmış segmentlerde şekillendiğini göstermektedir.

## 10. Sınırlılıklar

- Veri, analiz tarihindeki Google Maps içeriğine bağımlıdır; anlık değişiklikler yansıtılmamıştır.
- Yorum sayısı az olan işletmelerde metin benzerliği skoru düşük güvenilirliğe sahiptir.
- Koordinat bilgisi çekilemeyen işletmelerde adres benzerliği basit Jaccard skoruyla hesaplanmıştır.
- Google Maps'in Türkçe metin düzeni, selector güncellemelerinden etkilenebilir.
- Rekabet eşiği (0.45) araştırmacı kararıdır; farklı eşikler farklı ağ yapıları üretebilir.

---
*Rapor otomatik olarak `report_generator.py` tarafından {datetime.now().strftime("%d.%m.%Y %H:%M")} tarihinde üretilmiştir.*
"""


# ---------------------------------------------------------------------------
# Ana pipeline
# ---------------------------------------------------------------------------

def run_report(
    G: nx.Graph,
    metrics: dict,
    centrality_df: pd.DataFrame,
    summary_df: pd.DataFrame,
    modularity: float,
    robustness_df: pd.DataFrame,
    output_dir: str,
    city: str = "",
    district: str = "",
    biz_type: str = "kafe",
    graphs_dir: str = "outputs/graphs",
) -> str:
    """
    Tam rapor pipeline'ı. report.md ve report_sections.txt üretir.
    Returns: report Markdown string
    """
    os.makedirs(output_dir, exist_ok=True)

    sections = [
        _section_title(metrics, city, district, biz_type),
        _section_problem(biz_type),
        _section_dataset(metrics, city, district, biz_type),
        _section_model(),
        _section_basic_metrics(metrics),
        _section_centrality(centrality_df),
        _section_community(summary_df, modularity),
        _section_visualization(graphs_dir),
        _section_robustness(robustness_df),
        _section_conclusion(metrics, centrality_df, summary_df),
    ]

    full_report = "\n".join(sections)

    md_path = os.path.join(output_dir, "report.md")
    with open(md_path, "w", encoding="utf-8") as f:
        f.write(full_report)

    txt_path = os.path.join(output_dir, "report_sections.txt")
    with open(txt_path, "w", encoding="utf-8") as f:
        section_titles = [
            "1. Proje Başlığı ve Problem Tanımı",
            "2. Veri Seti",
            "3. Ağ Modelleme",
            "4. Temel Ağ Ölçütleri",
            "5. Merkezilik Analizi",
            "6. Topluluk Analizi",
            "7. Görselleştirme",
            "8. Dayanıklılık Analizi",
            "9. Sonuç",
            "10. Sınırlılıklar",
        ]
        f.write("RAPOR BÖLÜMLERİ\n")
        f.write("=" * 40 + "\n")
        for title in section_titles:
            f.write(f"  • {title}\n")
        f.write("\nRapor dosyası: outputs/report.md\n")

    logger.info(f"Rapor oluşturuldu: {md_path}")
    return full_report
