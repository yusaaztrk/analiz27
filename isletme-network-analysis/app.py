# -*- coding: utf-8 -*-
"""
app.py — İşletme Ağ Analizi GUI
Tkinter arayüzü ile parametreleri alıp pipeline'ı başlatır.
Çalıştır: python app.py
"""

import os, sys, threading, queue, time
from datetime import datetime
import tkinter as tk
from tkinter import ttk, scrolledtext, messagebox

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# ── Renkler ────────────────────────────────────────────────────────────────
C = {
    "bg":        "#0f1117",
    "panel":     "#1a1d27",
    "card":      "#22263a",
    "accent":    "#6366f1",
    "accent2":   "#818cf8",
    "success":   "#22c55e",
    "warning":   "#f59e0b",
    "danger":    "#ef4444",
    "text":      "#e2e8f0",
    "muted":     "#94a3b8",
    "border":    "#2e3347",
    "entry_bg":  "#1e2135",
}

FONT_TITLE  = ("Segoe UI", 15, "bold")
FONT_LABEL  = ("Segoe UI", 9,  "bold")
FONT_SMALL  = ("Segoe UI", 8)
FONT_MONO   = ("Consolas", 9)
FONT_BTN    = ("Segoe UI", 10, "bold")


# ── Yardımcı widget fabrikası ───────────────────────────────────────────────

def make_entry(parent, var, placeholder="", width=28):
    e = tk.Entry(
        parent, textvariable=var, width=width,
        bg=C["entry_bg"], fg=C["text"], insertbackground=C["text"],
        relief="flat", font=("Segoe UI", 10),
        highlightbackground=C["border"], highlightcolor=C["accent"],
        highlightthickness=1,
    )
    return e


def make_label(parent, text, muted=False):
    return tk.Label(
        parent, text=text,
        bg=C["card"], fg=C["muted"] if muted else C["text"],
        font=FONT_LABEL, anchor="w",
    )


def make_combo(parent, var, values, width=26):
    style = ttk.Style()
    style.theme_use("clam")
    style.configure("Dark.TCombobox",
        fieldbackground=C["entry_bg"], background=C["entry_bg"],
        foreground=C["text"], bordercolor=C["border"],
        arrowcolor=C["accent2"], selectbackground=C["accent"],
        selectforeground=C["text"],
    )
    c = ttk.Combobox(parent, textvariable=var, values=values,
                     width=width, state="readonly", style="Dark.TCombobox",
                     font=("Segoe UI", 10))
    return c


def make_check(parent, var, text):
    return tk.Checkbutton(
        parent, text=text, variable=var,
        bg=C["card"], fg=C["text"], selectcolor=C["entry_bg"],
        activebackground=C["card"], activeforeground=C["accent2"],
        font=FONT_SMALL, anchor="w",
    )


# ── Ana GUI sınıfı ──────────────────────────────────────────────────────────

