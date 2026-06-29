"""Mutfak alani, oyuncu ve pisirme mekanikleri.

Her oyuncunun kendi Kitchen ornegi vardir: malzeme kutulari, ocak + tencere
ve servis masasi. Grafikler tamamen pygame.draw ile uretildigi icin pygbag
icin harici gorsel dosyasi gerekmez.
"""

import math
import os
import random
import pygame

from .settings import (
    WIDTH, HEIGHT, WHITE, BLACK, GREY, LIGHT_GREY, WOOD, WOOD_DARK,
    TILE_A, TILE_B, RED, ORANGE, YELLOW, GREEN, get_font, SERVE_SCORE,
    PEEK_MAX, PEEK_DURATION, PEEK_PENALTY_1, PEEK_PENALTY_2,
    WRONG_INGREDIENT_PENALTY, QTY_WRONG_PENALTY,
    SURPRISE_LIKE, SURPRISE_DISLIKE,
)
from .recipes import INGREDIENTS, RECIPES, SURPRISE_PAIRS
from . import audio


# ----------------------------------------------------------------------------
# Sef karakter sprite'lari (assets/chefs.png erkek, chefs_female.png kadin)
# 2x2 atlas: satir 0 = kirmizi takim, satir 1 = mavi takim; sutun 0 = on,
# sutun 1 = yan (saga bakar). Yan poz sola bakacaginda yatay cevrilir.
# ----------------------------------------------------------------------------
CHEF_HEIGHT = 94          # oyun icinde karakterin yaklasik yuksekligi (px)
_CHEF_ATLAS = {}          # character -> [[front, side], [front, side]]
_CHEF_SCALED = {}         # (character, team, pose, flip, height) -> Surface

# CC BY 4.0 "Free pixel food 16x16" paketinden birebir eslesen ikonlar.
# Yanlis gorsel kullanmamak icin yalnizca anlamsal olarak tam karsiligi olan
# malzemeler sprite'a baglanir; digerleri ozel prosedurel 2D modelini korur.
_PIXEL_FOOD_FILES = {
    "Domates": "vegetable_tomato.png",
    "Yeşil Biber": "vegetable_bellpepper_green.png",
    "Yumurta": "eggs_white.png",
    "Patlıcan": "vegetable_eggplant.png",
    "Sarımsak": "vegetable_garlic.png",
}
_PIXEL_FOOD_CACHE = {}
_PIXEL_PLATE_CACHE = {}


def _load_chef_sprites(character="male"):
    """2x2 atlasi okur, hucreleri saydam kenardan kirpip dondurur."""
    if character in _CHEF_ATLAS:
        return _CHEF_ATLAS[character]
    filename = "chefs_female.png" if character == "female" else "chefs.png"
    path = os.path.join(os.path.dirname(__file__), "..", "assets", filename)
    try:
        atlas = pygame.image.load(path).convert_alpha()
        cw, ch = atlas.get_width() // 2, atlas.get_height() // 2
        rows = []
        for row in range(2):
            cells = []
            for col in range(2):
                cell = atlas.subsurface((col * cw, row * ch, cw, ch)).copy()
                b = cell.get_bounding_rect(min_alpha=8)
                b.inflate_ip(14, 14)
                b.clamp_ip(cell.get_rect())
                cells.append(cell.subsurface(b).copy())
            rows.append(cells)
        _CHEF_ATLAS[character] = rows
    except Exception:
        _CHEF_ATLAS[character] = None
    return _CHEF_ATLAS[character]


def get_chef_sprite(character, team, pose, flip, height):
    """Olceklenmis (ve gerekirse cevrilmis) sef sprite'ini onbellekten dondurur."""
    key = (character, team, pose, bool(flip), int(height))
    if key in _CHEF_SCALED:
        return _CHEF_SCALED[key]
    atlas = _load_chef_sprites(character)
    spr = None
    if atlas:
        src = atlas[team][pose]
        w = max(1, int(src.get_width() * height / src.get_height()))
        # Pixel-art karakterlerde renkleri bulaniklastirmamak icin point/nearest
        # olcekleme kullanilir. Sonuc onbellekte tutuldugundan kare maliyeti yoktur.
        spr = pygame.transform.scale(src, (w, int(height)))
        if flip:
            spr = pygame.transform.flip(spr, True, False)
    _CHEF_SCALED[key] = spr
    return spr


def draw_chef_preview(surface, team, character, center, height=180):
    """Secim ekraninda on poz onizlemesi cizer (ayaklar 'center'da)."""
    spr = get_chef_sprite(character, team, 0, False, height)
    if spr is not None:
        surface.blit(spr, spr.get_rect(midbottom=center))


def get_pixel_food_sprite(name, size=48):
    """Malzemenin 16x16 sprite'ini nearest-neighbor ile net olcekler."""
    filename = _PIXEL_FOOD_FILES.get(name)
    if not filename:
        return None
    key = (filename, int(size))
    if key in _PIXEL_FOOD_CACHE:
        return _PIXEL_FOOD_CACHE[key]
    path = os.path.join(os.path.dirname(__file__), "..", "assets",
                        "pixel_food", filename)
    try:
        src = pygame.image.load(path).convert_alpha()
        sprite = pygame.transform.scale(src, (int(size), int(size)))
    except Exception:
        sprite = None
    _PIXEL_FOOD_CACHE[key] = sprite
    return sprite


def draw_pixel_plate(surface, cx, cy, width=68, dish_color=None):
    """Servis ve sonuc ekranlari icin nearest-neighbor pixel tabak."""
    color_key = tuple(dish_color) if dish_color is not None else None
    key = (int(width), color_key)
    plate = _PIXEL_PLATE_CACHE.get(key)
    if plate is None:
        base = pygame.Surface((48, 26), pygame.SRCALPHA)
        pygame.draw.ellipse(base, (24, 25, 32, 90), (3, 16, 42, 9))
        pygame.draw.ellipse(base, (92, 98, 112), (2, 5, 44, 17))
        pygame.draw.ellipse(base, (244, 245, 242), (4, 4, 40, 16))
        pygame.draw.ellipse(base, (188, 198, 208), (8, 7, 32, 11), 2)
        if dish_color is not None:
            pygame.draw.ellipse(base, dish_color, (11, 8, 26, 8))
            hi = tuple(min(255, c + 35) for c in dish_color)
            pygame.draw.rect(base, hi, (15, 9, 8, 2))
        pygame.draw.rect(base, (255, 255, 255), (10, 6, 12, 2))
        height = max(12, int(width * base.get_height() / base.get_width()))
        plate = pygame.transform.scale(base, (int(width), height))
        _PIXEL_PLATE_CACHE[key] = plate
    surface.blit(plate, plate.get_rect(center=(int(cx), int(cy))))


def market_title(name):
    """Oyuncu adina gore market basligi uretir: 'Zeynep'in Marketi' gibi.

    Turkce iyelik (genitive) ekini ses uyumuna gore otomatik secer; iki oyuncu
    icin de adlarina gore calisir.
    """
    name = (name or "Oyuncu").strip()
    vmap = {'a': 'ı', 'ı': 'ı', 'o': 'u', 'u': 'u',
            'e': 'i', 'i': 'i', 'ö': 'ü', 'ü': 'ü'}
    low = name.lower()
    last = None
    for ch in reversed(low):
        if ch in vmap:
            last = ch
            break
    v = vmap.get(last, 'i')
    ends_vowel = low[-1] in vmap if low else False
    suffix = ("n" if ends_vowel else "") + v + "n"
    return f"{name}'{suffix} Marketi"


# ----------------------------------------------------------------------------
# Malzeme / nesne cizim yardimcilari
# ----------------------------------------------------------------------------
# Surpriz kutu urunleri (markete/tarife karismaz; kendi katalogu): (renk, sekil)
SURPRISE_ITEMS = {
    "Mozzarella":         ((245, 245, 232), "blob"),
    "Zeytin":             ((86, 104, 52), "blob"),
    "Parmesan":           ((236, 222, 150), "grain"),
    "Pesto Sos":          ((92, 150, 72), "blob"),
    "Çikolata":           ((92, 56, 36), "blob"),
    "Ceviz":              ((172, 132, 92), "blob"),
    "Patates Kızartması": ((240, 200, 92), "grain"),
    "Ketçap":             ((200, 52, 46), "blob"),
    "Yoğurt":             ((245, 245, 240), "blob"),
    "Kuyruk Yağı":        ((236, 226, 200), "blob"),
    "Nohut":              ((212, 182, 122), "blob"),
    "Brokoli":            ((64, 140, 72), "blob"),
}


def draw_surprise_item(surface, name, cx, cy, s=12):
    """Surpriz kutu urununun ikonu (kendi katalogundan)."""
    col, shape = SURPRISE_ITEMS.get(name, ((200, 200, 200), "blob"))
    _draw_shape(surface, col, shape, cx, cy, s)


def draw_ingredient(surface, name, cx, cy, s=18):
    """Tek bir malzeme ikonu cizer (tipine gore sekil)."""
    ing = INGREDIENTS[name]
    _draw_shape(surface, ing.color, ing.shape, cx, cy, s)


