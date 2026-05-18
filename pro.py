    import time
import random 
import tkinter as tk
from tkinter import messagebox, filedialog, scrolledtext, ttk
import threading
import queue
from selenium import webdriver
from selenium.webdriver.edge.service import Service
from selenium.webdriver.edge.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from openpyxl import Workbook, load_workbook
import os
import sys
import json
from PIL import Image
import io

# --- EXE UYUMLULUK FONKSIYONU ---
def resource_path(relative_path):
    """EXE içindeki dosya yolunu döndürür"""
    try:
        # PyInstaller tarafından oluşturulan geçici klasör
        base_path = sys._MEIPASS
    except Exception:
        # Normal Python çalıştırma
        base_path = os.path.abspath(".")
    return os.path.join(base_path, relative_path)

# --- YAPILANDIRMA ---
# EDGE_DRIVER_YOLU = 'msedgedriver.exe'  <-- Artık gerek yok, Selenium Manager halledecek
PROFILE_DIZINI = r"C:\Users\Admin\selenium_maps_profile" 
WHATSAPP_PROFILE = r"C:\Users\Admin\whatsapp_profile"
BASE_URL = "https://www.google.com/maps"

# Load Turkey location data
LOKASYON_DATA = {}
try:
    with open(resource_path('turkiye_lokasyonlar.json'), 'r', encoding='utf-8') as f:
        LOKASYON_DATA = json.load(f)
except:
    print("⚠️ turkiye_lokasyonlar.json bulunamadı!")

# --- HELPER FUNCTIONS ---
def normalize_phone(phone):
    """Normalize Turkish phone numbers for duplicate detection"""
    if not phone:
        return None
    
    # Remove all non-digit characters
    phone = ''.join(c for c in str(phone) if c.isdigit())
    
    # Handle +90 prefix
    if phone.startswith('90') and len(phone) == 12:
        phone = '0' + phone[2:]
    
    # Validate Turkish mobile format (05XX XXX XX XX)
    if phone.startswith('0') and len(phone) == 11:
        return phone
    
    return None

# --- EXCEL İŞLEMLERİ ---
def excel_hazirla(sektor, il):
    try:
        wb = Workbook()
        ws = wb.active
        ws.title = "Sonuclar"
        ws['A1'] = 'Isletme Adi'
        ws['B1'] = 'Adres'
        ws['C1'] = 'Telefon'
        return wb, ws
    except Exception as e:
        print(f"Excel hatası: {e}")
        return None, None

def excel_oku(dosya_yolu):
    """Excel'den telefon numaralarını okur"""
    try:
        wb = load_workbook(dosya_yolu)
        ws = wb.active
        
        veriler = []
        for row in ws.iter_rows(min_row=2, values_only=True):
            if row[0] and row[2]:
                isim = str(row[0]).strip()
                telefon = str(row[2]).strip()
                
                telefon = telefon.replace(' ', '').replace('-', '').replace('(', '').replace(')', '')
                
                if '/' in telefon:
                    telefon = telefon.split('/')[0].strip()
                
                if telefon.startswith('+90'):
                    telefon = '0' + telefon[3:]
                
                if telefon.startswith('0') and len(telefon) >= 10:
                    veriler.append({'isim': isim, 'telefon': telefon})
        
        return veriler
    except Exception as e:
        print(f"Excel okuma hatası: {e}")
        return []

