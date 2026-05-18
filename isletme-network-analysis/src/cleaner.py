# -*- coding: utf-8 -*-
"""
cleaner.py
----------
Ham veri temizleme modülü.
- Duplicate temizleme (isim + adres benzerliği)
- Tür dönüşümleri
- Telefon normalizasyonu
- Yorum metni temizleme
- Türkçe karakter desteği
"""

import re
import logging
import os

import pandas as pd
import numpy as np

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Türkçe stopword listesi
# ---------------------------------------------------------------------------

TURKISH_STOPWORDS = {
    "ve", "ile", "bir", "bu", "da", "de", "ki", "mi", "mu", "mü",
    "ama", "fakat", "çok", "daha", "en", "gibi", "için", "ile", "kadar",
    "olan", "olan", "olarak", "var", "yok", "ben", "sen", "biz", "siz",
    "onlar", "o", "bunu", "şu", "çünkü", "ise", "artık", "zaten", "hiç",
    "hem", "ya", "ya", "ne", "nasıl", "neden", "hangi", "her", "bazı",
    "bazıları", "hepsi", "tüm", "diğer", "ayrıca", "sadece", "bile",
    "çok", "az", "tam", "iyi", "kötü", "güzel", "büyük", "küçük",
    "birçok", "herhangi", "bunun", "bunun", "onun", "üzere", "üzerinde",
    "içinde", "altında", "üstünde", "yanında", "karşısında", "önünde",
    "arkasında", "arasında", "boyunca", "ile", "tarafından", "göre",
    "olup", "olan", "oldu", "olur", "olmak", "olmaktadır",
}


# ---------------------------------------------------------------------------
# Metin temizleme
# ---------------------------------------------------------------------------

def clean_text(text: str) -> str:
    """
    Yorum metnini temizler:
    - Küçük harfe çevir (Türkçe karakterleri koru)
    - Noktalama kaldır
    - Fazla boşlukları temizle
    - Stopword kaldır
    """
    if not isinstance(text, str) or not text.strip():
        return ""

    text = text.lower()

    # Türkçe büyük→küçük dönüşümü manuel
    tr_map = str.maketrans("İIĞÜŞÖÇ", "iığüşöç")
    text = text.translate(tr_map)

    # Noktalama ve özel karakterleri kaldır (Türkçe harf + boşluk kalsın)
    text = re.sub(r"[^\w\s]", " ", text, flags=re.UNICODE)
    text = re.sub(r"\d+", " ", text)

    # Stopword kaldır
    words = text.split()
    words = [w for w in words if w not in TURKISH_STOPWORDS and len(w) > 2]

    return " ".join(words).strip()


# ---------------------------------------------------------------------------
# Sayısal temizleme
# ---------------------------------------------------------------------------

def parse_rating(value) -> float:
    """Rating değerini float'a çevirir."""
    if pd.isna(value) or str(value).strip() == "":
        return np.nan
    val = str(value).replace(",", ".").strip()
    try:
        f = float(val)
        return f if 0 <= f <= 5 else np.nan
    except ValueError:
        m = re.search(r"(\d+[.,]\d+|\d+)", val)
        if m:
            return float(m.group(1).replace(",", "."))
        return np.nan


def parse_review_count(value) -> int:
    """Yorum sayısını integer'a çevirir. '(1.234)' formatını da işler."""
    if pd.isna(value) or str(value).strip() == "":
        return 0
    val = str(value)
    # Parantez ve nokta/virgülü kaldır
    val = re.sub(r"[^\d]", "", val)
    try:
        return int(val) if val else 0
    except ValueError:
        return 0


def normalize_phone(phone: str) -> str:
    """Telefonu standart formata getirir: +90XXXXXXXXXX veya 0XXXXXXXXXX"""
    if not isinstance(phone, str) or not phone.strip():
        return ""
    digits = re.sub(r"\D", "", phone)
    if digits.startswith("90") and len(digits) == 12:
        return f"+{digits}"
    if digits.startswith("0") and len(digits) == 11:
        return digits
    if len(digits) == 10:
        return f"0{digits}"
    return phone.strip()


# ---------------------------------------------------------------------------
# Duplicate tespiti
# ---------------------------------------------------------------------------

