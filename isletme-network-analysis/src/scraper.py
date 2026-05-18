# -*- coding: utf-8 -*-
"""
scraper.py
----------
Google Maps'ten işletme bilgilerini ve yorumlarını Selenium ile çeken modül.
Hata toleranslı, hız optimizasyonlu yapıda.
"""

import time
import re
import os
import logging
from typing import Optional

import pandas as pd
from tqdm import tqdm

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.chrome.service import Service as ChromeService
from selenium.webdriver.edge.service import Service as EdgeService
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import (
    TimeoutException, NoSuchElementException,
    StaleElementReferenceException, WebDriverException
)

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Yardımcı: URL'den koordinat parse etme
# ---------------------------------------------------------------------------

def parse_coords_from_url(url: str):
    """Google Maps URL'sinden enlem/boylam bilgisini çıkarır."""
    patterns = [
        r"@(-?\d+\.\d+),(-?\d+\.\d+)",
        r"!3d(-?\d+\.\d+)!4d(-?\d+\.\d+)",
        r"ll=(-?\d+\.\d+),(-?\d+\.\d+)",
    ]
    for pattern in patterns:
        m = re.search(pattern, url)
        if m:
            return float(m.group(1)), float(m.group(2))
    return None, None


# ---------------------------------------------------------------------------
# Driver başlatma
# ---------------------------------------------------------------------------

def _find_edge_driver() -> str:
    """
    msedgedriver.exe'yi şu sırayla arar:
    1. Proje kök dizini
    2. src/ dizini
    3. PATH
    4. Edge kurulum dizini
    """
    import shutil
    candidates = [
        os.path.join(os.path.dirname(os.path.dirname(__file__)), "msedgedriver.exe"),
        os.path.join(os.path.dirname(__file__), "msedgedriver.exe"),
        shutil.which("msedgedriver") or "",
        r"C:\Program Files (x86)\Microsoft\Edge\Application\148.0.3967.54\msedgedriver.exe",
        r"C:\Program Files\Microsoft\Edge\Application\148.0.3967.54\msedgedriver.exe",
    ]
    for p in candidates:
        if p and os.path.isfile(p):
            logger.info(f"msedgedriver bulundu: {p}")
            return p
    return ""


def init_driver(browser: str = "chrome", headless: bool = False) -> webdriver.Remote:
    """Chrome veya Edge WebDriver başlatır — eager strateji ile hızlı yükleme."""
    try:
        if browser.lower() == "edge":
            options = webdriver.EdgeOptions()
            options.add_argument("--ignore-certificate-errors")
            options.add_argument("--disable-blink-features=AutomationControlled")
            options.add_argument("--start-maximized")
            options.add_argument("--disable-gpu")
            options.add_argument("--no-sandbox")
            options.add_argument("--disable-dev-shm-usage")
            options.add_argument("--lang=tr")
            if headless:
                options.add_argument("--headless")
            # eager: DOM hazır olunca devam et, tüm resource'ları bekleme
            options.page_load_strategy = "eager"

            driver_path = _find_edge_driver()
            service = EdgeService(executable_path=driver_path) if driver_path else EdgeService()
            driver = webdriver.Edge(service=service, options=options)
        else:
            options = webdriver.ChromeOptions()
            options.add_argument("--ignore-certificate-errors")
            options.add_argument("--disable-blink-features=AutomationControlled")
            options.add_argument("--start-maximized")
            options.add_argument("--disable-gpu")
            options.add_argument("--no-sandbox")
            options.add_argument("--disable-dev-shm-usage")
            options.add_argument("--lang=tr")
            if headless:
                options.add_argument("--headless=new")
            options.page_load_strategy = "eager"
            try:
                service = ChromeService()
                driver = webdriver.Chrome(service=service, options=options)
            except Exception:
                from webdriver_manager.chrome import ChromeDriverManager
                service = ChromeService(ChromeDriverManager().install())
                driver = webdriver.Chrome(service=service, options=options)

        driver.implicitly_wait(0)   # 0 = anında hata, selector beklemesi YOK
        return driver

    except WebDriverException as e:
        logger.error(f"WebDriver başlatılamadı: {e}")
        raise


# ---------------------------------------------------------------------------
# İşletme listesi toplama
# ---------------------------------------------------------------------------