# --- GOOGLE MAPS ---
def maps_cekimi_yap(arama_kelimesi, il, ilce, mahalleler, excel_dosyasi_adi, log_callback=None):
    """
    District-level scraping with unlimited scrolling
    Args:
        arama_kelimesi: Meslek (örn: "Berber")
        il: İl adı (örn: "İzmir")
        ilce: İlçe adı (örn: "Karşıyaka")
        mahalleler: IGNORED - kept for compatibility
        excel_dosyasi_adi: Excel file path
        log_callback: Logging function
    """
    
    def log(mesaj):
        if log_callback:
            log_callback(mesaj)
        print(mesaj)
    
    log(f"📍 İl: {il}, İlçe: {ilce}")
    log(f"💼 Meslek: {arama_kelimesi}\n")
    
    # Load existing data for duplicate detection
    mevcut_telefonlar = set()
    satir_sayisi = 2
    
    if os.path.exists(excel_dosyasi_adi):
        log(f"📂 Mevcut Excel bulundu, duplicate kontrolü yapılıyor...")
        try:
            wb = load_workbook(excel_dosyasi_adi)
            ws = wb.active
            for row in ws.iter_rows(min_row=2, values_only=True):
                if row and len(row) > 2 and row[2]:  # Telefon column
                    telefon = normalize_phone(row[2])
                    if telefon:
                        mevcut_telefonlar.add(telefon)
            satir_sayisi = ws.max_row + 1
            log(f"   ✓ {len(mevcut_telefonlar)} mevcut telefon numarası yüklendi\n")
        except Exception as e:
            log(f"   ⚠️ Excel okuma hatası: {e}")
            wb, ws = excel_hazirla(arama_kelimesi, f"{il} {ilce}")
    else:
        wb, ws = excel_hazirla(arama_kelimesi, f"{il} {ilce}")
    
    yeni_eklenen = 0
    duplicate_atlanan = 0
    
    driver = None
    try:
        # Use Edge with Selenium Manager (auto-downloads correct driver)
        options = Options()
        options.add_argument('--ignore-certificate-errors')
        options.add_argument('--disable-blink-features=AutomationControlled')
        options.add_argument('--start-maximized')
        options.add_argument('--disable-gpu')  # Prevent GPU errors
        options.add_argument('--no-sandbox')
        options.add_argument('--disable-dev-shm-usage')
        options.page_load_strategy = 'normal'  # Wait for full page load
        
        service = Service()
        driver = webdriver.Edge(service=service, options=options)
    except Exception as e:
        log(f"❌ WebDriver hatası: {e}")
        return False
    
    wait = WebDriverWait(driver, 30)  # Increased timeout to 30 seconds

    try:
        log("🌐 Google Maps'e bağlanılıyor...")
        driver.get(BASE_URL) 
        time.sleep(8)
        
        # Single search for the entire district (no mahalle loop)
        tam_arama = f"{arama_kelimesi} {ilce} {il}"
        log(f"🔍 Arama: '{tam_arama}'\n")
        
        log("🔍 Arama kutusunu arıyor...")
        
        # Try multiple selectors for search box
        arama_kutusu = None
        selectors = [
            (By.ID, "searchboxinput"),
            (By.NAME, "q"),
            (By.CSS_SELECTOR, "input[aria-label*='Search']"),
            (By.CSS_SELECTOR, "input[placeholder*='Search']"),
            (By.XPATH, "//input[@id='searchboxinput']"),
            (By.XPATH, "//input[contains(@aria-label, 'Search')]"),
        ]
        
        for selector_type, selector_value in selectors:
            try:
                log(f"   Deneniyor: {selector_type} = {selector_value}")
                arama_kutusu = WebDriverWait(driver, 5).until(
                    EC.presence_of_element_located((selector_type, selector_value))
                )
                log(f"   ✓ Bulundu!")
                break
            except:
                continue
        
        if not arama_kutusu:
            log("❌ Arama kutusu hiçbir selector ile bulunamadı!")
            log("📄 Sayfa kaynağı kontrol ediliyor...")
            page_source = driver.page_source[:500]
            log(f"Sayfa başlangıcı: {page_source}")
            raise Exception("Arama kutusu bulunamadı")
        
        arama_kutusu.clear()
        arama_kutusu.send_keys(tam_arama)
        time.sleep(1)
        
        log("🔘 Arama başlatılıyor...")
        
        # Try ENTER key first (most reliable)
        try:
            arama_kutusu.send_keys(Keys.ENTER)
            log("   ✓ ENTER tuşu ile arama başlatıldı")
            time.sleep(5)
        except:
            # If ENTER doesn't work, try clicking the button
            log("   ENTER çalışmadı, buton aranıyor...")
            button_selectors = [
                (By.ID, "searchbox-searchbutton"),
                (By.CSS_SELECTOR, "button[aria-label*='Search']"),
                (By.CSS_SELECTOR, "button[jsaction*='search']"),
                (By.XPATH, "//button[@id='searchbox-searchbutton']"),
                (By.XPATH, "//button[contains(@aria-label, 'Search')]"),
            ]
            
            button_found = False
            for selector_type, selector_value in button_selectors:
                try:
                    log(f"   Deneniyor: {selector_type} = {selector_value}")
                    button = WebDriverWait(driver, 3).until(
                        EC.element_to_be_clickable((selector_type, selector_value))
                    )
                    button.click()
                    log(f"   ✓ Buton bulundu ve tıklandı!")
                    button_found = True
                    time.sleep(5)
                    break
                except:
                    continue
            
            if not button_found:
                log("   ⚠️ Buton bulunamadı ama devam ediliyor...")
                time.sleep(5)

        try:
            scroll_panel = wait.until(EC.presence_of_element_located((By.XPATH, "//div[@role='feed']")))
        except:
            log("⚠️ Scroll panel bulunamadı!")
            return False
        
        log("📜 Sonuçlar yükleniyor...")
        
        # Dynamic scrolling - scroll until no new results appear
        onceki_sonuc_sayisi = 0
        ayni_sonuc_sayaci = 0
        max_scroll = 100  # Increased to 100 for unlimited scrolling
        scroll_sayaci = 0
        
        log("🔄 Dinamik scroll başlatılıyor (tüm sonuçlar yüklenene kadar)...\n")
        
        while scroll_sayaci < max_scroll:
            # Scroll down
            driver.execute_script("arguments[0].scrollTop = arguments[0].scrollHeight", scroll_panel)
            time.sleep(3)  # Wait for new results to load (increased for slow internet)
            
            # Check current result count
            mevcut_linkler = driver.find_elements(By.XPATH, "//div[@role='feed']//a[contains(@href, '/maps/place/')]")
            mevcut_sonuc_sayisi = len(mevcut_linkler)
            
            scroll_sayaci += 1
            
            # Log progress every 5 scrolls
            if scroll_sayaci % 5 == 0:
                log(f"   Scroll {scroll_sayaci}/{max_scroll}: {mevcut_sonuc_sayisi} sonuç bulundu")
            
            # Check if new results appeared
            if mevcut_sonuc_sayisi == onceki_sonuc_sayisi:
                ayni_sonuc_sayaci += 1
                # If no new results for 5 consecutive scrolls, stop (increased for slow internet)
                if ayni_sonuc_sayaci >= 5:
                    log(f"   ✓ Tüm sonuçlar yüklendi (5 scroll'da yeni sonuç yok)\n")
                    break
            else:
                ayni_sonuc_sayaci = 0  # Reset counter if new results found
            
            onceki_sonuc_sayisi = mevcut_sonuc_sayisi
        
        if scroll_sayaci >= max_scroll:
            log(f"   ⚠️ Maksimum scroll limitine ulaşıldı ({max_scroll})\n")
        
        time.sleep(2)
        
        log("🔍 Veriler çekiliyor...\n")
        
        link_elementleri = driver.find_elements(By.XPATH, "//div[@role='feed']//a[contains(@href, '/maps/place/')]")
        
        isletme_linkleri = []
        for link in link_elementleri:
            try:
                href = link.get_attribute('href')
                if href and '/maps/place/' in href and href not in isletme_linkleri:
                    isletme_linkleri.append(href)
            except:
                continue
        
        log(f"✓ {len(isletme_linkleri)} işletme bulundu.")
        
        log("-" * 60)

        
        toplam_veri_sayisi = 0

        for idx, link in enumerate(isletme_linkleri, 1):
            try:
                driver.get(link)
                time.sleep(0.8)
                
                isim = ""
                adres = ""
                telefon = ""
                
                try:
                    isim = wait.until(EC.presence_of_element_located(
                        (By.XPATH, "//h1")
                    )).text.strip()
                except:
                    isim = ""
                
                if not isim:
                    continue
                
                try:
                    adres_button = driver.find_element(By.XPATH, "//button[@data-item-id='address']")
                    adres = adres_button.get_attribute('aria-label')
                    if adres:
                        adres = adres.replace('Adres: ', '').strip()
                except:
                    adres = ""
                
                try:
                    telefon_buttons = driver.find_elements(By.XPATH, "//button[contains(@data-item-id, 'phone:tel:')]")
                    
                    for telefon_button in telefon_buttons:
                        data_id = telefon_button.get_attribute('data-item-id')
                        if 'tel:' in data_id:
                            numara = data_id.split('tel:')[-1].strip()
                            if numara.startswith('+90'):
                                numara = '0' + numara[3:]
                            numara = numara.replace(' ', '').replace('-', '')
                            
                            if not telefon:
                                telefon = numara
                            elif numara.startswith('05') and not telefon.startswith('05'):
                                telefon = numara
                except:
                    pass
                
                if not telefon:
                    try:
                        telefon_links = driver.find_elements(By.XPATH, "//a[starts-with(@href, 'tel:')]")
                        for telefon_link in telefon_links:
                            href = telefon_link.get_attribute('href')
                            numara = href.replace('tel:', '').strip()
                            if numara.startswith('+90'):
                                numara = '0' + numara[3:]
                            numara = numara.replace(' ', '').replace('-', '')
                            
                            if not telefon:
                                telefon = numara
                    except:
                        pass
                
                # Duplicate kontrolü - telefon numarası varsa atla
                telefon_normalized = normalize_phone(telefon) if telefon else None
                
                if telefon_normalized and telefon_normalized in mevcut_telefonlar:
                    log(f"{idx}. {isim} - ⚠️ DUPLICATE (zaten var)")
                    duplicate_atlanan += 1
                    continue
                
                log(f"{idx}. {isim}")
                
                ws[f'A{satir_sayisi}'] = isim
                ws[f'B{satir_sayisi}'] = adres if adres else ""
                ws[f'C{satir_sayisi}'] = telefon if telefon else ""
                satir_sayisi += 1
                toplam_veri_sayisi += 1
                
                # Add to duplicate check set
                if telefon_normalized:
                    mevcut_telefonlar.add(telefon_normalized)
                    yeni_eklenen += 1
                    
            except:
                continue
        
        log(f"\n✓ {ilce} için {toplam_veri_sayisi} YENİ işletme kaydedildi.")
        if duplicate_atlanan > 0:
            log(f"⚠️ {duplicate_atlanan} duplicate atlandı.")
        
        # Final summary
        toplam_isletme = satir_sayisi - 2  # Subtract header row
        wb.save(excel_dosyasi_adi) 
        log("\n" + "=" * 60)
        log(f"✓ TAMAMLANDI!")
        log(f"✓ {toplam_isletme} işletme kaydedildi.")
        log(f"📁 Dosya: {excel_dosyasi_adi}")
        log("=" * 60)
        return True

    except Exception as e:
        log(f"❌ HATA: {type(e).__name__}: {str(e)}")
        import traceback
        log(f"Detay: {traceback.format_exc()}")
        return False
        
    finally:
        if driver: 
            driver.quit()

