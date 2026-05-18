# Yerel İşletmelerde Rekabet ve Müşteri Algısının Ağ Analizi ile İncelenmesi

**Alt Başlık:** Kafe Sektörü Üzerine Bir Uygulama — Atakum, Samsun
**Tarih:** 16.05.2026
**Analiz Dili:** Python 3 | NetworkX | Selenium

---


## 1. Proje Başlığı ve Problem Tanımı

Bu proje, yerel **kafe** sektöründe faaliyet gösteren işletmeler arasındaki rekabet
ilişkilerini ve müşteri algısına dayalı benzerlikleri **Sosyal Ağ Analizi (SNA)** yöntemiyle
incelemeyi amaçlamaktadır.

Çalışmada kafe işletmeleri **düğüm (node)**, işletmeler arasındaki rekabet/benzerlik
ilişkileri ise **ağırlıklı kenar (weighted edge)** olarak modellenmiştir.
İlişkiler; konum yakınlığı, Google puanı, yorum sayısı, kategori ve yorum metinlerinden
çıkarılan müşteri algısı skorlarına göre oluşturulmuştur.

**Temel araştırma soruları:**
- Yerel rekabet ağında en merkezi konumda yer alan işletme hangisidir?
- Farklı müşteri grupları arasında köprü işlevi gören işletmeler var mı?
- Benzer müşteri algısına sahip işletmeler belirgin kümeler oluşturuyor mu?
- Ağın kritik düğümlere karşı dayanıklılığı nasıldır?


## 2. Veri Seti

| Özellik | Değer |
|:---|:---|
| Veri Kaynağı | Google Maps |
| Bölge | Atakum, Samsun |
| İşletme Türü | Kafe |
| Düğüm Türü | İşletme işletmeleri |
| Kenar Türü | Rekabet / Müşteri algısı benzerliği |
| Veri Formatı | CSV (UTF-8-SIG) |
| Toplam İşletme | 30 |
| Toplam Kenar | 230 |
| Toplama Yöntemi | Selenium tabanlı Google Maps veri çekme |

> **Etik Not:** Veriler halka açık işletme bilgilerinden ve herkese açık yorumlardan
> yalnızca akademik analiz amacıyla toplanmıştır. Kişisel veri işlenmemiştir.


## 3. Ağ Modelleme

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


## 4. Temel Ağ Ölçütleri

| Ölçüt | Değer |
|:---|:---|
| Düğüm Sayısı | 30 |
| Kenar Sayısı | 230 |
| Yoğunluk | 0.5287 |
| Ortalama Derece | 15.3333 |
| Maksimum Derece | 23 |
| Minimum Derece | 1 |
| Çap (En Büyük Bileşen) | 5 |
| Ort. En Kısa Yol | 1.8483 |
| Ort. Kümeleme Katsayısı | 0.5742 |
| Bağlı Bileşen Sayısı | 1 |
| En Büyük Bileşen Büyüklüğü | 30 |
| En Büyük Bileşen Oranı | 1.0 |


### Yorum

- Ağ **yoğun** bir rekabet ilişkileri ağıdır (yoğunluk = 0.5287). İşletmeler arasında yaygın benzerlik ilişkileri mevcuttur.
- Yüksek kümeleme katsayısı, benzer müşteri profiline sahip işletmelerin kendi aralarında sıkı rekabet kümeleri oluşturduğunu göstermektedir.


## 5. Merkezilik Analizi

### 5.1 Degree Centrality (Derece Merkeziliği)

| İşletme | Degree Centrality |
|:---:|:---:|
| Dospresso Coffee & Donut Samsun | 0.793103 |
| Deniz Kızı Cafe | 0.758621 |
| Colombia Coffee Samsun Ömürevleri | 0.758621 |
| The Cakery Patisserie | 0.724138 |
| Bakku Coffee | 0.724138 |


**Yorum:** `Dospresso Coffee & Donut Samsun`, en fazla doğrudan rekabet ilişkisine sahip işletmedir.
Bu işletme, bölgedeki *ana rekabet aktörü* olarak konumlanmaktadır.
Yüksek degree değeri; geniş bir müşteri kesimiyle örtüşen ve birçok rakibin ilgilendiği
bir pazar segmentinde faaliyet gösterildiğine işaret eder.

---

### 5.2 Betweenness Centrality (Arasallık Merkeziliği)

| İşletme | Betweenness Centrality |
|:---:|:---:|
| Patili Kafe Atölye | 0.167488 |
| Funny Fun Oyun dünyası cafe | 0.123153 |
| Baraka Cafe & Restaurant | 0.115764 |
| Atakule Utku Kafe | 0.1133 |
| Cafe Milode | 0.068966 |