def search_businesses(driver: webdriver.Remote, query: str, max_count: int = 30) -> list:
    """Google Maps'te arama yaparak işletme linklerini toplar."""
    url = f"https://www.google.com/maps/search/{query.replace(' ', '+')}"
    logger.info(f"Arama URL: {url}")
    driver.get(url)
    time.sleep(2)   # 3 → 2

    _accept_cookies(driver)

    PANEL_SELECTORS = [
        'div[role="feed"]',
        'div.m6QErb[role="region"]',
        'div.section-layout',
    ]
    panel = None
    for sel in PANEL_SELECTORS:
        try:
            panel = WebDriverWait(driver, 8).until(   # 10 → 8
                EC.presence_of_element_located((By.CSS_SELECTOR, sel))
            )
            break
        except TimeoutException:
            continue

    if panel is None:
        logger.warning("Sonuç paneli bulunamadı.")
    else:
        _scroll_panel(driver, panel, max_count)

    links = _collect_links(driver)
    logger.info(f"Toplam {len(links)} işletme linki toplandı.")
    return links[:max_count]


def _accept_cookies(driver):
    """Çerez onay butonunu tıklar (varsa)."""
    COOKIE_SELECTORS = [
        'button[aria-label*="çerez"]',
        'button[aria-label*="cookie"]',
        'button[aria-label*="Kabul"]',
        'form[action*="consent"] button',
    ]
    for sel in COOKIE_SELECTORS:
        try:
            btn = driver.find_element(By.CSS_SELECTOR, sel)
            btn.click()
            time.sleep(0.5)   # 1 → 0.5
            return
        except Exception:
            pass


def _scroll_panel(driver, panel, max_count: int, max_scrolls: int = 40):  # 60 → 40
    """Sonuç panelini scroll ederek işletme yükler."""
    prev_count = 0
    same_count_iters = 0

    for _ in range(max_scrolls):
        links = _collect_links(driver)
        if len(links) >= max_count:
            break

        if len(links) == prev_count:
            same_count_iters += 1
        else:
            same_count_iters = 0
        prev_count = len(links)

        if same_count_iters >= 4:   # 5 → 4
            logger.info("Yeni içerik yüklenmiyor, scroll durduruluyor.")
            break

        try:
            driver.execute_script("arguments[0].scrollTop += 1200;", panel)  # 800 → 1200
        except Exception:
            try:
                panel.send_keys(Keys.PAGE_DOWN)
            except Exception:
                break
        time.sleep(0.8)   # 1.2 → 0.8

        try:
            end_texts = driver.find_elements(
                By.XPATH,
                "//*[contains(text(),'Sonuçların sonu') or contains(text(),'end of results')]"
            )
            if end_texts:
                break
        except Exception:
            pass


def _collect_links(driver) -> list:
    """Sayfadaki işletme linklerini döndürür."""
    LINK_SELECTORS = [
        'a[href*="/maps/place/"]',
        'a[data-value]',
    ]
    links = set()
    for sel in LINK_SELECTORS:
        try:
            elements = driver.find_elements(By.CSS_SELECTOR, sel)
            for el in elements:
                href = el.get_attribute("href") or ""
                if "/maps/place/" in href:
                    links.add(href.split("?")[0] + "?" + href.split("?")[1] if "?" in href else href)
        except Exception:
            pass
    return list(links)


# ---------------------------------------------------------------------------
# Tek işletme detayı çekme
# ---------------------------------------------------------------------------