# --- WHATSAPP BOT ---
def whatsapp_mesaj_gonder(excel_dosyasi, mesaj_sablonu, gorsel_yolu=None, log_callback=None, qr_ready_event=None):
    
    def log(mesaj):
        if log_callback:
            log_callback(mesaj)
        print(mesaj)
    
    log("🟢 WhatsApp Bot başlatılıyor...\n")
    
    veriler = excel_oku(excel_dosyasi)
    
    if not veriler:
        log("❌ Excel'de telefon bulunamadı!")
        return False
    
    log(f"✓ {len(veriler)} kişiye mesaj gönderilecek.\n")
    if gorsel_yolu:
        log(f"📸 Görsel eklendi: {os.path.basename(gorsel_yolu)}\n")
    
    driver = None
    try:
        # Use Edge for WhatsApp
        options = Options()
        options.add_argument('--start-maximized')
        options.add_argument('--disable-gpu')
        options.add_argument('--no-sandbox')
        
        service = Service()
        driver = webdriver.Edge(service=service, options=options)
    except Exception as e:
        log(f"❌ WebDriver hatası: {e}")
        return False
    
    wait = WebDriverWait(driver, 30)
    
    try:
        driver.get("https://web.whatsapp.com")
        log("📱 WhatsApp Web açıldı.")
        log("⏳ Lütfen QR kodu tarayın ve ardından 'QR Taradım' butonuna tıklayın...\n")
        
        # Wait for user to confirm QR scan
        if qr_ready_event:
            qr_ready_event.wait()  # Block until user clicks the button
        
        log("✓ Mesajlar gönderiliyor...\n")
        log("=" * 60)
        
        basarili = 0
        basarisiz = 0
        
        for idx, veri in enumerate(veriler, 1):
            try:
                isim = veri['isim']
                telefon = veri['telefon']
                
                # Kişiye özel mesajı hazırla
                mesaj = mesaj_sablonu.replace('[İsim]', isim).replace('[isim]', isim)
                
                log(f"{idx}. {isim} - {telefon}")
                
                # Link oluştur (Mesajı URL'e gömmüyoruz, manuel yazacağız)
                url = f"https://web.whatsapp.com/send?phone=90{telefon[1:]}"
                
                driver.get(url)
                
                # Sohbetin yüklenmesini bekle (Giriş kutusu görünene kadar)
                try:
                    # Sohbet kutusunun yüklenmesini bekle (contenteditable)
                    message_box = wait.until(EC.presence_of_element_located((By.XPATH, "//div[@contenteditable='true'][@data-tab='10']")))
                    time.sleep(4)  # Sohbet açıldıktan sonra 4 saniye bekle
                except:
                    log(f"   ⚠️ Sohbet açılamadı (Numara geçersiz olabilir)")
                    basarisiz += 1
                    continue

                # --- GÖRSEL GÖNDERME (CTRL+V YAPIŞTIR) ---
                if gorsel_yolu:
                    try:
                        # 1. Görseli Windows clipboard'a kopyala
                        import win32clipboard
                        from PIL import Image
                        
                        log(f"   📸 Görsel panoya kopyalanıyor...")
                        image = Image.open(gorsel_yolu)
                        
                        output = io.BytesIO()
                        image.convert("RGB").save(output, "BMP")
                        data = output.getvalue()[14:]
                        output.close()
                        
                        win32clipboard.OpenClipboard()
                        win32clipboard.EmptyClipboard()
                        win32clipboard.SetClipboardData(win32clipboard.CF_DIB, data)
                        win32clipboard.CloseClipboard()
                        
                        log(f"   📸 Görsel panoya kopyalandı")
                        
                        # 2. Mesaj kutusuna odaklan ve Ctrl+V yap
                        message_box.click()
                        time.sleep(1)
                        message_box.send_keys(Keys.CONTROL, 'v')
                        log(f"   📸 Görsel yapıştırıldı")
                        
                        # 3. Önizleme ekranının açılmasını bekle
                        time.sleep(3)
                        
                        # 4. Gönder butonunu bul ve tıkla (data-icon="wds-ic-send-filled")
                        send_btn = wait.until(EC.element_to_be_clickable(
                            (By.XPATH, "//span[@data-icon='wds-ic-send-filled']")
                        ))
                        send_btn.click()
                        log(f"   ✓ Görsel Gönderildi")
                        
                        # 5. 2 saniye bekle
                        time.sleep(2)
                        
                        # 6. Mesajı yaz
                        log(f"   💬 Mesaj yazılıyor...")
                        
                        # Mesajdaki newline'ları kaldır
                        mesaj_temiz = mesaj.replace('\n', ' ').replace('\r', ' ')
                        
                        # Mesaj kutusunu bul
                        message_box = wait.until(EC.presence_of_element_located(
                            (By.XPATH, "//div[@contenteditable='true'][@data-tab='10']")
                        ))
                        driver.execute_script("arguments[0].focus();", message_box)
                        time.sleep(0.5)
                        
                        # Mesajı karakter karakter yaz
                        for char in mesaj_temiz:
                            message_box.send_keys(char)
                            time.sleep(0.02)
                        
                        # 7. Enter'a bas
                        time.sleep(0.5)
                        message_box.send_keys(Keys.ENTER)
                        log(f"   ✓ Mesaj Gönderildi")
                        
                        # 8. 2 saniye bekle
                        time.sleep(2)
                        
                        basarili += 1
                        
                    except Exception as img_err:
                        log(f"   ❌ Görsel hatası: {str(img_err)}")
                        basarisiz += 1
                
                # --- SADECE METİN GÖNDERME (GÖRSEL YOKSA) ---
                elif not gorsel_yolu:
                    try:
                        message_box.click()
                        time.sleep(0.5)
                        
                        # Mesajı karakter karakter yaz (insan gibi)
                        for char in mesaj:
                            message_box.send_keys(char)
                            time.sleep(0.02)  # Her karakter arası küçük gecikme
                        
                        time.sleep(0.5)
                        # Enter tuşuna bas
                        message_box.send_keys(Keys.ENTER)
                        log(f"   ✓ Metin Gönderildi")
                        
                        # 2 saniye bekle
                        time.sleep(2)
                        
                        basarili += 1
                    except Exception as text_err:
                        log(f"   ❌ Metin gönderme hatası: {str(text_err)}")
                        basarisiz += 1

                # Rastgele bekleme süresi
                bekleme_suresi = random.uniform(10, 20)
                log(f"   ⏳ {int(bekleme_suresi)} saniye bekleniyor...\n")
                time.sleep(bekleme_suresi)
                
            except Exception as e:
                log(f"   ✗ Genel Hata: {str(e)}\n")
                basarisiz += 1
        
        log("=" * 60)
        log(f"✓ İŞLEM TAMAMLANDI!")
        log(f"✓ Başarılı: {basarili}")
        log(f"✗ Başarısız: {basarisiz}")
        log("=" * 60)
        return True
        
    except Exception as e:
        log(f"❌ Kritik Hata: {e}")
        import traceback
        log(traceback.format_exc())
        return False
    
    finally:
        if driver:
            time.sleep(3)
            driver.quit()