class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("İşletme Ağ Analizi")
        self.geometry("860x720")
        self.configure(bg=C["bg"])
        self.resizable(True, True)
        self.minsize(700, 600)

        self.log_queue = queue.Queue()
        self._running = False

        self._build_ui()
        self._poll_log()

    # ── UI yapısı ──────────────────────────────────────────────────────────

    def _build_ui(self):
        # ── Başlık ──
        header = tk.Frame(self, bg=C["accent"], height=62)
        header.pack(fill="x")
        header.pack_propagate(False)
        tk.Label(header, text="🕸  İşletme Ağ Analizi",
                 font=("Segoe UI", 16, "bold"),
                 bg=C["accent"], fg="white").pack(side="left", padx=20, pady=12)
        tk.Label(header, text="Google Maps → Sosyal Ağ Analizi Pipeline",
                 font=FONT_SMALL, bg=C["accent"], fg="#c7d2fe").pack(side="left")

        # ── Ana içerik: sol form + sağ log ──
        body = tk.Frame(self, bg=C["bg"])
        body.pack(fill="both", expand=True, padx=12, pady=10)

        # Sol panel — parametreler
        left = tk.Frame(body, bg=C["bg"])
        left.pack(side="left", fill="y", padx=(0, 10))

        self._build_form(left)

        # Sağ panel — log
        right = tk.Frame(body, bg=C["bg"])
        right.pack(side="left", fill="both", expand=True)
        self._build_log(right)

        # ── Alt butonlar ──
        self._build_buttons()

    def _section(self, parent, title):
        """Kart bölümü başlığı"""
        f = tk.Frame(parent, bg=C["card"], bd=0)
        f.pack(fill="x", pady=(0, 8))
        tk.Label(f, text=f"  {title}", font=("Segoe UI", 9, "bold"),
                 bg=C["accent"], fg="white", anchor="w",
                 padx=6, pady=3).pack(fill="x")
        inner = tk.Frame(f, bg=C["card"])
        inner.pack(fill="x", padx=10, pady=8)
        return inner

    def _row(self, parent, label, widget_fn):
        """Etiket + widget çifti"""
        r = tk.Frame(parent, bg=C["card"])
        r.pack(fill="x", pady=3)
        lbl = make_label(r, label)
        lbl.config(width=18)          # width Label'a ait — pack'e değil
        lbl.pack(side="left")
        w = widget_fn(r)
        w.pack(side="left", fill="x", expand=True, padx=(4, 0))
        return w

    def _build_form(self, parent):
        # Başlık
        tk.Label(parent, text="Analiz Parametreleri",
                 font=FONT_TITLE, bg=C["bg"], fg=C["accent2"]).pack(anchor="w", pady=(0, 6))

        # ── Bölge ──
        sec = self._section(parent, "📍  Bölge Bilgileri")

        self.v_city     = tk.StringVar(value="Samsun")
        self.v_district = tk.StringVar(value="Atakum")
        self.v_biz_type = tk.StringVar(value="kafe")

        self._row(sec, "İl:", lambda p: make_entry(p, self.v_city))
        self._row(sec, "İlçe / Bölge:", lambda p: make_entry(p, self.v_district))
        self._row(sec, "İşletme türü:", lambda p: make_entry(p, self.v_biz_type))

        # ── Veri çekme ──
        sec2 = self._section(parent, "🔢  Veri Çekme Ayarları")

        self.v_max_biz  = tk.StringVar(value="30")
        self.v_max_rev  = tk.StringVar(value="10")
        self.v_out_dir  = tk.StringVar(value="outputs")

        self._row(sec2, "Max işletme sayısı:", lambda p: make_entry(p, self.v_max_biz, width=10))
        self._row(sec2, "Max yorum / işletme:", lambda p: make_entry(p, self.v_max_rev, width=10))
        self._row(sec2, "Çıktı klasörü:", lambda p: make_entry(p, self.v_out_dir))

        # ── Tarayıcı ──
        sec3 = self._section(parent, "🌐  Tarayıcı & Analiz")

        self.v_browser   = tk.StringVar(value="edge")
        self.v_headless  = tk.BooleanVar(value=False)
        self.v_threshold = tk.StringVar(value="0.40")

        self._row(sec3, "Tarayıcı:",
                  lambda p: make_combo(p, self.v_browser, ["edge", "chrome"], width=12))

        r = tk.Frame(sec3, bg=C["card"])
        r.pack(fill="x", pady=3)
        lbl2 = make_label(r, "Headless mod:")
        lbl2.config(width=18)
        lbl2.pack(side="left")
        make_check(r, self.v_headless, "(pencere açılmasın)").pack(side="left", padx=(4, 0))

        self._row(sec3, "Rekabet eşiği (0-1):", lambda p: make_entry(p, self.v_threshold, width=10))

        # ── İpucu ──
        tk.Label(parent,
                 text="💡  Selenium çalışmazsa demo veri kullanılır",
                 font=FONT_SMALL, bg=C["bg"], fg=C["warning"]).pack(anchor="w", pady=(4, 0))

    def _build_log(self, parent):
        tk.Label(parent, text="İşlem Günlüğü",
                 font=FONT_TITLE, bg=C["bg"], fg=C["accent2"]).pack(anchor="w", pady=(0, 6))

        self.log_box = scrolledtext.ScrolledText(
            parent, font=FONT_MONO,
            bg=C["panel"], fg=C["text"], insertbackground=C["text"],
            relief="flat", wrap="word",
            highlightbackground=C["border"], highlightthickness=1,
        )
        self.log_box.pack(fill="both", expand=True)
        self.log_box.tag_config("ok",      foreground=C["success"])
        self.log_box.tag_config("warn",    foreground=C["warning"])
        self.log_box.tag_config("err",     foreground=C["danger"])
        self.log_box.tag_config("header",  foreground=C["accent2"])
        self.log_box.tag_config("muted",   foreground=C["muted"])
        self.log_box.config(state="disabled")

        # İlerleme çubuğu
        style = ttk.Style()
        style.configure("Accent.Horizontal.TProgressbar",
                        troughcolor=C["panel"],
                        background=C["accent"],
                        bordercolor=C["border"])
        self.progress = ttk.Progressbar(
            parent, mode="indeterminate",
            style="Accent.Horizontal.TProgressbar", length=400)
        self.progress.pack(fill="x", pady=(6, 0))

    def _build_buttons(self):
        bar = tk.Frame(self, bg=C["bg"], pady=8)
        bar.pack(fill="x", padx=12)

        self.btn_start = tk.Button(
            bar, text="▶  ANALİZİ BAŞLAT",
            font=FONT_BTN, bg=C["accent"], fg="white",
            activebackground=C["accent2"], activeforeground="white",
            relief="flat", cursor="hand2", pady=8,
            command=self._start,
        )
        self.btn_start.pack(side="left", fill="x", expand=True, padx=(0, 6))

        self.btn_clear = tk.Button(
            bar, text="🗑  Temizle",
            font=FONT_BTN, bg=C["card"], fg=C["muted"],
            activebackground=C["border"], activeforeground=C["text"],
            relief="flat", cursor="hand2", pady=8,
            command=self._clear_log,
        )
        self.btn_clear.pack(side="left", padx=(0, 6))

        self.btn_open = tk.Button(
            bar, text="📂  Çıktı Klasörü",
            font=FONT_BTN, bg=C["card"], fg=C["muted"],
            activebackground=C["border"], activeforeground=C["text"],
            relief="flat", cursor="hand2", pady=8,
            command=self._open_output,
        )
        self.btn_open.pack(side="left")

        self.status_lbl = tk.Label(
            bar, text="Hazır", font=FONT_SMALL,
            bg=C["bg"], fg=C["muted"],
        )
        self.status_lbl.pack(side="right", padx=10)

    # ── Log ────────────────────────────────────────────────────────────────

    def _log(self, text, tag=None):
        self.log_queue.put((text, tag))

    def _poll_log(self):
        try:
            while True:
                text, tag = self.log_queue.get_nowait()
                self.log_box.config(state="normal")
                self.log_box.insert("end", text + "\n", tag or "")
                self.log_box.see("end")
                self.log_box.config(state="disabled")
        except queue.Empty:
            pass
        self.after(80, self._poll_log)

    def _clear_log(self):
        self.log_box.config(state="normal")
        self.log_box.delete("1.0", "end")
        self.log_box.config(state="disabled")

    def _set_status(self, text, color=None):
        self.status_lbl.config(text=text, fg=color or C["muted"])

    # ── Çıktı klasörü ──────────────────────────────────────────────────────

    def _open_output(self):
        # Tarihli klasörler proje kökünde, o dizini aç
        base = os.path.dirname(os.path.abspath(__file__))
        prefix = self.v_out_dir.get().strip() or "outputs"
        # En son oluşturulan outputs_* klasörünü bul
        dated = sorted(
            [d for d in os.listdir(base) if d.startswith(prefix + "_") and os.path.isdir(os.path.join(base, d))],
            reverse=True
        )
        target = os.path.join(base, dated[0]) if dated else base
        os.makedirs(target, exist_ok=True)
        os.startfile(target)

    # ── Validasyon ─────────────────────────────────────────────────────────

    def _validate(self):
        errors = []
        if not self.v_city.get().strip():
            errors.append("İl boş olamaz.")
        if not self.v_district.get().strip():
            errors.append("İlçe boş olamaz.")
        try:
            n = int(self.v_max_biz.get())
            if n < 1: raise ValueError()
        except ValueError:
            errors.append("Maksimum işletme sayısı geçerli bir tamsayı olmalı.")
        try:
            t = float(self.v_threshold.get())
            if not 0 < t < 1: raise ValueError()
        except ValueError:
            errors.append("Rekabet eşiği 0 ile 1 arasında ondalık sayı olmalı.")
        return errors

    # ── Pipeline başlatma ──────────────────────────────────────────────────

    def _start(self):
        if self._running:
            messagebox.showwarning("Uyarı", "Analiz zaten çalışıyor!")
            return

        errors = self._validate()
        if errors:
            messagebox.showerror("Giriş Hatası", "\n".join(errors))
            return

        params = {
            "city":           self.v_city.get().strip(),
            "district":       self.v_district.get().strip(),
            "biz_type":       self.v_biz_type.get().strip() or "kafe",
            "max_businesses": int(self.v_max_biz.get()),
            "max_reviews":    int(self.v_max_rev.get()),
            "output_dir":     self.v_out_dir.get().strip() or "outputs",
            "browser":        self.v_browser.get(),
            "headless":       self.v_headless.get(),
            "edge_threshold": float(self.v_threshold.get()),
        }

        self._clear_log()
        self._running = True
        self.btn_start.config(state="disabled", bg=C["muted"], text="⏳  Çalışıyor...")
        self.progress.start(12)
        self._set_status("Analiz çalışıyor...", C["warning"])

        t = threading.Thread(target=self._run_pipeline, args=(params,), daemon=True)
        t.start()

    def _run_pipeline(self, params):
        """Pipeline'ı arka planda çalıştırır, log mesajlarını kuyruğa iter."""
        import logging

        class GuiHandler(logging.Handler):
            def __init__(self_, app):
                super().__init__()
                self_.app = app
            def emit(self_, record):
                msg = self_.format(record)
                tag = "ok" if record.levelno < 30 else "warn" if record.levelno < 40 else "err"
                self_.app._log(msg, tag)

        # Root logger'a GUI handler ekle
        handler = GuiHandler(self)
        handler.setFormatter(logging.Formatter("%(name)s — %(message)s"))
        logging.getLogger().addHandler(handler)
        logging.getLogger().setLevel(logging.INFO)

        try:
            self._log("═" * 52, "header")
            self._log(f"  Arama: {params['biz_type']} {params['district']} {params['city']}", "header")
            self._log(f"  İşletme: {params['max_businesses']} | Yorum: {params['max_reviews']}", "header")
            self._log(f"  Tarayıcı: {params['browser']} | Eşik: {params['edge_threshold']}", "header")
            self._log("═" * 52, "header")

            t0 = time.time()

            # ── Tarihli çıktı klasörü ───────────────────────────────────
            base_out = params["output_dir"]
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            out_dir = os.path.join(
                os.path.dirname(os.path.abspath(__file__)),
                f"{base_out}_{timestamp}"
            )
            os.makedirs(out_dir, exist_ok=True)
            params["_out_dir_full"] = out_dir  # pipeline'a gönder
            
            import pandas as pd
            data_dir = os.path.join(out_dir, "data")
            os.makedirs(data_dir, exist_ok=True)

            # Adım 1: Veri çekme
            self._log("\n[1/9] Veri çekme başlıyor...")

            biz_df, rev_df = self._step_scrape(params, data_dir)
            self._log(f"  ✓ {len(biz_df)} işletme, {len(rev_df)} yorum", "ok")

            # Adım 2: Temizle
            self._log("\n[2/9] Veri temizleme...")
            from src.cleaner import clean_businesses, clean_reviews
            clean_df  = clean_businesses(biz_df)
            clean_rev = clean_reviews(rev_df) if not rev_df.empty else pd.DataFrame()
            clean_df.to_csv(os.path.join(data_dir, "businesses_clean.csv"),
                            index=False, encoding="utf-8-sig")
            self._log(f"  ✓ Temiz kayıt: {len(clean_df)}", "ok")

            if clean_df.empty:
                self._log("  ✗ Temizlemeden sonra veri yok!", "err")
                return

            # Adım 3: Metin analizi
            self._log("\n[3/9] Metin analizi...")
            from src.text_analysis import run_text_analysis
            clean_df = run_text_analysis(clean_df)
            self._log("  ✓ 6 kategori skoru hesaplandı", "ok")

            # Adım 4: Graf
            self._log(f"\n[4/9] Rekabet grafı (eşik={params['edge_threshold']})...")
            from src.graph_builder import run_graph_builder
            G, edges_df = run_graph_builder(clean_df, output_dir=data_dir,
                                            threshold=params["edge_threshold"])
            self._log(f"  ✓ {G.number_of_nodes()} node, {G.number_of_edges()} edge", "ok")

            # Adım 5: Metrikler
            self._log("\n[5/9] Ağ ölçütleri & merkezilik...")
            tables_dir = os.path.join(out_dir, "tables")
            from src.network_metrics import run_network_metrics
            basic, centrality_df = run_network_metrics(G, output_dir=tables_dir)
            self._log(f"  ✓ Yoğunluk: {basic['density']} | Ort.Derece: {basic['avg_degree']}", "ok")

            # Adım 6: Topluluk
            self._log("\n[6/9] Topluluk analizi...")
            from src.community_analysis import run_community_analysis
            G, partition, summary_df, modularity = run_community_analysis(G, output_dir=tables_dir)
            n_comm = len(set(partition.values())) if partition else 0
            self._log(f"  ✓ {n_comm} topluluk | Modularity: {modularity}", "ok")

            # Adım 7: Görseller
            self._log("\n[7/9] Görseller üretiliyor...")
            graphs_dir = os.path.join(out_dir, "graphs")
            from src.visualization import run_visualization
            run_visualization(G, centrality_df, graphs_dir=graphs_dir)
            n_png = len([f for f in os.listdir(graphs_dir) if f.endswith(".png")])
            self._log(f"  ✓ {n_png} grafik oluşturuldu", "ok")

            # Adım 8: Dayanıklılık
            self._log("\n[8/9] Dayanıklılık analizi...")
            from src.robustness import run_robustness
            rob_df = run_robustness(G, output_dir=tables_dir)
            self._log(f"  ✓ 3 senaryo tamamlandı", "ok")

            # Adım 9: Rapor
            self._log("\n[9/9] Akademik rapor üretiliyor...")
            from src.report_generator import run_report
            run_report(
                G=G, metrics=basic, centrality_df=centrality_df,
                summary_df=summary_df, modularity=modularity,
                robustness_df=rob_df, output_dir=out_dir,
                city=params["city"], district=params["district"],
                biz_type=params["biz_type"], graphs_dir=graphs_dir,
            )
            self._log("  ✓ report.md oluşturuldu", "ok")

            # Özet
            elapsed = time.time() - t0
            self._log("\n" + "═" * 52, "header")
            self._log(f"  ✅ ANALİZ TAMAMLANDI ({elapsed:.1f}s)", "ok")
            self._log(f"  📁 Çıktı: {out_dir}", "header")
            if not centrality_df.empty:
                top = centrality_df.nlargest(1, "degree_centrality")["node"].values[0]
                self._log(f"  🏆 En merkezi: {top}", "ok")
            self._log("═" * 52, "header")

            self.after(0, lambda: self._set_status(f"Tamamlandı ({elapsed:.1f}s)", C["success"]))
            self.after(0, lambda: messagebox.showinfo(
                "Analiz Tamamlandı",
                f"✅ {G.number_of_nodes()} işletme analiz edildi!\n"
                f"📊 {G.number_of_edges()} rekabet ilişkisi\n"
                f"📁 Çıktı: {out_dir}\n"
                f"⏱ Süre: {elapsed:.1f} saniye"
            ))

        except Exception as e:
            import traceback
            self._log(f"\n✗ HATA: {e}", "err")
            self._log(traceback.format_exc(), "err")
            self.after(0, lambda: self._set_status("Hata oluştu!", C["danger"]))
            self.after(0, lambda: messagebox.showerror("Hata", str(e)))

        finally:
            logging.getLogger().removeHandler(handler)
            self._running = False
            self.after(0, self._reset_btn)

    def _reset_btn(self):
        self.btn_start.config(state="normal", bg=C["accent"], text="▶  ANALİZİ BAŞLAT")
        self.progress.stop()

    # ── Scraping adımı ─────────────────────────────────────────────────────

    def _step_scrape(self, params, data_dir):
        """
        Önce src/scraper.py ile dener.
        Hata alırsa demo veri üretir.
        """
        import pandas as pd, random, numpy as np
        raw_biz = os.path.join(data_dir, "raw_businesses.csv")
        raw_rev = os.path.join(data_dir, "raw_reviews.csv")

        try:
            from src.scraper import run_scraper
            biz_df, rev_df = run_scraper(
                city=params["city"], district=params["district"],
                business_type=params["biz_type"],
                max_businesses=params["max_businesses"],
                max_reviews=params["max_reviews"],
                output_dir=data_dir,
                browser=params["browser"],
                headless=params["headless"],
            )
            if not biz_df.empty:
                return biz_df, rev_df
            raise ValueError("Boş veri")

        except Exception as e:
            self._log(f"  ⚠ Selenium: {e} → Demo veri kullanılıyor", "warn")

        # Demo veri
        random.seed(42); np.random.seed(42)
        reviews_pool = [
            "kahve cok guzeldi fiyatlar uygun ortam sakin wifi hizli priz var ogrenci dostu",
            "garson hizli guleryuzlu servis iyi pasta nefisti kahve kaliteli espresso harika",
            "aile ile geldik cocuklar memnun ortam ferah dekorasyon sik sohbet guzel arkadas",
            "pahali ama kahve kaliteli servis yavas ortam kalabalikti bekleme uzun",
            "taze malzeme lezzetli yemekler pasta nefis waffle manzara muhtesem dekor",
            "uygun fiyatli sabah kahvaltisi ekonomik hesapli taze urunler priz var",
            "wifi iyi rahat calisabiliriz sessiz konsantre ders laptop ogrenci",
        ]
        n = params["max_businesses"]
        businesses, reviews = [], []
        for i in range(n):
            name = f"{params['biz_type'].title()} {i+1} {params['district']}"
            businesses.append({
                "name": name, "category": params["biz_type"],
                "address": f"{params['district']} Mah. {i+1}. Sokak, {params['city']}",
                "phone": f"036210{i:05d}", "rating": round(random.uniform(3.1, 4.9), 1),
                "review_count": random.randint(10, 500), "website": "",
                "maps_url": f"https://maps.google.com/?q={name}",
                "latitude": round(41.28 + random.uniform(-0.05, 0.05), 6),
                "longitude": round(36.33 + random.uniform(-0.05, 0.05), 6),
                "reviews_combined": " | ".join(random.choices(reviews_pool, k=params["max_reviews"])),
                "query": f"{params['biz_type']} {params['district']} {params['city']}",
                "city": params["city"], "district": params["district"],
            })
            for rev in random.choices(reviews_pool, k=params["max_reviews"]):
                reviews.append({"business_name": name, "maps_url": "",
                                "review_text": rev, "review_date": "1 ay önce",
                                "review_rating": random.randint(3, 5)})

        biz_df = pd.DataFrame(businesses)
        rev_df = pd.DataFrame(reviews)
        biz_df.to_csv(raw_biz, index=False, encoding="utf-8-sig")
        rev_df.to_csv(raw_rev, index=False, encoding="utf-8-sig")
        return biz_df, rev_df


# ── Giriş ──────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    try:
        app = App()
        app.mainloop()
    except KeyboardInterrupt:
        pass   # Ctrl+C ile kapatınca güül traceback gösterme
