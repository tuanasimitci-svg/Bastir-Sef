"""Tarif tanimlari, malzemeler ve level sistemi.

Yemekler 3 level'a ayrilmistir. Her yeni oyunda sistem rastgele bir yemek secer
(bir onceki oyundaki yemek haric). Miktarlar 1 kisilik olacak sekilde verilmistir.
"""

import random
from dataclasses import dataclass, field
from typing import List


@dataclass
class Ingredient:
    """Bir malzeme: ad, renk, cizim sekli ve varsayilan olcu birimi.

    Gercek miktar/birim her tarifin kendi item kaydindan gelir; buradaki unit
    yalnizca yedek (fallback) olarak kullanilir.
    """
    name: str
    color: tuple
    shape: str   # "drop", "noodle", "grain", "blob", "leaf", "egg"
    unit: str = "adet"


# Tum benzersiz malzemeler (tarifin tum gereksinimlerini kapsar)
INGREDIENTS = {
    "Su":              Ingredient("Su", (90, 170, 230), "drop", "su bardağı"),
    "Makarna":         Ingredient("Makarna", (240, 205, 110), "noodle", "su bardağı"),
    "Tuz":             Ingredient("Tuz", (236, 236, 240), "grain", "çay kaşığı"),
    "Karabiber":       Ingredient("Karabiber", (70, 62, 58), "grain", "çay kaşığı"),
    "Sıvı Yağ":        Ingredient("Sıvı Yağ", (236, 200, 90), "drop", "çay bardağı"),
    "Domates":         Ingredient("Domates", (215, 70, 60), "blob", "adet"),
    "Yeşil Biber":     Ingredient("Yeşil Biber", (95, 180, 85), "blob", "adet"),
    "Yumurta":         Ingredient("Yumurta", (245, 235, 200), "egg", "adet"),
    "Domates Salçası": Ingredient("Domates Salçası", (172, 48, 40), "blob", "çay kaşığı"),
    "Yufka":           Ingredient("Yufka", (236, 222, 184), "blob", "adet"),
    "Tereyağı":        Ingredient("Tereyağı", (246, 224, 130), "blob", "çay bardağı"),
    "Toz Şeker":       Ingredient("Toz Şeker", (250, 250, 250), "grain", "çay kaşığı"),
    "Antep Fıstığı":   Ingredient("Antep Fıstığı", (122, 172, 72), "grain", "su bardağı"),
    "Kaymak":          Ingredient("Kaymak", (250, 248, 240), "blob", "su bardağı"),
    "Patlıcan":        Ingredient("Patlıcan", (120, 80, 150), "blob", "adet"),
    "Yoğurt":          Ingredient("Yoğurt", (245, 245, 240), "blob", "su bardağı"),
    "Sarımsak":        Ingredient("Sarımsak", (236, 230, 214), "blob", "adet"),
    "Kıyma":           Ingredient("Kıyma", (152, 82, 70), "blob", "su bardağı"),
    "Kırmızı Biber":   Ingredient("Kırmızı Biber", (210, 72, 56), "grain", "çay kaşığı"),
    "Pirinç":          Ingredient("Pirinç", (246, 244, 232), "grain", "su bardağı"),
    "Et Suyu":         Ingredient("Et Suyu", (162, 112, 70), "drop", "su bardağı"),
    "Kuzu Eti":        Ingredient("Kuzu Eti", (176, 82, 70), "blob", "su bardağı"),
    "Pul Biber":       Ingredient("Pul Biber", (202, 72, 54), "grain", "çay kaşığı"),
    "Baklava Yufkası": Ingredient("Baklava Yufkası", (238, 222, 186), "blob", "adet"),
    "Şerbet":          Ingredient("Şerbet", (232, 190, 92), "drop", "su bardağı"),
    "Şeker":           Ingredient("Şeker", (252, 252, 252), "grain", "çay kaşığı"),
    "Nohut":           Ingredient("Nohut", (212, 182, 122), "blob", "su bardağı"),
    "Taze Sarımsak":   Ingredient("Taze Sarımsak", (120, 192, 110), "leaf", "adet"),
    "Taze Soğan":      Ingredient("Taze Soğan", (110, 200, 120), "leaf", "adet"),
    "Kuru Nane":       Ingredient("Kuru Nane", (96, 152, 92), "grain", "çay kaşığı"),
}


def _fmt_amount(a):
    """Miktari okunakli yazar: 0.5 -> 'yarım', tam sayilar duz, digerleri ondalik."""
    if abs(a - 0.5) < 1e-6:
        return "yarım"
    if float(a).is_integer():
        return str(int(a))
    return str(a)