# --- GUI ---
class BotGUI:
    def __init__(self, root):
        self.root = root
        self.root.title("Google Maps + WhatsApp Bot Pro")
        self.root.geometry("700x750")
        self.root.configure(bg='#f4f6f9')
        
        # Styles
        self.colors = {
            'primary': '#4361ee',       # Modern Indigo
            'secondary': '#3f37c9',     # Darker Indigo
            'success': '#06d6a0',       # Teal/Green
            'warning': '#f72585',       # Pink/Red
            'bg': '#f4f6f9',
            'white': '#ffffff',
            'text': '#2b2d42',
            'gray': '#8d99ae'
        }
        
        self.son_excel_dosyasi = None
        self.secilen_gorsel = None  # Yeni: Görsel yolu
        
        # Queue for thread-safe GUI updates
        self.log_queue = queue.Queue()
        self.process_log_queue()
        
        # Ana Container
        self.container = tk.Frame(root, bg=self.colors['bg'])
        self.container.pack(fill='both', expand=True)
        
        # Sekmeleri (Frame'leri) oluştur
        self.frame_maps = self.olustur_maps_sekmesi()
        self.frame_whatsapp = self.olustur_whatsapp_sekmesi()
        
        # İlk sekmeyi göster
        self.frame_maps.pack(fill='both', expand=True)
    
    def create_header(self, parent, icon, title, bg_color):
        header = tk.Frame(parent, bg=bg_color, height=80)
        header.pack(fill='x')
        header.pack_propagate(False) # Yüksekliği koru
        
        content = tk.Frame(header, bg=bg_color)
        content.pack(expand=True)
        
        tk.Label(content, text=icon, font=('Segoe UI', 24), bg=bg_color, fg='white').pack(side='left', padx=10)
        tk.Label(content, text=title, font=('Segoe UI', 16, 'bold'), fg='white', bg=bg_color).pack(side='left')
        return header

    def olustur_maps_sekmesi(self):
        frame = tk.Frame(self.container, bg=self.colors['bg'])
        
        # Header
        self.create_header(frame, "🗺️", "Google Maps Veri Çekici", self.colors['primary'])
        
        # Form Container
        card = tk.Frame(frame, bg=self.colors['white'], padx=20, pady=20)
        card.pack(pady=20, padx=20, fill='both', expand=True)
        
        # İl Seçimi
        tk.Label(card, text="Bir İl Seçin:", font=('Segoe UI', 10, 'bold'), bg='white', fg=self.colors['gray']).pack(anchor='w')
        self.il_var = tk.StringVar()
        self.il_dropdown = ttk.Combobox(card, textvariable=self.il_var, values=sorted(list(LOKASYON_DATA.keys())), 
                                        state='readonly', font=('Segoe UI', 11))
        self.il_dropdown.pack(fill='x', pady=(5, 15))
        self.il_dropdown.bind('<<ComboboxSelected>>', self.il_secildi)
        
        # İlçe Seçimi
        tk.Label(card, text="Bir İlçe Seçin:", font=('Segoe UI', 10, 'bold'), bg='white', fg=self.colors['gray']).pack(anchor='w')
        self.ilce_var = tk.StringVar()
        self.ilce_dropdown = ttk.Combobox(card, textvariable=self.ilce_var, state='disabled', font=('Segoe UI', 11))
        self.ilce_dropdown.pack(fill='x', pady=(5, 5))
        self.ilce_dropdown.bind('<<ComboboxSelected>>', self.ilce_secildi)
        
        self.ilce_info_label = tk.Label(card, text="", font=('Segoe UI', 9), bg='white', fg=self.colors['warning'], wraplength=400)
        self.ilce_info_label.pack(anchor='w', pady=(0, 15))
        
        # Mahalleler (Checkbox Area)
        tk.Label(card, text="Hedef Mahalleler:", font=('Segoe UI', 10, 'bold'), bg='white', fg=self.colors['gray']).pack(anchor='w')
        mahalle_frame = tk.Frame(card, bg='white', highlightbackground="#e9ecef", highlightthickness=1)
        mahalle_frame.pack(fill='both', expand=True, pady=(5, 15))
        
        # Scroll & Canvas
        scrollbar = tk.Scrollbar(mahalle_frame)
        scrollbar.pack(side='right', fill='y')
        
        self.mahalle_canvas = tk.Canvas(mahalle_frame, bg='white', height=100, yscrollcommand=scrollbar.set, highlightthickness=0)
        self.mahalle_canvas.pack(side='left', fill='both', expand=True)
        scrollbar.config(command=self.mahalle_canvas.yview)
        
        self.mahalle_inner_frame = tk.Frame(self.mahalle_canvas, bg='white')
        self.mahalle_canvas.create_window((0, 0), window=self.mahalle_inner_frame, anchor='nw')
        self.mahalle_checkboxes = {}
        
        # Tümünü Seç
        self.tumunu_sec_var = tk.BooleanVar()
        self.tumunu_sec_cb = tk.Checkbutton(self.mahalle_inner_frame, text="Tümünü Seç", variable=self.tumunu_sec_var, 
                                            command=self.tumunu_sec, bg='white', font=('Segoe UI', 9, 'bold'))
        self.tumunu_sec_cb.pack(anchor='w', pady=2, padx=5)
        tk.Frame(self.mahalle_inner_frame, height=1, bg='#e9ecef').pack(fill='x', pady=2)

        # Meslek
        tk.Label(card, text="Aranacak Meslek/İşletme:", font=('Segoe UI', 10, 'bold'), bg='white', fg=self.colors['gray']).pack(anchor='w')
        self.meslek = tk.Entry(card, font=('Segoe UI', 11),  relief='solid', borderwidth=1)
        self.meslek.pack(fill='x', pady=(5, 20), ipady=5)
        self.meslek.insert(0, "Kuaför")
        
        # Butonlar
        btn_frame = tk.Frame(card, bg='white')
        btn_frame.pack(fill='x')
        
        self.btn_veri_cek = tk.Button(btn_frame, text="VERİ ÇEKMEYİ BAŞLAT", font=('Segoe UI', 11, 'bold'), 
                                      bg=self.colors['primary'], fg='white', relief='flat', cursor='hand2', 
                                      command=self.veri_cek, pady=10)
        self.btn_veri_cek.pack(side='left', fill='x', expand=True, padx=(0, 5))
        
        tk.Button(btn_frame, text="WhatsApp'a Geç ➡️", font=('Segoe UI', 11), 
                 bg=self.colors['gray'], fg='white', relief='flat', cursor='hand2',
                 command=self.whatsapp_sekmesine_gec, pady=10).pack(side='right', padx=(5, 0))
        
        # Log Panel
        log_frame = tk.Frame(frame, bg=self.colors['bg'], pady=10, padx=20)
        log_frame.pack(fill='x')
        tk.Label(log_frame, text="İşlem Günlüğü:", font=('Segoe UI', 9, 'bold'), bg=self.colors['bg'], fg=self.colors['text']).pack(anchor='w')
        self.log1 = scrolledtext.ScrolledText(log_frame, height=6, font=('Consolas', 9), bg='white', relief='flat')
        self.log1.pack(fill='x', pady=5)
        
        return frame

    def olustur_whatsapp_sekmesi(self):
        frame = tk.Frame(self.container, bg=self.colors['bg'])
        
        # Header
        self.create_header(frame, "💬", "Otomatik WhatsApp Botu", self.colors['success'])
        
        # Form Container
        card = tk.Frame(frame, bg=self.colors['white'], padx=25, pady=25)
        card.pack(pady=20, padx=20, fill='both', expand=True)

        # 1. Dosya Seçimi Bölümü
        file_section = tk.LabelFrame(card, text=" 📂 Veri Kaynağı ", font=('Segoe UI', 10, 'bold'), bg='white', fg=self.colors['primary'])
        file_section.pack(fill='x', pady=(0, 15), ipady=5)
        
        tk.Frame(file_section, bg='white').pack(pady=2) # spacer
        
        file_row = tk.Frame(file_section, bg='white', padx=10)
        file_row.pack(fill='x')
        
        self.dosya_label = tk.Label(file_row, text="Henüz Excel dosyası seçilmedi...", font=('Segoe UI', 9, 'italic'), 
                                   bg='#f8f9fa', fg='#6c757d', relief='flat', anchor='w', padx=10)
        self.dosya_label.pack(side='left', fill='x', expand=True, ipady=8)
        
        tk.Button(file_row, text="Dosya Seç", command=self.dosya_sec, 
                 bg=self.colors['secondary'], fg='white', font=('Segoe UI', 9), relief='flat', padx=15).pack(side='right', padx=(10, 0))

        # 2. Medya Bölümü (YENİ)
        media_section = tk.LabelFrame(card, text=" 📸 Medya (İsteğe Bağlı) ", font=('Segoe UI', 10, 'bold'), bg='white', fg=self.colors['primary'])
        media_section.pack(fill='x', pady=(0, 15), ipady=5)
        
        media_row = tk.Frame(media_section, bg='white', padx=10)
        media_row.pack(fill='x')
        
        self.gorsel_label = tk.Label(media_row, text="Görsel eklemek için tıklayın (Opsiyonel)", font=('Segoe UI', 9, 'italic'), 
                                    bg='#f8f9fa', fg='#6c757d', relief='flat', anchor='w', padx=10)
        self.gorsel_label.pack(side='left', fill='x', expand=True, ipady=8)
        
        tk.Button(media_row, text="Görsel Seç", command=self.gorsel_sec, 
                 bg='#e83e8c', fg='white', font=('Segoe UI', 9), relief='flat', padx=15).pack(side='right', padx=(10, 0))
        
        tk.Button(media_section, text="❌ Kaldır", command=self.gorsel_kaldir,
                 font=('Segoe UI', 8), bg='white', fg='red', relief='flat', cursor='hand2').pack(anchor='e', padx=10, pady=2)


        # 3. Mesaj Bölümü
        msg_section = tk.LabelFrame(card, text=" ✉️ Mesaj İçeriği ", font=('Segoe UI', 10, 'bold'), bg='white', fg=self.colors['primary'])
        msg_section.pack(fill='both', expand=True, pady=(0, 15))
        
        tk.Label(msg_section, text="İpucu: [İsim] yazarsanız kişinin adı otomatik gelir.", font=('Segoe UI', 8), bg='white', fg='#adb5bd').pack(anchor='w', padx=10, pady=(5, 2))
        
        self.mesaj_text = tk.Text(msg_section, height=5, font=('Segoe UI', 10), bg='#fdfdfe', relief='solid', borderwidth=1)
        self.mesaj_text.pack(fill='both', expand=True, padx=10, pady=5)
        self.mesaj_text.insert('1.0', "Merhaba [İsim],\n\nSize özel tekliflerimiz var, incelemek ister misiniz?")

        # Aksiyon Butonları
        action_frame = tk.Frame(card, bg='white')
        action_frame.pack(fill='x', pady=10)
        
        tk.Button(action_frame, text="⬅️ Geri", command=self.maps_sekmesine_gec,
                 bg=self.colors['gray'], fg='white', font=('Segoe UI', 10), relief='flat', padx=15, pady=8).pack(side='left')
        
        self.btn_whatsapp = tk.Button(action_frame, text="MESAJLARI GÖNDER 🚀", command=self.whatsapp_gonder,
                                      bg=self.colors['success'], fg='white', font=('Segoe UI', 11, 'bold'), 
                                      relief='flat', padx=20, pady=8, cursor='hand2')
        self.btn_whatsapp.pack(side='right')

        # Log
        log_frame = tk.Frame(frame, bg=self.colors['bg'], pady=10, padx=20)
        log_frame.pack(fill='x')
        self.log2 = scrolledtext.ScrolledText(log_frame, height=6, font=('Consolas', 9), bg='white', relief='flat')
        self.log2.pack(fill='x')
        
        return frame
        
    def log_yaz(self, log_widget, mesaj):
        """Thread-safe logging using queue"""
        self.log_queue.put((log_widget, mesaj))
    
    def process_log_queue(self):
        """Process log messages from queue on main thread"""
        try:
            while True:
                log_widget, mesaj = self.log_queue.get_nowait()
                log_widget.insert('end', mesaj + '\n')
                log_widget.see('end')
        except queue.Empty:
            pass
        finally:
            self.root.after(100, self.process_log_queue)
