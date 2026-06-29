"""Genel ayarlar, renkler ve font yardimcilari.

Tum sabitler tek yerde toplanir ki proje modulerligi korunsun.
"""

import pygame

# --- Ekran ---
WIDTH, HEIGHT = 1280, 720
FPS = 60
TITLE = "Mutfak Yarisi"

# --- Oyun kurallari ---
WARNING_TIME = 5.0         # tarif gelmeden once gosterilen uyari suresi (saniye)
RECIPE_CARD_TIME = 5.0     # tarif kagidi ekranda kalma suresi (saniye)
GAME_TIME = 90.0           # varsayilan oyun suresi (tanimsiz seviyeler icin yedek)
# Seviyeye ozel oyun sureleri (saniye). Her seviyenin sayaci kendi suresinden baslar.
LEVEL_TIMES = {1: 45.0, 2: 60.0, 3: 75.0}
SERVE_SCORE = 5            # servis edilen her yemek puani (olumlu: +5)
UNSERVED_PENALTY = 1       # sure bitince servis edilmeyen yemek cezasi (-1)
WRONG_INGREDIENT_PENALTY = 1  # yanlis malzeme yemege eklenince dusen puan (-1)
QTY_WRONG_PENALTY = 1      # eksik/fazla MIKTARDA eklenen her malzeme icin aninda ceza (-1)
NO_DELIVERY_PENALTY = 1    # sure icinde hic yemek teslim etmeyen oyuncuya ceza (-1)
NO_ACTION_PENALTY = 20     # hic islem yapmadan (malzeme/pisirme/servis yok) sureyi bitiren oyuncuya ceza (-20, seflere saygisizlik)
SURPRISE_LIKE = 5          # sefin sevdigi surpriz urun kullanilirsa +puan (+5)
SURPRISE_DISLIKE = 1       # sefin sevmedigi surpriz urun kullanilirsa -puan (-1)

# --- Tarife bakma (oyun ici) ---
PEEK_MAX = 2               # her oyuncunun tarife bakma hakki
PEEK_DURATION = 5.0        # tarif ekranda kalma suresi (saniye)
PEEK_PENALTY_1 = 1         # 1. bakista dusen puan (-1)
PEEK_PENALTY_2 = 1         # 2. bakista dusen puan (-1)

# --- Renkler ---
WHITE = (245, 245, 245)
BLACK = (20, 20, 24)
DARK = (28, 30, 40)
GREY = (110, 115, 130)
LIGHT_GREY = (200, 205, 215)

CREAM = (250, 240, 220)
WOOD = (150, 100, 60)
WOOD_DARK = (110, 72, 42)
TILE_A = (236, 230, 220)
TILE_B = (220, 212, 200)

RED = (220, 70, 60)
ORANGE = (240, 150, 50)
YELLOW = (245, 205, 70)
GREEN = (90, 190, 110)
BLUE = (70, 150, 220)
PURPLE = (150, 110, 210)
TEAL = (60, 190, 185)

P1_COLOR = (235, 110, 90)    # sol oyuncu temasi
P2_COLOR = (90, 160, 230)    # sag oyuncu temasi

# --- Font onbellegi ---
_FONT_CACHE = {}


def get_font(size, bold=False):
    """Font olusturur ve onbellekte tutar (pygbag uyumlu varsayilan font)."""
    key = (size, bold)
    if key not in _FONT_CACHE:
        font = pygame.font.Font(None, size)
        font.set_bold(bold)
        _FONT_CACHE[key] = font
    return _FONT_CACHE[key]