@dataclass
class Recipe:
    """Bir tarif: level, malzemeler (miktar+birim) ve KRONOLOJIK yapilis adimlari.

    items: [{"name": str, "amount": float, "unit": str}, ...]
    steps: ilk eklenecek islem en ustte, son islem en altta.
    """
    name: str
    level: int
    items: List[dict]
    steps: List[str]
    temperature: int
    cook_time: float
    dish_color: tuple = (240, 210, 120)

    # --- geriye uyumluluk / yardimcilar ---
    @property
    def ingredients(self):
        """Sadece malzeme adlari (oyun mantigi bunu kullanir)."""
        return [it["name"] for it in self.items]

    def _item(self, name):
        for it in self.items:
            if it["name"] == name:
                return it
        return None

    def unit_of(self, name):
        it = self._item(name)
        return it["unit"] if it else INGREDIENTS[name].unit

    def amount_of(self, name):
        it = self._item(name)
        return it["amount"] if it else 1

    def amount_text(self, name):
        """'yarım çay bardağı' / '1 adet' gibi olculu miktar metni."""
        it = self._item(name)
        if not it:
            return ""
        return f"{_fmt_amount(it['amount'])} {it['unit']}"

    def display_name(self, name):
        return INGREDIENTS[name].name

    @property
    def temp_band(self):
        """Sicaklik gostergesinde yesil (ideal) hedef bolge.

        Aralik daraltildi (+-15 -> +-10): yesil alan kuculur, dogru sicakligi
        yakalamak biraz daha zor olur. Cubugun gorunumu/renkleri/mantigi ayni;
        hem cizim hem pisirme hem de sef puanlamasi bu araligi kullanir.
        """
        return (self.temperature - 10, self.temperature + 10)


def _it(name, amount, unit):
    return {"name": name, "amount": amount, "unit": unit}


# ============================ LEVEL 1 ============================
MENEMEN = Recipe(
    name="Menemen", level=1,
    items=[
        _it("Domates", 1, "adet"),
        _it("Yeşil Biber", 1, "adet"),
        _it("Yumurta", 1, "adet"),
        _it("Tuz", 1, "çay kaşığı"),
        _it("Karabiber", 1, "çay kaşığı"),
        _it("Sıvı Yağ", 0.5, "çay bardağı"),
    ],
    steps=[
        "Yağı ekle", "Biberi ekle", "Domatesi ekle", "Tuzu ekle",
        "Karabiberi ekle", "Yumurtayı ekle", "Pişir",
    ],
    temperature=90, cook_time=5.0, dish_color=(235, 120, 70),
)

MAKARNA = Recipe(
    name="Makarna", level=1,
    items=[
        _it("Su", 1, "su bardağı"),
        _it("Makarna", 1, "su bardağı"),
        _it("Tuz", 1, "çay kaşığı"),
        _it("Sıvı Yağ", 0.5, "çay bardağı"),
        _it("Domates Salçası", 1, "çay kaşığı"),
        _it("Karabiber", 1, "çay kaşığı"),
    ],
    steps=[
        "Suyu ekle", "Tuzu ekle", "Makarnayı ekle", "Haşla",
        "Yağı ekle", "Salçayı ekle", "Karabiberi ekle", "Karıştır",
    ],
    temperature=100, cook_time=5.0, dish_color=(240, 200, 120),
)

# ============================ LEVEL 2 ============================
KATMER = Recipe(
    name="Katmer", level=2,
    items=[
        _it("Yufka", 1, "adet"),
        _it("Tereyağı", 0.5, "çay bardağı"),
        _it("Toz Şeker", 2, "çay kaşığı"),
        _it("Antep Fıstığı", 0.5, "su bardağı"),
        _it("Kaymak", 0.5, "su bardağı"),
    ],
    steps=[
        "Yufkayı aç", "Tereyağı ekle", "Kaymak ekle", "Şeker ekle",
        "Antep fıstığı ekle", "Yufkayı kapat", "Pişir",
    ],
    temperature=160, cook_time=5.0, dish_color=(230, 200, 140),
)

ALI_NAZIK = Recipe(
    name="Ali Nazik", level=2,
    items=[
        _it("Patlıcan", 1, "adet"),
        _it("Yoğurt", 0.5, "su bardağı"),
        _it("Sarımsak", 1, "adet"),
        _it("Kıyma", 0.5, "su bardağı"),
        _it("Tuz", 1, "çay kaşığı"),
        _it("Karabiber", 1, "çay kaşığı"),
        _it("Kırmızı Biber", 1, "çay kaşığı"),
        _it("Tereyağı", 0.5, "çay bardağı"),
    ],
    steps=[
        "Patlıcanı közle", "Yoğurdu ekle", "Sarımsağı ekle", "Tuzu ekle",
        "Kıymayı ekle", "Tereyağını ekle", "Karabiberi ekle",
        "Kırmızı biberi ekle", "Karıştır",
    ],
    temperature=120, cook_time=5.5, dish_color=(205, 180, 150),
)

