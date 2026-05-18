# Yerel İşletmelerde Rekabet ve Müşteri Algısının Ağ Analizi

**Ders:** Sosyal Ağ Analizi  
**Başlık:** Yerel İşletmelerde Rekabet ve Müşteri Algısının Ağ Analizi ile İncelenmesi: İşletme Sektörü Üzerine Bir Uygulama

---

## 🎯 Proje Amacı

Google Maps'ten Selenium ile veri toplayarak seçilen bölgedeki işletmeler arasındaki
**rekabet ilişkilerini** ve **müşteri algısı benzerliklerini** Sosyal Ağ Analizi (SNA)
yöntemiyle modellemek ve görselleştirmek.

---

## 📁 Klasör Yapısı

```
isletme-network-analysis/
│
├── main.py                  ← Ana çalıştırma dosyası
├── requirements.txt
├── README.md
│
├── src/
│   ├── scraper.py           ← Google Maps Selenium veri çekme
│   ├── cleaner.py           ← Veri temizleme & normalizasyon
│   ├── text_analysis.py     ← Müşteri algısı skoru (6 kategori)
│   ├── graph_builder.py     ← Rekabet skoru & NetworkX graph
│   ├── network_metrics.py   ← Temel ölçütler & merkezilik
│   ├── community_analysis.py← Louvain / Greedy topluluk tespiti
│   ├── robustness.py        ← Dayanıklılık analizi (3 senaryo)
│   ├── visualization.py     ← 8 grafik çıktısı
│   └── report_generator.py  ← Akademik Markdown raporu
│
├── data/                    ← Ham ve temizlenmiş CSV dosyaları
├── outputs/
│   ├── graphs/              ← PNG grafik çıktıları
│   ├── tables/              ← CSV tablo çıktıları
│   └── report.md            ← Akademik rapor
│
└── notebooks/
    └── isletme_network_analysis.ipynb
```

---

## ⚙️ Kurulum

```bash
# 1. Depoyu klonla veya dosyaları indir
cd isletme-network-analysis

# 2. Sanal ortam oluştur (önerilen)
python -m venv venv
venv\Scripts\activate      # Windows
# source venv/bin/activate # Linux/Mac

# 3. Bağımlılıkları kur
pip install -r requirements.txt

# 4. Chrome veya Edge WebDriver'ı kur
# Chrome: https://chromedriver.chromium.org/
# Edge:   https://developer.microsoft.com/en-us/microsoft-edge/tools/webdriver/
# (webdriver-manager kuruluysa otomatik indirilir)
```

---

## 🚀 Kullanım

```bash
python main.py
```

Program çalışınca sırasıyla şunları sorar:
1. İl (örn: Samsun)
2. İlçe/Bölge (örn: Atakum)
3. İşletme türü (varsayılan: kafe)
4. Maksimum işletme sayısı (varsayılan: 30)
5. Her işletme için max yorum sayısı (varsayılan: 10)
6. Çıktı klasörü adı (varsayılan: outputs)
7. Tarayıcı: chrome / edge
8. Headless mod (pencere gizle): e/h
9. Rekabet eşiği (varsayılan: 0.45)

> **Not:** Selenium başlamazsa veya Google Maps engellenirse program otomatik olarak
> demo veri üretir ve analizi tamamlar.

### Jupyter Notebook ile Çalıştırma

```bash
pip install jupyter
jupyter notebook notebooks/isletme_network_analysis.ipynb
```

---

## 📤 Çıktı Dosyaları

| Dosya | Açıklama |
|:---|:---|
| `data/raw_businesses.csv` | Ham işletme verisi |
| `data/raw_reviews.csv` | Ham yorum verisi |
| `data/businesses_clean.csv` | Temizlenmiş işletme verisi + algı skorları |
| `data/edges_competition.csv` | Rekabet kenar listesi |
| `outputs/graphs/general_network.png` | Genel ağ grafiği |
| `outputs/graphs/degree_centrality_network.png` | Degree centrality ağı |
| `outputs/graphs/betweenness_network.png` | Betweenness (köprü) ağı |
| `outputs/graphs/community_network.png` | Topluluk analizi ağı |
| `outputs/graphs/degree_distribution.png` | Derece dağılımı |
| `outputs/graphs/top10_*.png` | Top 10 merkezilik bar chartları |
| `outputs/tables/basic_metrics.csv` | Temel ağ ölçütleri |
| `outputs/tables/all_node_centralities.csv` | Tüm node merkezilik değerleri |
| `outputs/tables/centrality_*_top5.csv` | Top 5 merkezilik tabloları |
| `outputs/tables/community_summary.csv` | Topluluk özeti |
| `outputs/tables/robustness_analysis.csv` | Dayanıklılık senaryoları |
| `outputs/report.md` | Otomatik akademik rapor |
| `outputs/report_sections.txt` | Rapor bölüm listesi |

---

## 📚 Analiz Kapsamı (Ödev Gereksinimleri)

| Bölüm | Modül | Durum |
|:---|:---|:---|
| Veri toplama | `scraper.py` | ✅ |
| Veri temizleme | `cleaner.py` | ✅ |
| Metin analizi (6 kategori) | `text_analysis.py` | ✅ |
| G=(V,E) graph modeli | `graph_builder.py` | ✅ |
| Temel ağ ölçütleri | `network_metrics.py` | ✅ |
| Merkezilik (5 ölçüt) | `network_metrics.py` | ✅ |
| Topluluk analizi (Louvain) | `community_analysis.py` | ✅ |
| Görselleştirme (8 grafik) | `visualization.py` | ✅ |
| Dayanıklılık (3 senaryo) | `robustness.py` | ✅ |
| Akademik rapor | `report_generator.py` | ✅ |

---

## 🛠️ Kullanılan Teknolojiler

| Paket | Amaç |
|:---|:---|
| `selenium` | Google Maps otomasyonu |
| `webdriver-manager` | WebDriver otomatik indirme |
| `pandas` | Veri işleme |
| `numpy` | Sayısal hesaplamalar |
| `networkx` | Graf modeli ve ağ metrikleri |
| `scikit-learn` | Cosine similarity |
| `matplotlib` | Görselleştirme |
| `python-louvain` | Louvain topluluk tespiti |
| `tqdm` | İlerleme çubuğu |
| `scipy` | İstatistiksel hesaplamalar |
| `openpyxl` | Excel destek |

---

## ⚠️ Notlar

- Google Maps'in HTML yapısı güncellendikçe selector'lar güncellenebilir.
  Fallback selector'lar eklenmiştir; yine de sorun yaşanırsa `scraper.py`'deki
  selector listelerini kontrol edin.
- Veri çekilemeyen alanlar boş bırakılır; program çökmez.
- Çok sayıda işletme için veri çekme uzun sürebilir.
  `headless=True` modu daha hızlı çalışır.
- Tüm CSV dosyaları `UTF-8-SIG` formatında kaydedilir (Excel uyumlu).
- `competition_score ≥ 0.45` eşiğini değiştirerek ağ yoğunluğunu ayarlayabilirsiniz.
- Koordinat çekilemeyen işletmeler için adres Jaccard benzerliği kullanılır.

---

*Sosyal Ağ Analizi Dersi — Akademik Proje*