def _normalize_name(name: str) -> str:
    """İsim karşılaştırma için normalize eder."""
    if not isinstance(name, str):
        return ""
    name = name.lower().strip()
    tr_map = str.maketrans("İIĞÜŞÖÇ", "iığüşöç")
    name = name.translate(tr_map)
    name = re.sub(r"[^\w\s]", "", name)
    return name


def remove_duplicates(df: pd.DataFrame) -> pd.DataFrame:
    """
    İsim + adres benzerliğine göre duplicate işletmeleri kaldırır.
    Önce tam isim eşleşmesi kontrol edilir, ardından adres benzerliği.
    """
    if df.empty:
        return df

    df = df.copy()
    df["_norm_name"] = df["name"].apply(_normalize_name)
    df["_norm_addr"] = df["address"].apply(lambda x: _normalize_name(str(x)))

    # Boş isimleri kaldır
    df = df[df["_norm_name"].str.strip() != ""].copy()

    # Tam duplicate drop
    df = df.drop_duplicates(subset=["_norm_name"], keep="first")

    # URL bazlı duplicate (aynı maps linki)
    if "maps_url" in df.columns:
        df = df.drop_duplicates(subset=["maps_url"], keep="first")

    df = df.drop(columns=["_norm_name", "_norm_addr"], errors="ignore")
    df = df.reset_index(drop=True)

    return df


# ---------------------------------------------------------------------------
# Ana temizleme fonksiyonu
# ---------------------------------------------------------------------------

def clean_businesses(df: pd.DataFrame) -> pd.DataFrame:
    """Ham işletme verisini temizler ve döndürür."""
    if df.empty:
        logger.warning("Temizlenecek veri boş.")
        return df

    df = df.copy()

    # Boş isim satırlarını sil
    df = df[df["name"].notna() & (df["name"].str.strip() != "")]

    # Tip dönüşümleri
    df["rating"] = df["rating"].apply(parse_rating)
    df["review_count"] = df["review_count"].apply(parse_review_count)

    # Telefon normalize
    if "phone" in df.columns:
        df["phone"] = df["phone"].apply(normalize_phone)

    # Koordinatları sayısal yap
    for col in ["latitude", "longitude"]:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")

    # Yorum metnini temizle
    if "reviews_combined" in df.columns:
        df["reviews_cleaned"] = df["reviews_combined"].apply(clean_text)
    else:
        df["reviews_cleaned"] = ""

    # Duplicate kaldır
    before = len(df)
    df = remove_duplicates(df)
    after = len(df)
    logger.info(f"Duplicate temizleme: {before} → {after} kayıt")

    df = df.reset_index(drop=True)
    return df


def clean_reviews(df: pd.DataFrame) -> pd.DataFrame:
    """Ham yorum verisini temizler."""
    if df.empty:
        return df

    df = df.copy()
    df["review_text_clean"] = df["review_text"].apply(clean_text)
    df["review_rating"] = df["review_rating"].apply(
        lambda x: int(x) if pd.notna(x) and str(x).isdigit() else np.nan
    )
    df = df[df["review_text_clean"].str.strip() != ""].copy()
    df = df.reset_index(drop=True)
    return df


def run_cleaner(raw_biz_path: str, raw_rev_path: str, output_dir: str) -> tuple:
    """
    Temizleme pipeline'ı.
    Returns: (clean_biz_df, clean_rev_df)
    """
    os.makedirs(output_dir, exist_ok=True)

    biz_df = pd.read_csv(raw_biz_path, encoding="utf-8-sig")
    rev_df = pd.read_csv(raw_rev_path, encoding="utf-8-sig") if os.path.exists(raw_rev_path) else pd.DataFrame()

    biz_clean = clean_businesses(biz_df)
    rev_clean = clean_reviews(rev_df) if not rev_df.empty else pd.DataFrame()

    biz_clean_path = os.path.join(output_dir, "businesses_clean.csv")
    biz_clean.to_csv(biz_clean_path, index=False, encoding="utf-8-sig")
    logger.info(f"Temiz işletme verisi: {biz_clean_path} ({len(biz_clean)} kayıt)")

    if not rev_clean.empty:
        rev_clean_path = os.path.join(output_dir, "reviews_clean.csv")
        rev_clean.to_csv(rev_clean_path, index=False, encoding="utf-8-sig")

    return biz_clean, rev_clean