def get_business_details(driver: webdriver.Remote, url: str, max_reviews: int = 10) -> dict:
    """İşletme detay sayfasından bilgileri ve yorumları çeker."""
    info = {
        "name": "", "address": "", "phone": "",
        "rating": "", "review_count": "", "category": "",
        "website": "", "maps_url": url,
        "latitude": "", "longitude": "",
        "reviews": [], "review_dates": [], "review_ratings": [],
    }

    try:
        driver.get(url)
        time.sleep(1.2)   # 2.5 → 1.2

        _accept_cookies(driver)

        current_url = driver.current_url
        lat, lon = parse_coords_from_url(current_url)
        info["latitude"]  = lat if lat else ""
        info["longitude"] = lon if lon else ""

        # İsim — kısa explicit wait
        try:
            h1 = WebDriverWait(driver, 4).until(
                EC.presence_of_element_located((By.CSS_SELECTOR, "h1"))
            )
            info["name"] = h1.text.strip()
        except TimeoutException:
            info["name"] = _safe_text(driver, ['h1.DUwDvf', 'h1[class*="fontHeadlineLarge"]', 'h1'])

        if not info["name"]:
            return info

        info["rating"] = _safe_text(driver, [
            'div.F7nice span[aria-hidden="true"]',
            'span.MW4etd',
            'span[aria-label*="yıldız"]',
        ])
        info["review_count"] = _safe_text(driver, [
            'div.F7nice span[aria-label*="yorum"]',
            'span.UY7F9',
            'button[jsaction*="pane.rating"]',
        ])
        info["address"] = _safe_text(driver, [
            'button[data-item-id="address"]',
            'div[data-item-id="address"]',
        ])
        info["phone"] = _safe_text(driver, [
            'button[data-item-id*="phone"]',
            'span[aria-label*="Telefon"]',
        ])
        info["category"] = _safe_text(driver, [
            'button.DkEaL',
            'span.mgr77e button',
        ])
        info["website"] = _safe_attr(driver, [
            'a[data-item-id="authority"]',
            'a[href*="http"][aria-label*="web"]',
        ], "href")

        if max_reviews > 0:
            reviews, dates, ratings = _collect_reviews(driver, max_reviews)
            info["reviews"]        = reviews
            info["review_dates"]   = dates
            info["review_ratings"] = ratings

    except Exception as e:
        logger.error(f"İşletme detayı çekilirken hata ({url}): {e}")

    return info


def _safe_text(driver, selectors: list) -> str:
    """find_elements kullanır — eleman yoksa anında boş liste döner, beklemez."""
    for sel in selectors:
        try:
            els = driver.find_elements(By.CSS_SELECTOR, sel)
            if els:
                text = els[0].text.strip() or els[0].get_attribute("aria-label") or ""
                if text:
                    return text
        except Exception:
            pass
    return ""


def _safe_attr(driver, selectors: list, attr: str) -> str:
    """find_elements kullanır — eleman yoksa anında boş liste döner, beklemez."""
    for sel in selectors:
        try:
            els = driver.find_elements(By.CSS_SELECTOR, sel)
            if els:
                val = els[0].get_attribute(attr) or ""
                if val:
                    return val
        except Exception:
            pass
    return ""