def draw_ingredient_model(surface, name, cx, cy, s=24):
    """Market kutulari icin okunakli, katmanli 2D urun modeli.

    Model yalnizca render edilir; malzeme adi/konumu ve tum etkilesim verileri
    eski sistemde kalir. Kucuk generik noktalar yerine urun sinifina gore ayirt
    edilebilir siluet, zemin golgesi ve parlama kullanilir.
    """
    ing = INGREDIENTS[name]
    col = ing.color
    dark = tuple(max(0, c - 58) for c in col)
    light = tuple(min(255, c + 48) for c in col)

    shadow = pygame.Surface((s * 3, max(8, s)), pygame.SRCALPHA)
    pygame.draw.ellipse(shadow, (20, 18, 24, 72), shadow.get_rect())
    surface.blit(shadow, shadow.get_rect(center=(cx + 2, cy + s - 1)))

    sprite = get_pixel_food_sprite(name, max(32, s * 2))
    if sprite is not None:
        surface.blit(sprite, sprite.get_rect(center=(cx, cy)))
        return

    def _jar(fill_color, lid_color=(82, 88, 98), label_color=(246, 238, 214)):
        body = pygame.Rect(cx - s * 2 // 3, cy - s // 2, s * 4 // 3, s * 3 // 2)
        pygame.draw.rect(surface, (214, 224, 230), body, border_radius=6)
        inner = body.inflate(-6, -8)
        inner.top += 5
        pygame.draw.rect(surface, fill_color, inner, border_radius=4)
        pygame.draw.rect(surface, (62, 68, 78), body, 2, border_radius=6)
        pygame.draw.rect(surface, lid_color,
                         (body.x - 2, body.y - 6, body.width + 4, 8), border_radius=3)
        label = pygame.Rect(body.x + 5, body.centery - 5, body.width - 10, 11)
        pygame.draw.rect(surface, label_color, label, border_radius=3)
        pygame.draw.line(surface, (255, 255, 255), (body.left + 4, body.top + 6),
                         (body.left + 4, body.centery), 2)

    def _bowl(fill_color, grain_colors=()):
        bowl = pygame.Rect(cx - s, cy, s * 2, s)
        pygame.draw.ellipse(surface, (78, 64, 58), bowl.move(0, 4))
        pygame.draw.ellipse(surface, (224, 217, 202), bowl)
        pygame.draw.ellipse(surface, fill_color,
                            (bowl.x + 4, bowl.y - 5, bowl.width - 8, bowl.height - 1))
        pygame.draw.ellipse(surface, (118, 104, 88), bowl, 2)
        dots = [(-12, -2), (-5, -7), (4, -5), (12, -1), (0, 2)]
        for i, (dx, dy) in enumerate(dots):
            gc = grain_colors[i % len(grain_colors)] if grain_colors else light
            pygame.draw.ellipse(surface, gc, (cx + dx - 2, cy + dy - 2, 5, 4))

    # Benzer renkli urunler dahi farkli siluetlerle okunur.
    if name == "Su":
        glass = pygame.Rect(cx - s * 2 // 3, cy - s // 2, s * 4 // 3, s * 3 // 2)
        pygame.draw.polygon(surface, (205, 226, 238),
                            [(glass.left, glass.top), (glass.right, glass.top),
                             (glass.right - 4, glass.bottom), (glass.left + 4, glass.bottom)])
        water = pygame.Rect(glass.left + 4, glass.centery, glass.width - 8,
                            glass.bottom - glass.centery - 3)
        pygame.draw.rect(surface, col, water, border_radius=3)
        pygame.draw.line(surface, (72, 120, 160), (glass.left, glass.top),
                         (glass.left + 4, glass.bottom), 2)
        pygame.draw.line(surface, (255, 255, 255), (glass.left + 5, glass.top + 5),
                         (glass.left + 7, glass.centery), 2)
        pygame.draw.circle(surface, (220, 245, 255), (cx + 5, cy + 8), 2)
    elif name == "Sıvı Yağ":
        body = pygame.Rect(cx - s // 2, cy - s, s, s * 2)
        pygame.draw.rect(surface, (235, 222, 150), body, border_radius=6)
        pygame.draw.rect(surface, col, body.inflate(-6, -9), border_radius=4)
        pygame.draw.rect(surface, (74, 104, 62),
                         (cx - s // 4, body.top - 7, s // 2, 10), border_radius=2)
        pygame.draw.rect(surface, (250, 244, 214),
                         (body.x + 4, body.centery - 6, body.width - 8, 13), border_radius=3)
        pygame.draw.circle(surface, (92, 136, 70), (cx, body.centery), 3)
        pygame.draw.line(surface, (255, 249, 210), (body.left + 4, body.top + 7),
                         (body.left + 4, body.centery - 3), 2)
    elif name == "Et Suyu":
        mug = pygame.Rect(cx - s * 3 // 4, cy - s // 3, s * 3 // 2, s)
        pygame.draw.rect(surface, (142, 84, 52), mug, border_radius=5)
        pygame.draw.ellipse(surface, col, (mug.x + 3, mug.y - 5, mug.width - 6, 11))
        pygame.draw.arc(surface, (112, 68, 44),
                        (mug.right - 3, mug.y + 4, s // 2, s // 2),
                        -math.pi / 2, math.pi / 2, 4)
        for i in range(2):
            sway = int(math.sin(i + s) * 3)
            pygame.draw.arc(surface, (238, 238, 226),
                            (cx - 9 + i * 12 + sway, cy - s - 5, 12, s),
                            math.pi * 0.45, math.pi * 1.45, 2)
    elif name == "Şerbet":
        cup = pygame.Rect(cx - s * 2 // 3, cy - s // 2, s * 4 // 3, s * 3 // 2)
        pygame.draw.polygon(surface, (230, 224, 200),
                            [(cup.left, cup.top), (cup.right, cup.top),
                             (cup.right - 5, cup.bottom), (cup.left + 5, cup.bottom)])
        pygame.draw.polygon(surface, col,
                            [(cup.left + 4, cup.centery - 2), (cup.right - 4, cup.centery - 2),
                             (cup.right - 8, cup.bottom - 3), (cup.left + 8, cup.bottom - 3)])
        pygame.draw.circle(surface, (210, 62, 54), (cx + 5, cup.centery + 2), 3)
        pygame.draw.line(surface, (255, 242, 190), (cup.left + 5, cup.top + 5),
                         (cup.left + 7, cup.centery), 2)
    elif name == "Tuz":
        shaker = pygame.Rect(cx - s // 2, cy - s * 2 // 3, s, s * 3 // 2)
        pygame.draw.rect(surface, (240, 243, 246), shaker, border_radius=7)
        pygame.draw.rect(surface, (112, 120, 132), shaker, 2, border_radius=7)
        cap = pygame.Rect(shaker.x, shaker.y - 6, shaker.width, 10)
        pygame.draw.rect(surface, (154, 162, 172), cap, border_radius=4)
        for dx in (-5, 0, 5):
            pygame.draw.circle(surface, (58, 62, 70), (cx + dx, cap.y + 3), 1)
        pygame.draw.line(surface, (205, 210, 218), (shaker.left + 4, shaker.centery),
                         (shaker.right - 4, shaker.centery), 2)
    elif name == "Karabiber":
        mill = pygame.Rect(cx - s // 2, cy - s * 2 // 3, s, s * 3 // 2)
        pygame.draw.ellipse(surface, (58, 47, 42), (mill.x, mill.y - 6, mill.width, 13))
        pygame.draw.rect(surface, (82, 61, 48), mill, border_radius=8)
        pygame.draw.rect(surface, (46, 38, 36), mill, 2, border_radius=8)
        pygame.draw.line(surface, (150, 112, 76), (mill.left + 5, mill.top + 8),
                         (mill.left + 5, mill.bottom - 7), 3)
        pygame.draw.ellipse(surface, (42, 36, 34),
                            (mill.x + 3, mill.bottom - 8, mill.width - 6, 10))
    elif name == "Toz Şeker":
        sack = pygame.Rect(cx - s * 3 // 4, cy - s // 2, s * 3 // 2, s * 3 // 2)
        pygame.draw.polygon(surface, (242, 237, 222),
                            [(sack.left + 5, sack.top), (sack.right - 5, sack.top),
                             (sack.right, sack.bottom), (sack.left, sack.bottom)])
        pygame.draw.line(surface, (180, 164, 140), (sack.left + 3, sack.top + 6),
                         (sack.right - 3, sack.top + 6), 2)
        pygame.draw.circle(surface, (225, 194, 92), sack.center, max(5, s // 4))
        pygame.draw.line(surface, (255, 255, 255), (sack.centerx - 4, sack.centery),
                         (sack.centerx + 4, sack.centery), 2)
    elif name == "Şeker":
        for dx, dy in [(-10, 4), (8, 5), (0, -7)]:
            cube = pygame.Rect(cx + dx - 7, cy + dy - 7, 15, 15)
            pygame.draw.rect(surface, (188, 190, 194), cube.move(2, 3), border_radius=2)
            pygame.draw.rect(surface, (250, 250, 248), cube, border_radius=2)
            pygame.draw.line(surface, (255, 255, 255), cube.topleft,
                             (cube.right - 2, cube.top), 2)
    elif name == "Antep Fıstığı":
        _bowl((102, 82, 48), ((188, 210, 106), (112, 164, 66)))
        for dx in (-9, 8):
            pygame.draw.arc(surface, (235, 218, 170),
                            (cx + dx - 6, cy - 13, 12, 18), 0.2, math.pi - 0.2, 3)
    elif name == "Pirinç":
        _bowl((238, 232, 210), ((255, 254, 246), (218, 210, 190)))
        for dx in (-11, -3, 6, 13):
            pygame.draw.ellipse(surface, (255, 255, 248), (cx + dx - 3, cy - 10, 7, 3))
    elif name == "Pul Biber":
        _bowl((126, 58, 42), ((232, 82, 54), (182, 52, 38), (246, 132, 66)))
        for dx, dy in [(-8, -8), (2, -11), (10, -7)]:
            pygame.draw.polygon(surface, (235, 92, 56),
                                [(cx + dx, cy + dy), (cx + dx + 4, cy + dy + 2),
                                 (cx + dx + 1, cy + dy + 5)])
    elif name == "Kırmızı Biber":
        _jar((190, 52, 38), lid_color=(170, 42, 34), label_color=(250, 210, 154))
        pygame.draw.polygon(surface, (216, 64, 42),
                            [(cx - 5, cy + 5), (cx + 7, cy + 2), (cx + 3, cy + 9)])
    elif name == "Kuru Nane":
        _jar((76, 126, 68), lid_color=(74, 88, 62), label_color=(218, 234, 190))
        for dx, dy in [(-5, 1), (4, -2), (7, 5)]:
            pygame.draw.circle(surface, (128, 180, 94), (cx + dx, cy + dy), 2)
    elif name == "Nohut":
        _bowl((132, 96, 52), ((225, 194, 132), (196, 154, 94)))
        for dx in (-10, 0, 10):
            pygame.draw.circle(surface, (218, 184, 118), (cx + dx, cy - 8), 5)
            pygame.draw.circle(surface, (246, 220, 164), (cx + dx - 2, cy - 10), 2)
    elif name == "Domates Salçası":
        _jar((158, 42, 34), lid_color=(202, 54, 42), label_color=(250, 224, 174))
        pygame.draw.circle(surface, (225, 72, 52), (cx, cy + 4), 4)
    elif name == "Kıyma":
        tray = pygame.Rect(cx - s, cy - s // 2, s * 2, s)
        pygame.draw.rect(surface, (230, 224, 212), tray, border_radius=5)
        for i in range(5):
            y = tray.top + 5 + i * 4
            pygame.draw.arc(surface, (150, 70, 64),
                            (tray.x + 5 + (i % 2) * 3, y, tray.width - 10, 9),
                            0.1, math.pi - 0.1, 3)
        pygame.draw.rect(surface, (106, 84, 78), tray, 2, border_radius=5)
    elif name == "Kuzu Eti":
        meat = pygame.Rect(cx - s * 3 // 4, cy - s // 2, s * 3 // 2, s)
        pygame.draw.ellipse(surface, (126, 54, 48), meat.move(2, 3))
        pygame.draw.ellipse(surface, col, meat)
        pygame.draw.circle(surface, (242, 224, 194), (meat.right - 4, meat.centery), 6)
        pygame.draw.circle(surface, (168, 138, 112), (meat.right - 4, meat.centery), 2)
        pygame.draw.arc(surface, light, meat.inflate(-8, -6), 2.5, 4.2, 2)
    elif name == "Yoğurt":
        cup = pygame.Rect(cx - s * 2 // 3, cy - s // 2, s * 4 // 3, s * 3 // 2)
        pygame.draw.polygon(surface, (225, 235, 242),
                            [(cup.left, cup.top), (cup.right, cup.top),
                             (cup.right - 4, cup.bottom), (cup.left + 4, cup.bottom)])
        pygame.draw.rect(surface, (80, 150, 210), (cup.x, cup.y, cup.width, 7), border_radius=3)
        pygame.draw.ellipse(surface, (255, 255, 252),
                            (cup.x + 4, cup.y + 8, cup.width - 8, cup.height - 14))
        pygame.draw.circle(surface, (90, 160, 220), cup.center, 4)
    elif name == "Kaymak":
        _bowl((252, 248, 226))
        pygame.draw.arc(surface, (255, 255, 255),
                        (cx - s // 2, cy - 15, s, 17), math.pi, math.tau, 3)
        pygame.draw.circle(surface, (250, 226, 152), (cx + 7, cy - 7), 3)
    elif name == "Yufka":
        pygame.draw.circle(surface, (186, 164, 126), (cx + 2, cy + 3), s)
        pygame.draw.circle(surface, col, (cx, cy), s)
        pygame.draw.arc(surface, light, (cx - s + 5, cy - s + 5, s * 2 - 10, s * 2 - 10),
                        0.3, 2.2, 2)
        pygame.draw.line(surface, dark, (cx - s // 2, cy), (cx + s // 2, cy + 5), 2)
    elif name == "Baklava Yufkası":
        for i in range(4):
            r = pygame.Rect(cx - s + i * 3, cy - s // 2 - i * 4, s * 2 - 8, s)
            pygame.draw.rect(surface, dark, r.move(2, 3), border_radius=3)
            pygame.draw.rect(surface, col, r, border_radius=3)
            pygame.draw.line(surface, light, (r.left + 3, r.top + 2),
                             (r.right - 3, r.top + 2), 1)
    elif name == "Sarımsak":
        for dx in (-9, 0, 9):
            pygame.draw.ellipse(surface, (184, 174, 154),
                                (cx + dx - 7 + 2, cy - 7 + 3, 14, 20))
            pygame.draw.ellipse(surface, col, (cx + dx - 7, cy - 7, 14, 20))
        pygame.draw.line(surface, (112, 138, 76), (cx, cy - 8), (cx + 2, cy - s), 3)
    elif name == "Taze Soğan":
        for dx in (-8, 0, 8):
            pygame.draw.line(surface, (66, 150, 74), (cx + dx, cy + 8),
                             (cx + dx + 4, cy - s), 5)
            pygame.draw.ellipse(surface, (238, 236, 208),
                                (cx + dx - 5, cy + 2, 11, 16))
        pygame.draw.line(surface, (210, 176, 92), (cx - 12, cy + 8),
                         (cx + 13, cy + 8), 3)
    elif name == "Taze Sarımsak":
        pygame.draw.ellipse(surface, (238, 232, 210),
                            (cx - 10, cy - 2, 20, 22))
        for dx in (-5, 1, 6):
            pygame.draw.line(surface, (76, 160, 82), (cx + dx, cy + 2),
                             (cx + dx - 3, cy - s), 5)
        pygame.draw.line(surface, (210, 168, 86), (cx - 12, cy + 4),
                         (cx + 12, cy + 4), 3)
    elif name == "Makarna":
        bowl = pygame.Rect(cx - s, cy, s * 2, s)
        pygame.draw.ellipse(surface, dark, bowl)
        pygame.draw.arc(surface, (250, 224, 132),
                        (cx - s + 3, cy - s // 2, s * 2 - 6, s + 4),
                        0.2, math.pi - 0.2, 4)
        pygame.draw.arc(surface, light,
                        (cx - s + 6, cy - s // 3, s * 2 - 12, s),
                        0.2, math.pi - 0.2, 3)
        pygame.draw.ellipse(surface, (232, 235, 238), bowl, 2)
    elif name == "Domates":
        pygame.draw.circle(surface, dark, (cx + 2, cy + 3), s)
        pygame.draw.circle(surface, col, (cx, cy), s)
        pygame.draw.circle(surface, light, (cx - s // 3, cy - s // 3), max(3, s // 4))
        pygame.draw.polygon(surface, (62, 132, 65),
                            [(cx, cy - s), (cx - 8, cy - s + 9),
                             (cx, cy - s + 6), (cx + 8, cy - s + 9)])
    elif "Biber" in name:
        body = pygame.Rect(cx - s, cy - s // 2, s * 2, s)
        pygame.draw.ellipse(surface, dark, body.move(2, 3))
        pygame.draw.ellipse(surface, col, body)
        pygame.draw.circle(surface, light, (cx - s // 3, cy - 3), max(2, s // 5))
        pygame.draw.line(surface, (72, 125, 62), (cx + s - 4, cy - 2),
                         (cx + s + 6, cy - 9), 4)
    elif name == "Patlıcan":
        body = pygame.Rect(cx - s, cy - s // 2, s * 2, s + 5)
        pygame.draw.ellipse(surface, dark, body.move(2, 3))
        pygame.draw.ellipse(surface, col, body)
        pygame.draw.arc(surface, light, body.inflate(-8, -7), 2.3, 4.2, 3)
        pygame.draw.polygon(surface, (72, 135, 65),
                            [(cx - s + 5, cy - 2), (cx - s - 4, cy - 10),
                             (cx - s + 9, cy - 9), (cx - s + 14, cy - 1)])
    elif name == "Yumurta":
        outer = pygame.Rect(cx - s, cy - s, s * 2, s * 2 + 4)
        pygame.draw.ellipse(surface, (150, 142, 124), outer.move(2, 3))
        pygame.draw.ellipse(surface, col, outer)
        pygame.draw.ellipse(surface, (255, 250, 226), outer.inflate(-8, -8))
        pygame.draw.circle(surface, (242, 184, 64), (cx + 2, cy + 3), max(5, s // 3))
    elif name == "Tereyağı":
        r = pygame.Rect(cx - s, cy - s // 2, s * 2, s)
        pygame.draw.rect(surface, dark, r.move(3, 4), border_radius=4)
        pygame.draw.rect(surface, col, r, border_radius=4)
        pygame.draw.polygon(surface, light,
                            [(r.left, r.top), (r.left + 8, r.top - 7),
                             (r.right + 8, r.top - 7), (r.right, r.top)])
    elif ing.shape == "grain" or name in {"Nohut"}:
        bowl = pygame.Rect(cx - s, cy, s * 2, s)
        pygame.draw.ellipse(surface, (92, 72, 58), bowl)
        for i, (dx, dy) in enumerate([(-12, -3), (0, -7), (12, -2), (-5, 4), (8, 5)]):
            r = max(3, s // 6)
            pygame.draw.circle(surface, dark, (cx + dx + 1, cy + dy + 2), r)
            pygame.draw.circle(surface, col, (cx + dx, cy + dy), r)
        pygame.draw.ellipse(surface, (202, 176, 132), bowl, 2)
    elif ing.shape == "leaf":
        for dx, ang in [(-9, -18), (0, 8), (9, 24)]:
            leaf = pygame.Surface((s * 2, s), pygame.SRCALPHA)
            pygame.draw.ellipse(leaf, dark, leaf.get_rect())
            pygame.draw.ellipse(leaf, col, leaf.get_rect().inflate(-3, -3))
            leaf = pygame.transform.rotate(leaf, ang)
            surface.blit(leaf, leaf.get_rect(center=(cx + dx, cy)))
    else:
        # Sarimsak, nohut ve benzeri yumusak formlar: hacimli kucuk demet.
        for dx, dy in [(-9, 3), (8, 4), (0, -6)]:
            r = max(7, s // 2)
            pygame.draw.circle(surface, dark, (cx + dx + 2, cy + dy + 3), r)
            pygame.draw.circle(surface, col, (cx + dx, cy + dy), r)
            pygame.draw.circle(surface, light, (cx + dx - 3, cy + dy - 3), max(2, r // 3))


def _draw_shape(surface, col, shape, cx, cy, s=18):
    """Renk + sekle gore sert kenarli, katmanli pixel-art ikon cizer."""
    dark = tuple(max(0, c - 52) for c in col)
    light = tuple(min(255, c + 46) for c in col)
    if shape == "drop":
        pygame.draw.circle(surface, dark, (cx + 2, cy + s // 4 + 2), s + 1)
        pygame.draw.polygon(surface, dark,
                            [(cx - s + 2, cy + 2), (cx + s + 1, cy + 2),
                             (cx + 2, cy - s - 2)])
        pygame.draw.circle(surface, col, (cx, cy + s // 4), s)
        pygame.draw.polygon(surface, col, [(cx - s + 2, cy), (cx + s - 2, cy), (cx, cy - s)])
        pygame.draw.circle(surface, light, (cx - s // 3, cy), max(2, s // 5))
    elif shape == "noodle":
        for i in range(-1, 2):
            pygame.draw.arc(surface, dark,
                            (cx - s + i * 3, cy - s + 2, s * 2, s * 2),
                            0.4, math.pi - 0.4, 7)
            pygame.draw.arc(surface, col, (cx - s + i * 3, cy - s, s * 2, s * 2),
                            0.4, math.pi - 0.4, 4)
        pygame.draw.circle(surface, dark, (cx, cy), s, 3)
        pygame.draw.line(surface, light, (cx - s // 2, cy - s // 3),
                         (cx + s // 3, cy - s // 2), 2)
    elif shape == "grain":
        for dx, dy in [(-6, -4), (5, -6), (-3, 6), (7, 4), (0, 0)]:
            size = max(4, s // 3)
            pygame.draw.rect(surface, dark, (cx + dx + 2, cy + dy + 2, size, size),
                             border_radius=2)
            pygame.draw.rect(surface, col, (cx + dx, cy + dy, size, size),
                             border_radius=2)
            pygame.draw.rect(surface, light, (cx + dx + 1, cy + dy + 1,
                                               max(1, size // 3), max(1, size // 3)))
    elif shape == "blob":
        pygame.draw.circle(surface, dark, (cx + 2, cy + 2), s + 1)
        pygame.draw.circle(surface, col, (cx, cy), s)
        pygame.draw.circle(surface, light, (cx - max(2, s // 3), cy - max(2, s // 3)),
                           max(2, s // 3))
    elif shape == "leaf":
        pygame.draw.ellipse(surface, dark, (cx - s + 2, cy - s // 2 + 2, s * 2, s))
        pygame.draw.ellipse(surface, col, (cx - s, cy - s // 2, s * 2, s))
        pygame.draw.line(surface, light, (cx - s + 4, cy), (cx + s - 4, cy), 2)
        pygame.draw.line(surface, dark, (cx, cy), (cx + s // 2, cy - s // 3), 1)
    elif shape == "egg":
        pygame.draw.circle(surface, dark, (cx + 2, cy + 2), s + 1)
        pygame.draw.circle(surface, col, (cx, cy), s)
        pygame.draw.circle(surface, light, (cx - s // 3, cy - s // 3), max(2, s // 4))
    else:
        pygame.draw.circle(surface, dark, (cx + 2, cy + 2), s + 1)
        pygame.draw.circle(surface, col, (cx, cy), s)
        pygame.draw.circle(surface, light, (cx - s // 3, cy - s // 3), max(2, s // 4))


# ----------------------------------------------------------------------------
# Tarif kagidi cizimi (hem acilis karti hem de oyun ici "Tarife Bak" kullanir)
# ----------------------------------------------------------------------------
CARD_W, CARD_H = 680, 640   # tarif kagidi olcusu (cok malzemeli tarifler de sigsin)

# Malzeme kutusu etkilesim yaricapi. Orta-alt kutu ile ocak arasi mesafe ~70px
# oldugu icin bu degeri ondan KUCUK tutuyoruz; boylece ocak ve kutu bolgeleri
# cakismaz (kutuda dururken ocak bosaltma, ocakta dururken kutu acilmaz).
BIN_RADIUS = 60


def _wrap_text(text, font, max_w):
    """Bir metni verilen genislige sigacak sekilde satirlara boler."""
    words = text.split(" ")
    lines, cur = [], ""
    for w in words:
        trial = (cur + " " + w).strip()
        if font.size(trial)[0] <= max_w or not cur:
            cur = trial
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def _fit_font(text, max_w, start_size, min_size=12, bold=False):
    """Metni max_w genisligine sigdiran en buyuk fontu dondurur."""
    size = start_size
    while size > min_size and get_font(size, bold).size(text)[0] > max_w:
        size -= 1
    return get_font(size, bold)


def _qty_spec(base_unit):
    """Bir malzemenin olcu birimini ve miktar seceneklerini dondurur.

    - tane/adet urunler -> 'adet',          secenekler 1, 2, 3
    - sivi urunler      -> 'su bardağı',     secenekler 0.5, 1.0, 1.5, 2.0
    - toz urunler       -> 'tatlı kaşığı',   secenekler 0.5, 1.0, 1.5, 2.0
    """
    if base_unit == "adet":
        return "adet", [1, 2, 3]
    if base_unit in ("su bardağı", "çay bardağı"):
        return "su bardağı", [0.5, 1.0, 1.5, 2.0]
    # cay kasigi vb. toz olcuLeri -> tatli kasigi
    return "tatlı kaşığı", [0.5, 1.0, 1.5, 2.0]


def _fmt_qty(amount, unit):
    """Miktari okunakli yazar: adet tam sayi, digerleri '0,5' / '1,0' bicimi."""
    if unit == "adet":
        return str(int(amount))
    return f"{amount:.1f}".replace(".", ",")


def make_recipe_surface(recipe, countdown=None):
    """Tarif kagidini tek bir yuzeye cizer ve dondurur.

    Malzeme ve adim sayisina gore satir araligi/font otomatik ayarlanir; boylece
    az veya cok malzemeli tum tarifler okunakli sekilde sigar. Ayni gorsel hem
    acilis kartinda hem de oyun ici "Tarife Bak" ekraninda kullanilir.
    """
    surf = pygame.Surface((CARD_W, CARD_H), pygame.SRCALPHA)
    rect = surf.get_rect()

    # kagit zemin + cerceve
    pygame.draw.rect(surf, (252, 248, 235), rect, border_radius=20)
    pygame.draw.rect(surf, (190, 180, 150), rect, 6, border_radius=20)
    pygame.draw.rect(surf, (236, 226, 200), (0, 0, CARD_W, 14),
                     border_top_left_radius=20, border_top_right_radius=20)

    # baslik
    ti = get_font(42, True).render("TARİF", True, (180, 90, 50))
    surf.blit(ti, ti.get_rect(center=(CARD_W // 2, 46)))
    ni = get_font(58, True).render(recipe.name, True, (40, 40, 50))
    surf.blit(ni, ni.get_rect(center=(CARD_W // 2, 104)))
    pygame.draw.line(surf, (205, 195, 165), (40, 146), (CARD_W - 40, 146), 3)

    top = 166                 # liste baslik y'si
    list_top = top + 40       # ilk satir y'si
    list_bottom = CARD_H - 104
    avail = list_bottom - list_top

    # --- Malzemeler (miktar + olcu birimi ile), kart ortasinda ---
    # Yapilis/hazirlanis adimlari bilerek gosterilmez; sadece malzeme listesi.
    mh = get_font(30, True).render("Malzemeler", True, (150, 80, 50))
    surf.blit(mh, mh.get_rect(center=(CARD_W // 2, top + mh.get_height() // 2)))
    items = recipe.ingredients
    step_n = max(1, len(items))
    g = min(54, avail / step_n)                 # satir araligi
    ing_fs = int(max(16, min(27, g - 8)))       # taban font boyutu
    content_w = 460                             # ortalanmis liste genisligi
    left = (CARD_W - content_w) // 2
    block_h = step_n * g
    start_y = list_top + max(0, (avail - block_h) / 2)   # listeyi dikey ortala
    for i, nm in enumerate(items):
        y = int(start_y + i * g)
        if i % 2 == 0:
            pygame.draw.rect(surf, (244, 238, 220), (left, y, content_w, int(g) - 2),
                             border_radius=8)
        cy = y + int(g) // 2
        draw_ingredient(surf, nm, left + 30, cy, min(13, int(g / 3)))
        line = f"{recipe.amount_text(nm)} {recipe.display_name(nm)}"
        f = _fit_font(line, content_w - 90, ing_fs, 13, bold=True)
        img = f.render(line, True, (45, 45, 55))
        surf.blit(img, (left + 60, cy - img.get_height() // 2))

    # --- Alt bilgi serisi: pisirme sicakligi ve suresi ---
    bar = pygame.Rect(40, CARD_H - 92, CARD_W - 80, 42)
    pygame.draw.rect(surf, (250, 235, 215), bar, border_radius=10)
    pygame.draw.rect(surf, (210, 150, 110), bar, 2, border_radius=10)
    info = f"Pişirme: {recipe.temperature}°C    •    Süre: {recipe.cook_time:.0f} sn"
    ii = get_font(25, True).render(info, True, (170, 80, 50))
    surf.blit(ii, ii.get_rect(center=(bar.centerx, bar.centery)))

    if countdown is not None:
        ci = get_font(21, True).render(f"{countdown} sn sonra kapanıyor...",
                                       True, (130, 130, 140))
        surf.blit(ci, ci.get_rect(center=(CARD_W // 2, CARD_H - 28)))

    return surf


# ----------------------------------------------------------------------------
# Oyuncu
# ----------------------------------------------------------------------------
def _shade(color, f):
    """Rengi koyulastirir (f<1) veya aydinlatir (f>1)."""
    if f <= 1:
        return tuple(int(c * f) for c in color)
    return tuple(min(255, int(c + (255 - c) * (f - 1))) for c in color)


def draw_star(surface, cx, cy, r, rot=0.0, color=(255, 215, 70),
              outline=(180, 120, 20)):
    """5 koseli pixel-art yildiz cizer (sersemletme/yildiz efekti icin)."""
    pts = []
    for i in range(10):
        ang = rot - math.pi / 2 + i * math.pi / 5
        rad = r if i % 2 == 0 else r * 0.44
        pts.append((cx + math.cos(ang) * rad, cy + math.sin(ang) * rad))
    pygame.draw.polygon(surface, color, pts)
    pygame.draw.polygon(surface, outline, pts, 1)


def draw_stun_stars(surface, cx, cy, t, n=5, radius=28):
    """Kafanin etrafinda donen, parildayan yildizlardan olusan sersemletme efekti.

    cx, cy: yildiz halkasinin merkezi (kafanin biraz ustu). t: zaman/animasyon
    fazi. Halka egiktir (yatay genis, dikey dar) ki kafanin etrafinda donuyormus
    gibi dursun; ondeki yildizlar buyur, arkadakiler kuculur.
    """
    order = []
    for i in range(n):
        ang = t * 4.6 + i * (math.tau / n)
        depth = (math.sin(ang) + 1) * 0.5            # 0=arka, 1=on
        order.append((depth, ang, i))
    # arkadakiler once cizilsin (derinlik hissi)
    for depth, ang, i in sorted(order):
        ox = math.cos(ang) * radius
        oy = math.sin(ang) * (radius * 0.34)
        twinkle = 0.82 + 0.24 * math.sin(t * 9 + i * 1.7)
        r = (4.0 + depth * 3.4) * twinkle
        col = (255, 232, 120) if i % 2 == 0 else (255, 255, 255)
        draw_star(surface, cx + ox, cy + oy, r, rot=t * 5 + i, color=col)


class Player:
    """Yarismaci sef karakteri (top-down 3/4 gorunum, insansi).

    Mavi tema = erkek, kirmizi tema = kadin. Yon (on/arka/yan) yuz ve sac ile
    ayirt edilir; tum cizim pygame.draw ile uretilir (harici gorsel gerekmez).
    """

    def __init__(self, name, x, y, color, controls, gender="male", team_index=0):
        self.name = name or "Oyuncu"
        self.x = x
        self.y = y
        self.color = color
        self.gender = gender          # "male" / "female" (sprite dosyasini secer)
        self.team_index = team_index  # 0 = kirmizi takim, 1 = mavi takim (atlas satiri)
        self.controls = controls   # {"up","down","left","right","interact"}
        # Hareket hizi (iki oyuncu icin de ayni). Etkilesim mesafeleri/carpisma
        # konuma bagli oldugundan gorsel tasarim degisse de aynen calisir.
        self.speed = 290
        self.radius = 26
        self.bob = 0.0
        self.moving = False
        self.basket = []           # toplanan malzemeler
        self.has_dish = False
        self.facing = 1            # yatay yon (-1 sol / +1 sag)
        self.facing4 = "down"      # 4 yon: down/up/left/right (top-down)
        self.block_timer = 0.0     # tava ile bloke kalan sure (2. seviye)
        self.carrying_pan = False  # elinde tava tasiyor mu
        # 3. seviye kaygan zemin (yag) savrulmasi
        self.want = (0.0, 0.0)     # gitmek istedigi yon (savrulma yonu icin)
        self.slip_timer = 0.0
        self.slip_vx = 0.0
        self.slip_vy = 0.0
        self.surprise_held = None  # surpriz kutudan alinan urun (elde)

    @property
    def pos(self):
        return (int(self.x), int(self.y))

    def update(self, dt, keys, bounds, pad_axis=(0.0, 0.0)):
        c = self.controls
        kx = keys[c["right"]] - keys[c["left"]]
        ky = keys[c["down"]] - keys[c["up"]]
        pax, pay = pad_axis
        # Gamepad sol analog cubugu baskinsa onu kullan; yoksa klavye yonu.
        dx = pax if pax != 0.0 else float(kx)
        dy = pay if pay != 0.0 else float(ky)
        mag = math.hypot(dx, dy)
        self.moving = mag > 0.08
        if dx:
            self.facing = 1 if dx > 0 else -1
        # yonu belirle (yatay baskinsa yan, degilse on/arka)
        if dx and abs(dx) >= abs(dy):
            self.facing4 = "right" if dx > 0 else "left"
        elif dy:
            self.facing4 = "down" if dy > 0 else "up"
        # Bilesik hizi 1 ile sinirla: klavye caprazi (1,1) ya da tasan analog
        # degerler ayni azami hiza insin (analog ara degerler korunur).
        if mag > 1.0:
            dx /= mag
            dy /= mag
        self.want = (dx, dy)
        if self.slip_timer > 0:
            # Kaygan zemin: savrulma hizi baskin, input zayif (kontrol zor - madde 19)
            self.slip_timer = max(0.0, self.slip_timer - dt)
            self.x += self.slip_vx * dt + dx * self.speed * 0.30 * dt
            self.y += self.slip_vy * dt + dy * self.speed * 0.30 * dt
            self.slip_vx *= 0.95
            self.slip_vy *= 0.95
            self.moving = True
        else:
            self.x += dx * self.speed * dt
            self.y += dy * self.speed * dt
        # mutfak sinirlari icinde tut
        self.x = max(bounds.left + self.radius, min(bounds.right - self.radius, self.x))
        self.y = max(bounds.top + self.radius, min(bounds.bottom - self.radius, self.y))
        self.bob += dt * (10 if self.moving else 4)

    def start_slip(self):
        """Yag dokuntusune basinca gitmek istedigi yonun TERSINE savrulur (2 sn)."""
        if self.slip_timer > 0:
            return False
        wx, wy = self.want
        if wx == 0 and wy == 0:
            wx, wy = {"down": (0, 1), "up": (0, -1),
                      "left": (-1, 0), "right": (1, 0)}[self.facing4]
        mag = math.hypot(wx, wy) or 1.0
        sp = 330
        px, py = -wy / mag, wx / mag                  # yana savrulma (zorluk)
        side = 1 if (int(self.bob * 7) % 2 == 0) else -1
        self.slip_vx = (-wx / mag) * sp + px * 90 * side
        self.slip_vy = (-wy / mag) * sp + py * 90 * side
        self.slip_timer = 2.0                          # savrulma 2 saniye (madde 18)
        return True

    # --- renk paleti ---
    def _palette(self):
        a = self.color
        return {
            "accent": a,
            "accent_d": _shade(a, 0.72),
            "accent_l": _shade(a, 1.25),
            "jacket": (245, 243, 236),
            "jacket_sh": (214, 212, 203),
            "skin": (236, 198, 165),
            "skin_sh": (212, 170, 138),
            "hair": (62, 44, 32) if self.gender == "male" else (108, 60, 42),
            "pants": (62, 64, 74),
            "shoe": (242, 242, 247),
        }

    def _sprite(self):
        """Bakis yonune gore uygun sef sprite'ini dondurur (yoksa None)."""
        character = self.gender if self.gender in ("male", "female") else "male"
        d = self.facing4
        if d == "left":
            return get_chef_sprite(character, self.team_index, 1, True, CHEF_HEIGHT)
        if d == "right":
            return get_chef_sprite(character, self.team_index, 1, False, CHEF_HEIGHT)
        return get_chef_sprite(character, self.team_index, 0, False, CHEF_HEIGHT)

    def draw(self, surface):
        cx, cy = self.pos
        bob = math.sin(self.bob) * (3 if self.moving else 1.2)

        # zemin golgesi
        sh = pygame.Surface((52, 20), pygame.SRCALPHA)
        pygame.draw.ellipse(sh, (0, 0, 0, 70), sh.get_rect())
        surface.blit(sh, (cx - 26, cy + 16))

        spr = self._sprite()
        if spr is not None:
            # Gercek sef gorseli: ayaklar oyuncu konumunun altinda
            rect = spr.get_rect(midbottom=(cx, int(cy + 30 + bob)))
            surface.blit(spr, rect)
            head_top = rect.top - 6
        else:
            # Yedek: prosedurel karakter (gorsel yuklenemezse)
            cy_b = int(cy + bob)
            swing = math.sin(self.bob) * (4 if self.moving else 0)
            pal = self._palette()
            self._draw_legs(surface, cx, cy_b, swing, pal)
            self._draw_body(surface, cx, cy_b, swing, pal)
            self._draw_head(surface, cx, cy_b, pal)
            head_top = cy_b - 52        # tasinan ogeler/etiketler icin referans
        # tasinan malzemeler (sepet ogeleri: (ad, miktar))
        if self.basket:
            bx = cx - (len(self.basket) - 1) * 11
            for i, (nm, _amt) in enumerate(self.basket):
                draw_ingredient(surface, nm, bx + i * 22, head_top, 9)
        # tasinan yemek tabagi
        if self.has_dish:
            draw_pixel_plate(surface, cx, head_top + 1, 42, (235, 200, 120))

        # elde tutulan surpriz urun (altin halka icinde, dikkat cekici)
        if self.surprise_held is not None:
            sx, sy = cx + 22, head_top - 2
            ga = 90 + int(math.sin(self.bob) * 60)
            gl = pygame.Surface((34, 34), pygame.SRCALPHA)
            pygame.draw.circle(gl, (255, 225, 120, max(40, ga)), (17, 17), 16)
            surface.blit(gl, (sx - 17, sy - 17))
            pygame.draw.circle(surface, (250, 246, 235), (sx, sy), 12)
            pygame.draw.circle(surface, (235, 195, 90), (sx, sy), 12, 2)
            draw_surprise_item(surface, self.surprise_held, sx, sy, 8)

        # isim etiketi
        img = get_font(22, True).render(self.name, True, WHITE)
        bgr = img.get_rect(center=(cx, cy + 38))
        bg = bgr.inflate(12, 6)
        s2 = pygame.Surface(bg.size, pygame.SRCALPHA)
        s2.fill((0, 0, 0, 140))
        surface.blit(s2, bg)
        surface.blit(img, bgr)

        # Sersemletme efekti (tava ile vurulunca): kafanin etrafinda donen,
        # parildayan yildizlar + 'Sersem!' etiketi. block_timer surdukce gosterilir.
        if self.block_timer > 0:
            # hafif sersem sallanma: kafanin biraz ustunde yildiz halkasi
            wobble = math.sin(self.bob * 7) * 2
            draw_stun_stars(surface, cx + wobble, head_top - 12, self.bob)
            bi = get_font(20, True).render("Sersem!", True, (255, 210, 80))
            br = bi.get_rect(center=(cx, head_top - 30))
            bgp = br.inflate(12, 6)
            sb = pygame.Surface(bgp.size, pygame.SRCALPHA)
            sb.fill((0, 0, 0, 150))
            surface.blit(sb, bgp)
            surface.blit(bi, br)

    # ------------------------------------------------------------------
    # Karakter parcalari
    # ------------------------------------------------------------------
    def _draw_legs(self, surface, cx, cy_b, swing, pal):
        """Rahat pantolon + spor ayakkabi (yuruyusle hafif salinim)."""
        s = int(swing)
        for side, off in ((-1, s), (1, -s)):
            hx = cx + side * 7
            fx = cx + side * 8
            fy = cy_b + 24 + off
            pygame.draw.line(surface, pal["pants"], (hx, cy_b + 12), (fx, fy), 9)
            # spor ayakkabi
            pygame.draw.ellipse(surface, pal["shoe"], (fx - 8, fy - 3, 18, 11))
            pygame.draw.ellipse(surface, pal["accent"], (fx - 8, fy + 3, 18, 5))
            pygame.draw.ellipse(surface, pal["jacket_sh"], (fx - 8, fy - 3, 18, 11), 1)

    def _draw_body(self, surface, cx, cy_b, swing, pal):
        """Modern sef ceketi + onluk (yon farkina gore on/arka)."""
        d = self.facing4
        s = int(swing)
        # --- kollar (cepheye gore) ---
        for side, off in ((-1, -s), (1, s)):
            sx = cx + side * 15
            hx = cx + side * 17
            hy = cy_b + 12 + off
            pygame.draw.line(surface, pal["jacket"], (sx, cy_b - 6), (hx, hy), 10)
            pygame.draw.line(surface, pal["accent"], (hx - side, hy - 3), (hx + side, hy + 4), 6)  # manset
            pygame.draw.circle(surface, pal["skin"], (hx, hy + 3), 4)   # el

        # --- govde (ceket) ---
        torso = pygame.Rect(cx - 18, cy_b - 12, 36, 30)
        pygame.draw.rect(surface, pal["jacket"], torso, border_radius=11)
        pygame.draw.rect(surface, pal["jacket_sh"], torso, 2, border_radius=11)
        # omuz golgesi
        pygame.draw.ellipse(surface, pal["jacket_sh"], (cx - 18, cy_b - 13, 36, 10))

        if d == "up":
            # ARKA: onluk yok; capraz onluk ipleri + yaka
            pygame.draw.line(surface, pal["accent_d"], (cx - 10, cy_b - 8), (cx + 10, cy_b + 12), 3)
            pygame.draw.line(surface, pal["accent_d"], (cx + 10, cy_b - 8), (cx - 10, cy_b + 12), 3)
            pygame.draw.rect(surface, pal["accent"], (cx - 11, cy_b - 13, 22, 5), border_radius=3)
        else:
            # ON/YAN: onluk (aksan rengi) + cift sira dugme
            apron = pygame.Rect(cx - 13, cy_b - 6, 26, 24)
            pygame.draw.rect(surface, pal["accent"], apron, border_radius=8)
            pygame.draw.rect(surface, pal["accent_d"], apron, 2, border_radius=8)
            pygame.draw.line(surface, pal["accent_d"], (cx - 9, cy_b - 6), (cx - 6, cy_b - 12), 2)  # askilar
            pygame.draw.line(surface, pal["accent_d"], (cx + 9, cy_b - 6), (cx + 6, cy_b - 12), 2)
            # yaka (V)
            pygame.draw.line(surface, pal["accent"], (cx - 8, cy_b - 12), (cx, cy_b - 4), 3)
            pygame.draw.line(surface, pal["accent"], (cx + 8, cy_b - 12), (cx, cy_b - 4), 3)
            # cep
            pygame.draw.rect(surface, pal["accent_d"], (cx - 6, cy_b + 6, 12, 8), 2, border_radius=2)

    def _draw_head(self, surface, cx, cy_b, pal):
        """Bas: cilt + sac (cinsiyet/yone gore) + yuz + sef sapkasi."""
        d = self.facing4
        hy = cy_b - 24
        hr = 13
        female = self.gender == "female"
        hair = pal["hair"]

        # kadin: arka sac (at kuyrugu) bas arkasinda kalir
        if female and d != "down":
            if d == "up":
                pygame.draw.ellipse(surface, hair, (cx - 7, hy + 2, 14, 26))
                pygame.draw.circle(surface, _shade(hair, 1.12), (cx, hy + 24), 4)
            else:
                back = -1 if d == "right" else 1   # arka, yonun tersi
                pygame.draw.ellipse(surface, hair, (cx + back * 6 - 6, hy - 2, 13, 24))

        # boyun + bas
        pygame.draw.line(surface, pal["skin_sh"], (cx, hy + hr - 2), (cx, hy + hr + 4), 8)
        pygame.draw.circle(surface, pal["skin"], (cx, hy), hr)
        pygame.draw.circle(surface, pal["skin_sh"], (cx, hy), hr, 1)

        if d == "down":
            self._draw_face_front(surface, cx, hy, hr, pal, female)
        elif d == "up":
            self._draw_hair_back(surface, cx, hy, hr, hair, female)
        else:  # yan profil
            self._draw_face_side(surface, cx, hy, hr, pal, hair, female,
                                 1 if d == "right" else -1)

        self._draw_toque(surface, cx, hy - hr + 2, pal)

    def _draw_face_front(self, surface, cx, hy, hr, pal, female):
        hair = pal["hair"]
        # sac: alin cizgisi (erkek kisa kep / kadin ortadan ayrik)
        pygame.draw.circle(surface, hair, (cx, hy - 3), hr, 0)
        pygame.draw.circle(surface, pal["skin"], (cx, hy + 2), hr - 1)
        if female:
            pygame.draw.line(surface, _shade(hair, 0.9), (cx, hy - hr + 2), (cx, hy - 4), 2)
            pygame.draw.ellipse(surface, hair, (cx - hr - 1, hy - 6, 6, 16))   # yan sac
            pygame.draw.ellipse(surface, hair, (cx + hr - 5, hy - 6, 6, 16))
        else:
            pygame.draw.rect(surface, hair, (cx - hr + 1, hy - hr + 1, 2 * hr - 2, 6),
                             border_radius=3)
        # kaslar (enerjik/rekabetci - hafif iceri egik)
        pygame.draw.line(surface, _shade(hair, 0.8), (cx - 8, hy - 1), (cx - 3, hy - 2), 2)
        pygame.draw.line(surface, _shade(hair, 0.8), (cx + 3, hy - 2), (cx + 8, hy - 1), 2)
        # gozler
        for ex in (-5, 5):
            pygame.draw.circle(surface, (250, 250, 252), (cx + ex, hy + 3), 3)
            pygame.draw.circle(surface, (45, 35, 30), (cx + ex + 1, hy + 3), 2)
            pygame.draw.circle(surface, (255, 255, 255), (cx + ex + 2, hy + 2), 1)
        # burun + guleryuz
        pygame.draw.line(surface, pal["skin_sh"], (cx, hy + 4), (cx, hy + 6), 1)
        pygame.draw.arc(surface, (150, 70, 60), (cx - 5, hy + 5, 10, 7), math.pi, math.tau, 2)
        if female:   # dudak vurgusu (kirmizi temaya gonderme)
            pygame.draw.line(surface, (190, 90, 90), (cx - 3, hy + 9), (cx + 3, hy + 9), 2)

    def _draw_hair_back(self, surface, cx, hy, hr, hair, female):
        # arka kafa tamamen sac
        pygame.draw.circle(surface, hair, (cx, hy), hr)
        pygame.draw.circle(surface, _shade(hair, 1.12), (cx, hy - 3), hr - 4)
        if not female:
            pygame.draw.line(surface, _shade(hair, 0.8), (cx - 6, hy + hr - 2),
                             (cx + 6, hy + hr - 2), 2)  # ense

    def _draw_face_side(self, surface, cx, hy, hr, pal, hair, female, dr):
        # sac: arka tarafi kapla
        pygame.draw.circle(surface, hair, (cx - dr * 3, hy - 2), hr)
        pygame.draw.circle(surface, pal["skin"], (cx + dr * 3, hy + 1), hr - 2)
        # burun (on kenar)
        pygame.draw.circle(surface, pal["skin_sh"], (cx + dr * (hr - 1), hy + 3), 2)
        # tek goz
        pygame.draw.circle(surface, (250, 250, 252), (cx + dr * 5, hy + 2), 3)
        pygame.draw.circle(surface, (45, 35, 30), (cx + dr * 6, hy + 2), 2)
        # kas
        pygame.draw.line(surface, _shade(hair, 0.8), (cx + dr * 2, hy - 2),
                         (cx + dr * 8, hy - 1), 2)
        # gulumseme
        pygame.draw.line(surface, (150, 70, 60), (cx + dr * 4, hy + 7), (cx + dr * 8, hy + 6), 2)

    def _draw_toque(self, surface, cx, top_y, pal):
        """Modern sef sapkasi (beyaz) + ince aksan bandi."""
        band = pygame.Rect(cx - 15, top_y - 2, 30, 8)
        pygame.draw.rect(surface, pal["jacket"], band, border_radius=4)
        pygame.draw.rect(surface, pal["accent"], (cx - 15, top_y + 2, 30, 3))  # aksan band
        pygame.draw.circle(surface, pal["jacket"], (cx - 9, top_y - 6), 8)
        pygame.draw.circle(surface, pal["jacket"], (cx + 9, top_y - 6), 8)
        pygame.draw.circle(surface, pal["jacket"], (cx, top_y - 11), 10)
        pygame.draw.circle(surface, pal["jacket_sh"], (cx, top_y - 11), 10, 1)


# ----------------------------------------------------------------------------
# Mutfak
# ----------------------------------------------------------------------------
class Kitchen:
    """Tek bir oyuncunun mutfak alani ve tum etkilesim mantigi."""

    def __init__(self, rect, name, color, controls, accent, peek_label="X",
                 recipe=None, gender="male", team_index=0):
        self.gender = gender
        self.team_index = team_index
        self.area = rect                       # tum mutfak dikdortgeni
        self.interior = rect.inflate(-40, -40)  # bu mutfagin kendi sinirlari
        self.interior.top = rect.top + 20
        # Oyuncu hareket siniri. Varsayilan kendi mutfagidir; GameState ortak
        # harita icin bunu tum ekrana genisletir (oyuncular her yere gidebilir).
        self.move_bounds = self.interior
        self.color = color
        self.accent = accent
        self.score = 0
        self.served = []                       # servis edilen tariflerin adlari
        # Juri sefi puanlama metrikleri (seviye boyunca toplanir)
        self.m_wrong = 0          # yanlis urun sayisi
        self.m_excess = 0         # ayni dogru urunun fazla/tekrar kullanimi
        self.m_added = 0          # tencereye eklenen toplam urun
        self.m_order_hits = 0     # dogru sirada eklenen malzeme adedi
        self.m_order_total = 0    # toplam beklenen malzeme adedi
        self.m_gram_hits = 0      # dogru miktarli malzeme (teslim edilen yemekte)
        self.m_gram_total = 0     # kontrol edilen toplam malzeme
        self.m_qty_wrong = 0      # eksik/fazla miktarli malzeme adedi
        self.pot_amounts = {}     # mevcut yemekte malzeme -> toplam eklenen miktar
        self.carried_qty_wrong = 0  # elde tasinan yemekteki hatali miktar sayisi
        # Bir kez servis yapinca bu seviye boyunca market kapanir (yeni seviyede
        # yeni Kitchen olusturuldugu icin kendiliginden tekrar acilir).
        self.market_locked = False
        self.m_overheat = 0.0     # hedef ustunde pisirme suresi (saniye)
        self.add_order = []       # mevcut yemekte ekleme sirasi
        self.anim_t = 0.0
        self.flash = 0.0                       # servis/feedback flash zamanlayici
        self.flash_text = ""

        # tarife bakma durumu (oyun ici)
        self.peek_label = peek_label           # tus etiketi ("X" / "Ü")
        self.peek_count = 0                    # kac defa bakildi
        self.peek_timer = 0.0                  # tarif ekranda kalma sayaci
        self.in_play = False                   # sadece oyun fazinda aktif
        self.peek_btn = pygame.Rect(0, 0, 196, 50)
        self.peek_btn.center = (rect.right - 110, rect.bottom - 38)

        # miktar secme kutucugu (None = kapali). Sadece bu oyuncuya aittir.
        # ornek: {"name": "Su", "amount": 1, "unit": "su bardağı"}
        self.qty = None

        # bu oyunun yemegi (sistem tarafindan secilir; varsayilan ilk tarif)
        self.recipe = recipe if recipe is not None else RECIPES[0]

        # ocak / tencere durumu
        self.pot_contents = set()
        self.temp = 20.0
        self.cook_progress = 0.0
        self.cooked = False
        self.cooking_now = False        # ocakta aktif pisirme (pisirme sesi icin)

        # yerlesim (mutfak yerel koordinatlari)
        kx = rect.x
        self.stove_pos = (kx + rect.width // 2, rect.top + 250)
        self.serve_pos = (kx + rect.width // 2, rect.bottom - 60)

        # malzeme deposu: tarifin malzemeleri KARISIK sirada dizilir; boylece
        # oyuncu kutulara bakarak tarif sirasini cikaramaz.
        self._build_bins()

        # oyuncu mutfak ortasinda
        px = kx + rect.width // 2
        py = rect.top + 370
        self.player = Player(name, px, py, color, controls,
                             gender=self.gender, team_index=self.team_index)

    def _build_bins(self):
        """Markete tarif malzemeleri + birkac EKSTRA urun koyar, KARISIK sirada.

        Markette her zaman tarif malzemesi sayisindan FAZLA secenek bulunur.
        Ekstra urunler katalogtan (hepsi gercek mutfak malzemesi) secilir; yani
        alakasiz degildir. Dogru malzemeler ozel isaret/renk ile belli edilmez.
        """
        a = self.area
        needed = list(self.recipe.ingredients)
        n = len(needed)
        # toplam kutu <=10 olacak sekilde en az 1 ekstra urun ekle
        extra_count = min(4, 10 - n)
        pool = [nm for nm in INGREDIENTS if nm not in needed]
        random.shuffle(pool)
        # Şiveydiz: nohut tariften cikarildi; markette de gorunmesin. Yerine
        # tarifte olmayan gereksiz bir malzeme (Makarna) garanti edilir (madde 9-11).
        if self.recipe.name == "Şiveydiz":
            pool = [nm for nm in pool if nm != "Nohut"]
            if "Makarna" in pool:
                pool.remove("Makarna")
                pool.insert(0, "Makarna")
        names = needed + pool[:extra_count]
        random.shuffle(names)                     # karisik sira (madde 6/7/10)
        total = len(names)
        cols = min(5, max(3, math.ceil(total / 2)))
        col_w = a.width / cols
        bw = int(min(96, col_w - 22))
        bh = int(min(66, bw * 0.74))
        # iki sira ust tezgaha; alt sira ocagin uzerine gelmeyecek kadar yukarida
        top = a.top + 58
        row_gap = 86
        self.bins = []
        for i, nm in enumerate(names):
            col = i % cols
            row = i // cols
            x = a.x + int(col_w * (col + 0.5))
            y = top + row * row_gap
            self.bins.append({"name": nm, "pos": (x, y), "w": bw, "h": bh})

    # --- yardimcilar ---
    def _near(self, pos, radius=78):
        px, py = self.player.pos
        return math.hypot(px - pos[0], py - pos[1]) <= radius

    @property
    def needed(self):
        return set(self.recipe.ingredients)

    @property
    def pot_full(self):
        return self.pot_contents == self.needed

    def _set_flash(self, text):
        self.flash = 1.2
        self.flash_text = text

    # --- tarife bakma ---
    def peek_available(self):
        """Henuz bakma hakki var mi? (2 hakkin ardindan buton da kalkar)"""
        return self.peek_count < PEEK_MAX

    def try_peek(self):
        """Oyuncu tarife bakmak istedi. Hak varsa tarifi acar ve puan duser."""
        if not self.in_play or not self.peek_available():
            return False
        self.peek_count += 1
        self.peek_timer = PEEK_DURATION
        penalty = PEEK_PENALTY_1 if self.peek_count == 1 else PEEK_PENALTY_2
        self.score -= penalty
        self._set_flash(f"Tarife bakıldı  (-{penalty})")
        return True

    # --- miktar secme ---
    def qty_adjust(self, delta):
        """Miktar kutucugu acikken secenekler arasinda gezinir."""
        if self.qty is None:
            return
        q = self.qty
        q["idx"] = max(0, min(len(q["options"]) - 1, q["idx"] + delta))

    def _confirm_qty(self):
        """Secilen miktar onaylanir; urun SECILEN MIKTARIYLA sepete eklenir.

        Miktar artik sepete/tencereye tasinir; uygunluk kontrolu yemek teslim
        edildiginde (gercek eklenen miktar uzerinden) yapilir.
        """
        q = self.qty
        self.qty = None
        nm = q["name"]
        amount = q["options"][q["idx"]]
        self.player.basket.append((nm, amount))
        audio.play("pickup")              # markette urun alma sesi (genel)
        self._set_flash(f"{_fmt_qty(amount, q['unit'])} {q['unit']} "
                        f"{INGREDIENTS[nm].name} alındı")

    # --- guncelleme ---
    def update(self, dt, keys, pad_axis=(0.0, 0.0), pad_interact=False):
        self.anim_t += dt
        self.cooking_now = False          # erken cikislarda pisirme sesi susar
        self.flash = max(0.0, self.flash - dt)
        if self.peek_timer > 0:
            self.peek_timer = max(0.0, self.peek_timer - dt)
        # Tava ile bloke: 3 sn boyunca hareket/pisirme/etkilesim yok (madde 13-14)
        if self.player.block_timer > 0:
            self.player.block_timer = max(0.0, self.player.block_timer - dt)
            return
        # miktar kutucugu acikken bu oyuncu beklemede (hareket/pisirme donmus)
        if self.qty is not None:
            return
        self.player.update(dt, keys, self.move_bounds, pad_axis)

        # ocak isisi: tencere dolu ve pisirme bitmediyse (tava tasirken pisirilemez).
        # Etkilesim tusu klavyede basili VEYA gamepad'de A (✕) basili olabilir.
        interact_held = keys[self.player.controls["interact"]] or pad_interact
        heating = (interact_held
                   and self.pot_full and not self.cooked
                   and self._near(self.stove_pos, 90)
                   and not self.player.carrying_pan)
        self.cooking_now = bool(heating)      # pisirme sesi icin (GameState okur)
        if self.pot_full and not self.cooked:
            if heating:
                self.temp = min(200.0, self.temp + 130 * dt)
            else:
                self.temp = max(20.0, self.temp - 70 * dt)
            lo, hi = self.recipe.temp_band
            if lo <= self.temp <= hi:
                self.cook_progress += dt
                if self.cook_progress >= self.recipe.cook_time:
                    self.cooked = True
                    self._set_flash("Pisti! Tabagi al")
            elif self.temp > hi:
                # hedefin uzerinde pisirme (pisme derecesi puanini etkiler)
                self.m_overheat += dt
        else:
            self.temp = max(20.0, self.temp - 40 * dt)

    def interact(self):
        """Etkilesim tusuna basildiginda cagrilir (tek seferlik)."""
        p = self.player

        # 0) Miktar kutucugu acuksa, etkilesim tusu MIKTARI ONAYLAR
        if self.qty is not None:
            self._confirm_qty()
            return

        # 1) Pisen yemegi al
        if self.cooked and not p.has_dish and self._near(self.stove_pos, 95):
            self._record_order()                          # ekleme sirasi puani
            self.carried_qty_wrong = self._record_quantities()  # miktar uygunlugu
            p.has_dish = True
            self._reset_pot()
            self._set_flash("Tabak alindi")
            return

        # 2) Servis masasina birak
        if p.has_dish and self._near(self.serve_pos, 95):
            p.has_dish = False
            self.score += SERVE_SCORE
            self.served.append(self.recipe)
            # Miktar cezasi artik EKLEME aninda (ocakta) uygulanir; serviste degil.
            self._set_flash(f"+{SERVE_SCORE} Servis!")
            self.carried_qty_wrong = 0
            # Elde surpriz urun varsa yemege eklenmis sayilir -> sefin ozel puani.
            # (Normal puanlamayi/sirayi/gramaji/yanlis-malzemeyi etkilemez.)
            if p.surprise_held is not None:
                self._use_surprise(p)
            # Servis sonrasi bu seviye boyunca market kapanir (madde 2/6).
            self.market_locked = True
            self._next_recipe()
            return

        # 3) Malzeme kutusuna etkilesim -> HER ZAMAN MIKTAR SECME kutucugu acilir
        #    (madde 11-13: hicbir urun miktar sectirmeden otomatik alinmaz).
        #    Ayni urun tekrar tekrar alinabilir (madde 1-3); engel yoktur.
        #    Oyuncu hangi malzemeyi kullanacagini dusunerek secer; dogru olan
        #    ozel isaretle belli edilmez.
        for b in self.bins:
            if self._near(b["pos"], BIN_RADIUS):
                nm = b["name"]
                if self.market_locked:
                    # Servis yapan oyuncu bu seviyede artik urun alamaz (madde 5)
                    self._set_flash("Servis yapıldı, market kapalı")
                elif len(p.basket) >= 4:
                    self._set_flash("Sepet dolu")
                else:
                    unit, opts = _qty_spec(self.recipe.unit_of(nm))
                    idx = opts.index(1.0) if 1.0 in opts else 0   # varsayilan 1
                    self.qty = {"name": nm, "unit": unit,
                                "options": opts, "idx": idx}
                return

        # 4) Sepetteki malzemeleri tencereye bosalt
        #    Dogru malzemeler tencereye girer; YANLIS malzeme de eklenebilir
        #    ama eklendigi an oyuncudan puan duser.
        if (self._near(self.stove_pos, 95) and not self.cooked
                and (p.basket or p.surprise_held is not None)):
            had_basket = bool(p.basket)
            wrong = 0       # yanlis urun (tarifte yok)
            excess = 0      # ayni dogru urunu tekrar ekleme (fazla)
            q_eksik = 0     # eksik MIKTARDA eklenen malzeme
            q_fazla = 0     # fazla MIKTARDA eklenen malzeme
            for nm, amt in list(p.basket):
                self.m_added += 1
                if nm in self.needed:
                    if nm not in self.pot_contents:
                        self.pot_contents.add(nm)
                        self.add_order.append(nm)   # ekleme sirasini kaydet
                        self.pot_amounts[nm] = amt
                        # MIKTAR kontrolu: eksik/fazla eklenirse aninda ceza
                        req = self.recipe.amount_of(nm)
                        if amt < req - 1e-6:
                            q_eksik += 1
                        elif amt > req + 1e-6:
                            q_fazla += 1
                    else:
                        self.pot_amounts[nm] = self.pot_amounts.get(nm, 0) + amt
                        excess += 1   # ayni dogru malzeme tekrar -> fazla kullanim
                else:
                    wrong += 1
            self.m_wrong += wrong
            self.m_excess += excess
            p.basket = []
            # yanlis/fazla urun + eksik/fazla MIKTAR -> aninda puan kirimi
            penalty = ((wrong + excess) * WRONG_INGREDIENT_PENALTY
                       + (q_eksik + q_fazla) * QTY_WRONG_PENALTY)
            if penalty:
                self.score -= penalty
                audio.play("wrong")       # yanlis/eksik-fazla miktar sesi
                labels = []
                if wrong:
                    labels.append("yanlış ürün")
                if q_eksik:
                    labels.append("eksik miktar")
                if q_fazla or excess:
                    labels.append("fazla miktar")
                self._set_flash(f"{', '.join(labels).capitalize()}! (-{penalty})")
            elif had_basket and p.surprise_held is None:
                audio.play("correct")     # tencereye dogru urun(ler) eklendi
                self._set_flash("Tencereye eklendi")
            # Elde surpriz urun varsa YEMEGE EKLENIR -> sefin ozel puani
            # (normal puanlama/sira/gramaj/yanlis-malzeme etkilenmez). Bu, sürprizi
            # ocakta yemege koyma aksiyonudur.
            if p.surprise_held is not None:
                self._use_surprise(p)
            return

    def drop_item(self):
        """Sepetteki bir urunu markete geri birakir (yanlislikla alinani iade).

        Oyuncu bir malzeme kutusunun ustundeyse o malzemeyi sepetten cikarir;
        eslesen kutuda degilse en son alinan urunu birakir. Yalnizca eldeki
        (sepet) urunler icindir; tencereye eklenmis urunler etkilenmez. Puanlamayi
        etkilemez (urun henuz yemege girmemistir).
        """
        if not self.player.basket:
            self._set_flash("Sepet boş")
            return
        # Ustunde durulan malzeme kutusuna ait urunu sepetten cikar.
        for b in self.bins:
            if self._near(b["pos"], BIN_RADIUS):
                nm = b["name"]
                for i in range(len(self.player.basket) - 1, -1, -1):
                    if self.player.basket[i][0] == nm:
                        self.player.basket.pop(i)
                        audio.play("button")
                        self._set_flash(f"{INGREDIENTS[nm].name} geri bırakıldı")
                        return
                break
        # Bir kutu uzerinde degil / eslesme yok: en son alinan urunu geri birak.
        nm, _amt = self.player.basket.pop()
        audio.play("button")
        self._set_flash(f"{INGREDIENTS[nm].name} geri bırakıldı")

    def _record_order(self):
        """Mevcut yemekteki ekleme sirasinin tarif sirasina uygunlugunu olcer."""
        order = self.add_order
        if not order:
            return
        canon = list(self.recipe.ingredients)
        hits = sum(1 for i, nm in enumerate(order)
                   if i < len(canon) and canon[i] == nm)
        self.m_order_hits += hits
        self.m_order_total += len(canon)

    def _record_quantities(self):
        """Tencerede biriken GERCEK miktarlari tarif miktarlariyla karsilastirir.

        Her malzeme icin eklenen toplam miktar tarifte yazandan eksik VEYA fazla
        ise hatali sayilir. Hatali malzeme adedini dondurur (servis cezasi icin).
        """
        qty_wrong = 0
        for nm in self.recipe.ingredients:
            required = self.recipe.amount_of(nm)
            actual = self.pot_amounts.get(nm, 0)
            self.m_gram_total += 1
            if abs(actual - required) < 1e-6:
                self.m_gram_hits += 1
            else:
                qty_wrong += 1        # eksik veya fazla
        self.m_qty_wrong += qty_wrong
        return qty_wrong

    def _reset_pot(self):
        self.pot_contents = set()
        self.pot_amounts = {}
        self.temp = 20.0
        self.cook_progress = 0.0
        self.cooked = False
        self.add_order = []

    def _use_surprise(self, p):
        """Elde tutulan surpriz urun yemege eklenir; sefin ozel puani uygulanir.

        Sefin sevdigi urun -> +SURPRISE_LIKE, sevmedigi -> -SURPRISE_DISLIKE.
        Bu puan normal tarif puanlamasina EK olarak skora yansir; tarif sirasi,
        gramaj, yanlis-malzeme ve pisirme metrikleri ETKILENMEZ.
        """
        item = p.surprise_held
        p.surprise_held = None
        pair = SURPRISE_PAIRS.get(self.recipe.name)
        if not pair or item is None:
            return
        liked, disliked = pair
        if item == liked:
            self.score += SURPRISE_LIKE
            self._set_flash(f"Şefin favorisi: {item}! (+{SURPRISE_LIKE})")
        elif item == disliked:
            self.score -= SURPRISE_DISLIKE
            self._set_flash(f"Şef sevmedi: {item} (-{SURPRISE_DISLIKE})")

    def _next_recipe(self):
        # Yemek tum oyun boyunca aynidir (sistem oyun basinda secer); servis
        # sonrasi oyuncu ayni yemegi tekrar yapabilir. Sadece sepet temizlenir.
        self.player.basket = []

    def end_penalty(self):
        """Sure bitiminde elinde/tencerede yemek varsa ceza miktarini dondurur."""
        from .settings import UNSERVED_PENALTY
        pending = 0
        if self.player.has_dish:
            pending += 1
        if self.pot_contents:
            pending += 1
        return pending * UNSERVED_PENALTY

    def did_nothing(self):
        """Oyuncu sure boyunca hicbir yemek hazirlama islemi yapti mi?

        True ise: hic malzeme almadi/eklemedi, hic pisirme yapmadi ve hic servis
        yapmadi. Bu durumda puanlama bunu 'dogru urun' saymaz; oyuncuya sabit
        eksi puan verilir ve seflere saygisizlik notu gosterilir (madde 1-7).
        """
        return (not self.served
                and self.m_added == 0
                and self.m_overheat == 0.0
                and self.cook_progress == 0.0
                and not self.player.basket
                and not self.player.has_dish
                and not self.pot_contents
                and self.player.surprise_held is None)

    # --- cizim ---
    def draw(self, surface):
        # Tek cagri ile tam cizim (bagimsiz/test kullanimi icin).
        self.draw_world(surface)
        self.draw_actor(surface)

    def draw_world(self, surface):
        """Zemin, market, ocak, servis ve skor/gosterge (oyuncularin ALTI)."""
        self._draw_floor(surface)
        self._draw_counters(surface)
        for b in self.bins:
            self._draw_bin(surface, b)
        self._draw_serving(surface)
        self._draw_stove(surface)
        self._draw_hud(surface)
        if self.in_play:
            self._draw_peek_button(surface)

    def draw_actor(self, surface):
        """Oyuncu ve ona bagli UI (oyuncularin USTU).

        Ortak haritada oyuncu diger oyuncunun alanina girince arkada kalmasin
        diye, tum mutfaklarin 'world' katmani cizildikten SONRA cizilir.
        """
        self.player.draw(surface)
        self._draw_prompts(surface)
        self._draw_flash(surface)
        if self.qty is not None:
            self._draw_qty_box(surface)
        if self.in_play and self.peek_timer > 0:
            self._draw_peek_overlay(surface)

    def _draw_qty_box(self, surface):
        """Etkilesim yapan oyuncunun yaninda acilan kisiye ozel miktar kutucugu."""
        q = self.qty
        bw, bh = 250, 138
        # oyuncunun ustunde konumlandir, mutfak alani icine sigdir
        cx = max(self.area.left + bw // 2 + 8,
                 min(self.area.right - bw // 2 - 8, int(self.player.x)))
        cy = max(self.area.top + bh // 2 + 8, int(self.player.y) - 120)
        rect = pygame.Rect(0, 0, bw, bh)
        rect.center = (cx, cy)

        # golge + kagit zemin (tema ile uyumlu krem)
        sh = pygame.Surface((bw, bh + 6), pygame.SRCALPHA)
        pygame.draw.rect(sh, (0, 0, 0, 90), (0, 6, bw, bh), border_radius=14)
        surface.blit(sh, (rect.x, rect.y))
        pygame.draw.rect(surface, (250, 246, 236), rect, border_radius=14)
        pygame.draw.rect(surface, self.accent, rect, 4, border_radius=14)
        # konusma balonu sivri ucu (oyuncuya isaret)
        pygame.draw.polygon(surface, (250, 246, 236),
                            [(cx - 12, rect.bottom - 2), (cx + 12, rect.bottom - 2),
                             (cx, rect.bottom + 14)])

        # baslik: malzeme adi + ikon
        draw_ingredient(surface, q["name"], rect.x + 28, rect.y + 26, 12)
        nm = get_font(26, True).render(INGREDIENTS[q["name"]].name, True, (45, 45, 55))
        surface.blit(nm, (rect.x + 50, rect.y + 12))

        # miktar satiri:  ◀   N birim   ▶
        midy = rect.y + 70
        pygame.draw.polygon(surface, self.accent,
                            [(rect.x + 22, midy), (rect.x + 40, midy - 12),
                             (rect.x + 40, midy + 12)])
        pygame.draw.polygon(surface, self.accent,
                            [(rect.right - 22, midy), (rect.right - 40, midy - 12),
                             (rect.right - 40, midy + 12)])
        amount = q["options"][q["idx"]]
        amt = get_font(40, True).render(_fmt_qty(amount, q["unit"]), True, (40, 40, 50))
        surface.blit(amt, amt.get_rect(center=(cx, midy)))
        unit = get_font(20, True).render(q["unit"], True, (120, 90, 70))
        surface.blit(unit, unit.get_rect(center=(cx, midy + 26)))

        # alt ipucu: hareket tuslari miktari degistirir, etkilesim onaylar
        key_name = {pygame.K_e: "E", pygame.K_RSHIFT: "Shift"}.get(
            self.player.controls["interact"], "")
        hint = get_font(17, True).render(f"− / +  ile seç    [{key_name}] Onayla",
                                         True, (110, 110, 120))
        surface.blit(hint, hint.get_rect(center=(cx, rect.bottom - 16)))

    def _draw_peek_button(self, surface):
        """Oyuncunun kendi kosesindeki 'Tarife Bak' butonu.

        2 hak da kullanilinca buton gizlenir (madde 18).
        """
        if not self.peek_available():
            return
        r = self.peek_btn
        # golge + zemin
        pygame.draw.rect(surface, (0, 0, 0, 90), r.move(0, 4), border_radius=12)
        pygame.draw.rect(surface, self.accent, r, border_radius=12)
        pygame.draw.rect(surface, tuple(max(0, c - 50) for c in self.accent),
                         r, 3, border_radius=12)
        t = get_font(24, True).render(f"Tarife Bak  [{self.peek_label}]", True, WHITE)
        surface.blit(t, t.get_rect(center=(r.centerx, r.centery - 8)))
        remaining = PEEK_MAX - self.peek_count
        sub = get_font(18, True).render(f"Kalan hak: {remaining}", True, (240, 240, 245))
        surface.blit(sub, sub.get_rect(center=(r.centerx, r.centery + 14)))

    def _draw_peek_overlay(self, surface):
        """Tarife bakildiginda oyuncunun KENDI tarafinda tarifi gosterir."""
        a = self.area
        # sadece bu oyuncunun yarisini karart
        dim = pygame.Surface((a.width, a.height), pygame.SRCALPHA)
        dim.fill((0, 0, 0, 150))
        surface.blit(dim, a.topleft)

        countdown = int(math.ceil(self.peek_timer))
        sheet = make_recipe_surface(self.recipe, countdown=countdown)
        # oyuncunun yarisina sigacak sekilde olcekle
        max_w, max_h = a.width - 50, a.height - 90
        scale = min(max_w / CARD_W, max_h / CARD_H)
        sw, sh = int(CARD_W * scale), int(CARD_H * scale)
        scaled = pygame.transform.smoothscale(sheet, (sw, sh))
        rect = scaled.get_rect(center=a.center)
        # hafif salinim (tema ile uyumlu)
        rect.y += int(math.sin(self.anim_t * 2) * 3)
        surface.blit(scaled, rect)

    def _draw_floor(self, surface):
        a = self.area
        # Pastel pixel mutfak zemini: daha kucuk karo, belirgin derz ve seyrek
        # piksel detaylari. Alan/hitbox olculeri degismez.
        pygame.draw.rect(surface, (202, 198, 188), a)
        tile = 48
        for ty in range(a.top, a.bottom, tile):
            for tx in range(a.left, a.right, tile):
                even = (tx // tile + ty // tile) % 2 == 0
                c = (232, 226, 215) if even else (218, 211, 201)
                r = pygame.Rect(tx + 2, ty + 2, tile - 4, tile - 4)
                pygame.draw.rect(surface, c, r)
                pygame.draw.line(surface, (246, 241, 232), r.topleft,
                                 (r.right - 1, r.top), 2)
                pygame.draw.line(surface, (190, 184, 178),
                                 (r.left, r.bottom - 1), (r.right, r.bottom - 1), 2)
                if ((tx // tile) * 3 + ty // tile) % 7 == 0:
                    pygame.draw.rect(surface, (206, 198, 188),
                                     (r.x + 9, r.y + 13, 3, 3))
        # Cerceve: ORTA CIZGI olmadan (ortak harita). Yalnizca dis kenarlar +
        # ust/alt cizgiler cizilir; iki alanin birlestigi merkez kenari bos kalir.
        col = tuple(max(0, x - 30) for x in self.accent)
        pygame.draw.line(surface, col, (a.left, a.top + 3), (a.right, a.top + 3), 6)
        pygame.draw.line(surface, col, (a.left, a.bottom - 3), (a.right, a.bottom - 3), 6)
        if a.left <= 0:
            pygame.draw.line(surface, col, (a.left + 3, a.top), (a.left + 3, a.bottom), 6)
        if a.right >= WIDTH:
            pygame.draw.line(surface, col, (a.right - 3, a.top), (a.right - 3, a.bottom), 6)

    def _draw_counters(self, surface):
        # Market masasi (ahsap tabla + uzerine serili kirmizi-beyaz damali sofra
        # bezi). Urun kutulari bu masanin uzerine otursun diye genis tutulur.
        top = pygame.Rect(self.area.x + 20, self.area.top + 34, self.area.width - 40, 196)
        # Masa ayaklari (tablanin altindan, kose kenarlarda gorunsun)
        self._draw_table_legs(surface, top, lw=20, lh=28, inset=30)
        # 1) Ahsap masa govdesi: golge + tabla + koyu kontur (masa hissi)
        pygame.draw.rect(surface, (58, 38, 30), top.move(0, 7), border_radius=9)
        pygame.draw.rect(surface, (126, 82, 52), top, border_radius=9)
        pygame.draw.rect(surface, (72, 47, 37), top, 4, border_radius=9)
        # Tablanin alt kenari: ahsap kalsin ki kenar/masa kalinligi gorunsun;
        # uzerine yatay ahsap damarlari isle.
        for yy in range(top.bottom - 24, top.bottom - 4, 7):
            pygame.draw.line(surface, (104, 66, 44), (top.left + 9, yy),
                             (top.right - 9, yy), 2)
        pygame.draw.rect(surface, (170, 116, 72),
                         (top.x + 6, top.y + 5, top.width - 12, 5))
        # 2) Kirmizi-beyaz damali (gingham) sofra bezi: tablanin uzerine serili,
        # alt kenari fistolu (sarkmis) gorunsun diye masa kenari altta acikta kalir.
        cloth = pygame.Rect(top.left + 7, top.top + 6, top.width - 14, top.height - 30)
        self._draw_checkered_cloth(surface, cloth)
        # market basligi: "<Ad>'in Marketi" - market alaninin ustunde, ortalanmis,
        # buyuk ve belirgin (beyaz degil; oyuncu vurgu rengi + golge ile okunakli).
        title = market_title(self.player.name)
        f = get_font(32, True)
        cx, cy = self.area.centerx, self.area.top + 19
        rect = f.render(title, True, self.accent).get_rect(center=(cx, cy))
        title_bg = rect.inflate(28, 8)
        bg = pygame.Surface(title_bg.size, pygame.SRCALPHA)
        pygame.draw.rect(bg, (20, 18, 24, 214), bg.get_rect(), border_radius=10)
        pygame.draw.rect(bg, (*self.accent, 120), bg.get_rect(), 2, border_radius=10)
        surface.blit(bg, title_bg.topleft)
        bright = tuple(min(255, c + 52) for c in self.accent)
        surface.blit(f.render(title, True, (8, 8, 12)), rect.move(2, 2))
        surface.blit(f.render(title, True, bright), rect)

    def _draw_table_legs(self, surface, rect, lw=18, lh=24, inset=18):
        """Masanin on iki ayagini cizer (sol ve sag alt kose).

        Tabla cizilmeden ONCE cagrilmali; boylece ayaklarin ust kismi masanin
        altinda kalir ve ayaklar tablanin altindan disari uzaniyormus gibi durur.
        """
        for lx in (rect.left + inset, rect.right - inset - lw):
            leg = pygame.Rect(lx, rect.bottom - 6, lw, lh)
            pygame.draw.rect(surface, (38, 25, 19), leg.move(2, 3), border_radius=3)  # golge
            pygame.draw.rect(surface, (96, 62, 42), leg, border_radius=3)             # ahsap
            pygame.draw.rect(surface, (58, 38, 28), leg, 2, border_radius=3)          # kontur
            pygame.draw.line(surface, (140, 94, 60), (leg.left + 4, leg.top + 4),
                             (leg.left + 4, leg.bottom - 5), 2)                       # ic isik

    def _draw_checkered_cloth(self, surface, rect, cell=18):
        """Kirmizi-beyaz damali (gingham) sofra bezi cizer.

        Gercek piknik ortusu gibi 3 tonlu gingham: beyaz/krem zemin uzerine yari
        saydam kirmizi dikey ve yatay bantlar bindirilir; bantlarin kesistigi
        yerler koyu kirmizi, tek bant olan yerler acik kirmizi, hicbiri olmayan
        yerler beyaz kalir. Alt kenar fistolu (yarim daire sarkmalar) yapilarak
        masaya serili bir ortu izlenimi verilir.
        """
        red = (210, 55, 50)
        sc_r = 9                                  # alt kenar fisto (sarkma) yaricapi
        cloth = pygame.Surface(rect.size, pygame.SRCALPHA)
        cloth.fill((250, 248, 243))               # beyaz/krem zemin
        # dikey kirmizi bantlar (bir atla bir)
        vband = pygame.Surface((cell, rect.height), pygame.SRCALPHA)
        vband.fill((*red, 115))
        for i, x in enumerate(range(0, rect.width, cell)):
            if i % 2 == 0:
                cloth.blit(vband, (x, 0))
        # yatay kirmizi bantlar (kesisimde koyulasir -> gingham)
        hband = pygame.Surface((rect.width, cell), pygame.SRCALPHA)
        hband.fill((*red, 115))
        for j, y in enumerate(range(0, rect.height, cell)):
            if j % 2 == 0:
                cloth.blit(hband, (0, y))
        # ince beyaz dokuma cizgileri (kumas hissi)
        for x in range(0, rect.width, cell):
            pygame.draw.line(cloth, (255, 255, 255, 38), (x, 0), (x, rect.height))
        for y in range(0, rect.height, cell):
            pygame.draw.line(cloth, (255, 255, 255, 38), (0, y), (rect.width, y))
        # Maske: ust koseler yuvarlak, alt kenar fistolu (yarim daireler).
        mask = pygame.Surface(rect.size, pygame.SRCALPHA)
        body_h = rect.height - sc_r
        pygame.draw.rect(mask, (255, 255, 255, 255), (0, 0, rect.width, body_h),
                         border_top_left_radius=10, border_top_right_radius=10)
        for cxp in range(sc_r, rect.width, sc_r * 2):
            pygame.draw.circle(mask, (255, 255, 255, 255), (cxp, body_h), sc_r)
        cloth.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
        surface.blit(cloth, rect.topleft)
        # ust kenar parlak seridi + fisto alt golgesi (hacim hissi)
        pygame.draw.line(surface, (255, 255, 255, 150),
                         (rect.left + 10, rect.top + 2),
                         (rect.right - 10, rect.top + 2), 2)
        for cxp in range(sc_r, rect.width, sc_r * 2):
            pygame.draw.arc(surface, (150, 32, 30),
                            pygame.Rect(rect.left + cxp - sc_r,
                                        rect.top + body_h - sc_r,
                                        sc_r * 2, sc_r * 2),
                            math.pi, math.tau, 2)

    def _draw_bin(self, surface, b):
        bx, by = b["pos"]
        w = b.get("w", 88)
        h = b.get("h", 72)
        rect = pygame.Rect(0, 0, w, h)
        rect.center = (bx, by)
        near = self._near(b["pos"], BIN_RADIUS)
        pulse = 0.5 + 0.5 * math.sin(self.anim_t * 4.0 + bx * 0.017)
        lift = int((1.2 + pulse * 1.5) if near else (pulse * 0.7))

        # Derinlikli modern kart: sabit hitbox, sadece render katmani hareket eder.
        shadow = pygame.Surface((w + 14, h + 18), pygame.SRCALPHA)
        pygame.draw.rect(shadow, (10, 10, 16, 92),
                         (7, 9, w, h), border_radius=13)
        surface.blit(shadow, (rect.x - 7, rect.y - 4))
        card_col = (226, 230, 236) if not near else (248, 245, 232)
        pygame.draw.rect(surface, card_col, rect, border_radius=7)
        pygame.draw.rect(surface, (52, 54, 66), rect, 3, border_radius=7)
        pygame.draw.rect(surface, (255, 255, 255),
                         (rect.left + 6, rect.top + 5, rect.width - 12, 3))
        if near:
            glow = pygame.Surface((w + 16, h + 16), pygame.SRCALPHA)
            pygame.draw.rect(glow, (*self.accent, int(70 + pulse * 70)),
                             glow.get_rect(), 4, border_radius=16)
            surface.blit(glow, (rect.x - 8, rect.y - 8))
            pygame.draw.line(surface, (255, 255, 255),
                             (rect.left + 12, rect.top + 7),
                             (rect.right - 12, rect.top + 7), 2)

        # Tek ve buyuk 2D model, urunleri uzaktan da ayirt edilebilir yapar.
        model_size = max(18, min(27, int(min(w, h) * 0.34)))
        draw_ingredient_model(surface, b["name"], bx, by - 3 - lift, model_size)

        # Yuksek kontrastli isim kapsulu: koyu ahsapta dahi okunur.
        f = _fit_font(b["name"], w + 30, 18, 12, bold=True)
        label_col = (255, 226, 132) if near else (248, 248, 250)
        label = f.render(b["name"], False, label_col)
        label_rect = label.get_rect(center=(bx, rect.bottom + 10))
        pill = label_rect.inflate(12, 4)
        pill_bg = pygame.Surface(pill.size, pygame.SRCALPHA)
        pygame.draw.rect(pill_bg, (18, 18, 24, 235), pill_bg.get_rect(), border_radius=5)
        pygame.draw.rect(pill_bg, (*self.accent, 105), pill_bg.get_rect(), 1,
                         border_radius=5)
        surface.blit(pill_bg, pill.topleft)
        surface.blit(label, label_rect)
        # Not: dogru malzemeler hicbir ayirt edici simge (yesil yuvarlak vb.) ile
        # belli edilmez; oyuncu dogru olani yalnizca tarife bakarak secer.

    def _draw_stove(self, surface):
        sx, sy = self.stove_pos
        active = self.pot_full and not self.cooked and self.temp > 40
        if active:
            glow = pygame.Surface((210, 150), pygame.SRCALPHA)
            glow_alpha = 34 + int(14 * (0.5 + 0.5 * math.sin(self.anim_t * 7)))
            pygame.draw.ellipse(glow, (255, 128, 46, glow_alpha), glow.get_rect())
            surface.blit(glow, glow.get_rect(center=(sx, sy + 8)))
        # ocak govdesi
        body = pygame.Rect(sx - 80, sy - 50, 160, 110)
        pygame.draw.rect(surface, (32, 34, 43), body.move(0, 5), border_radius=7)
        pygame.draw.rect(surface, (76, 81, 94), body, border_radius=7)
        pygame.draw.rect(surface, (36, 39, 48), body, 4, border_radius=7)
        pygame.draw.rect(surface, (145, 151, 164),
                         (body.x + 8, body.y + 6, body.width - 16, 4))
        for px in (body.left + 11, body.right - 11):
            for py in (body.top + 12, body.bottom - 12):
                pygame.draw.rect(surface, (185, 190, 198), (px - 2, py - 2, 5, 5))
        # ocak gozu
        pygame.draw.circle(surface, (30, 32, 40), (sx, sy + 4), 46)
        # alev animasyonu (pisirirken)
        if active:
            for i in range(8):
                ang = i / 8 * math.tau
                flick = 10 + 8 * abs(math.sin(self.anim_t * 9 + i))
                fx = sx + math.cos(ang) * 30
                fy = sy + 4 + math.sin(ang) * 30
                pygame.draw.circle(surface, ORANGE, (int(fx), int(fy)), int(flick * 0.5))
                pygame.draw.circle(surface, YELLOW, (int(fx), int(fy)), int(flick * 0.3))

        # Sert konturlu pixel tencere: genis agiz, trapez govde, blok kulplar.
        pot_body = [(sx - 48, sy - 18), (sx + 48, sy - 18),
                    (sx + 38, sy + 28), (sx - 38, sy + 28)]
        shadow_body = [(x + 2, y + 4) for x, y in pot_body]
        pygame.draw.polygon(surface, (31, 34, 43), shadow_body)
        pygame.draw.polygon(surface, (92, 99, 112), pot_body)
        pygame.draw.lines(surface, (42, 46, 56), True, pot_body, 4)
        pygame.draw.rect(surface, (43, 47, 58), (sx - 66, sy - 15, 18, 10))
        pygame.draw.rect(surface, (43, 47, 58), (sx + 48, sy - 15, 18, 10))
        pygame.draw.rect(surface, (142, 150, 164), (sx - 58, sy - 12, 10, 3))
        pygame.draw.rect(surface, (142, 150, 164), (sx + 48, sy - 12, 10, 3))
        rim = pygame.Rect(sx - 50, sy - 26, 100, 28)
        pygame.draw.ellipse(surface, (45, 49, 59), rim)
        pygame.draw.ellipse(surface, (166, 174, 188), rim, 4)
        pygame.draw.rect(surface, (181, 188, 199), (sx - 31, sy + 18, 24, 4))
        # icindekiler
        if self.pot_contents:
            col = self.recipe.dish_color
            inner = pygame.Rect(sx - 41, sy - 21, 82, 19)
            pygame.draw.ellipse(surface, col, inner)
            pygame.draw.rect(surface, tuple(min(255, c + 35) for c in col),
                             (sx - 24, sy - 17, 18, 3))
            for j, nm in enumerate(sorted(self.pot_contents)):
                draw_ingredient(surface, nm, sx - 30 + j * 20, sy - 10, 8)
        # buhar (pisirirken)
        if active or self.cooked:
            for i in range(3):
                off = (self.anim_t * 30 + i * 18) % 54
                alpha = max(0, 160 - int(off * 3))
                s = pygame.Surface((20, 20), pygame.SRCALPHA)
                pygame.draw.circle(s, (255, 255, 255, alpha), (10, 10),
                                   6 + i, 0)
                surface.blit(s, (sx - 10 + (i - 1) * 14, sy - 40 - off))
        # pisme halkasi
        if self.pot_full and not self.cooked:
            frac = min(1.0, self.cook_progress / self.recipe.cook_time)
            rect = pygame.Rect(sx - 40, sy - 70, 80, 80)
            pygame.draw.arc(surface, (60, 60, 70), rect, 0, math.tau, 5)
            pygame.draw.arc(surface, GREEN, rect, -math.pi / 2,
                            -math.pi / 2 + frac * math.tau, 6)
        if self.cooked:
            pygame.draw.circle(surface, GREEN, (sx, sy - 56), 14)
            tick = get_font(26, True).render("OK", True, WHITE)
            surface.blit(tick, tick.get_rect(center=(sx, sy - 56)))

    def _draw_serving(self, surface):
        sx, sy = self.serve_pos
        near = self._near(self.serve_pos, 95)
        pulse = 0.5 + 0.5 * math.sin(self.anim_t * 4.2)
        table = pygame.Rect(sx - 110, sy - 28, 220, 60)
        if near:
            glow = pygame.Surface((table.width + 24, table.height + 24), pygame.SRCALPHA)
            pygame.draw.rect(glow, (*self.accent, int(42 + pulse * 44)),
                             glow.get_rect(), 5, border_radius=17)
            surface.blit(glow, (table.x - 12, table.y - 12))
        # Masa ayaklari (tablanin altindan gorunsun)
        self._draw_table_legs(surface, table, lw=16, lh=22, inset=16)
        # Ahsap masa govdesi
        pygame.draw.rect(surface, (64, 42, 36), table.move(0, 5), border_radius=6)
        pygame.draw.rect(surface, (124, 78, 50), table, border_radius=6)
        pygame.draw.rect(surface, (52, 35, 32), table, 3, border_radius=6)
        # alt kenarda ahsap damar (masa kenari/kalinligi gorunsun)
        for yy in range(table.bottom - 11, table.bottom - 3, 4):
            pygame.draw.line(surface, (96, 60, 42), (table.left + 9, yy),
                             (table.right - 9, yy), 1)
        # Kirmizi-beyaz damali sofra bezi: market masasiyla ayni ortu, serili
        cloth = pygame.Rect(table.left + 6, table.top + 5,
                            table.width - 12, table.height - 15)
        self._draw_checkered_cloth(surface, cloth, cell=16)
        # tabak ortunun uzerine konur
        draw_pixel_plate(surface, sx, sy, 76)
        # Yakindayken tabak uzerinden gecen kucuk parilti servis noktasini anlatir.
        if near:
            glint_x = sx - 24 + int(48 * pulse)
            pygame.draw.line(surface, (255, 255, 255),
                             (glint_x - 4, sy - 9), (glint_x + 4, sy + 1), 2)
        # "SERVIS" yazisi: cerceve yok. Beyaz harfler, kenarlari siyah (outline)
        # ve altinda siyah golge -> her zemin uzerinde sade ama net gorunur.
        f = get_font(20, True)
        black = f.render("SERVIS", True, (0, 0, 0))
        white = f.render("SERVIS", True, WHITE)
        lr = white.get_rect(center=(sx, sy - 42 - (1 if near else 0)))
        # golge (biraz asagi-saga kaydirilmis siyah kopya)
        surface.blit(black, lr.move(2, 3))
        # siyah kenarlik: harfleri 8 yone tasiyarak konturla
        for dx, dy in ((-2, 0), (2, 0), (0, -2), (0, 2),
                       (-2, -2), (2, -2), (-2, 2), (2, 2)):
            surface.blit(black, lr.move(dx, dy))
        # beyaz yazi en uste
        surface.blit(white, lr)

    def _draw_prompts(self, surface):
        """Yakindaki etkilesim icin ipucu balonu."""
        p = self.player
        # miktar kutucugu acikken normal ipucu gosterilmez
        if self.qty is not None:
            return
        hint = None
        # sira interact() ile ayni: once ocak/servis durumlari, sonra kutular,
        # en son ocak bosaltma/pisirme (kutu-ocak cakismasini onlemek icin).
        if self.cooked and not p.has_dish and self._near(self.stove_pos, 95):
            hint = "Tabagi Al"
        elif p.has_dish and self._near(self.serve_pos, 95):
            hint = "Servis Et"
        else:
            # tum kutular icin ayni ipucu; dogru/yanlis ayrimi yapilmaz.
            # Her etkilesim miktar kutucugu acar (ayni urun tekrar alinabilir).
            # Servis yapan oyuncu icin market kapali oldugundan ipucu gosterilmez.
            if not self.market_locked:
                for b in self.bins:
                    if self._near(b["pos"], BIN_RADIUS):
                        hint = "Topla"
                        break
            if hint is None:
                if (p.surprise_held is not None and not self.cooked
                        and self._near(self.stove_pos, 95)):
                    hint = "Sürprizi Yemeğe Koy"   # ocakta surprizi ekle
                elif self.pot_full and not self.cooked and self._near(self.stove_pos, 95):
                    hint = "Pisir (BASILI TUT)"
                elif self._near(self.stove_pos, 95) and p.basket:
                    hint = "Tencereye Koy"
        if hint:
            key_name = {pygame.K_e: "E", pygame.K_RSHIFT: "SHIFT"}.get(
                p.controls["interact"], "")
            txt = f"[{key_name}] {hint}"
            img = get_font(22, True).render(txt, True, BLACK)
            r = img.get_rect(center=(p.x, p.y - 70))
            bg = r.inflate(16, 10)
            pygame.draw.rect(surface, YELLOW, bg, border_radius=8)
            pygame.draw.rect(surface, BLACK, bg, 2, border_radius=8)
            surface.blit(img, r)

    def _draw_hud(self, surface):
        """Bu oyuncunun skoru ve (pisirme sirasinda) sicaklik gostergesi.

        Tarif malzeme listesi artik buradan cizilmez; iki oyuncu icin TEK ortak
        liste GameState tarafindan merkeze cizilir.
        """
        # skor (sag ust)
        sc = get_font(30, True).render(f"{self.score}", True, WHITE)
        scr = sc.get_rect(topright=(self.area.right - 16, self.area.top + 6))
        bg = scr.inflate(24, 10)
        ss = pygame.Surface(bg.size, pygame.SRCALPHA)
        ss.fill((20, 22, 30, 200))
        surface.blit(ss, bg)
        pygame.draw.rect(surface, self.accent, bg, 2, border_radius=6)
        surface.blit(sc, scr)

        # sicaklik gostergesi (pisirme sirasinda)
        if self.pot_full and not self.cooked:
            self._draw_temp_gauge(surface)

    def _draw_temp_gauge(self, surface):
        gw, gh = 250, 26
        # Mutfagin DIS kenarina yerlesir; merkezdeki ortak tarif panelinin
        # arkasinda kalmasin diye (sol mutfak sol kenar, sag mutfak sag kenar).
        if self.area.centerx < WIDTH // 2:
            gx = self.area.left + 16
        else:
            gx = self.area.right - 16 - gw
        gy = self.area.bottom - 230
        bar = pygame.Rect(gx, gy, gw, gh)
        pygame.draw.rect(surface, (40, 42, 52), bar, border_radius=6)
        lo, hi = self.recipe.temp_band
        # yesil hedef bant
        bx = gx + int(lo / 200 * gw)
        bw = int((hi - lo) / 200 * gw)
        pygame.draw.rect(surface, (50, 140, 70), (bx, gy, bw, gh), border_radius=4)
        # ibre
        nx = gx + int(min(200, self.temp) / 200 * gw)
        pygame.draw.rect(surface, RED, (nx - 3, gy - 4, 6, gh + 8), border_radius=3)
        t = get_font(20, True).render(
            f"{int(self.temp)}C / hedef {self.recipe.temperature}C", True, WHITE)
        surface.blit(t, (gx, gy - 24))

    def _draw_flash(self, surface):
        if self.flash <= 0:
            return
        alpha = int(255 * min(1.0, self.flash / 0.4))
        img = get_font(30, True).render(self.flash_text, True, WHITE)
        r = img.get_rect(center=(self.area.centerx, self.area.top + 220))
        bg = r.inflate(24, 14)
        s = pygame.Surface(bg.size, pygame.SRCALPHA)
        s.fill((30, 30, 40, min(220, alpha)))
        surface.blit(s, bg)
        img.set_alpha(alpha)
        surface.blit(img, r)
