# 🍳 Bastır Şef

**Kahke Games** tarafından geliştirilen, iki oyunculu, **Gaziantep mutfağı**
temalı yarışmacı bir pişirme oyunu. **Python + Pygame** ile yazıldı ve
**pygbag** ile web tarayıcısında çalışacak şekilde hazırlandı.

Tüm grafikler kod içinde `pygame.draw` ile üretilir; oyun küçük bir asset
seti (ses efektleri ve seviye sonu sürpriz videoları) dışında harici görsele
ihtiyaç duymaz. Bu sayede web paketi küçük kalır.

İki şef karşı karşıya geçer, aynı tarifi aynı anda hazırlar; doğru malzeme,
doğru miktar, doğru pişirme ve hızlı servis puanı belirler.

---

## 🎮 Nasıl Oynanır

1. **Kahke Games** stüdyo açılış animasyonu → ana menü.
2. İki oyuncu adını girer.
3. Ekranda **tarif kâğıdı** açılır: malzemeler, miktarlar ve yapılış adımları
   birkaç saniye gösterilir, sonra kapanır.
4. Seviyeye göre belirlenen süre boyunca (45 / 60 / 75 sn) yemeği hazırla ve
   servis et.
5. Süre bitince **sonuç** ve **sıralama / rozet** ekranları gelir.

### Oyun döngüsü
1. **Malzeme kutularına** yürü, etkileşim tuşuyla tarifte gereken malzemeleri
   **doğru miktarda** topla.
2. **Ocağa/tavaya** git, malzemeleri tencereye/tavaya koy.
3. Etkileşim tuşunu **basılı tutarak** ocağı ısıt; sıcaklığı hedef bandın
   içinde tut. İlerleme dolunca yemek **pişer**.
4. Pişen yemeği al, **servis masasına** götür ve servis et.
5. Tarife emin değilsen sınırlı **"Tarife Bak"** hakkını kullan (puan düşürür).

### Puanlama (özet)
| Olay | Puan |
|---|---|
| Servis edilen her yemek | **+5** |
| Şefin sevdiği sürpriz ürün | **+5** |
| Yanlış malzeme eklemek | −1 |
| Eksik/fazla miktar | −1 |
| Şefin sevmediği sürpriz ürün | −1 |
| Süre bitince serviste kalan yemek | −1 |
| Hiç teslimat yapmamak | −1 |
| Tarife bakma (her bakış) | −1 |
| Hiç işlem yapmadan süreyi bitirmek | **−20** |

> Sayıların tamamı [`oyun/settings.py`](oyun/settings.py) üzerinden ayarlanır.

---

## 🎛️ Kontroller

| | Sol oyuncu | Sağ oyuncu |
|---|---|---|
| Hareket | `W A S D` | `← ↑ → ↓` |
| Etkileşim (topla / koy / pişir / servis) | `E` | `Sağ Shift` |
| Tarife Bak | `X` | `Ü` / `[` |
| Duraklat | `ESC` | `ESC` |

### 🎮 Oyun kolu (gamepad)
PlayStation / Xbox kolları desteklenir (SDL Game Controller API). Bağlanan ilk
kol 1. oyuncuya, ikinci kol 2. oyuncuya atanır.

- Sol analog çubuk → hareket
- **A** (PS: ✕) → etkileşim
- **X** (PS: □) → tarife bak
- **B** (PS: ○) → sepetteki ürünü geri bırak

Kol takılı değilse oyun klavyeyle aynen çalışır; gamepad tamamen ek bir girdi
katmanıdır.

---

## 🍽️ Tarifler

Yemekler 3 seviyeye ayrılır. Her oyunda sistem rastgele bir yemek seçer (bir
önceki oyundaki yemek hariç).

| Seviye | Süre | Yemekler |
|---|---|---|
| 1 | 45 sn | Menemen, Makarna |
| 2 | 60 sn | Katmer, Ali Nazik |
| 3 | 75 sn | Beyran, Baklava, Şiveydiz |

---

## 🖥️ Masaüstünde Çalıştırma

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python main.py
```

> `ffpyplayer` kurulu değilse seviye sonu sürpriz videoları sessizce atlanır;
> oyun yine çalışır. Python 3.10–3.13 önerilir.

---

## 🌐 Web (pygbag) Build / Çalıştırma

```bash
pip install pygbag
# Bu klasörün BİR ÜSTÜNDEN, klasör adıyla çalıştırın:
pygbag bastir-sef-main             # http://localhost:8000 adresinde sunar
# Sadece statik dosyaları üretmek için:
pygbag --build bastir-sef-main     # çıktı: bastir-sef-main/build/web/
```

> ⚠️ Sanal ortam (`.venv`) klasörünü proje klasörünün **dışında** tutun;
> aksi halde pygbag onu da paketleyip build'i şişirir.

Üretilen `build/web/` klasörünü herhangi bir statik web sunucusuna (GitHub
Pages, Netlify, itch.io vb.) yükleyerek yayınlayabilirsiniz.

---

## 📁 Proje Yapısı

```
bastir-sef-main/
├── main.py                  # Giriş noktası: asenkron ana döngü (pygbag uyumlu) + ekran yöneticisi
├── requirements.txt
├── player_stats.json        # Oyuncu istatistikleri (otomatik üretilir, git'e dahil değil)
└── oyun/
    ├── settings.py          # Sabitler, renkler, puan kuralları, font yardımcıları
    ├── recipes.py           # Tarifler, malzemeler ve seviye sistemi
    ├── ui.py                # Buton, metin girişi, geçiş animasyonu, çizim yardımcıları
    ├── kitchen.py           # Oyuncu + mutfak + ocak/tava mekanikleri ve çizimi
    ├── pan.py / oil.py      # Tava ve yağ mekanikleri
    ├── states.py            # Ekranlar: Açılış, Menü, İsim, Oyun, Sonuç, Sıralama
    ├── audio.py             # Ses efektleri ve arka plan müziği (mixer yoksa sessiz çalışır)
    ├── video.py             # Sürpriz video oynatıcı (ffpyplayer ile, masaüstü)
    ├── surprise.py          # Seviye sonu sürpriz ürün/video mantığı
    ├── gamepad.py           # PlayStation / Xbox oyun kolu desteği
    ├── player_stats.py      # Oyuncu istatistiklerinin kaydı/okunması
    ├── score_badges_screen.py  # Skor ve rozet ekranı
    └── visuals.py           # Ortak görsel/çizim yardımcıları
```

> `sesler/` klasörü, ses efektleri ve seviye sonu sürpriz açıklama videolarının
> kaynak dosyalarını içerir (`.orig.mp4` kaynakları `.gitignore`'dadır).

---

## 🏷️ Atıf

Geliştirici: **Kahke Games**.