def _collect_reviews(driver, max_reviews: int):
    """İşletmenin yorumlarını hızlı çeker."""
    reviews, dates, ratings = [], [], []

    # ── "Yorumlar" sekmesine kesin olarak geç ──────────────────────────────
    # Önce XPATH ile tab metnine göre bul (en güvenilir)
    yorumlar_clicked = False
    try:
        # Google Maps tab: aria-label="Yorumlar" veya text="Yorumlar"
        tab = WebDriverWait(driver, 4).until(
            EC.element_to_be_clickable((
                By.XPATH,
                "//button[contains(@aria-label,'Yorumlar') or "
                "contains(@aria-label,'Reviews') or "
                ".//span[text()='Yorumlar'] or "
                ".//div[text()='Yorumlar']]"
            ))
        )
        tab.click()
        time.sleep(0.8)
        yorumlar_clicked = True
    except Exception:
        pass

    # Fallback: tablist içindeki 3. butonu dene (Genel Bakış=1, Menü=2, Yorumlar=3)
    if not yorumlar_clicked:
        try:
            tabs = driver.find_elements(
                By.XPATH, "//div[@role='tablist']//button"
            )
            # "Yorumlar" metnini içeren tab'ı bul
            for tab in tabs:
                label = (tab.get_attribute("aria-label") or "").lower()
                text  = (tab.text or "").lower()
                if "yorum" in label or "yorum" in text or "review" in label:
                    tab.click()
                    time.sleep(0.8)
                    yorumlar_clicked = True
                    break
        except Exception:
            pass

    if not yorumlar_clicked:
        logger.debug("Yorumlar sekmesi bulunamadı, mevcut sayfadan yorum çekiliyor.")

    # Scroll container bul
    container = None
    for sel in ['div.m6QErb[role="region"]', 'div.jftiEf']:
        try:
            container = driver.find_element(By.CSS_SELECTOR, sel)
            break
        except Exception:
            pass

    if container:
        n_scrolls = min(max_reviews // 3 + 1, 6)   # makul üst sınır
        for _ in range(n_scrolls):
            try:
                driver.execute_script("arguments[0].scrollTop += 800;", container)
            except Exception:
                break
            time.sleep(0.4)   # 1.0 → 0.4

    # "Daha fazla" genişlet
    try:
        more_btns = driver.find_elements(
            By.CSS_SELECTOR, 'button[aria-label*="Daha fazla"], button.w8nwRe'
        )
        for btn in more_btns[:max_reviews]:
            try:
                btn.click()
                time.sleep(0.15)   # 0.3 → 0.15
            except Exception:
                pass
    except Exception:
        pass

    # Yorum elementlerini topla
    review_elements = []
    for sel in ['span.wiI7pd', 'div.MyEned span']:
        els = driver.find_elements(By.CSS_SELECTOR, sel)
        if els:
            review_elements = els
            break

    date_elements = []
    for sel in ['span.rsqaWe', 'span[aria-label*="önce"]']:
        els = driver.find_elements(By.CSS_SELECTOR, sel)
        if els:
            date_elements = els
            break

    rating_elements = []
    for sel in ['span.kvMYJc', 'div.lTi8oc span[aria-hidden]']:
        els = driver.find_elements(By.CSS_SELECTOR, sel)
        if els:
            rating_elements = els
            break

    for i, el in enumerate(review_elements[:max_reviews]):
        try:
            reviews.append(el.text.strip())
        except Exception:
            reviews.append("")
        try:
            dates.append(date_elements[i].text.strip() if i < len(date_elements) else "")
        except Exception:
            dates.append("")
        try:
            r_text = rating_elements[i].get_attribute("aria-label") or ""
            r_num = re.search(r"(\d)", r_text)
            ratings.append(int(r_num.group(1)) if r_num else "")
        except Exception:
            ratings.append("")

    return reviews, dates, ratings


# ---------------------------------------------------------------------------
# Ana toplama fonksiyonu
# ---------------------------------------------------------------------------

def run_scraper(
    city: str,
    district: str,
    business_type: str,
    max_businesses: int,
    max_reviews: int,
    output_dir: str,
    browser: str = "chrome",
    headless: bool = False,
) -> tuple:
    """
    Tam pipeline: arama → link toplama → detay çekme → CSV kayıt.
    Returns: (businesses_df, reviews_df)
    """
    os.makedirs(output_dir, exist_ok=True)

    query = f"{business_type} {district} {city}"
    logger.info(f"Arama sorgusu: '{query}'")

    driver = init_driver(browser=browser, headless=headless)

    businesses  = []
    all_reviews = []

    try:
        links = search_businesses(driver, query, max_count=max_businesses)

        for idx, link in enumerate(tqdm(links, desc="İşletmeler çekiliyor")):
            try:
                details = get_business_details(driver, link, max_reviews=max_reviews)
                details["query"]    = query
                details["city"]     = city
                details["district"] = district

                reviews_list  = details.pop("reviews", [])
                dates_list    = details.pop("review_dates", [])
                ratings_list  = details.pop("review_ratings", [])

                details["reviews_combined"] = " | ".join(str(r) for r in reviews_list)
                businesses.append(details)

                for r_text, r_date, r_rating in zip(reviews_list, dates_list, ratings_list):
                    all_reviews.append({
                        "business_name": details.get("name", ""),
                        "maps_url":      details.get("maps_url", ""),
                        "review_text":   r_text,
                        "review_date":   r_date,
                        "review_rating": r_rating,
                    })

                time.sleep(0.5)   # 1.5 → 0.5

            except Exception as e:
                logger.error(f"[{idx}] {link} işlenirken hata: {e}")
                continue

    finally:
        driver.quit()

    biz_df = pd.DataFrame(businesses)
    rev_df = pd.DataFrame(all_reviews)

    biz_path = os.path.join(output_dir, "raw_businesses.csv")
    rev_path = os.path.join(output_dir, "raw_reviews.csv")

    biz_df.to_csv(biz_path, index=False, encoding="utf-8-sig")
    rev_df.to_csv(rev_path, index=False, encoding="utf-8-sig")

    logger.info(f"Ham veri kaydedildi: {biz_path} ({len(biz_df)} kayıt)")
    logger.info(f"Yorum verisi kaydedildi: {rev_path} ({len(rev_df)} kayıt)")

    return biz_df, rev_df