# --- Event Handlers & Helpers ---

    def il_secildi(self, event):
        il = self.il_var.get()
        if il and il in LOKASYON_DATA:
            ilceler = ["🔄 Hepsi (Tüm İlçeler)"] + sorted(list(LOKASYON_DATA[il].keys()))
            self.ilce_dropdown['values'] = ilceler
            self.ilce_dropdown['state'] = 'readonly'
            self.ilce_var.set('')
            self.ilce_info_label.config(text="")
            self.update_mahalle_list([]) # Clear

    def ilce_secildi(self, event):
        il = self.il_var.get()
        ilce = self.ilce_var.get()
        
        if ilce == "🔄 Hepsi (Tüm İlçeler)":
            self.ilce_info_label.config(text="⚠️ Tüm ilçeler sırayla taranacak.")
            self.update_mahalle_list([])
            return
        
        self.ilce_info_label.config(text="")
        if il and ilce and il in LOKASYON_DATA:
            mahalleler = sorted(LOKASYON_DATA[il][ilce])
            self.update_mahalle_list(mahalleler)

    def update_mahalle_list(self, mahalleler):
        # Clear checkboxes
        for widget in self.mahalle_inner_frame.winfo_children()[2:]:
            widget.destroy()
        self.mahalle_checkboxes.clear()
        self.tumunu_sec_var.set(False)
        
        for mahalle in mahalleler:
            var = tk.BooleanVar()
            cb = tk.Checkbutton(self.mahalle_inner_frame, text=mahalle, variable=var, bg='white', font=('Segoe UI', 9))
            cb.pack(anchor='w', pady=1, padx=5)
            self.mahalle_checkboxes[mahalle] = var
            
        self.mahalle_inner_frame.update_idletasks()
        self.mahalle_canvas.config(scrollregion=self.mahalle_canvas.bbox('all'))

    def tumunu_sec(self):
        durum = self.tumunu_sec_var.get()
        for var in self.mahalle_checkboxes.values():
            var.set(durum)

    def maps_sekmesine_gec(self):
        self.frame_whatsapp.pack_forget()
        self.frame_maps.pack(fill='both', expand=True)
    
    def whatsapp_sekmesine_gec(self):
        self.frame_maps.pack_forget()
        self.frame_whatsapp.pack(fill='both', expand=True)

    def dosya_sec(self):
        dosya = filedialog.askopenfilename(title="Excel Dosyası Seç", filetypes=[("Excel", "*.xlsx;*.xls")])
        if dosya:
            self.son_excel_dosyasi = dosya
            self.dosya_label.config(text=f"✅ {os.path.basename(dosya)}", fg=self.colors['success'], font=('Segoe UI', 9, 'bold'))

    def gorsel_sec(self):
        dosya = filedialog.askopenfilename(title="Görsel Seç", filetypes=[("Görseller", "*.jpg;*.jpeg;*.png;*.bmp")])
        if dosya:
            self.secilen_gorsel = dosya
            self.gorsel_label.config(text=f"✅ {os.path.basename(dosya)}", fg='#e83e8c', font=('Segoe UI', 9, 'bold'))

    def gorsel_kaldir(self):
        self.secilen_gorsel = None
        self.gorsel_label.config(text="Görsel eklemek için tıklayın (Opsiyonel)", fg='#6c757d', font=('Segoe UI', 9, 'italic'))

    def veri_cek(self):
        # ... logic similar to before but updated logging ...
        il = self.il_var.get().strip()
        ilce = self.ilce_var.get().strip()
        meslek = self.meslek.get().strip()
        
        if not il or not ilce or not meslek:
            messagebox.showwarning("Eksik Bilgi", "Lütfen İl, İlçe ve Meslek alanlarını doldurun!")
            return
            
        hepsi_modu = (ilce == "🔄 Hepsi (Tüm İlçeler)")
        self.btn_veri_cek.config(state='disabled', text='⏳ Lütfen Bekleyin...', bg=self.colors['gray'])
        self.log1.delete('1.0', 'end')
        
        # Thread function
        def calistir():
            try:
                excel_dosyasi = f"Maps_{il}_{meslek}.xlsx"
                il_clean = il.replace(' ','_')
                
                # ... same map scraping logic simplified for brevity here ... 
                # Reusing existing map scrapping logic but adapting to new UI logging
                
                if hepsi_modu:
                    tum_ilceler = sorted(list(LOKASYON_DATA[il].keys()))
                    self.log_yaz(self.log1, f"🚀 Toplu Tarama Başlıyor: {il} ({len(tum_ilceler)} ilçe)")
                    
                    for i, tek_ilce in enumerate(tum_ilceler):
                        self.log_yaz(self.log1, f"\n>>> [{i+1}/{len(tum_ilceler)}] {tek_ilce} taranıyor...")
                        result = maps_cekimi_yap(meslek, il, tek_ilce, [], excel_dosyasi, lambda m: self.log_yaz(self.log1, m))
                        
                        if i < len(tum_ilceler)-1:
                            wait_t = random.randint(30, 60) # Faster wait
                            self.log_yaz(self.log1, f"☕ Mola veriliyor ({wait_t} sn)...")
                            time.sleep(wait_t)
                else:
                    self.log_yaz(self.log1, f"🚀 Tarama Başlıyor: {il}/{ilce} - {meslek}")
                    maps_cekimi_yap(meslek, il, ilce, [], excel_dosyasi, lambda m: self.log_yaz(self.log1, m))

                self.son_excel_dosyasi = os.path.abspath(excel_dosyasi)
                self.root.after(0, lambda: self.dosya_label.config(text=f"✅ {excel_dosyasi}", fg=self.colors['success'], font=('Segoe UI', 9, 'bold')))
                self.root.after(0, lambda: messagebox.showinfo("Bitti", "Veri çekme işlemi tamamlandı."))
                
            except Exception as e:
                self.log_yaz(self.log1, f"❌ HATA: {e}")
            finally:
                self.root.after(0, lambda: self.btn_veri_cek.config(state='normal', text='VERİ ÇEKMEYİ BAŞLAT', bg=self.colors['primary']))

        threading.Thread(target=calistir, daemon=True).start()

    def whatsapp_gonder(self):
        if not self.son_excel_dosyasi:
            messagebox.showwarning("Dosya Yok", "Lütfen önce bir Excel veri dosyası seçin.")
            return
            
        mesaj = self.mesaj_text.get('1.0', 'end').strip()
        if not mesaj:
            messagebox.showwarning("Mesaj Yok", "Lütfen gönderilecek mesajı yazın.")
            return

        confirm_msg = f"⚠ DİKKAT!\n\nSeçilen Dosya: {os.path.basename(self.son_excel_dosyasi)}\n"
        if self.secilen_gorsel:
            confirm_msg += f"📸 Görsel: VAR ({os.path.basename(self.secilen_gorsel)})\n"
        else:
            confirm_msg += "📸 Görsel: YOK (Sadece metin gönderilecek)\n"
            
        confirm_msg += "\nİşlemi başlatmak istiyor musunuz?"
        
        if not messagebox.askyesno("Onay", confirm_msg):
            return

        self.btn_whatsapp.config(state='disabled', text='⏳ Gönderim Yapılıyor...', bg=self.colors['gray'])
        self.log2.delete('1.0', 'end')
        
        # Create threading event for QR confirmation
        qr_event = threading.Event()
        
        # Create QR confirmation button
        qr_confirm_btn = tk.Button(
            self.frame_whatsapp,
            text="✅ QR TARADIM - DEVAM ET",
            command=lambda: qr_event.set(),
            bg='#06d6a0',
            fg='white',
            font=('Segoe UI', 12, 'bold'),
            relief='flat',
            padx=20,
            pady=12,
            cursor='hand2'
        )
        qr_confirm_btn.pack(pady=10)

        def calistir():
            try:
                whatsapp_mesaj_gonder(
                    self.son_excel_dosyasi, 
                    mesaj, 
                    self.secilen_gorsel, 
                    lambda m: self.log_yaz(self.log2, m),
                    qr_ready_event=qr_event
                )
                self.root.after(0, lambda: messagebox.showinfo("Bitti", "WhatsApp gönderimi tamamlandı."))
            except Exception as e:
                self.log_yaz(self.log2, f"❌ HATA: {e}")
            finally:
                self.root.after(0, lambda: self.btn_whatsapp.config(state='normal', text='MESAJLARI GÖNDER 🚀', bg=self.colors['success']))
                self.root.after(0, lambda: qr_confirm_btn.destroy())

        threading.Thread(target=calistir, daemon=True).start()

if __name__ == "__main__":
    root = tk.Tk()
    # Try to set default font
    try:
        root.option_add( "*font", "SegoeUI 9" )
    except:
        pass
    app = BotGUI(root)
    root.mainloop()