**Yorum:** `Patili Kafe Atölye`, farklı işletme grupları arasında **köprü** işlevi gören işletmedir.
Bu işletmenin ağdan çıkarılması, rekabet ağının parçalanma riskini artırabilir.
Köprü konumundaki işletmeler, farklı müşteri profillerini bir arada çeken karma kimliklere sahip olabilir.

---

### 5.3 Closeness Centrality (Yakınlık Merkeziliği)

| İşletme | Closeness Centrality |
|:---:|:---:|
| Dospresso Coffee & Donut Samsun | 0.725 |
| Colombia Coffee Samsun Ömürevleri | 0.707317 |
| The Cakery Patisserie | 0.690476 |
| Bakku Coffee | 0.690476 |
| Eliminaltı cafe restoran | 0.690476 |


**Yorum:** `Dospresso Coffee & Donut Samsun`, rekabet ağı içinde diğer tüm işletmelere **en hızlı erişen** aktördür.
Bu işletme hem konum hem müşteri profili açısından yerel pazarın merkezinde yer almaktadır.

---

### 5.4 Eigenvector Centrality (Özvektör Merkeziliği)

| İşletme | Eigenvector Centrality |
|:---:|:---:|
| Dospresso Coffee & Donut Samsun | 0.254194 |
| Colombia Coffee Samsun Ömürevleri | 0.24921 |
| Deniz Kızı Cafe | 0.248605 |
| Palmiye Kafe Plaj | 0.244052 |
| Bakku Coffee | 0.234403 |


**Yorum:** `Dospresso Coffee & Donut Samsun`, **önemli rakiplerle bağlantılı, etkili** bir işletmedir.
Özvektör merkeziliği, yalnızca bağlantı sayısını değil; bağlantıların kalitesini de ölçer.
Bu işletme, güçlü rakiplerle komşu olduğundan pazar içi etkisi yüksektir.

---

### 5.5 PageRank

| İşletme | Pagerank |
|:---:|:---:|
| Dospresso Coffee & Donut Samsun | 0.044895 |
| Colombia Coffee Samsun Ömürevleri | 0.043289 |
| Deniz Kızı Cafe | 0.042929 |
| Palmiye Kafe Plaj | 0.041392 |
| Bakku Coffee | 0.040977 |


**Yorum:** `Dospresso Coffee & Donut Samsun`, ağ içinde **algısal ve rekabet otoritesi** en yüksek işletmedir.
Güçlü rakipler tarafından tanınan bu işletme, bölgede referans noktası konumundadır.


## 6. Topluluk Analizi

| Ölçüt | Değer |
|:---|:---|
| Topluluk Sayısı | 3 |
| En Büyük Topluluk (üye) | 12 |
| Modularity Değeri | 0.1466 |

### Topluluk Özeti

| community_id | member_count | avg_rating | members |
|:---:|:---:|:---:|:---:|
| 1 | 12 | 4.28 | Deniz Kızı Cafe; PastaHane; Hayal Kahvesi Samsun; MADAMIN KAHVESİ SAMSUN; Passage Coffee & Kitchen; bakku Roastery&Bakery Atakent; The Orjin; Limon da Cafe; Dospresso Coffee & Donut Samsun; The Cakery Patisserie; Nefes Et Lokantası; Çobanlı İskele Kafe |
| 2 | 12 | 4.23 | Eliminaltı cafe restoran; Patili Kafe Atölye; Meshk Patisserie; Palmiye Kafe Plaj; Bakku Coffee; Cafe Home; Taşocak Sahil Exclusive; Luuq Coffee Samsun Atakum; Baraka Cafe & Restaurant; Colombia Coffee Samsun Ömürevleri; Yalı Cafe; MADO Samsun Atakum |
| 0 | 6 | 4.88 | Select Cafe Bistro; Atakule Utku Kafe; ES COFFEE; Selanik Kafe; Funny Fun Oyun dünyası cafe; Cafe Milode |


### Yorum

- **Modularity = 0.1466:** Zayıf-orta düzey topluluk ayrışması gözlemlenmiştir.
- Aynı toplulukta yer alan işletmeler, müşteri algısı, konum veya rekabet benzerliği açısından birbirine yakındır.
- En büyük topluluk (12 üye) yerel pazardaki **ana rekabet kümesini** temsil etmektedir.
- Farklı topluluklar arasında kenar kuran, yüksek betweenness değerine sahip düğümler **köprü işletmeler** olarak öne çıkmaktadır.


## 7. Görselleştirme

### Genel Rekabet Ağı

**Dosya:** `graphs/general_network.png`  
**Açıklama:** Tüm işletmelerin ağ görünümü; düğüm boyutu derece, kenar kalınlığı ağırlıkla orantılıdır.

### Degree Centrality Ağı

**Dosya:** `graphs/degree_centrality_network.png`  
**Açıklama:** Düğüm boyutu ve rengi degree centrality değeriyle orantılıdır.

