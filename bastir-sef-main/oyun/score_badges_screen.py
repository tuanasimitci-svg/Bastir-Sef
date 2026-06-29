"""'SKOR TABLOSU & ROZETLER' ekrani (offline).

Mevcut kazanan ekranindan SONRA araya eklenen tamamen offline bir ozet ekranidir.
Oyun mekaniklerine (hareket, tarif, pisirme, yanma, tava, sure, skor, level,
collision, sprite, game loop, ana menu, kazanan ekrani) HICBIR sekilde dokunmaz;
sadece player_stats verisini cizer ve kendi event/animasyonunu yonetir.

Turkiye siralamasi / online leaderboard / il-ulke genel sira YOKTUR. Podyum,
gercek 2 oyuncu + yerel (fake) rakiplerle skora gore olusur.

Ekran, projenin State sistemine uyacak sekilde State'ten turetilmistir; Game
yoneticisi handle_event/update/draw cagirir. Devam/Geri, eski final-sonrasi
hedefe baglanmak uzere callback'lerle disaridan verilir.
"""

import math
import os
import random

import pygame

from .settings import WIDTH, HEIGHT, get_font
from .states import State
from . import player_stats as ps

# Sag-ust panelde gosterilecek sef fotografi (assets/chef_enzi.png), onbellekli.
_CHEF_IMG_CACHE = {}


def _remove_background(surf, tol=46):
    """Sef fotografinin DUZ arka planini (beyaz ya da krem) seffaf yapar.

    Arka plan rengi 4 koseden ornenir; ama sefin onlugu de acik renkli oldugundan
    duz renk-anahtari onlugu de yiyebilir. Bunun yerine kenarlardan (alt kenar
    HARIC, cunku onluk alta tasiyor) baslayip BIRBIRINE BAGLI arka-plan-renkli
    pikselleri tasiyarak doldururuz; sefin koyu dis hatti ve farkli renkli onlugu
    yayilmayi durdurur, boylece yalnizca arka plan seffaf olur, sef korunur.
    """
    from collections import deque
    surf = surf.convert_alpha()
    w, h = surf.get_size()
    cs = [surf.get_at((0, 0)), surf.get_at((w - 1, 0)),
          surf.get_at((0, h - 1)), surf.get_at((w - 1, h - 1))]
    br = sum(c[0] for c in cs) // 4
    bgc = sum(c[1] for c in cs) // 4
    bb = sum(c[2] for c in cs) // 4
    tol2 = tol * tol

    def is_bg(c):
        dr, dg, db = c[0] - br, c[1] - bgc, c[2] - bb
        return dr * dr + dg * dg + db * db <= tol2

    visited = bytearray(w * h)
    dq = deque()
    surf.lock()
    # tohumlar: ust kenar + sol/sag kenar (alt kenar degil)
    seeds = [(x, 0) for x in range(w)]
    seeds += [(0, y) for y in range(h)] + [(w - 1, y) for y in range(h)]
    for x, y in seeds:
        i = y * w + x
        if not visited[i] and is_bg(surf.get_at((x, y))):
            visited[i] = 1
            dq.append((x, y))
    while dq:
        x, y = dq.popleft()
        surf.set_at((x, y), (0, 0, 0, 0))
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nx, ny = x + dx, y + dy
            if 0 <= nx < w and 0 <= ny < h:
                j = ny * w + nx
                if not visited[j] and is_bg(surf.get_at((nx, ny))):
                    visited[j] = 1
                    dq.append((nx, ny))
    surf.unlock()
    return surf


def _get_chef_image():
    if "img" in _CHEF_IMG_CACHE:
        return _CHEF_IMG_CACHE["img"]
    path = os.path.join(os.path.dirname(os.path.dirname(__file__)),
                        "assets", "chef_enzi.png")
    img = None
    try:
        raw = pygame.image.load(path)
        # en-boy oranini koruyarak isleme boyutuna kucult, sonra arka plani sec
        iw, ih = raw.get_size()
        sc = 400 / max(iw, ih)
        raw = pygame.transform.smoothscale(
            raw, (max(1, int(iw * sc)), max(1, int(ih * sc))))
        img = _remove_background(raw)
    except Exception as e:
        print(f"[score] sef gorseli yuklenemedi: {e}")
    _CHEF_IMG_CACHE["img"] = img
    return img

# --- Renk paleti (istenen pixel-art mutfak temasi) -----------------------
WOOD_DARK = (84, 45, 20)
WOOD = (139, 82, 35)
PANEL = (238, 215, 170)
PANEL_LIGHT = (255, 236, 190)
PANEL_DARK = (180, 135, 78)
GOLD = (245, 182, 40)
SILVER = (190, 195, 205)
BRONZE = (180, 92, 35)
GREEN = (70, 170, 65)
RED = (160, 45, 35)
TEXT = (45, 30, 20)
LOCKED = (145, 140, 130)
WHITE = (245, 245, 235)
DARK = (25, 18, 12)

