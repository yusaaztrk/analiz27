# -*- coding: utf-8 -*-
"""
text_analysis.py
----------------
Yorum metinlerinden müşteri algısı skorları çıkaran modül.
Her işletme için 6 kategori skoru hesaplanır:
  price_score, service_score, taste_score, atmosphere_score, study_score, social_score
"""

import logging
import re

import pandas as pd
import numpy as np

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Anahtar kelime kategorileri
# ---------------------------------------------------------------------------

KEYWORD_CATEGORIES = {
    "price_score": [
        "ucuz", "pahalı", "uygun", "fiyat", "hesaplı", "ekonomik",
        "değer", "fahiş", "makul", "fiyatı", "ücret", "para",
        "fiyatlar", "bütçe", "indirim", "kampanya", "promosyon",
    ],
    "service_score": [
        "servis", "garson", "çalışan", "ilgi", "hızlı", "yavaş",
        "güler yüz", "personel", "hizmet", "nezaket", "ilgili",
        "yardımcı", "bekledik", "bekleme", "gülümseme", "profesyonel",
        "kaliteli servis", "hızlı servis", "kötü servis",
    ],
    "taste_score": [
        "kahve", "tatlı", "pasta", "yemek", "lezzet", "taze",
        "sıcak", "soğuk", "lezzetli", "nefis", "harika",
        "sandviç", "krep", "waffle", "kurabiye", "kek",
        "espresso", "latte", "cappuccino", "çay", "içecek",
        "porsiyon", "sunum", "kalite", "tad", "tat",
    ],
    "atmosphere_score": [
        "ortam", "ambiyans", "dekorasyon", "manzara", "ferah",
        "kalabalık", "sessiz", "şık", "güzel ortam", "mekan",
        "iç mekan", "dış mekan", "teras", "bahçe", "müzik",
        "aydınlık", "karanlık", "rahat", "konforlu", "modern",
        "ahşap", "vintage", "hijyen", "temiz", "pis",
    ],
    "study_score": [
        "ders", "çalışmak", "öğrenci", "laptop", "priz",
        "sakin", "wifi", "internet", "çalışma", "bilgisayar",
        "kulaklık", "sessiz", "konsantre", "kütüphane",
        "fiber", "hızlı internet", "şarj",
    ],
    "social_score": [
        "aile", "arkadaş", "buluşma", "sohbet", "çocuk",
        "dost", "toplantı", "kutlama", "doğum günü", "özel gün",
        "grupla", "beraber", "birlikte", "arkadaşlarla",
        "eğlence", "muhabbet", "keyif",
    ],
}


def compute_category_score(text: str, keywords: list) -> float:
    """
    Metinde verilen anahtar kelime listesinin geçme sıklığına göre
    normalize edilmiş skor döndürür (0–1 arası).
    """
    if not isinstance(text, str) or not text.strip():
        return 0.0

    text_lower = text.lower()
    count = 0
    for kw in keywords:
        # Her kelime/ifadeyi say
        count += len(re.findall(re.escape(kw.lower()), text_lower))

    if count == 0:
        return 0.0

    # Toplam kelime sayısına göre normalize
    total_words = max(len(text.split()), 1)
    raw_score = count / total_words

    # Sigmoid benzeri ölçek (0-1 arası)
    normalized = min(raw_score * 20, 1.0)
    return round(normalized, 4)


def compute_all_scores(text: str) -> dict:
    """Bir metin için tüm kategori skorlarını hesaplar."""
    scores = {}
    for category, keywords in KEYWORD_CATEGORIES.items():
        scores[category] = compute_category_score(text, keywords)
    return scores


def add_text_scores(df: pd.DataFrame, text_col: str = "reviews_cleaned") -> pd.DataFrame:
    """
    DataFrame'deki metin sütununa göre tüm işletmelerin
    kategori skorlarını hesaplar ve sütun olarak ekler.
    """
    if df.empty:
        return df

    if text_col not in df.columns:
        logger.warning(f"'{text_col}' sütunu bulunamadı. Skor sütunları 0 olarak ekleniyor.")
        for cat in KEYWORD_CATEGORIES:
            df[cat] = 0.0
        return df

    scores_list = df[text_col].apply(compute_all_scores)
    scores_df = pd.DataFrame(scores_list.tolist())

    for col in scores_df.columns:
        df[col] = scores_df[col].values

    logger.info("Tüm kategori skorları hesaplandı.")
    return df


def run_text_analysis(clean_df: pd.DataFrame) -> pd.DataFrame:
    """
    Metin analizi pipeline'ı.
    Returns: Skor sütunları eklenmiş DataFrame
    """
    # Eğer hem reviews_combined hem reviews_cleaned varsa cleaned kullan
    text_col = "reviews_cleaned" if "reviews_cleaned" in clean_df.columns else "reviews_combined"
    return add_text_scores(clean_df, text_col=text_col)