# ============================ LEVEL 3 ============================
BEYRAN = Recipe(
    name="Beyran", level=3,
    items=[
        _it("Pirinç", 0.5, "su bardağı"),
        _it("Et Suyu", 1, "su bardağı"),
        _it("Kuzu Eti", 0.5, "su bardağı"),
        _it("Sarımsak", 1, "adet"),
        _it("Tuz", 1, "çay kaşığı"),
        _it("Karabiber", 1, "çay kaşığı"),
        _it("Pul Biber", 1, "çay kaşığı"),
    ],
    steps=[
        "Et suyunu ekle", "Pirinci ekle", "Kuzu etini ekle", "Sarımsağı ekle",
        "Tuzu ekle", "Karabiberi ekle", "Pul biberi ekle", "Kaynat",
    ],
    temperature=110, cook_time=5.5, dish_color=(200, 160, 120),
)

BAKLAVA = Recipe(
    name="Baklava", level=3,
    items=[
        _it("Baklava Yufkası", 3, "adet"),
        _it("Antep Fıstığı", 0.5, "su bardağı"),
        _it("Tereyağı", 0.5, "çay bardağı"),
        _it("Şerbet", 0.5, "su bardağı"),
        _it("Şeker", 2, "çay kaşığı"),
    ],
    steps=[
        "Yufkayı yerleştir", "Tereyağı sür", "Antep fıstığı ekle",
        "Tekrar yufka ekle", "Tekrar tereyağı sür", "Pişir", "Şerbet ekle",
    ],
    temperature=180, cook_time=6.0, dish_color=(222, 182, 110),
)

SIVEYDIZ = Recipe(
    name="Şiveydiz", level=3,
    items=[
        _it("Kuzu Eti", 0.5, "su bardağı"),
        _it("Taze Sarımsak", 1, "adet"),
        _it("Taze Soğan", 1, "adet"),
        _it("Yoğurt", 1, "su bardağı"),
        _it("Yumurta", 1, "adet"),
        _it("Tuz", 1, "çay kaşığı"),
        _it("Karabiber", 1, "çay kaşığı"),
        _it("Kuru Nane", 1, "çay kaşığı"),
    ],
    steps=[
        "Kuzu etini ekle", "Taze sarımsağı ekle",
        "Taze soğanı ekle", "Yoğurdu ekle", "Yumurtayı ekle", "Tuzu ekle",
        "Karabiberi ekle", "Kuru naneyi ekle", "Pişir",
    ],
    temperature=110, cook_time=6.0, dish_color=(236, 230, 200),
)


# Level bazli gruplar
LEVELS = {
    1: [MENEMEN, MAKARNA],
    2: [KATMER, ALI_NAZIK],
    3: [BEYRAN, BAKLAVA, SIVEYDIZ],
}

# Tum tarifler (level sirasiyla)
RECIPES = [r for lvl in sorted(LEVELS) for r in LEVELS[lvl]]


# Surpriz kutu eslesmeleri: tarif -> (sefin SEVDIGI, sefin SEVMEDIGI) surpriz urun.
# Kutular bu ikiliden uretilir: sevilen-sevilen / sevmedigi-sevmedigi / karisik.
SURPRISE_PAIRS = {
    "Menemen":   ("Mozzarella", "Zeytin"),
    "Makarna":   ("Parmesan", "Pesto Sos"),
    "Katmer":    ("Çikolata", "Ceviz"),
    "Ali Nazik": ("Patates Kızartması", "Ketçap"),
    "Beyran":    ("Yoğurt", "Kuyruk Yağı"),
    "Şiveydiz":  ("Nohut", "Brokoli"),
}


def pick_random_recipe(exclude_name=None):
    """Rastgele bir tarif secer; bir onceki oyunun tarifini (exclude) tekrar etmez."""
    pool = [r for r in RECIPES if r.name != exclude_name]
    if not pool:
        pool = list(RECIPES)
    return random.choice(pool)


def pick_level_recipe(level, exclude_name=None):
    """Verilen seviyeden rastgele bir yemek secer (bir onceki yemegi tekrarlamadan).

    Seviye 1 -> Menemen/Makarna, Seviye 2 -> Katmer/Ali Nazik, ...
    """
    group = LEVELS.get(level, RECIPES)
    pool = [r for r in group if r.name != exclude_name]
    if not pool:
        pool = list(group)
    return random.choice(pool)