SPOON_COLORS = [GOLD, SILVER, BRONZE]
SPOON_TITLES = ["Mutfak Sultanı", "Mutfak Ağası", "Mutfak Çavuşu"]
SPOON_NAMES = ["Altın Kaşık", "Gümüş Kaşık", "Bakır Kaşık"]


# =========================================================================
# Cizim yardimcilari (yalnizca cizim yapar; oyun mantigina dokunmaz)
# =========================================================================
def _text(surface, text, size, x, y, color=TEXT, center=True, bold=True,
          shadow=True):
    """Tek satir metin (oyunun kendi 'draw_text' stiliyle ayni: net, konturlu).

    Buyuk metinlerde anti-alias acik; kucuk/kalin metinlerde kapali ve 1px koyu
    kontur eklenir; boylece harfler her zeminde net ve okunakli olur.
    """
    font = get_font(size, bold)
    aa = size >= 28
    img = font.render(text, aa, color)
    r = img.get_rect()
    if center:
        r.center = (x, y)
    else:
        r.topleft = (x, y)
    # Yalnizca ACIK renkli yazilara koyu kontur eklenir (koyu zemin/kutu uzerinde
    # netlesir). Koyu yazi zaten krem panelde yuksek kontrastli ve net oldugu icin
    # konturla sismez.
    lum = 0.299 * color[0] + 0.587 * color[1] + 0.114 * color[2]
    if shadow and lum >= 140:
        outline = font.render(text, aa, (26, 16, 10))
        for ox, oy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            surface.blit(outline, r.move(ox, oy))
    surface.blit(img, r)
    return r


def draw_wrapped_text(surface, text, font, color, rect, center=False,
                      shadow=True, line_gap=3):
    """Metni kutuya (rect) sigacak sekilde satirlara bolerek cizer."""
    words_lines = []
    for para in text.split("\n"):
        words = para.split(" ")
        line = ""
        for wd in words:
            test = (line + " " + wd).strip()
            if font.size(test)[0] <= rect.width or not line:
                line = test
            else:
                words_lines.append(line)
                line = wd
        words_lines.append(line)
    aa = font.get_height() >= 26
    lum = 0.299 * color[0] + 0.587 * color[1] + 0.114 * color[2]
    outline_on = shadow and lum >= 140
    lh = font.get_height() + line_gap
    y = rect.top
    for ln in words_lines:
        if y + lh > rect.bottom + 2:
            break
        img = font.render(ln, aa, color)
        if center:
            r = img.get_rect(midtop=(rect.centerx, y))
        else:
            r = img.get_rect(topleft=(rect.left, y))
        if outline_on:
            outline = font.render(ln, aa, (26, 16, 10))
            for ox, oy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                surface.blit(outline, r.move(ox, oy))
        surface.blit(img, r)
        y += lh
    return y - rect.top


def draw_pixel_panel(surface, rect, bg_color=PANEL, border_color=WOOD_DARK,
                     shadow=True, radius=10, border=4):
    """Ahsap cerceveli, hafif golgeli pixel panel."""
    if shadow:
        sh = pygame.Surface((rect.width, rect.height), pygame.SRCALPHA)
        pygame.draw.rect(sh, (0, 0, 0, 70), sh.get_rect(), border_radius=radius)
        surface.blit(sh, (rect.x + 4, rect.y + 5))
    pygame.draw.rect(surface, bg_color, rect, border_radius=radius)
    # ust kenar acik seridi (hacim)
    pygame.draw.rect(surface, PANEL_LIGHT, (rect.x + border, rect.y + border,
                     rect.width - border * 2, 4), border_radius=3)
    pygame.draw.rect(surface, border_color, rect, border, border_radius=radius)


def draw_button(surface, rect, text, hover=False, base=WOOD, font_size=24):
    """Tiklanabilir buton (hover'da renk degisir)."""
    col = tuple(min(255, c + 30) for c in base) if hover else base
    sh = pygame.Surface((rect.width, rect.height), pygame.SRCALPHA)
    pygame.draw.rect(sh, (0, 0, 0, 90), sh.get_rect(), border_radius=10)
    surface.blit(sh, (rect.x + 2, rect.y + 4))
    pygame.draw.rect(surface, col, rect, border_radius=10)
    pygame.draw.rect(surface, PANEL_LIGHT, (rect.x + 5, rect.y + 5,
                     rect.width - 10, 3), border_radius=2)
    pygame.draw.rect(surface, WOOD_DARK, rect, 3, border_radius=10)
    _text(surface, text, font_size, rect.centerx, rect.centery, WHITE, bold=True)