### Betweenness Centrality Ağı

**Dosya:** `graphs/betweenness_network.png`  
**Açıklama:** Köprü işletmeler daha büyük düğümlerle temsil edilmiştir.

### Topluluk Analizi Ağı

**Dosya:** `graphs/community_network.png`  
**Açıklama:** Düğüm renkleri community_id'ye göre ayrılmıştır.

### Derece Dağılımı

**Dosya:** `graphs/degree_distribution.png`  
**Açıklama:** Frekans ve log-log dağılım grafikleri.

### Top 10 Degree Centrality

**Dosya:** `graphs/top10_degree_centrality.png`  
**Açıklama:** Yatay bar grafik.

### Top 10 Betweenness

**Dosya:** `graphs/top10_betweenness_centrality.png`  
**Açıklama:** Yatay bar grafik.

### Top 10 PageRank

**Dosya:** `graphs/top10_pagerank.png`  
**Açıklama:** Yatay bar grafik.


## 8. Dayanıklılık Analizi

| scenario | node_count | edge_count | density | n_components | removed_node |
|:---:|:---:|:---:|:---:|:---:|:---:|
| Senaryo 1 - Önce (Degree) | 30 | 230 | 0.5287 | 1 | Dospresso Coffee & Donut Samsun |
| Senaryo 1 - Sonra (Degree Kaldırıldı) | 29 | 207 | 0.5099 | 1 | Dospresso Coffee & Donut Samsun |
| Senaryo 2 - Önce (Betweenness) | 30 | 230 | 0.5287 | 1 | Patili Kafe Atölye |
| Senaryo 2 - Sonra (Betweenness Kaldırıldı) | 29 | 219 | 0.5394 | 1 | Patili Kafe Atölye |
| Senaryo 3 - Önce (Rastgele) | 30 | 230 | 0.5287 | 1 | The Orjin |
| Senaryo 3 - Sonra (Rastgele Kaldırıldı) | 29 | 212 | 0.5222 | 1 | The Orjin |


### Yorum

- **Senaryo 1 (Degree):** En yüksek bağlantılı işletmenin kaldırılması, kenar sayısında ve
  ağırlıklı yoğunluğunda en belirgin düşüşe neden olmaktadır. Bu, söz konusu işletmenin
  pazar genelinde bağlayıcı bir rol üstlendiğini gösterir.

- **Senaryo 2 (Betweenness):** Köprü işletmenin çıkarılması bileşen sayısını artırarak
  ağı parçalayabilir. Bu bulgu, yerel rekabet ağının köprü işletmelere karşı kırılganlığını ortaya koymaktadır.

- **Senaryo 3 (Rastgele):** Rastgele node kaldırma, hedefli çıkarmaya kıyasla ağa daha
  az zarar vermektedir. Bu, ağın **ölçeksiz (scale-free)** benzeri bir yapıya sahip olabileceğine işaret eder:
  rastgele arızalara dayanıklı, hedefli saldırılara kırılgan.


## 9. Sonuç

Bu çalışmada 30 işletme düğüm, 230 rekabet ilişkisi kenar olarak modellenmiş;
yoğunluk 0.5287 olarak hesaplanmıştır.

**Temel bulgular:**

- En önemli rekabet aktörü (Degree): **Dospresso Coffee & Donut Samsun**
- Köprü işletme (Betweenness): **Patili Kafe Atölye**
- Ağa en hızlı erişen (Closeness): **Dospresso Coffee & Donut Samsun**
- Etki sahibi rakiplerle bağlı (Eigenvector): **Dospresso Coffee & Donut Samsun**
- PageRank lideri: **Dospresso Coffee & Donut Samsun**
- Ağda **3 farklı topluluk** tespit edilmiştir.

Ağın seyrek/yoğun yapısı ve köprü işletmelerin varlığı, bölgedeki rekabetin tek bir
monolitik kümede değil, birbirinden kısmen ayrışmış segmentlerde şekillendiğini göstermektedir.

## 10. Sınırlılıklar

- Veri, analiz tarihindeki Google Maps içeriğine bağımlıdır; anlık değişiklikler yansıtılmamıştır.
- Yorum sayısı az olan işletmelerde metin benzerliği skoru düşük güvenilirliğe sahiptir.
- Koordinat bilgisi çekilemeyen işletmelerde adres benzerliği basit Jaccard skoruyla hesaplanmıştır.
- Google Maps'in Türkçe metin düzeni, selector güncellemelerinden etkilenebilir.
- Rekabet eşiği (0.45) araştırmacı kararıdır; farklı eşikler farklı ağ yapıları üretebilir.

---
*Rapor otomatik olarak `report_generator.py` tarafından 16.05.2026 23:18 tarihinde üretilmiştir.*