def draw_spoon_trophy(surface, cx, cy, color, scale=1.0):
    """Podyum odulu KASIK (kepce degil). cy = kasik govdesi merkezi."""
    dark = tuple(max(0, int(c * 0.55)) for c in color)
    light = tuple(min(255, int(c * 1.3)) for c in color)
    bowl_w, bowl_h = int(26 * scale), int(34 * scale)
    handle_w, handle_h = max(5, int(8 * scale)), int(40 * scale)
    # sap (asagi dogru)
    hr = pygame.Rect(0, 0, handle_w, handle_h)
    hr.center = (cx, cy + bowl_h // 2 + handle_h // 2 - 5)
    pygame.draw.rect(surface, dark, hr.move(2, 2), border_radius=handle_w // 2)
    pygame.draw.rect(surface, color, hr, border_radius=handle_w // 2)
    pygame.draw.rect(surface, light, (hr.x + 1, hr.y + 2, 2, hr.height - 6),
                     border_radius=1)
    # kepce yerine kasik agzi (dikey oval)
    br = pygame.Rect(0, 0, bowl_w, bowl_h)
    br.center = (cx, cy)
    pygame.draw.ellipse(surface, dark, br.move(2, 2))
    pygame.draw.ellipse(surface, color, br)
    pygame.draw.ellipse(surface, light, pygame.Rect(br.x + 4, br.y + 3,
                        bowl_w // 2, bowl_h // 2))
    pygame.draw.ellipse(surface, dark, br, 2)


def draw_confetti(surface, confetti_list):
    for c in confetti_list:
        srf = pygame.Surface((c["w"], c["h"]), pygame.SRCALPHA)
        srf.fill(c["color"])
        srf = pygame.transform.rotate(srf, c["rot"])
        surface.blit(srf, srf.get_rect(center=(int(c["x"]), int(c["y"]))))


# =========================================================================
# Ekran
# =========================================================================
class ScoreBadgesScreen(State):
    def __init__(self, game, player1_name, player2_name,
                 winner_name=None, loser_name=None, winner_score=None,
                 genders=None, on_back=None, on_continue=None):
        super().__init__(game)
        self.p1 = player1_name or "Oyuncu 1"
        self.p2 = player2_name or "Oyuncu 2"
        self.winner_name = winner_name
        self.loser_name = loser_name
        self.genders = genders or ("female", "male")
        self.on_back = on_back
        self.on_continue = on_continue

        # --- veriyi bir kez topla (kayit ekran acilmadan once yapilmistir) ---
        stats = ps.load_player_stats()
        self.p1_stat = ps.ensure_player_stats(stats, self.p1)
        self.p2_stat = ps.ensure_player_stats(stats, self.p2)
        self.leaderboard = ps.build_leaderboard([self.p1, self.p2])[:3]
        self.summary = ps.get_match_summary(winner_name, loser_name, winner_score)

        # sef konusma balonu: kazanan/kaybeden seri durumuna gore
        w_stat = self.p1_stat if winner_name == self.p1 else self.p2_stat
        l_stat = self.p2_stat if winner_name == self.p1 else self.p1_stat
        if not winner_name:
            w_stat = l_stat = None
        self.chef_message = ps.get_chef_message(w_stat, l_stat)

        # rozetler: iki gercek oyuncudan herhangi biri actiysa ACIK kabul edilir
        self.badge_unlocked = {}
        for b in ps.BADGE_NAMES:
            self.badge_unlocked[b] = bool(
                self.p1_stat["badges"].get(b) or self.p2_stat["badges"].get(b))

        self.popup_index = None       # acik rozet popup'i (None = kapali)
        self.confetti = []
        self._w = self._h = None
        self._compute_layout(WIDTH, HEIGHT)
        self._spawn_confetti(WIDTH, HEIGHT)

    # ----- yerlesim (responsive) -----
    def _compute_layout(self, w, h):
        self._w, self._h = w, h
        m = int(w * 0.0125)                       # kenar bosluk
        self.header_h = int(h * 0.075)
        self.back_rect = pygame.Rect(m, int(h * 0.014), int(w * 0.08),
                                     int(h * 0.05))
        self.topright_rect = pygame.Rect(w - m - int(w * 0.125), int(h * 0.013),
                                         int(w * 0.125), int(h * 0.052))
        top = self.header_h + int(h * 0.01)

        # Ust satir: Mac Ozeti | Podyum | Sef (podyum yazilari buyusun diye daha yuksek)
        rowA_h = int(h * 0.33)
        sum_w = int(w * 0.235)
        chef_w = int(w * 0.245)
        pod_w = w - 2 * m - sum_w - chef_w - 2 * m
        self.summary_rect = pygame.Rect(m, top, sum_w, rowA_h)
        self.podium_rect = pygame.Rect(self.summary_rect.right + m, top,
                                       pod_w, rowA_h)
        self.chef_rect = pygame.Rect(self.podium_rect.right + m, top,
                                     chef_w, rowA_h)

        # Orta satir: iki oyuncu gecmis karti (yazilar buyusun diye daha yuksek)
        rowB_top = self.summary_rect.bottom + int(h * 0.012)
        rowB_h = int(h * 0.205)
        card_w = (w - 2 * m - m) // 2
        self.pcard1_rect = pygame.Rect(m, rowB_top, card_w, rowB_h)
        self.pcard2_rect = pygame.Rect(self.pcard1_rect.right + m, rowB_top,
                                       card_w, rowB_h)

        # Alt satir: rozet basligi + 5 rozet karti
        self.badge_title_y = self.pcard1_rect.bottom + int(h * 0.022)
        badge_top = self.badge_title_y + int(h * 0.022)
        bottom_btn_h = int(h * 0.058)
        badge_h = h - badge_top - bottom_btn_h - int(h * 0.03)
        gap = int(w * 0.009)
        bw = (w - 2 * m - gap * 4) // 5
        self.badge_rects = []
        for i in range(5):
            self.badge_rects.append(
                pygame.Rect(m + i * (bw + gap), badge_top, bw, badge_h))

        # Devam butonu (alt orta)
        cont_w = int(w * 0.28)
        self.continue_rect = pygame.Rect((w - cont_w) // 2,
                                         h - bottom_btn_h - int(h * 0.012),
                                         cont_w, bottom_btn_h)

    def _spawn_confetti(self, w, h):
        cols = [GOLD, SILVER, BRONZE, GREEN, RED, WHITE]
        self.confetti = []
        for _ in range(70):
            self.confetti.append({
                "x": random.uniform(0, w),
                "y": random.uniform(-h, h),
                "vy": random.uniform(22, 55),       # yavasca dusen hafif konfeti
                "drift": random.uniform(-12, 12),
                "rot": random.uniform(0, 360),
                "spin": random.uniform(-40, 40),
                "color": random.choice(cols),
                "w": random.randint(5, 9),
                "h": random.randint(7, 12),
            })

    # ----- event -----
    def handle_event(self, event):
        if event.type == pygame.KEYDOWN:
            if event.key in (pygame.K_ESCAPE, pygame.K_BACKSPACE):
                self._back()
            elif event.key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
                self._continue()
            return
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            pos = event.pos
            if self.back_rect.collidepoint(pos):
                self._back(); return
            if self.continue_rect.collidepoint(pos):
                self._continue(); return
            # rozet kartlari: ayni karta tekrar tiklayinca kapanir, farkliya
            # tiklayinca o acilir
            for i, r in enumerate(self.badge_rects):
                if r.collidepoint(pos):
                    self.popup_index = None if self.popup_index == i else i
                    return
            # baska bir yere tiklandi -> acik popup'i kapat
            if self.popup_index is not None:
                self.popup_index = None

    def _back(self):
        if callable(self.on_back):
            self.on_back()

    def _continue(self):
        if callable(self.on_continue):
            self.on_continue()

    # ----- update -----
    def update(self, dt):
        super().update(dt)
        h = self._h or HEIGHT
        w = self._w or WIDTH
        for c in self.confetti:
            c["y"] += c["vy"] * dt
            c["x"] += c["drift"] * dt
            c["rot"] = (c["rot"] + c["spin"] * dt) % 360
            if c["y"] > h + 14:                    # alttan cikinca tepeden don
                c["y"] = -14
                c["x"] = random.uniform(0, w)

    # ----- draw -----
    def draw(self, surface):
        w, h = surface.get_size()
        if (w, h) != (self._w, self._h):
            self._compute_layout(w, h)

        # ahsap zemin
        surface.fill(WOOD_DARK)
        for yy in range(0, h, 8):
            shade = WOOD if (yy // 8) % 2 == 0 else (128, 75, 32)
            pygame.draw.rect(surface, shade, (0, yy, w, 8))

        draw_confetti(surface, self.confetti)
        self._draw_header(surface, w)
        self._draw_match_summary_card(surface, self.summary_rect)
        self._draw_podium(surface, self.podium_rect)
        self._draw_chef_area(surface, self.chef_rect, self.chef_message)
        self._draw_player_stats_card(surface, self.pcard1_rect, self.p1,
                                     self.p1_stat, order_mode="win_first",
                                     title="Oyuncu 1 Geçmiş Maçlar")
        self._draw_player_stats_card(surface, self.pcard2_rect, self.p2,
                                     self.p2_stat, order_mode="loss_first",
                                     title="Oyuncu 2 Geçmiş Maçlar")
        _text(surface, "SEVİYE BAZLI KOMİK ROZETLER", int(h * 0.03),
              w // 2, self.badge_title_y, GOLD, bold=True)
        mp = pygame.mouse.get_pos()
        for i, r in enumerate(self.badge_rects):
            self._draw_badge_card(surface, r, ps.BADGE_DEFS[i],
                                  self.badge_unlocked[ps.BADGE_NAMES[i]],
                                  hover=r.collidepoint(mp),
                                  selected=(self.popup_index == i))
        # devam butonu
        draw_button(surface, self.continue_rect, "DEVAM / MENÜYE DÖN",
                    hover=self.continue_rect.collidepoint(mp), base=GREEN,
                    font_size=int(h * 0.032))

        if self.popup_index is not None:
            self._draw_badge_popup(surface, ps.BADGE_DEFS[self.popup_index],
                                   self.badge_unlocked[
                                       ps.BADGE_NAMES[self.popup_index]])

    # ----- bolumler -----
    def _draw_header(self, surface, w):
        bar = pygame.Rect(0, 0, w, self.header_h)
        pygame.draw.rect(surface, WOOD_DARK, bar)
        pygame.draw.rect(surface, GOLD, (0, self.header_h - 4, w, 4))
        _text(surface, "SKOR TABLOSU & ROZETLER", int(self.header_h * 0.46),
              w // 2, self.header_h // 2, GOLD, bold=True)
        # geri butonu
        mp = pygame.mouse.get_pos()
        draw_button(surface, self.back_rect, "‹ Geri",
                    hover=self.back_rect.collidepoint(mp), base=WOOD,
                    font_size=int(self.back_rect.height * 0.46))
        # sag-ust kucuk offline panel (oyunun online meta'si yok -> 'Offline Maç')
        draw_pixel_panel(surface, self.topright_rect, PANEL, WOOD_DARK,
                         shadow=False, radius=8, border=3)
        tm = self.summary.get("winner_total_matches", 0) if not self.summary.get(
            "tie") else 0
        _text(surface, "Offline Maç", int(self.topright_rect.height * 0.38),
              self.topright_rect.centerx, self.topright_rect.centery - 8,
              TEXT, bold=True)
        _text(surface, f"Toplam: {tm}", int(self.topright_rect.height * 0.34),
              self.topright_rect.centerx, self.topright_rect.centery + 10,
              WOOD_DARK, bold=True)

    def _draw_match_summary_card(self, surface, rect):
        draw_pixel_panel(surface, rect, PANEL, WOOD_DARK)
        cx = rect.centerx
        _text(surface, "MAÇ ÖZETİ", int(rect.height * 0.125), cx,
              rect.top + int(rect.height * 0.09), WOOD_DARK, bold=True)
        y = rect.top + int(rect.height * 0.21)
        step = int(rect.height * 0.115)
        s = self.summary
        small = int(rect.height * 0.097)
        if s.get("tie"):
            _text(surface, "Beraberlik!", int(rect.height * 0.1), cx, y, RED,
                  bold=True)
            _text(surface, "Bu maç seriyi bozmadı.", small, cx, y + step, TEXT)
            y += step * 2
        else:
            lines = [
                ("Kazanan: ", s["winner_name"], GREEN),
                ("Kaybeden: ", s["loser_name"], RED),
                ("Skor: ", str(s["winner_score"]), WOOD_DARK),
                ("Seri: ", s["winner_streak_text"], TEXT),
                ("Toplam Maç: ", str(s["winner_total_matches"]), TEXT),
            ]
            font = get_font(small, True)
            for label, val, col in lines:
                _text(surface, label, small, rect.left + int(rect.width * 0.07),
                      y, TEXT, center=False, bold=True)
                lw = font.size(label)[0]
                _text(surface, val, small,
                      rect.left + int(rect.width * 0.07) + lw, y, col,
                      center=False, bold=True)
                y += step
        # motivasyon mesaji (kutuya sigdir)
        msg_rect = pygame.Rect(rect.left + 12, y + 4, rect.width - 24,
                               rect.bottom - y - 10)
        pygame.draw.rect(surface, PANEL_DARK, msg_rect, border_radius=8)
        pygame.draw.rect(surface, WOOD_DARK, msg_rect, 2, border_radius=8)
        draw_wrapped_text(surface, s["motivation"], get_font(small, True),
                          WHITE, msg_rect.inflate(-14, -10), center=True)

    def _draw_podium(self, surface, rect):
        draw_pixel_panel(surface, rect, (60, 38, 22), WOOD_DARK)
        _text(surface, "SKOR TABLOSU (PODYUM)", int(rect.height * 0.095),
              rect.centerx, rect.top + int(rect.height * 0.08), GOLD, bold=True)
        order = [1, 0, 2]                         # ekran sirasi: 2., 1., 3.
        n = len(self.leaderboard)
        col_w = int(rect.width * 0.3)
        gap = int(rect.width * 0.025)
        total = col_w * 3 + gap * 2
        start_x = rect.centerx - total // 2
        bob = math.sin(self.t * 2.2)
        for slot, rank in enumerate(order):
            if rank >= n:
                continue
            data = self.leaderboard[rank]
            cx = start_x + slot * (col_w + gap) + col_w // 2
            is_first = (rank == 0)
            block_h = int(rect.height * (0.56 if is_first else 0.48))
            block_top = rect.bottom - block_h - int(rect.height * 0.03)
            block = pygame.Rect(cx - col_w // 2, block_top, col_w, block_h)
            # 1.lik hafif parlama
            if is_first:
                glow = pygame.Surface((block.width + 16, block.height + 16),
                                      pygame.SRCALPHA)
                a = int(70 + 50 * (0.5 + 0.5 * math.sin(self.t * 4)))
                pygame.draw.rect(glow, (*GOLD, a), glow.get_rect(),
                                 border_radius=12)
                surface.blit(glow, (block.x - 8, block.y - 8))
            draw_pixel_panel(surface, block, PANEL_LIGHT if is_first else PANEL,
                             SPOON_COLORS[rank], radius=8, border=3)
            # kasik odulu (hafif yukari-asagi)
            spoon_y = block.top - int(rect.height * 0.125) + int(
                bob * (4 if is_first else 2))
            draw_spoon_trophy(surface, cx, spoon_y, SPOON_COLORS[rank],
                              scale=(1.2 if is_first else 0.95))
            # Yazi boyutlari blok yuksekligine gore (buyuk ve okunakli)
            _text(surface, f"{rank + 1}.", int(block_h * 0.19), cx,
                  block.top + int(block_h * 0.15), SPOON_COLORS[rank], bold=True)
            _text(surface, SPOON_TITLES[rank], int(block_h * 0.135), cx,
                  block.top + int(block_h * 0.31), WOOD_DARK, bold=True)
            name = data["name"]
            if len(name) > 11:
                name = name[:10] + "…"
            _text(surface, name, int(block_h * 0.165), cx,
                  block.top + int(block_h * 0.48),
                  GREEN if data["is_real"] else TEXT, bold=True)
            _text(surface, f"{data['score']} puan", int(block_h * 0.155),
                  cx, block.top + int(block_h * 0.64), WOOD_DARK, bold=True)
            srect = pygame.Rect(block.left + 4, block.top + int(block_h * 0.77),
                                block.width - 8, int(block_h * 0.21))
            draw_wrapped_text(surface, data["streak_text"],
                              get_font(int(block_h * 0.115), True), TEXT,
                              srect, center=True, shadow=False)

    def _draw_chef_area(self, surface, rect, message):
        draw_pixel_panel(surface, rect, PANEL, WOOD_DARK)
        # konusma balonu (ustte)
        bub = pygame.Rect(rect.left + 10, rect.top + 8, rect.width - 20,
                          int(rect.height * 0.36))
        pygame.draw.rect(surface, WHITE, bub, border_radius=10)
        pygame.draw.rect(surface, WOOD_DARK, bub, 3, border_radius=10)
        pygame.draw.polygon(surface, WHITE, [
            (bub.centerx - 10, bub.bottom - 1), (bub.centerx + 10, bub.bottom - 1),
            (bub.centerx, bub.bottom + 14)])
        draw_wrapped_text(surface, message, get_font(int(rect.height * 0.084), True),
                          TEXT, bub.inflate(-18, -12), center=True, shadow=False)
        # sef fotografi (assets/chef_enzi.png) - varsa onu, yoksa basit cizimi goster
        img = _get_chef_image()
        area = pygame.Rect(rect.left + 8, bub.bottom + 8, rect.width - 16,
                           rect.bottom - bub.bottom - 14)
        if img is not None:
            iw, ih = img.get_size()
            scale = min(area.width / iw, area.height / ih)
            sw, sh = max(1, int(iw * scale)), max(1, int(ih * scale))
            simg = pygame.transform.smoothscale(img, (sw, sh))
            surface.blit(simg, simg.get_rect(midbottom=(area.centerx, area.bottom)))
        else:
            self._draw_simple_chef(surface, rect.centerx,
                                   rect.bottom - int(rect.height * 0.24),
                                   int(rect.height * 0.3))

    def _draw_simple_chef(self, surface, cx, cy, size):
        skin = (245, 205, 165)
        # govde (onlugu)
        body = pygame.Rect(0, 0, int(size * 0.9), int(size * 0.7))
        body.center = (cx, cy + int(size * 0.55))
        pygame.draw.rect(surface, WHITE, body, border_radius=6)
        pygame.draw.rect(surface, WOOD_DARK, body, 2, border_radius=6)
        # yuz
        pygame.draw.circle(surface, skin, (cx, cy), int(size * 0.42))
        pygame.draw.circle(surface, (60, 40, 30), (cx - int(size * 0.16),
                           cy - int(size * 0.05)), max(2, int(size * 0.05)))
        pygame.draw.circle(surface, (60, 40, 30), (cx + int(size * 0.16),
                           cy - int(size * 0.05)), max(2, int(size * 0.05)))
        pygame.draw.arc(surface, (150, 60, 50),
                        pygame.Rect(cx - int(size * 0.2), cy,
                                    int(size * 0.4), int(size * 0.25)),
                        math.pi, math.tau, 2)
        # asci sapkasi
        hat = pygame.Rect(0, 0, int(size * 0.8), int(size * 0.32))
        hat.center = (cx, cy - int(size * 0.5))
        pygame.draw.circle(surface, WHITE, (cx - int(size * 0.25),
                           hat.centery), int(size * 0.22))
        pygame.draw.circle(surface, WHITE, (cx + int(size * 0.25),
                           hat.centery), int(size * 0.22))
        pygame.draw.circle(surface, WHITE, (cx, hat.centery - int(size * 0.08)),
                           int(size * 0.24))
        pygame.draw.rect(surface, WHITE, hat, border_radius=6)
        pygame.draw.rect(surface, (210, 210, 200), hat, 2, border_radius=6)

    def _draw_player_stats_card(self, surface, rect, name, stat, order_mode,
                                title):
        draw_pixel_panel(surface, rect, PANEL, WOOD_DARK)
        _text(surface, title, int(rect.height * 0.13), rect.centerx,
              rect.top + int(rect.height * 0.085), WOOD_DARK, bold=True)
        wins = stat.get("wins", 0)
        losses = stat.get("losses", 0)
        win_line = ("Kazanma: ", str(wins), GREEN)
        loss_line = ("Kaybetme: ", str(losses), RED)
        rows = [("", name, TEXT)]
        if order_mode == "win_first":
            rows += [win_line, loss_line]
        else:
            rows += [loss_line, win_line]
        rows += [
            ("Toplam Maç: ", str(stat.get("total_matches", 0)), TEXT),
            ("Kazanma Oranı: ", f"%{ps.calculate_win_rate(stat):.0f}", WOOD_DARK),
            ("Seri: ", ps.calculate_streak_text(stat), TEXT),
        ]
        fs = int(rect.height * 0.108)
        font = get_font(fs, True)
        x = rect.left + int(rect.width * 0.05)
        y = rect.top + int(rect.height * 0.225)
        step = int(rect.height * 0.108)
        for label, val, col in rows:
            if label:
                _text(surface, label, fs, x, y, TEXT, center=False, bold=True)
                _text(surface, val, fs, x + font.size(label)[0], y, col,
                      center=False, bold=True)
            else:
                _text(surface, val, int(rect.height * 0.135), x, y,
                      GREEN if name == self.winner_name else TEXT,
                      center=False, bold=True)
            y += step
        # son maclar (W yesil / L kirmizi kutucuklar)
        _text(surface, "Son Maçlar:", fs, x, y, TEXT, center=False, bold=True)
        bx = x + font.size("Son Maçlar: ")[0]
        box = int(rect.height * 0.11)
        for res in stat.get("last_results", [])[-10:]:
            col = GREEN if res == "W" else RED
            br = pygame.Rect(bx, y - 1, box, box)
            pygame.draw.rect(surface, col, br, border_radius=3)
            pygame.draw.rect(surface, WOOD_DARK, br, 2, border_radius=3)
            _text(surface, res, int(box * 0.8), br.centerx, br.centery, WHITE,
                  bold=True, shadow=False)
            bx += box + 4
            if bx > rect.right - box:
                break

    def _draw_badge_card(self, surface, rect, bdef, unlocked, hover, selected):
        scale = 1.04 if (hover or selected) else 1.0
        r = rect.inflate(int(rect.width * (scale - 1)),
                         int(rect.height * (scale - 1)))
        bg = PANEL if unlocked else (205, 200, 192)
        border = GREEN if unlocked else LOCKED
        draw_pixel_panel(surface, r, bg, border, radius=10, border=4)
        # acik rozet cercevesi hafif parlar
        if unlocked:
            a = int(60 + 60 * (0.5 + 0.5 * math.sin(self.t * 4 + rect.x)))
            glow = pygame.Surface((r.width + 12, r.height + 12), pygame.SRCALPHA)
            pygame.draw.rect(glow, (*GREEN, a), glow.get_rect(), 4,
                             border_radius=12)
            surface.blit(glow, (r.x - 6, r.y - 6))
        # ikon alani
        icx = r.centerx
        icy = r.top + int(r.height * 0.27)
        self._draw_badge_icon(surface, ps.BADGE_NAMES[ps.BADGE_DEFS.index(bdef)],
                              icx, icy, int(r.height * 0.16), unlocked)
        # kapali rozette kilit
        if not unlocked:
            self._draw_lock(surface, r.right - int(r.width * 0.16),
                            r.top + int(r.height * 0.14), int(r.height * 0.1))
        name_col = TEXT if unlocked else LOCKED
        _text(surface, bdef["name"], int(r.height * 0.13), icx,
              r.top + int(r.height * 0.5), name_col, bold=True)
        # sart
        sr = pygame.Rect(r.left + 6, r.top + int(r.height * 0.59),
                         r.width - 12, int(r.height * 0.2))
        draw_wrapped_text(surface, bdef["requirement"],
                          get_font(int(r.height * 0.084), True),
                          WOOD_DARK if unlocked else LOCKED, sr, center=True,
                          shadow=False)
        # durum etiketi
        st = "AÇIK" if unlocked else "KİLİTLİ"
        _text(surface, st, int(r.height * 0.092), icx, r.bottom - int(r.height * 0.08),
              GREEN if unlocked else RED, bold=True)

    def _draw_badge_icon(self, surface, badge_name, cx, cy, s, unlocked):
        base = None if unlocked else LOCKED
        if badge_name == "Acemi Çaylak":            # civciv + corba
            col = base or (245, 205, 70)
            pygame.draw.circle(surface, col, (cx, cy), s)
            pygame.draw.polygon(surface, base or (230, 140, 40),
                                [(cx + s, cy), (cx + s + 6, cy - 3),
                                 (cx + s + 6, cy + 3)])
            pygame.draw.circle(surface, (40, 30, 20), (cx + int(s * 0.3),
                               cy - int(s * 0.2)), max(1, s // 6))
            pygame.draw.rect(surface, base or (255, 255, 255),
                             (cx - s, cy + s, s * 2, max(3, s // 2)),
                             border_radius=3)
        elif badge_name == "Tava Hokeycisi":         # tava + hareket cizgisi
            col = base or (60, 60, 70)
            pygame.draw.circle(surface, col, (cx, cy), s)
            pygame.draw.rect(surface, col, (cx + s - 2, cy - 3, s, 6),
                             border_radius=3)
            for k in range(3):
                pygame.draw.line(surface, base or (230, 230, 230),
                                 (cx - s - 8 - k * 5, cy), (cx - s - k * 5, cy), 2)
        elif badge_name == "Temiz Pati":             # parlayan ayak izi
            col = base or (90, 180, 220)
            pygame.draw.ellipse(surface, col, (cx - s, cy - 2, int(s * 1.4),
                                int(s * 1.4)))
            for k in range(3):
                pygame.draw.circle(surface, col,
                                   (cx - s + k * int(s * 0.6), cy - s), max(2, s // 4))
            pygame.draw.line(surface, base or (255, 255, 255),
                             (cx + s, cy - s), (cx + s + 6, cy - s - 6), 2)
        elif badge_name == "Tombul Ayak":            # tombul ayak + kayma
            col = base or (210, 150, 110)
            pygame.draw.ellipse(surface, col, (cx - s, cy - 4, int(s * 1.6),
                                int(s * 1.5)))
            for k in range(4):
                pygame.draw.circle(surface, col,
                                   (cx - s + k * int(s * 0.45), cy - s), max(2, s // 4))
            pygame.draw.line(surface, base or (120, 200, 230),
                             (cx - s - 6, cy + s), (cx + s, cy + s), 3)
        else:                                        # Yanik Firin: dumanli yanik
            col = base or (50, 45, 45)
            pygame.draw.rect(surface, col, (cx - s, cy - s, s * 2, s * 2),
                             border_radius=4)
            pygame.draw.rect(surface, base or (200, 80, 40),
                             (cx - s + 3, cy + 2, s * 2 - 6, s - 2), border_radius=3)
            for k in range(3):
                pygame.draw.circle(surface, base or (120, 120, 120),
                                   (cx - 6 + k * 6, cy - s - 6 - k * 4),
                                   max(2, s // 3))

    def _draw_lock(self, surface, cx, cy, s):
        body = pygame.Rect(cx - s, cy, s * 2, int(s * 1.5))
        pygame.draw.rect(surface, (80, 75, 70), body, border_radius=3)
        pygame.draw.arc(surface, (80, 75, 70),
                        pygame.Rect(cx - s + 2, cy - s, s * 2 - 4, s * 2),
                        0, math.pi, 3)

    def _draw_badge_popup(self, surface, bdef, unlocked):
        w, h = surface.get_size()
        ov = pygame.Surface((w, h), pygame.SRCALPHA)
        ov.fill((10, 6, 4, 170))
        surface.blit(ov, (0, 0))
        pr = pygame.Rect(0, 0, int(w * 0.5), int(h * 0.5))
        pr.center = (w // 2, h // 2)
        draw_pixel_panel(surface, pr, PANEL, GREEN if unlocked else LOCKED,
                         radius=14, border=5)
        self._draw_badge_icon(surface, bdef["name"], pr.centerx,
                              pr.top + int(pr.height * 0.2), int(pr.height * 0.1),
                              unlocked)
        _text(surface, bdef["name"], int(pr.height * 0.1), pr.centerx,
              pr.top + int(pr.height * 0.38), TEXT, bold=True)
        _text(surface, ("Durum: AÇIK" if unlocked else "Durum: KİLİTLİ"),
              int(pr.height * 0.06), pr.centerx, pr.top + int(pr.height * 0.48),
              GREEN if unlocked else RED, bold=True)
        _text(surface, f"Şart: {bdef['requirement']}", int(pr.height * 0.055),
              pr.centerx, pr.top + int(pr.height * 0.56), WOOD_DARK, bold=True)
        dr = pygame.Rect(pr.left + 20, pr.top + int(pr.height * 0.62),
                         pr.width - 40, int(pr.height * 0.3))
        draw_wrapped_text(surface, bdef["description"],
                          get_font(int(pr.height * 0.058), True), TEXT, dr,
                          center=True, shadow=False)
        _text(surface, "(kapatmak için tıkla)", int(pr.height * 0.045),
              pr.centerx, pr.bottom - int(pr.height * 0.05), LOCKED, bold=True)
