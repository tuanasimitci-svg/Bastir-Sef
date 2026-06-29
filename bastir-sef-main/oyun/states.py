"""Oyun ekranlari (state'ler): Karsilama, Isim Girisi, Oyun, Sonuc, Siralama.

Her state handle_event / update / draw arayuzunu uygular. Ekran gecisleri
manager (Game) uzerinden animasyonlu yapilir.
"""

import math
import os
import random
import pygame

from .settings import (
    WIDTH, HEIGHT, WHITE, BLACK, DARK, GREY, LIGHT_GREY, YELLOW, GREEN,
    ORANGE, RED, P1_COLOR, P2_COLOR, GAME_TIME, LEVEL_TIMES, RECIPE_CARD_TIME,
    WARNING_TIME, UNSERVED_PENALTY, NO_DELIVERY_PENALTY, NO_ACTION_PENALTY, get_font,
)
from .ui import (Button, TextInput, Transition, AudioControls, draw_text,
                 draw_vertical_gradient)
from .kitchen import (Kitchen, draw_ingredient, draw_ingredient_model,
                      make_recipe_surface, _fit_font,
                      draw_chef_preview, draw_pixel_plate)
from .recipes import (RECIPES, INGREDIENTS, SURPRISE_PAIRS,
                      pick_random_recipe, pick_level_recipe)
from .pan import Pan
from .oil import OilSystem
from .surprise import SurpriseBoxSystem
from .video import SurpriseVideoState, video_path_for
from . import audio
from .visuals import (
    clamp01, ease_in_out_cubic, ease_out_back, ease_out_cubic,
    draw_atmosphere, draw_shimmer,
)


# Her seviyenin puanlama (juri) sefi - sirasiyla
LEVEL_CHEFS = {1: "Tuti Chef", 2: "Enzi Chef", 3: "Nursi Chef"}


def chef_for_level(level):
    """Verilen seviyenin juri sefinin adi (tanimsiz seviyede 1. sefe doner)."""
    return LEVEL_CHEFS.get(level, LEVEL_CHEFS[1])


# ----------------------------------------------------------------------------
# Temel state
# ----------------------------------------------------------------------------
class State:
    def __init__(self, game):
        self.game = game
        self.t = 0.0

    def handle_event(self, event):
        pass

    def update(self, dt):
        self.t += dt

    def draw(self, surface):
        pass


def _floating_food_bg(surface, t):
    """Karsilama/isim ekranlari icin animasyonlu yemek arka plani."""
    draw_vertical_gradient(surface, (0, 0, WIDTH, HEIGHT), (40, 30, 55), (20, 18, 32))
    names = list(INGREDIENTS.keys())
    for i in range(14):
        nm = names[i % len(names)]
        bx = (i * 137 + int(t * 18) * (1 if i % 2 else -1)) % (WIDTH + 80) - 40
        by = (i * 91 + int(math.sin(t * 0.8 + i) * 30)) % HEIGHT
        draw_ingredient(surface, nm, bx, by, 16)


# ----------------------------------------------------------------------------
# 0) Studyo acilis animasyonu (Kahke Games)
# ----------------------------------------------------------------------------
class StudioSplashState(State):
    """Ana ekrandan once gelen 'KAHKE GAMES' acilis animasyonu.

    Donen susamli kahke (simit), susam yagmuru, parlayan slogan ve yumusak
    fade in/out. Bir tusa basinca / tiklayinca atlanir; sure sonunda otomatik
    olarak karsilama ekranina gecer.
    """

    DURATION = 3.2

    def __init__(self, game):
        super().__init__(game)
        self._left = False

    def handle_event(self, event):
        if self.t > 0.5 and event.type in (pygame.KEYDOWN, pygame.MOUSEBUTTONDOWN):
            self._go()

    def update(self, dt):
        super().update(dt)
        if self.t >= self.DURATION:
            self._go()

    def _go(self):
        if not self._left and not self.game.transition.busy:
            self._left = True
            self.game.change(lambda: WelcomeState(self.game))

    # --- cizim ---
    def draw(self, surface):
        t = self.t
        cx = WIDTH // 2
        # sicak firin tonunda arka plan
        draw_vertical_gradient(surface, (0, 0, WIDTH, HEIGHT), (48, 30, 20), (12, 9, 11))

        # logo arkasinda yumusak isik halesi
        glow = pygame.Surface((620, 620), pygame.SRCALPHA)
        for r, a in ((300, 16), (230, 22), (160, 30), (95, 40)):
            pygame.draw.circle(glow, (255, 190, 90, a), (310, 310), r)
        surface.blit(glow, glow.get_rect(center=(cx, 326)))

        self._draw_kahke(surface, cx, 326, t)
        self._draw_sesame_rain(surface, cx, t)

        # --- baslik: KAHKE GAMES (pop-in + afilli) ---
        pop = 1 - (1 - min(1.0, t / 0.55)) ** 3
        size = max(8, int(94 * (0.55 + 0.45 * pop)))
        f = get_font(size, True)
        title = "KAHKE GAMES"
        main = f.render(title, True, (250, 200, 78))
        rect = main.get_rect(center=(cx, 150))
        surface.blit(f.render(title, True, (24, 14, 8)), rect.move(5, 6))
        for ox, oy in ((-2, 0), (2, 0), (0, -2), (0, 2)):
            surface.blit(f.render(title, True, (150, 92, 30)), rect.move(ox, oy))
        surface.blit(main, rect)

        # --- slogan: parlayan ---
        if pop > 0.6:
            sf = get_font(32, True)
            slogan = "Lezzet tutkuyla yarışır."
            gi = sf.render(slogan, True, (255, 185, 70))
            gi.set_alpha(70 + int((math.sin(t * 4) + 1) * 45))
            for ox, oy in ((-2, 0), (2, 0), (0, -2), (0, 2)):
                surface.blit(gi, gi.get_rect(center=(cx + ox, 214 + oy)))
            sh = int((math.sin(t * 4.4) + 1) * 26)
            base = sf.render(slogan, True, (255, min(255, 205 + sh // 3), 90 + sh))
            surface.blit(base, base.get_rect(center=(cx, 214)))

        # yukleniyor + atlama ipucu
        dots = "." * (1 + int(t * 3) % 3)
        draw_text(surface, f"Yükleniyor{dots}", 28, cx, 600, WHITE, bold=True)
        draw_text(surface, "Geçmek için bir tuşa bas veya tıkla", 18, cx, 644, LIGHT_GREY)

        # fade in/out (siyah ortuyle, guvenilir)
        fade = min(min(1.0, t / 0.5), min(1.0, max(0.0, (self.DURATION - t) / 0.55)))
        if fade < 1.0:
            ov = pygame.Surface((WIDTH, HEIGHT))
            ov.fill((8, 6, 8))
            ov.set_alpha(int(255 * (1 - fade)))
            surface.blit(ov, (0, 0))

    def _draw_kahke(self, surface, cx, cy, t):
        """Donen susamli kahke (simit halkasi)."""
        size = 240
        icon = pygame.Surface((size, size), pygame.SRCALPHA)
        c = size // 2
        R = 78
        # halka govdesi (kalin cember) - koyu kenar + sicak ic
        pygame.draw.circle(icon, (120, 72, 36), (c, c), R, 42)
        pygame.draw.circle(icon, (196, 132, 64), (c, c), R, 32)
        pygame.draw.circle(icon, (224, 160, 86), (c, c), R - 4, 22)
        # ust-sol parlama
        pygame.draw.arc(icon, (255, 214, 140), (c - R - 6, c - R - 6, (R + 6) * 2, (R + 6) * 2),
                        2.3, 3.7, 7)
        # susamlar (halka uzerine serpili)
        for i in range(30):
            ang = i * math.tau / 30 + (i % 3) * 0.12
            rr = R + (-10 + (i % 3) * 10)
            x = c + int(math.cos(ang) * rr)
            y = c + int(math.sin(ang) * rr)
            pygame.draw.ellipse(icon, (250, 236, 188), (x - 4, y - 2, 8, 5))
            pygame.draw.ellipse(icon, (210, 180, 120), (x - 4, y - 2, 8, 5), 1)
        # don + hafif nabiz
        scale = 1.0 + 0.04 * math.sin(t * 3)
        icon = pygame.transform.rotozoom(icon, -t * 95, scale)
        surface.blit(icon, icon.get_rect(center=(cx, cy)))

    def _draw_sesame_rain(self, surface, cx, t):
        """Kahkeden dokulen susam taneleri."""
        for i in range(30):
            phase = (t * (120 + (i % 5) * 14) + i * 41) % 320
            x = cx + int(math.sin(i * 2.1 + t) * (60 + (i % 6) * 10))
            y = 330 + int(phase)
            a = max(0, 220 - int(phase * 0.6))
            s = pygame.Surface((9, 5), pygame.SRCALPHA)
            pygame.draw.ellipse(s, (247, 228, 170, a), s.get_rect())
            surface.blit(s, (x, y))


# ----------------------------------------------------------------------------
# 1) Karsilama ekrani
# ----------------------------------------------------------------------------
_WELCOME_BG = "unloaded"   # tembel yuklenir; basarisizsa None
_WELCOME_BG_BIG = None     # hafif kayma (Ken Burns) icin biraz buyuk surum


def _welcome_bg():
    """Karsilama arka plan gorseli (ust sahte pencere cubugu kirpilir, ekrana olceklenir)."""
    global _WELCOME_BG, _WELCOME_BG_BIG
    if _WELCOME_BG != "unloaded":
        return _WELCOME_BG
    path = os.path.join(os.path.dirname(__file__), "..", "assets", "welcome_bg.png")
    try:
        img = pygame.image.load(path).convert()
        w, h = img.get_size()
        crop_top = int(h * 72 / 1568)            # ustteki sahte pencere serisini at
        img = img.subsurface((0, crop_top, w, h - crop_top)).copy()
        _WELCOME_BG = pygame.transform.smoothscale(img, (WIDTH, HEIGHT))
        # ekrandan biraz buyuk surum: hafif kayma efekti icin (kenar bosluk olmasin)
        _WELCOME_BG_BIG = pygame.transform.smoothscale(img, (WIDTH + 28, HEIGHT + 28))
    except Exception:
        _WELCOME_BG = None
    return _WELCOME_BG


class WelcomeState(State):
    """Karsilama ekrani: hazir gorsel arka plan + uzerine tiklanabilir butonlar."""

    def __init__(self, game):
        super().__init__(game)
        # Gorseldeki butonlarin tam konumuna denk gelen tiklanabilir alanlar
        self.play_rect = pygame.Rect(0, 0, 330, 82)
        self.play_rect.center = (655, 464)
        self.exit_rect = pygame.Rect(0, 0, 330, 82)
        self.exit_rect.center = (655, 588)

    def handle_event(self, event):
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self.play_rect.collidepoint(event.pos):
                # Oyuna Basla -> oyuncu adi girme ekrani
                audio.play("button")
                self.game.change(lambda: NameInputState(self.game))
            elif self.exit_rect.collidepoint(event.pos):
                # Cikis -> oyunu kapat (ana dongu QUIT'i isler)
                audio.play("button")
                pygame.event.post(pygame.event.Event(pygame.QUIT))

    # baslik "BASTIR ŞEF" yaklasik bolgesi (parilti/parlama icin)
    TITLE_RECT = pygame.Rect(446, 268, 420, 78)

    def draw(self, surface):
        bg = _welcome_bg()
        t = self.t
        if bg is not None:
            # hafif kayma (Ken Burns): butonlarin tiklama alani sabit kalsin diye az
            if _WELCOME_BG_BIG is not None:
                dx = int(math.sin(t * 0.5) * 5)
                dy = int(math.cos(t * 0.4) * 4)
                surface.blit(_WELCOME_BG_BIG, (-14 + dx, -14 + dy))
            else:
                surface.blit(bg, (0, 0))
            self._draw_anim(surface, t)
        else:
            # gorsel yoksa basit yedek
            _floating_food_bg(surface, t)
            draw_text(surface, "BASTIR ŞEF", 90, WIDTH // 2, 300, (250, 205, 70), bold=True)

        self._draw_buttons(surface, bg is None, t)

    # --- animasyon katmanlari ---
    def _draw_anim(self, surface, t):
        cx = WIDTH // 2
        # 1) yukselen buhar (merkez)
        for i in range(7):
            phase = (t * 42 + i * 46) % 320
            y = 430 - phase
            x = cx - 6 + int(math.sin(t * 1.3 + i * 1.7) * 34)
            life = min(phase / 60.0, (320 - phase) / 120.0)
            a = max(0, int(46 * min(1.0, life)))
            if a <= 0:
                continue
            rad = 14 + int(phase * 0.07)
            s = pygame.Surface((rad * 2, rad * 2), pygame.SRCALPHA)
            pygame.draw.circle(s, (255, 250, 240, a), (rad, rad), rad)
            surface.blit(s, (int(x - rad), int(y - rad)))

        # 2) altin tozu pirilti (yavasca yukselen + parildayan)
        for i in range(22):
            bx = (i * 137 + 60) % WIDTH
            span = HEIGHT + 90
            by = HEIGHT + 30 - int((t * 26 + i * 73) % span)
            tw = (math.sin(t * 3 + i * 1.4) + 1) * 0.5
            a = int(40 + 150 * tw)
            r = 1 + int(tw * 2)
            s = pygame.Surface((r * 2 + 2, r * 2 + 2), pygame.SRCALPHA)
            pygame.draw.circle(s, (255, 230, 150, a), (r + 1, r + 1), r)
            surface.blit(s, (bx, by))

        # Arka plana gomulu basligin uzerinden seyrek gecen nazik parilti.
        # Dikdortgen sabit oldugu icin metnin okunurlugu ve ana kompozisyon bozulmaz.
        draw_shimmer(surface, self.TITLE_RECT, t, alpha=24, period=3.8, width=42)


    def _draw_buttons(self, surface, fallback, t):
        mp = pygame.mouse.get_pos()
        for rect, label in ((self.play_rect, "Oyuna Başla"), (self.exit_rect, "Çıkış")):
            if fallback:
                pygame.draw.rect(surface, P1_COLOR, rect, border_radius=12)
                pygame.draw.rect(surface, tuple(max(0, c - 50) for c in P1_COLOR),
                                 rect, 3, border_radius=12)
                draw_text(surface, label, 34, rect.centerx, rect.centery, WHITE, bold=True)
                continue
            hovered = rect.collidepoint(mp)
            # nefes alan altin cerceve (tiklanabilir oldugunu belli eder)
            pulse = (math.sin(t * 2.6) + 1) * 0.5
            glow = pygame.Surface(rect.inflate(10, 10).size, pygame.SRCALPHA)
            gr = glow.get_rect()
            if hovered:
                pygame.draw.rect(glow, (255, 255, 255, 60), gr.inflate(-10, -10), border_radius=14)
                pygame.draw.rect(glow, (255, 246, 210, 220), gr.inflate(-6, -6), 4, border_radius=16)
            else:
                a = int(70 + 90 * pulse)
                pygame.draw.rect(glow, (255, 224, 150, a), gr.inflate(-6, -6), 3, border_radius=16)
            surface.blit(glow, rect.inflate(10, 10).topleft)


# ----------------------------------------------------------------------------
# Tus kapagi (keycap) cizim yardimcilari
# ----------------------------------------------------------------------------
def _draw_keycap(surface, cx, cy, accent, label=None, arrow=None, size=58):
    """Tek bir tus kapagini cizer; uzerinde harf (label) veya ok (arrow)."""
    r = pygame.Rect(0, 0, size, size)
    r.center = (cx, cy)
    pygame.draw.rect(surface, (0, 0, 0, 90), r.move(0, 5), border_radius=12)
    pygame.draw.rect(surface, (250, 248, 240), r, border_radius=12)
    pygame.draw.rect(surface, accent, r, 3, border_radius=12)
    ink = (55, 55, 65)
    if label is not None:
        draw_text(surface, label, int(size * 0.55), cx, cy, ink, bold=True)
    elif arrow is not None:
        s = size * 0.22
        if arrow == "up":
            pts = [(cx, cy - s), (cx - s, cy + s), (cx + s, cy + s)]
        elif arrow == "down":
            pts = [(cx, cy + s), (cx - s, cy - s), (cx + s, cy - s)]
        elif arrow == "left":
            pts = [(cx - s, cy), (cx + s, cy - s), (cx + s, cy + s)]
        else:  # right
            pts = [(cx + s, cy), (cx - s, cy - s), (cx - s, cy + s)]
        pygame.draw.polygon(surface, ink, pts)


def _draw_key_cluster(surface, cx, cy, accent, arrows=False):
    """WASD veya ok tuslarini klasik T duzeninde cizer. cy = ust tus merkezi."""
    g = 66  # tuslar arasi mesafe
    if arrows:
        _draw_keycap(surface, cx, cy, accent, arrow="up")
        _draw_keycap(surface, cx - g, cy + g, accent, arrow="left")
        _draw_keycap(surface, cx, cy + g, accent, arrow="down")
        _draw_keycap(surface, cx + g, cy + g, accent, arrow="right")
    else:
        _draw_keycap(surface, cx, cy, accent, label="W")
        _draw_keycap(surface, cx - g, cy + g, accent, label="A")
        _draw_keycap(surface, cx, cy + g, accent, label="S")
        _draw_keycap(surface, cx + g, cy + g, accent, label="D")


# ----------------------------------------------------------------------------
# 2) Tanitim (nasil oynanir) sayfasi
# ----------------------------------------------------------------------------
class TutorialState(State):
    INTRO_TIME = 1.9      # "1. Seviye" gecis yazisinin ekranda kalma suresi

    def __init__(self, game, name1, name2, genders=("female", "male")):
        super().__init__(game)
        self.name1 = name1
        self.name2 = name2
        self.genders = genders
        self.play_btn = Button("Oyna", (WIDTH // 2, HEIGHT - 70),
                               size=(260, 76), base_color=GREEN, font_size=38)
        self.intro_t = None      # "1. Seviye" efekti zamanlayici (Oyna'dan sonra)
        self._started = False

    def handle_event(self, event):
        if self.intro_t is not None:
            return               # efekt basladiysa girisler yok sayilir
        if self.play_btn.handle_event(event):
            # Oyna -> oyun HEMEN baslamaz; once '1. Seviye' efekti gosterilir (madde 3-4)
            self.intro_t = 0.0

    def update(self, dt):
        super().update(dt)
        self.play_btn.update(dt, pygame.mouse.get_pos())
        if self.intro_t is not None:
            self.intro_t += dt
            if self.intro_t >= self.INTRO_TIME and not self._started:
                self._started = True
                n1, n2, g = self.name1, self.name2, self.genders
                self.game.change(
                    lambda: GameState(self.game, n1, n2, level=1, genders=g))

    def draw(self, surface):
        _floating_food_bg(surface, self.t)
        draw_text(surface, "Nasıl Oynanır?", 64, WIDTH // 2, 70, WHITE, bold=True)
        # Oyunun amaci (kisa ve dikkat cekici)
        draw_text(surface, "Tarifteki yemeği hazırla, pişir ve servis et!", 30,
                  WIDTH // 2, 128, YELLOW, bold=True)
        draw_text(surface, "Süre bitmeden en çok puanı toplayan kazanır.", 24,
                  WIDTH // 2, 162, LIGHT_GREY)

        self._draw_player_panel(surface, WIDTH // 4, "Sol Oyuncu", P1_COLOR,
                                arrows=False, interact="E", peek="X")
        self._draw_player_panel(surface, WIDTH * 3 // 4, "Sağ Oyuncu", P2_COLOR,
                                arrows=True, interact="Sağ Shift", peek="Ü")
        # Gamepad baglandiysa kontrol ipucu (klavye kontrolleri aynen gecerli)
        pad = getattr(self.game, "gamepad", None)
        if pad is not None and pad.available:
            draw_text(surface,
                      "Gamepad: Sol analog = hareket,  Çarpı = etkileşim,"
                      "  Yuvarlak = ürünü geri bırak,  Kare = tarife bak",
                      21, WIDTH // 2, 578, (170, 215, 255), bold=True)
        self.play_btn.draw(surface)
        if self.intro_t is not None:
            self._draw_level_intro(surface)

    def _draw_level_intro(self, surface):
        """Sayfanin uzerine tatli bir gecis efektiyle '1. Seviye' yazisi (madde 4-5)."""
        t = self.intro_t
        p = min(1.0, t / 0.45)
        ease = 1 - (1 - p) ** 3
        # ekrani yumusakca karart
        ov = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        ov.fill((10, 10, 16, int(200 * ease)))
        surface.blit(ov, (0, 0))
        # parlayan altin bant
        band_h = int(220 * ease)
        if band_h > 4:
            band = pygame.Surface((WIDTH, band_h), pygame.SRCALPHA)
            band.fill((28, 22, 14, 210))
            surface.blit(band, (0, HEIGHT // 2 - band_h // 2))
        pulse = 1 + 0.05 * math.sin(t * 9)
        size = max(8, int(120 * (0.6 + 0.4 * ease) * pulse))
        f = get_font(size, True)
        txt = "1. SEVİYE"
        img = f.render(txt, True, (245, 195, 75))
        sh = f.render(txt, True, (20, 20, 28))
        rect = img.get_rect(center=(WIDTH // 2, HEIGHT // 2 - 12))
        surface.blit(sh, rect.move(4, 4))
        surface.blit(img, rect)
        if ease > 0.7:
            draw_text(surface, "Başlıyor...", 30, WIDTH // 2, HEIGHT // 2 + 62,
                      WHITE, bold=True)

    def _draw_player_panel(self, surface, cx, title, accent, arrows, interact, peek):
        # Paneller iki yandan yumusakca yerlerine oturur; kontrol alanlari yoktur,
        # dolayisiyla bu sadece sunum katmanini etkiler.
        entry = ease_out_cubic(self.t / 0.55)
        direction = -1 if cx < WIDTH // 2 else 1
        cx += int(direction * 72 * (1.0 - entry))
        # tema ile uyumlu yari saydam kart
        panel = pygame.Rect(0, 0, 460, 360)
        panel.center = (cx, 360)
        card = pygame.Surface(panel.size, pygame.SRCALPHA)
        card.fill((20, 22, 30, 232))
        surface.blit(card, panel)
        pygame.draw.rect(surface, accent, panel, 4, border_radius=16)

        # kucuk asci sapkasi (tema dokunusu)
        hx, hy = cx, panel.top + 44
        pygame.draw.rect(surface, WHITE, (hx - 22, hy - 4, 44, 14), border_radius=5)
        pygame.draw.circle(surface, WHITE, (hx - 14, hy - 8), 11)
        pygame.draw.circle(surface, WHITE, (hx + 14, hy - 8), 11)
        pygame.draw.circle(surface, WHITE, (hx, hy - 16), 13)

        draw_text(surface, title, 34, cx, panel.top + 84, accent, bold=True)
        draw_text(surface, "Hareket", 24, cx, panel.top + 124, LIGHT_GREY)

        _draw_key_cluster(surface, cx, panel.top + 168, accent, arrows=arrows)

        # kisa kontrol ozeti (kalabalik olmasin diye iki satir)
        draw_text(surface, f"Etkileşim:  {interact}", 24, cx, panel.bottom - 56,
                  WHITE, bold=True)
        draw_text(surface, f"Tarife Bak:  {peek}", 22, cx, panel.bottom - 26,
                  LIGHT_GREY)


# ----------------------------------------------------------------------------
# 3) Isim girisi ekrani
# ----------------------------------------------------------------------------
class NameInputState(State):
    """Isim + cinsiyet (Kız/Erkek) secimi - her iki oyuncu icin ayri ayri."""

    def __init__(self, game):
        super().__init__(game)
        self.cols = (WIDTH // 4, WIDTH * 3 // 4)
        self.in1 = TextInput((self.cols[0], 180), size=(380, 56),
                              placeholder="1. Oyuncu adı", accent=P1_COLOR)
        self.in2 = TextInput((self.cols[1], 180), size=(380, 56),
                             placeholder="2. Oyuncu adı", accent=P2_COLOR)
        self.genders = ["female", "male"]   # varsayilan: sol kiz, sag erkek
        bs = (128, 46)
        self.gb = [
            Button("Kız", (self.cols[0] - 72, 248), size=bs, font_size=28),
            Button("Erkek", (self.cols[0] + 72, 248), size=bs, font_size=28),
            Button("Kız", (self.cols[1] - 72, 248), size=bs, font_size=28),
            Button("Erkek", (self.cols[1] + 72, 248), size=bs, font_size=28),
        ]
        self.start_btn = Button("Başla", (WIDTH // 2, 600), size=(260, 72),
                                base_color=GREEN, font_size=38)

    def handle_event(self, event):
        self.in1.handle_event(event)
        self.in2.handle_event(event)
        # cinsiyet butonlari (0,1 -> p1 kiz/erkek ; 2,3 -> p2 kiz/erkek)
        for i, b in enumerate(self.gb):
            if b.handle_event(event):
                self.genders[i // 2] = "female" if i % 2 == 0 else "male"
        if self.start_btn.handle_event(event):
            self._start()

    def _start(self):
        n1 = self.in1.text.strip() or "Aşçı 1"
        n2 = self.in2.text.strip() or "Aşçı 2"
        g = (self.genders[0], self.genders[1])
        # Isimlerden sonra 'Nasıl Oynanır?' sayfasi acilir (isim + cinsiyet tasinir)
        self.game.change(lambda: TutorialState(self.game, n1, n2, genders=g))

    def update(self, dt):
        super().update(dt)
        self.in1.update(dt)
        self.in2.update(dt)
        mp = pygame.mouse.get_pos()
        accents = (P1_COLOR, P2_COLOR)
        for i, b in enumerate(self.gb):
            chosen = (self.genders[i // 2] == ("female" if i % 2 == 0 else "male"))
            b.base_color = accents[i // 2] if chosen else (66, 68, 80)
            b.update(dt, mp)
        self.start_btn.enabled = True
        self.start_btn.update(dt, mp)

    def draw(self, surface):
        _floating_food_bg(surface, self.t)
        draw_text(surface, "Oyuncu Kurulumu", 56, WIDTH // 2, 46, WHITE, bold=True)
        draw_text(surface, "Adını yaz, karakterini seç ve 'Başla'ya bas", 24,
                  WIDTH // 2, 88, LIGHT_GREY)

        self._column(surface, 0, "1. Oyuncu", "WASD + E", P1_COLOR, self.in1)
        self._column(surface, 1, "2. Oyuncu", "Ok tuşları + Sağ Shift", P2_COLOR, self.in2)
        self.start_btn.draw(surface)

    def _column(self, surface, idx, title, hint, accent, inp):
        cx = self.cols[idx]
        draw_text(surface, title, 32, cx, 118, accent, bold=True)
        draw_text(surface, hint, 20, cx, 146, LIGHT_GREY)
        inp.draw(surface)
        # cinsiyet butonlari
        self.gb[idx * 2].draw(surface)
        self.gb[idx * 2 + 1].draw(surface)
        # secili karakter onizlemesi (sprite); takim: sol=0 kirmizi, sag=1 mavi
        plate = pygame.Rect(0, 0, 230, 250)
        plate.midbottom = (cx, 556)
        s = pygame.Surface(plate.size, pygame.SRCALPHA)
        s.fill((20, 22, 30, 150))
        surface.blit(s, plate)
        pygame.draw.rect(surface, accent, plate, 3, border_radius=14)
        draw_chef_preview(surface, idx, self.genders[idx], (cx, 548), height=224)


# ----------------------------------------------------------------------------
# Sef konusma videosundan ONCE gelen kisa ara mesaj ekrani
# ----------------------------------------------------------------------------
class ChefIntroState(State):
    """Sef konusma videosundan once gelen kisa, tema-uyumlu ara mesaj ekrani.

    Basligi ("Şefin Sürprizi Yakalayan Kişiye Mesajı") kisa sure gosterir,
    ardindan akici bir gecisle sef konusma (video) ekranina baglanir. Bir tusa
    basinca erken gecilebilir. Tema, puanlama ve oyun akisi degismez.
    """

    DURATION = 2.2      # ekranda kalma suresi (sn); sonra videoya gecer

    def __init__(self, game, on_done):
        super().__init__(game)
        self.on_done = on_done
        self._left = False

    def _go(self):
        if not self._left and not self.game.transition.busy:
            self._left = True
            self.game.change(self.on_done)

    def handle_event(self, event):
        if self.t > 0.4 and event.type in (pygame.KEYDOWN, pygame.MOUSEBUTTONDOWN):
            self._go()

    def update(self, dt):
        super().update(dt)
        if self.t >= self.DURATION:
            self._go()

    def _draw_toque(self, surface, cx, cy, scale=1.0):
        """Dekoratif beyaz sef sapkasi."""
        band = pygame.Rect(0, 0, int(96 * scale), int(26 * scale))
        band.center = (cx, cy + int(30 * scale))
        pygame.draw.rect(surface, (236, 236, 242), band, border_radius=7)
        pygame.draw.rect(surface, (198, 198, 208), band, 2, border_radius=7)
        for dx, r in ((-int(36 * scale), int(30 * scale)),
                      (int(36 * scale), int(30 * scale)),
                      (0, int(40 * scale))):
            pygame.draw.circle(surface, (247, 247, 252), (cx + dx, cy), r)
        pygame.draw.circle(surface, (215, 215, 224), (cx, cy - int(4 * scale)),
                           int(42 * scale), 2)

    def draw(self, surface):
        t = self.t
        cx = WIDTH // 2
        # tema-uyumlu sicak gradyan arka plan (sonuc ekraniyla ayni tonlar)
        draw_vertical_gradient(surface, (0, 0, WIDTH, HEIGHT), (48, 34, 26), (24, 18, 16))
        pulse = (math.sin(t * 3) + 1) * 0.5
        # arka isik halesi (nabiz)
        glow = pygame.Surface((900, 520), pygame.SRCALPHA)
        for r, a in ((360, 12), (270, 16), (180, 22)):
            pygame.draw.circle(glow, (255, 190, 90, int(a + 10 * pulse)), (450, 260), r)
        surface.blit(glow, glow.get_rect(center=(cx, 312)))
        # Sef ve metin tek bir gorsel katmanda akar: yumusak yukselme, pop ve
        # cikisa yakin nazik solma. State suresi/tetikleme sirasi degismez.
        entry = ease_out_back(t / 0.62)
        exit_vis = ease_in_out_cubic((self.DURATION - t) / 0.38)
        visibility = min(clamp01(entry), exit_vis)
        content = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        lift = int(38 * (1.0 - clamp01(entry)))
        # sef sapkasi (dekoratif)
        self._draw_toque(content, cx, 232 + lift, 0.9 + 0.1 * entry + 0.035 * pulse)
        # baslik (tek satira sigdirilmis, golgeli altin)
        title = "Şefin Sürprizi Yakalayan Kişiye Mesajı"
        f = _fit_font(title, WIDTH - 180, 50, 28, bold=True)
        ti = f.render(title, True, (250, 205, 90))
        rect = ti.get_rect(center=(cx, 372 + lift))
        content.blit(f.render(title, True, (38, 22, 12)), rect.move(3, 4))
        content.blit(ti, rect)
        # ince altin ayrac
        half_line = int(230 * clamp01(entry))
        pygame.draw.line(content, (210, 160, 90),
                         (cx - half_line, 410 + lift), (cx + half_line, 410 + lift), 2)
        # alt ipucu (yanip sonen)
        sub = get_font(24, True).render("Şef birazdan konuşacak…", True, (224, 212, 200))
        sub.set_alpha(150 + int(85 * pulse))
        content.blit(sub, sub.get_rect(center=(cx, 446 + lift)))
        content.set_alpha(int(255 * visibility))
        surface.blit(content, (0, 0))
        # yukselen altin toz (tema)
        for i in range(20):
            bx = (i * 137 + 60) % WIDTH
            by = HEIGHT - 30 - int((t * 30 + i * 80) % (HEIGHT + 60))
            tw = (math.sin(t * 3 + i) + 1) * 0.5
            s = pygame.Surface((4, 4), pygame.SRCALPHA)
            pygame.draw.circle(s, (255, 225, 150, int(40 + 120 * tw)), (2, 2),
                               1 + int(tw * 1.5))
            surface.blit(s, (bx, by))


# ----------------------------------------------------------------------------
# 3) Oyun ekrani
# ----------------------------------------------------------------------------
class GameState(State):
    def __init__(self, game, name1, name2, level=1, genders=None):
        super().__init__(game)
        self.level = level
        # Cinsiyet secimleri seviyeler arasi korunur (oyun yoneticisinde tutulur)
        genders = genders or getattr(self.game, "genders", ("female", "male"))
        self.game.genders = genders
        g1, g2 = genders
        half = WIDTH // 2
        left_rect = pygame.Rect(0, 90, half, HEIGHT - 90)
        right_rect = pygame.Rect(half, 90, half, HEIGHT - 90)

        p1_controls = {"up": pygame.K_w, "down": pygame.K_s, "left": pygame.K_a,
                       "right": pygame.K_d, "interact": pygame.K_e}
        p2_controls = {"up": pygame.K_UP, "down": pygame.K_DOWN, "left": pygame.K_LEFT,
                       "right": pygame.K_RIGHT, "interact": pygame.K_RSHIFT}

        # Sistem bu SEVIYENIN yemegini, o seviyenin yemekleri arasindan RASTGELE
        # secer; bir onceki seviyenin yemegini tekrar etmez. Iki oyuncu ayni yemegi
        # yapar. (Seviye 1 -> Menemen/Makarna, Seviye 2 -> Katmer/Ali Nazik)
        prev = getattr(self.game, "last_recipe", None)
        recipe = pick_level_recipe(level, exclude_name=prev)
        self.game.last_recipe = recipe.name
        self.recipe = recipe

        # sol oyuncu X ile, sag oyuncu Ü ile tarife bakar.
        # Takim rengi tarafa baglidir (sol=kirmizi/0, sag=mavi/1); cinsiyet ise
        # baslangic ekranindan secilir (sprite dosyasini belirler).
        self.k1 = Kitchen(left_rect, name1, P1_COLOR, p1_controls, P1_COLOR,
                          peek_label="X", recipe=recipe, gender=g1, team_index=0)
        self.k2 = Kitchen(right_rect, name2, P2_COLOR, p2_controls, P2_COLOR,
                          peek_label="Ü", recipe=recipe, gender=g2, team_index=1)

        # Ortak harita: iki oyuncu da tum haritada gezebilir (orta cizgi yok).
        # Marketler/ocaklar yine kendi taraflarinda kalir; etkilesim her oyuncu
        # icin yalnizca kendi mutfagiyla oldugu icin kimse digerinin marketinden
        # malzeme alamaz.
        full_bounds = pygame.Rect(0, 90, WIDTH, HEIGHT - 90).inflate(-40, -40)
        full_bounds.top = 110
        self.k1.move_bounds = full_bounds
        self.k2.move_bounds = full_bounds

        # Tava sistemi 2. VE 3. seviyede aktif (madde 11-12)
        self.pan = None
        if level in (2, 3):
            self.pan = Pan([self.k1.player, self.k2.player], (WIDTH // 2, 410))

        # 3. seviyeye ozel kaygan zemin: yag dokuntuleri (madde 13-21)
        self.oil = None
        if level == 3:
            self.oil = OilSystem([self.k1.player, self.k2.player])

        # Surpriz kutu sistemi: TUM seviyelerde (tarifin surpriz urunlerinden)
        self.surprise = SurpriseBoxSystem(
            recipe.name, [self.k1.player, self.k2.player],
            LEVEL_TIMES.get(level, GAME_TIME))

        # 3 seviyenin toplam puanlari: yeni oyunda (1. seviye) sifirlanir
        if level == 1:
            self.game.totals = [0, 0]
            # Yeni mac basladi: skor/rozet ekrani mac sonucunu TEK kez kaydetsin
            # diye bayrak sifirlanir (mukerrer kayit onlenir).
            self.game.match_recorded = False

        self.phase = "warn"           # "warn" -> "card" -> "play" -> "done"
        self.warn_t = 0.0             # tarif gelmeden onceki uyari sayaci
        self._timelow_played = False  # 'sure azaldi' uyari sesi bir kez calsin
        self.card_t = 0.0
        self.play_t = 0.0             # oynanis suresi (periyodik tarif listesi icin)
        # Bu seviyenin oyun suresi (1. seviye 30, 2. 45, 3. 60 sn)
        self.time_left = LEVEL_TIMES.get(level, GAME_TIME)

        # Oyun ici duraklatma: sol-ust kosede tiklanabilir durdurma butonu
        self.paused = False
        self.pause_btn = pygame.Rect(12, 16, 60, 56)
        self.resume_btn = Button("Devam Et", (WIDTH // 2, 330), size=(300, 64),
                                 base_color=GREEN, font_size=32)
        self.restart_btn = Button("Baştan Başla", (WIDTH // 2, 408), size=(300, 64),
                                  base_color=P2_COLOR, font_size=30)
        self.quit_btn = Button("Çıkış", (WIDTH // 2, 486), size=(300, 64),
                               base_color=(180, 82, 70), font_size=32)
        # Duraklatma menusundeki ses kontrolleri: ses kapatma + ses azaltma.
        # 'Çıkış' butonunun altinda, ortalanmis; etiketi solda yazilir.
        self.audio_ui = AudioControls()
        self.audio_ui.set_position(WIDTH // 2 + 70, 530)

    def handle_event(self, event):
        # Sol-ust durdurma butonuna tiklayinca duraklat (tus yok)
        if (not self.paused and self.phase in ("warn", "card", "play")
                and event.type == pygame.MOUSEBUTTONDOWN and event.button == 1
                and self.pause_btn.collidepoint(event.pos)):
            audio.play("button")
            self.paused = True
            return
        if self.paused:
            # duraklatma menusu etkilesimleri (oyun girisleri yok sayilir)
            if self.audio_ui.handle_event(event):
                return                          # ses butonu: sesi ayarla, menude kal
            if self.resume_btn.handle_event(event):
                self.paused = False
            elif self.restart_btn.handle_event(event):
                self._restart()
            elif self.quit_btn.handle_event(event):
                pygame.event.post(pygame.event.Event(pygame.QUIT))
            return
        if self.phase != "play":
            return
        if event.type == pygame.KEYDOWN:
            # miktar kutucugu acik olan oyuncunun hareket tuslari MIKTARI ayarlar
            # (bloke oyuncunun tuslari yok sayilir - madde 14)
            for k in (self.k1, self.k2):
                if k.qty is not None and k.player.block_timer <= 0:
                    c = k.player.controls
                    if event.key in (c["up"], c["right"]):
                        k.qty_adjust(+1)
                        return
                    if event.key in (c["down"], c["left"]):
                        k.qty_adjust(-1)
                        return
            if event.key == self.k1.player.controls["interact"]:
                self._player_interact(0)
            elif event.key == self.k2.player.controls["interact"]:
                self._player_interact(1)
            # --- Tarife Bak tuslari (bloke degilse) ---
            elif event.key == pygame.K_x and self.k1.player.block_timer <= 0:
                self.k1.try_peek()
            elif ((event.unicode and event.unicode.lower() == "ü")
                  or event.key == pygame.K_LEFTBRACKET) \
                    and self.k2.player.block_timer <= 0:
                self.k2.try_peek()
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            # butona fare ile de basilabilir (yalnizca hak varken, bloke degilse)
            if self.k1.player.block_timer <= 0 and self.k1.peek_available() \
                    and self.k1.peek_btn.collidepoint(event.pos):
                self.k1.try_peek()
            elif self.k2.player.block_timer <= 0 and self.k2.peek_available() \
                    and self.k2.peek_btn.collidepoint(event.pos):
                self.k2.try_peek()

    def _player_interact(self, idx):
        """Bir oyuncunun etkilesim tusu: once bloke, sonra TAVA, sonra mutfak."""
        k = self.k1 if idx == 0 else self.k2
        if k.player.block_timer > 0:
            return                              # bloke: hicbir etkilesim (madde 14)
        if self.pan is not None:
            if self.pan.carrier == idx:         # tava elinde -> firlat (madde 10)
                self.pan.throw()
                return
            if self.pan.can_pick(idx) and self.pan.near_table(k.player):
                self.pan.pickup(idx)            # masadan tavayi al (madde 7)
                return
        # Surpriz kutu: ayni etkilesim tusuyla acan ILK oyuncu urunu alir
        if self.surprise is not None and self.surprise.near(k.player):
            item = self.surprise.open(k.player)
            if item is not None:
                k._set_flash(f"Sürpriz kutu: {item}!")
                return
        k.interact()

    def _handle_pad_actions(self, pad):
        """Gamepad edge aksiyonlarini klavyeyle AYNI mantikla uygular.

        A dugmesi (PS: ✕)  -> etkilesim / miktar onayi (klavyedeki E / Sağ Shift)
        B dugmesi (PS: ○)  -> sepetteki (yanlislikla alinan) urunu markete geri birak
        X dugmesi (PS: □)  -> tarife (menu) listesine tekrar bakma
        Sol cubuk / D-pad  -> miktar kutucugu acikken miktari ayarlar
        """
        for idx, k in ((0, self.k1), (1, self.k2)):
            act = pad.poll_actions(idx)
            if k.player.block_timer > 0:
                continue                       # bloke: hicbir etkilesim (madde 14)
            # miktar kutucugu aciksa cubuk/D-pad miktari ayarlar (klavye ile ayni)
            if act["qty"] and k.qty is not None:
                k.qty_adjust(act["qty"])
            if act["interact"]:
                self._player_interact(idx)     # tava/surpriz/mutfak + miktar onayi
            if act["drop"] and k.qty is None:
                k.drop_item()                   # sepetteki urunu geri birak (○)
            if act["peek"]:
                k.try_peek()                    # hak/bloke kontrolu try_peek icinde

    def _restart(self):
        # Baştan Başla -> oyun tamamen en basa doner
        audio.stop_all_loops()
        self.game.totals = [0, 0]
        self.game.last_recipe = None
        self.game.change(lambda: StudioSplashState(self.game))

    @staticmethod
    def _is_walking(k):
        """Oyuncu gercekten hareket ediyor mu? (bloke/savrulma/miktar secimi haric)"""
        return (k.qty is None and k.player.block_timer <= 0
                and k.player.slip_timer <= 0 and k.player.moving)

    def update(self, dt):
        if self.paused:
            # her sey dondu; sadece menu butonlari guncellenir
            audio.stop_all_loops()       # duraklatmada yurume/pisirme sesi sussun
            mp = pygame.mouse.get_pos()
            for b in (self.resume_btn, self.restart_btn, self.quit_btn):
                b.update(dt, mp)
            return
        super().update(dt)
        if self.phase == "warn":
            # Tarif gelmeden once: oyuncular henuz oynamaz, sadece uyari sayar.
            self.k1.in_play = self.k2.in_play = False
            self.warn_t += dt
            # ocak animasyonlari aksin diye anim zamanini ilerlet
            self.k1.anim_t += dt
            self.k2.anim_t += dt
            if self.warn_t >= WARNING_TIME:
                self.phase = "card"
            return
        if self.phase == "card":
            self.k1.in_play = self.k2.in_play = False
            self.card_t += dt
            # ocak animasyonlari aksin diye anim zamanini ilerlet
            self.k1.anim_t += dt
            self.k2.anim_t += dt
            if self.card_t >= RECIPE_CARD_TIME:
                self.phase = "play"
            return

        if self.phase == "play":
            self.k1.in_play = self.k2.in_play = True
            self.play_t += dt
            keys = pygame.key.get_pressed()
            # Gamepad sol analog cubuk yon vektorleri (yoksa (0,0) -> klavye)
            pad = getattr(self.game, "gamepad", None)
            ax1 = pad.movement(0) if pad is not None else (0.0, 0.0)
            ax2 = pad.movement(1) if pad is not None else (0.0, 0.0)
            # Pisirme icin A (✕) BASILI durumu: ocakta tutarak isitma calissin.
            hi1 = pad.interact_held(0) if pad is not None else False
            hi2 = pad.interact_held(1) if pad is not None else False
            self.k1.update(dt, keys, ax1, hi1)
            self.k2.update(dt, keys, ax2, hi2)
            # Gamepad tek-seferlik aksiyonlar: A=etkilesim, X=tarife bak, cubuk/D-pad=miktar
            if pad is not None and pad.available:
                self._handle_pad_actions(pad)
            if self.pan is not None:
                self.pan.update(dt)
            if self.oil is not None:
                self.oil.update(dt)
            if self.surprise is not None:
                self.surprise.update(dt)
            # surekli sesler: yurume (hareket eden oyuncu) ve pisirme (aktif ocak)
            audio.set_loop("walk", self._is_walking(self.k1) or self._is_walking(self.k2))
            audio.set_loop("cook", self.k1.cooking_now or self.k2.cooking_now)
            self.time_left -= dt
            # Sure azalinca (sayac kirmizi olunca, yani son 10 sn) bir kez uyari sesi
            if self.time_left <= 10 and not self._timelow_played:
                audio.play("timelow")
                self._timelow_played = True
            if self.time_left <= 0:
                self.time_left = 0
                self._finish()
            elif self.k1.served and self.k2.served:
                # iki oyuncu da yemegini teslim etti -> seviye erken biter
                self._finish()

    def _finish(self):
        self.phase = "done"
        audio.stop_all_loops()           # seviye bitti: surekli sesleri durdur
        results = []
        for k in (self.k1, self.k2):
            served_count = len(k.served)
            penalty = k.end_penalty()
            # Hic islem yapmadan (malzeme/pisirme/servis yok) sureyi bitirme
            # kontrolu - tum seviyelerde gecerli (madde 1-7).
            inactive = k.did_nothing()
            if inactive:
                # Hic yemek hazirlamayan oyuncu: bu 'dogru urun' SAYILMAZ; sabit
                # -20 puan verilir (madde 2-4). NO_DELIVERY ile cifte ceza olmaz.
                no_delivery = 0
                no_action = NO_ACTION_PENALTY
            else:
                # hicbir yemek teslim etmeyen oyuncuya ek eksi puan (madde 5)
                no_delivery = NO_DELIVERY_PENALTY if served_count == 0 else 0
                no_action = 0
            final = k.score - penalty - no_delivery - no_action  # puan eksiye dusebilir

            # --- Juri sefi kriterleri (0-100) ---
            order = round(k.m_order_hits / k.m_order_total * 100) if k.m_order_total else 0
            gram = round(k.m_gram_hits / k.m_gram_total * 100) if k.m_gram_total else 0
            cooking = 0 if served_count == 0 else max(40, 100 - int(k.m_overheat * 12))
            # yanlis VE fazla (tekrar) urun kullanimi 'Dogru Urun' puanini dusurur.
            # Hic islem yapilmadiysa 'Dogru Urun' 100 verilmez -> 0 (madde 1-3).
            mistakes = k.m_wrong + k.m_excess
            if inactive:
                wrong_score = 0
            else:
                wrong_score = 100 if mistakes == 0 else max(0, 100 - mistakes * 25)
            intime = 100 if served_count > 0 else 0
            criteria = [
                ("Malzeme Sırası", order),
                ("Pişme Derecesi", cooking),
                ("Miktar Uygunluğu", gram),   # malzeme miktarinin tarife uygunlugu
                ("Doğru Ürün", wrong_score),
                ("Süresinde Teslim", intime),
            ]
            results.append({
                "name": k.player.name,
                "color": k.color,
                "score": final,
                "served": list(k.served),
                "served_count": served_count,
                "penalty": penalty + no_delivery + no_action,
                "criteria": criteria,
                # Hic islem yapmayan oyuncuya gosterilecek kisa aciklama (madde 6)
                "note": ("Hiç yemek hazırlamadın, bu şeflere saygısızlık!"
                         if inactive else ""),
            })
        # 3 seviyenin toplam puanini biriktir (final siralama icin)
        if not hasattr(self.game, "totals") or self.game.totals is None:
            self.game.totals = [0, 0]
        for idx, res in enumerate(results):
            self.game.totals[idx] += res["score"]

        lvl = self.level
        names = [self.k1.player.name, self.k2.player.name]
        result_factory = lambda: ResultState(self.game, results, level=lvl, names=names)

        # Surpriz kutu acildiysa, seviye biter bitmez o surpriz urunu aciklayan
        # videoyu goster (eksi puanli -> '-kotu', arti puanli -> '-iyi'). Videodan
        # ONCE kisa bir ara mesaj ekrani (ChefIntroState) gelir; ardindan video,
        # bitince/atlaninca normal puanlama ekranina (result_factory) gecilir.
        vpath = self._surprise_video_path()
        if vpath:
            video_factory = lambda: SurpriseVideoState(self.game, vpath, result_factory)
            self.game.change(lambda: ChefIntroState(self.game, video_factory))
        else:
            self.game.change(result_factory)

    def _surprise_video_path(self):
        """Bu seviyede acilan surpriz urune gore oynatilacak video yolu (yoksa None)."""
        s = self.surprise
        if s is None or not s.active or not s.opened or s.item is None:
            return None
        pair = SURPRISE_PAIRS.get(self.k1.recipe.name)
        if not pair:
            return None
        liked, _disliked = pair
        return video_path_for(self.k1.recipe.name, s.item == liked)

    def draw(self, surface):
        surface.fill(DARK)
        # Ortak harita: once iki mutfagin zemin/market/ocak katmani, sonra
        # oyuncular ustte. Boylece bir oyuncu digerinin alanina girince arkada
        # kalmaz. ORTA AYIRICI CIZGI cizilmez.
        self.k1.draw_world(surface)
        self.k2.draw_world(surface)
        if self.oil is not None:                  # yag dokuntuleri (zeminde, en altta)
            self.oil.draw(surface)
        if self.pan is not None:                  # tava masasi (oyuncularin altinda)
            self.pan.draw_table(surface)
        self.k1.draw_actor(surface)
        self.k2.draw_actor(surface)
        if self.pan is not None:                  # tasinan/ucan tava (ustte)
            self.pan.draw_overlay(surface)
        if self.surprise is not None:             # surpriz kutu (dikkat cekici, ustte)
            self.surprise.draw(surface)
        # UI'nin altinda kalan atmosfer katmani: ocaklardan sicak isik, acik
        # surpriz kutudan altin vurgu. Yalnizca son pikselleri etkiler.
        lights = [
            (*self.k1.stove_pos, 150, (255, 126, 52),
             0.72 if self.k1.cooking_now else 0.30),
            (*self.k2.stove_pos, 150, (255, 126, 52),
             0.72 if self.k2.cooking_now else 0.30),
        ]
        if (self.surprise is not None and self.surprise.spawned
                and not self.surprise.opened):
            lights.append((self.surprise.x, self.surprise.y, 118,
                           (255, 208, 92), 0.55))
        draw_atmosphere(surface, lights, self.t, ambient_alpha=19,
                        vignette_strength=34)
        # Kalici malzeme listesi yoktur. Oynanis sirasinda her 10 saniyede bir,
        # 5 saniyeligine TARIF listesi acilir; her oyuncuya ayri (sol ve sag),
        # ortada hicbir sey gosterilmez.
        if self.phase == "play" and self.play_t >= 10 and (self.play_t % 10) < 5:
            self._draw_tarif_list(surface)
        self._draw_topbar(surface)
        if self.phase in ("warn", "card", "play") and not self.paused:
            self._draw_pause_button(surface)
        if self.phase == "warn":
            self._draw_warning(surface)
        if self.phase == "card":
            self._draw_recipe_card(surface)
        if self.paused:
            self._draw_pause(surface)

    def _draw_pause_button(self, surface):
        """Sol-ust kosede durdurma (pause) butonu."""
        r = self.pause_btn
        hover = r.collidepoint(pygame.mouse.get_pos())
        pygame.draw.rect(surface, (0, 0, 0, 90), r.move(0, 3), border_radius=12)
        pygame.draw.rect(surface, (54, 58, 72) if hover else (38, 40, 52), r,
                         border_radius=12)
        pygame.draw.rect(surface, (232, 180, 80), r, 2, border_radius=12)
        # iki dikey cubuk (pause ikonu)
        bw, bh = 8, 26
        gap = 8
        cy = r.centery
        for sx in (r.centerx - gap - bw, r.centerx + gap):
            pygame.draw.rect(surface, (245, 235, 215), (sx, cy - bh // 2, bw, bh),
                             border_radius=3)

    def _draw_pause(self, surface):
        """Duraklatma katmani: karartma + temiz menu paneli."""
        ov = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        ov.fill((6, 6, 12, 185))
        surface.blit(ov, (0, 0))
        panel = pygame.Rect(0, 0, 440, 432)
        panel.center = (WIDTH // 2, 372)
        s = pygame.Surface(panel.size, pygame.SRCALPHA)
        s.fill((20, 20, 30, 245))
        surface.blit(s, panel.topleft)
        pygame.draw.rect(surface, (232, 180, 80), panel, 3, border_radius=18)

        draw_text(surface, "DURAKLATILDI", 60, WIDTH // 2, 212, (250, 205, 80), bold=True)
        draw_text(surface, "Oyun durduruldu", 24, WIDTH // 2, 258, LIGHT_GREY)
        self.resume_btn.draw(surface)
        self.restart_btn.draw(surface)
        self.quit_btn.draw(surface)
        # ses kontrolleri (kapatma + azaltma) - 'Ses' etiketiyle, butonlarin solunda
        draw_text(surface, "Ses", 22, self.audio_ui.vol_btn.left - 20,
                  self.audio_ui.vol_btn.centery, LIGHT_GREY, bold=True)
        self.audio_ui.draw(surface)

    def _draw_tarif_list(self, surface):
        """Periyodik (5 sn) TARIF listesi - her oyuncuya AYRI: biri solda biri sagda.

        Paneller saydamdir, kucuk yazilir ve iyice kenarlara yaslanir. Ortada
        hicbir sey gosterilmez. Sadece malzemeler + DOGRU MIKTARLAR gosterilir.
        """
        self._draw_tarif_panel(surface, "left")
        self._draw_tarif_panel(surface, "right")

    def _draw_tarif_panel(self, surface, side):
        """Tek bir saydam tarif panelini ekran kenarina yaslayarak cizer.

        Kucuk yazilar okunamadigi icin her satirda malzeme ADI yerine artik
        IKONU ve yanina MIKTARI (adet/olcu) yazilir; bu sayede oyuncu malzemeyi
        ikonundan taniyip kac adet/ne kadar gerektigini hizlica okuyabilir.
        """
        r = self.recipe
        ings = r.ingredients
        line_h = 32
        pw = 300
        ph = 60 + len(ings) * line_h + 8
        panel = pygame.Rect(0, 0, pw, ph)
        margin = 12
        # Her periyotta panel kendi kenarindan kayarak gelir. Konumu sadece
        # cizimde degisir; tarif zamanlamasi ve oyun inputlari aynen kalir.
        phase = self.play_t % 10
        entry = ease_out_back(min(1.0, phase / 0.42), overshoot=1.08)
        offset = int((1.0 - entry) * (pw + margin + 8))
        if side == "left":
            panel.bottomleft = (margin - offset, 626)
        else:
            panel.bottomright = (WIDTH - margin + offset, 626)

        # saydam zemin + ince cerceve
        s = pygame.Surface(panel.size, pygame.SRCALPHA)
        s.fill((16, 18, 26, 105))
        surface.blit(s, panel.topleft)
        pygame.draw.rect(surface, (232, 180, 80), panel, 2, border_radius=8)

        draw_text(surface, f"Tarif: {r.name}", 19, panel.centerx, panel.top + 13,
                  YELLOW, bold=True)
        remain = max(1, int(math.ceil(5 - (self.play_t % 10))))
        draw_text(surface, f"{remain} sn", 15, panel.right - 22, panel.top + 12,
                  (232, 232, 238), bold=True)

        # malzemeler: her satirda once "N x", sonra IKON. Isim ve birim yazilmaz.
        draw_text(surface, "Malzemeler", 15, panel.centerx, panel.top + 36,
                  (250, 215, 110), bold=True)
        top = panel.top + 60
        text_x = panel.left + 20
        for i, nm in enumerate(ings):
            cy = top + i * line_h
            # 1) once MIKTAR -> "1 x" / "0.5 x" (birim degil, 'x' ile; yarim 0.5 yazilir)
            q = r.amount_of(nm)
            qn = str(int(q)) if float(q).is_integer() else str(q)
            amt = f"{qn} x"
            f = _fit_font(amt, pw - 80, 26, 16, bold=True)
            t = f.render(amt, False, WHITE)
            tr = t.get_rect(midleft=(text_x, cy))
            surface.blit(f.render(amt, False, (12, 12, 18)), tr.move(1, 1))
            surface.blit(t, tr)
            # 2) sonra IKON - miktarin hemen sagina (markettekiyle ayni model)
            draw_ingredient_model(surface, nm, tr.right + 20, cy, 14)

    def _draw_topbar(self, surface):
        # Modern, yuksek kontrastli ust HUD. Tum veriler eskisiyle aynidir.
        pygame.draw.rect(surface, (16, 17, 24), (0, 0, WIDTH, 90))
        pygame.draw.rect(surface, (25, 27, 38), (0, 0, WIDTH, 7))
        pygame.draw.line(surface, (70, 48, 38), (0, 88), (WIDTH, 88), 2)
        pygame.draw.line(surface, ORANGE, (WIDTH // 2 - 74, 88),
                         (WIDTH // 2 + 74, 88), 3)

        cards = [
            (pygame.Rect(86, 14, 350, 60), P1_COLOR,
             f"{self.k1.player.name}: {self.k1.score}"),
            (pygame.Rect(WIDTH - 436, 14, 350, 60), P2_COLOR,
             f"{self.k2.player.name}: {self.k2.score}"),
        ]
        for card, accent, text in cards:
            layer = pygame.Surface(card.size, pygame.SRCALPHA)
            pygame.draw.rect(layer, (31, 33, 44, 238), layer.get_rect(), border_radius=14)
            pygame.draw.rect(layer, (*accent, 180), layer.get_rect(), 2, border_radius=14)
            surface.blit(layer, card.topleft)
            draw_shimmer(surface, card.inflate(-8, -8), self.t + card.x * 0.003,
                         color=accent, alpha=15, period=4.6, width=34)
            font = _fit_font(text, card.width - 32, 30, 20, bold=True)
            img = font.render(text, True, tuple(min(255, c + 42) for c in accent))
            surface.blit(img, img.get_rect(center=card.center))

        # sayac
        secs = int(math.ceil(self.time_left))
        col = RED if secs <= 10 and self.phase == "play" else WHITE
        timer_rect = pygame.Rect(0, 0, 74, 74)
        timer_rect.center = (WIDTH // 2, 47)
        pygame.draw.circle(surface, (34, 36, 47), timer_rect.center, 37)
        pygame.draw.circle(surface, (74, 76, 88), timer_rect.center, 37, 3)
        total = LEVEL_TIMES.get(self.level, GAME_TIME)
        frac = max(0.0, min(1.0, self.time_left / max(1.0, total)))
        pygame.draw.arc(surface, col, timer_rect, -math.pi / 2,
                        -math.pi / 2 + math.tau * frac, 4)
        draw_text(surface, "SÜRE", 24, WIDTH // 2, 26, LIGHT_GREY, bold=True)
        draw_text(surface, f"{secs}", 48, WIDTH // 2, 59, col, bold=True)

    def _draw_recipe_card(self, surface):
        # karartma
        ov = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        ov.fill((0, 0, 0, 150))
        surface.blit(ov, (0, 0))

        # acilis/kapanis animasyonu (scale)
        intro = min(1.0, self.card_t / 0.5)
        outro = min(1.0, max(0.0, (RECIPE_CARD_TIME - self.card_t) / 0.5))
        scale = ease_out_back(min(intro, outro), overshoot=1.08)
        if scale <= 0.02:
            return

        # ortak (buyuk, okunakli) tarif kagidini olceklenerek goster
        remain = max(0, int(math.ceil(RECIPE_CARD_TIME - self.card_t)))
        sheet = make_recipe_surface(self.recipe, countdown=remain)
        cw = max(4, int(sheet.get_width() * scale))
        ch = max(4, int(sheet.get_height() * scale))
        scaled = pygame.transform.smoothscale(sheet, (cw, ch))
        rect = scaled.get_rect(center=(WIDTH // 2, HEIGHT // 2))
        rect.y += int(math.sin(self.t * 2) * 4)   # hafif salinim
        surface.blit(scaled, rect)

    def _draw_warning(self, surface):
        """Tarif gelmeden once 5 sn boyunca gosterilen DIKKAT uyarisi.

        Oyunculara tarifin yalnizca 5 saniye gosterilecegini ve dikkatle
        bakmalari gerektigini hatirlatir.
        """
        # karartma (tarif kartindan biraz daha koyu, dikkat cekici)
        ov = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        ov.fill((0, 0, 0, 175))
        surface.blit(ov, (0, 0))

        # acilis animasyonu (pop)
        intro = ease_out_back(min(1.0, self.warn_t / 0.4), overshoot=1.1)
        if intro <= 0.02:
            return

        remain = max(1, int(math.ceil(WARNING_TIME - self.warn_t)))
        cx = WIDTH // 2

        # panel
        pw, ph = 760, 320
        panel = pygame.Rect(0, 0, int(pw * intro), int(ph * intro))
        panel.center = (cx, HEIGHT // 2)
        s = pygame.Surface(panel.size, pygame.SRCALPHA)
        s.fill((22, 18, 24, 245))
        surface.blit(s, panel.topleft)
        # yanip sonen kirmizi kenarlik (dikkat)
        pulse = 0.5 + 0.5 * math.sin(self.t * 6)
        border = (int(200 + 55 * pulse), int(70 + 40 * pulse), 60)
        pygame.draw.rect(surface, border, panel, 4, border_radius=20)

        if intro < 0.6:
            return  # panel acilirken yazilari henuz cizme

        cy = panel.centery
        draw_text(surface, "!  DİKKAT  !", 64, cx, cy - 96, (250, 205, 80), bold=True)
        draw_text(surface, "Tarif birazdan EKRANA GELECEK", 38, cx, cy - 30,
                  WHITE, bold=True)
        draw_text(surface, "ve yalnızca 5 saniye gösterilecek!", 34, cx, cy + 12,
                  (250, 150, 70), bold=True)
        draw_text(surface, "Hazır olun ve tarife DİKKATLE bakın.", 28, cx, cy + 58,
                  LIGHT_GREY)
        # geri sayim
        draw_text(surface, f"{remain}", 56, cx, panel.bottom + 44,
                  (250, 205, 80), bold=True)


# ----------------------------------------------------------------------------
# 4) Sonuc ekrani
# ----------------------------------------------------------------------------
class ResultState(State):
    """Juri sefinin puanlama ekrani. Seviye 1 bitince kriter puanlari gosterilir,
    ardindan '2. Seviye' efekti gelir ve 2. seviyeye otomatik gecilir. Son seviyede
    ise 'Sıralama Ekranına Geç' butonu ile siralama ekranina gidilir.
    """

    REVEAL = 2.6      # kriterler okunduktan sonra '2. Seviye' efektinin baslamasi
    EFFECT = 2.2      # efektin ekranda kalma suresi

    def __init__(self, game, results, level=1, names=None):
        super().__init__(game)
        self.results = results
        self.level = level
        self.names = names or [r["name"] for r in results]
        # Bu BOLUMUN (seviyenin) kazanani: bu seviyede daha yuksek puan alan oyuncu.
        # Esitlik varsa berabere (None). Her bolum sonunda ekranda gosterilir.
        self.level_winner_idx = None
        if len(self.results) >= 2:
            s0, s1 = self.results[0]["score"], self.results[1]["score"]
            if s0 > s1:
                self.level_winner_idx = 0
            elif s1 > s0:
                self.level_winner_idx = 1
        self.next_level = level + 1
        self.advancing = level < 3           # 1->2->3 otomatik gecer; 3'te buton
        self.effect_t = None                 # 'N. Seviye' efekti zamanlayici
        self._advanced = False
        # Bir sonraki seviyenin duyuru yazisi (madde 6-8)
        if self.next_level == 2:
            self.feat_head = "*  YENİ ÖZELLİK  *"
            self.feat_text = "Mutfaktaki tava ile rakibini geçici süre bloke edebilirsin!"
        elif self.next_level == 3:
            self.feat_head = "*  DİKKAT  *"
            self.feat_text = "Bu seviyede yerlere yağ dökülmüş, zemin kaygan olabilir."
        else:
            self.feat_head = self.feat_text = ""
        self.next_btn = None
        if not self.advancing:
            self.next_btn = Button("Sıralamayı Gör", (WIDTH // 2, HEIGHT - 56),
                                   size=(420, 72), base_color=P2_COLOR, font_size=32)

    def handle_event(self, event):
        if self.next_btn and self.next_btn.handle_event(event):
            # 3. seviye sonrasi final siralama ekrani (madde 25-26)
            self.game.change(lambda: FinalRankingState(self.game, self.names))

    def update(self, dt):
        super().update(dt)
        if self.next_btn:
            self.next_btn.update(dt, pygame.mouse.get_pos())
        if self.advancing:
            # kriterler gosterildikten sonra '2. Seviye' efektini baslat
            if self.t >= self.REVEAL and self.effect_t is None:
                self.effect_t = 0.0
            if self.effect_t is not None:
                self.effect_t += dt
                if self.effect_t >= self.EFFECT and not self._advanced:
                    self._advanced = True
                    nm, nl = self.names, self.next_level
                    self.game.change(
                        lambda: GameState(self.game, nm[0], nm[1], level=nl))

    # --- cizim ---
    def draw(self, surface):
        draw_vertical_gradient(surface, (0, 0, WIDTH, HEIGHT), (45, 35, 30), (25, 20, 18))
        draw_text(surface, f"{chef_for_level(self.level)}'in Puanları", 56,
                  WIDTH // 2, 44, WHITE, bold=True)
        draw_text(surface, f"Seviye {self.level} değerlendirmesi", 24, WIDTH // 2, 84,
                  LIGHT_GREY)
        # Bu bolumun kazanani (her bolum sonunda kim kazandi belirgin yazilir)
        if self.level_winner_idx is not None:
            wn = self.results[self.level_winner_idx]
            draw_text(surface, f"Bu Bölümün Kazananı: {wn['name']}!", 32,
                      WIDTH // 2, 118, wn["color"], bold=True)
        else:
            draw_text(surface, "Bu Bölüm Berabere!", 32, WIDTH // 2, 118,
                      YELLOW, bold=True)

        panels = [pygame.Rect(70, 146, 540, 464), pygame.Rect(WIDTH - 610, 146, 540, 464)]
        for i, (res, panel) in enumerate(zip(self.results, panels)):
            self._draw_player_panel(surface, panel, res,
                                    is_winner=(i == self.level_winner_idx))

        if self.next_btn:
            self.next_btn.draw(surface)
        if self.effect_t is not None:
            self._draw_level_effect(surface)

    def _draw_player_panel(self, surface, panel, res, is_winner=False):
        s = pygame.Surface(panel.size, pygame.SRCALPHA)
        s.fill((22, 20, 26, 215))
        surface.blit(s, panel.topleft)
        # Kazanan panelin cercevesi altin ve kalin olur (belirgin gosterim)
        border_col = (245, 205, 90) if is_winner else res["color"]
        pygame.draw.rect(surface, border_col, panel, 5 if is_winner else 4,
                         border_radius=16)

        draw_text(surface, res["name"], 36, panel.centerx, panel.top + 30,
                  res["color"], bold=True)

        # Bu bolumu kazanan oyuncunun panelinin ust kenarinda altin 'KAZANAN' rozeti
        if is_winner:
            bf = get_font(22, True)
            bi = bf.render("★ KAZANAN ★", True, (45, 32, 10))
            br = bi.get_rect(center=(panel.centerx, panel.top))
            bg = br.inflate(22, 12)
            pygame.draw.rect(surface, (245, 205, 90), bg, border_radius=11)
            pygame.draw.rect(surface, (170, 120, 30), bg, 2, border_radius=11)
            surface.blit(bi, br)

        # servis edilen yemekler (kucuk tabaklar, animasyonlu)
        dishes = res["served"]
        if not dishes:
            draw_text(surface, "(servis yok)", 22, panel.centerx, panel.top + 78, GREY)
        else:
            n = min(len(dishes), 5)
            for di in range(n):
                appear = max(0.0, min(1.0, (self.t - di * 0.12) * 3))
                if appear <= 0:
                    continue
                bob = math.sin(self.t * 3 + di) * 4 * appear
                self._draw_plate(surface, panel.centerx - (n - 1) * 23 + di * 46,
                                 int(panel.top + 84 + bob), dishes[di], appear)
            draw_text(surface, f"{res['served_count']} servis", 20, panel.centerx,
                      panel.top + 126, LIGHT_GREY)

        # Juri sefi kriterleri
        cy = panel.top + 158
        for label, val in res["criteria"]:
            self._draw_criterion(surface, panel.x + 28, cy, panel.width - 56, label, val)
            cy += 46

        # Hic islem yapmayan oyuncuya kisa saygisizlik aciklamasi (madde 5-6)
        note = res.get("note")
        if note:
            nf = _fit_font(note, panel.width - 44, 20, 13, bold=True)
            ni = nf.render(note, True, RED)
            surface.blit(ni, ni.get_rect(center=(panel.centerx, panel.bottom - 54)))

        # toplam puan
        draw_text(surface, f"Toplam Puan: {res['score']}", 30, panel.centerx,
                  panel.bottom - 26, YELLOW, bold=True)

    def _draw_criterion(self, surface, x, y, w, label, val):
        draw_text(surface, label, 22, x, y, WHITE, center=False, bold=True)
        vcol = GREEN if val >= 75 else (YELLOW if val >= 50 else RED)
        draw_text(surface, f"{val}", 22, x + w, y, vcol, center=False, bold=True)
        # cubuk
        bar = pygame.Rect(x, y + 24, w, 9)
        pygame.draw.rect(surface, (55, 52, 60), bar, border_radius=5)
        if val > 0:
            pygame.draw.rect(surface, vcol, (x, y + 24, int(w * val / 100), 9),
                             border_radius=5)

    def _draw_plate(self, surface, px, py, recipe, scale):
        r = int(22 * scale)
        if r < 4:
            return
        draw_pixel_plate(surface, px, py, r * 2, recipe.dish_color)

    def _draw_level_effect(self, surface):
        """Puanlama ekrani uzerinde efektli 'N. Seviye' yazisi + duyuru (madde 6-8)."""
        t = self.effect_t
        p = min(1.0, t / 0.45)
        ease = 1 - (1 - p) ** 3
        band_h = int(320 * ease)
        if band_h > 4:
            band = pygame.Surface((WIDTH, band_h), pygame.SRCALPHA)
            band.fill((10, 10, 16, 222))
            surface.blit(band, (0, HEIGHT // 2 - band_h // 2))
        pulse = 1 + 0.05 * math.sin(t * 9)
        size = max(8, int(112 * (0.6 + 0.4 * ease) * pulse))
        f = get_font(size, True)
        txt = f"{self.next_level}. SEVİYE"
        img = f.render(txt, True, (235, 180, 70))
        sh = f.render(txt, True, (20, 20, 28))
        rect = img.get_rect(center=(WIDTH // 2, HEIGHT // 2 - 56))
        surface.blit(sh, rect.move(4, 4))
        surface.blit(img, rect)
        if ease > 0.7:
            draw_text(surface, "Hazır olun!", 30, WIDTH // 2, HEIGHT // 2 + 8,
                      WHITE, bold=True)
            head_col = (245, 200, 80) if self.next_level == 2 else (255, 150, 70)
            draw_text(surface, self.feat_head, 30, WIDTH // 2, HEIGHT // 2 + 58,
                      head_col, bold=True)
            draw_text(surface, self.feat_text, 26, WIDTH // 2, HEIGHT // 2 + 98,
                      WHITE, bold=True)


# ----------------------------------------------------------------------------
# 4b) Final siralama ekrani (3 seviyenin toplami + kazanan + konfeti)
# ----------------------------------------------------------------------------
class FinalRankingState(State):
    """3 seviyenin toplam puani hesaplanir, kazanan altin sef sapkasiyla aciklanir."""

    def __init__(self, game, names):
        super().__init__(game)
        totals = list(getattr(game, "totals", [0, 0]))
        if len(totals) < 2:
            totals = (totals + [0, 0])[:2]
        self.players = [
            {"name": names[0], "total": totals[0], "color": P1_COLOR},
            {"name": names[1], "total": totals[1], "color": P2_COLOR},
        ]
        self.ranking = sorted(self.players, key=lambda p: p["total"], reverse=True)
        self.winner = self.ranking[0]
        self.tie = self.ranking[0]["total"] == self.ranking[1]["total"]
        self.confetti = []
        self._burst = False
        # Alt sirada 3 buton: Tekrar Oyna | Skor & Rozetler | Çıkış
        self.replay_btn = Button("Tekrar Oyna", (WIDTH // 2 - 330, HEIGHT - 56),
                                 size=(290, 70), base_color=GREEN, font_size=30)
        self.badges_btn = Button("Skor & Rozetler", (WIDTH // 2, HEIGHT - 56),
                                 size=(320, 70), base_color=P2_COLOR, font_size=29)
        self.exit_btn = Button("Çıkış", (WIDTH // 2 + 330, HEIGHT - 56),
                               size=(290, 70), base_color=(180, 82, 70), font_size=30)

        # --- Mac sonucunu offline istatistige TEK kez kaydet ---
        # (Beraberlikte kaydedilmez; mukerrer kayit 'match_recorded' ile onlenir.)
        if not self.tie and not getattr(self.game, "match_recorded", False):
            try:
                from .player_stats import record_match_result
                record_match_result(self.winner["name"], self.ranking[1]["name"])
            except Exception as e:
                print(f"[score] mac kaydi atlandi: {e}")
        self.game.match_recorded = True

    def handle_event(self, event):
        if self.badges_btn.handle_event(event):
            self._open_score_badges()
        elif self.replay_btn.handle_event(event):
            self._replay()
        elif self.exit_btn.handle_event(event):
            pygame.event.post(pygame.event.Event(pygame.QUIT))
        elif event.type == pygame.KEYDOWN and event.key in (
                pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
            self._open_score_badges()

    def _open_score_badges(self):
        """Kazanan ekranindan SONRA araya eklenen 'Skor Tablosu & Rozetler'
        ekranini acar. DEVAM, eski final-sonrasi hedefe (Tekrar Oyna -> ana
        giris) gider; GERI bu kazanan ekranina doner.
        """
        from .score_badges_screen import ScoreBadgesScreen
        names = [self.players[0]["name"], self.players[1]["name"]]
        if self.tie:
            wn = ln = wscore = None
        else:
            wn = self.winner["name"]
            ln = self.ranking[1]["name"]
            wscore = self.winner["total"]
        genders = getattr(self.game, "genders", ("female", "male"))
        self.game.change(lambda: ScoreBadgesScreen(
            self.game, names[0], names[1],
            winner_name=wn, loser_name=ln, winner_score=wscore, genders=genders,
            on_back=lambda: self.game.change(
                lambda: FinalRankingState(self.game, names)),
            on_continue=self._replay,
        ))

    def _replay(self):
        # Oyun tamamen en basa doner (madde 33)
        self.game.totals = [0, 0]
        self.game.last_recipe = None
        self.game.change(lambda: StudioSplashState(self.game))

    def update(self, dt):
        super().update(dt)
        mp = pygame.mouse.get_pos()
        self.replay_btn.update(dt, mp)
        self.badges_btn.update(dt, mp)
        self.exit_btn.update(dt, mp)
        if self.t > 0.4 and not self._burst:    # kazanan aciklaninca konfeti (madde 31)
            self._burst = True
            self._spawn_confetti()
        for c in self.confetti:
            c["vy"] += 320 * dt
            c["x"] += c["vx"] * dt
            c["y"] += c["vy"] * dt
            c["rot"] += c["spin"] * dt
        self.confetti = [c for c in self.confetti if c["y"] < HEIGHT + 40]

    def _spawn_confetti(self):
        cols = [(235, 110, 90), (90, 160, 230), (245, 205, 70),
                (90, 190, 110), (150, 110, 210), (255, 255, 255)]
        for _ in range(170):
            spd = random.uniform(160, 540)
            ang = random.uniform(-math.pi, 0)   # yukari dogru
            self.confetti.append({
                "x": WIDTH // 2 + random.uniform(-70, 70), "y": 250,
                "vx": math.cos(ang) * spd * 0.7 + random.uniform(-120, 120),
                "vy": math.sin(ang) * spd,
                "rot": random.uniform(0, 6), "spin": random.uniform(-9, 9),
                "color": random.choice(cols),
                "w": random.randint(6, 12), "h": random.randint(9, 16),
            })

    def draw(self, surface):
        draw_vertical_gradient(surface, (0, 0, WIDTH, HEIGHT), (32, 28, 48), (16, 14, 26))
        draw_text(surface, "Final Sıralama", 64, WIDTH // 2, 54, WHITE, bold=True)
        draw_text(surface, "3 seviyenin toplam puanı", 24, WIDTH // 2, 98, LIGHT_GREY)

        # altin sef sapkasi + kazanan adi (madde 28-30)
        bob = int(math.sin(self.t * 2) * 6)
        self._draw_gold_hat(surface, WIDTH // 2, 234 + bob)
        if self.tie:
            draw_text(surface, "Berabere!", 46, WIDTH // 2, 360, YELLOW, bold=True)
        else:
            draw_text(surface, self.winner["name"], 46, WIDTH // 2, 360,
                      self.winner["color"], bold=True)
            draw_text(surface, "1. Şef!", 26, WIDTH // 2, 402, (245, 205, 90), bold=True)

        # iki oyuncunun toplam puani (cubuklar)
        mx = max(1, max(abs(p["total"]) for p in self.players))
        for i, p in enumerate(self.ranking):
            y = 452 + i * 66
            medal = (245, 205, 90) if i == 0 else GREY
            draw_text(surface, f"{i + 1}.", 34, 350, y + 22, medal, bold=True)
            draw_text(surface, p["name"], 28, 396, y, p["color"], center=False, bold=True)
            bar = pygame.Rect(396, y + 26, 470, 24)
            pygame.draw.rect(surface, (50, 52, 64), bar, border_radius=8)
            w = int(470 * max(0, p["total"]) / mx * min(1.0, self.t * 1.2))
            if w > 0:
                pygame.draw.rect(surface, p["color"], (396, y + 26, w, 24), border_radius=8)
            draw_text(surface, f"{p['total']} puan", 26, 905, y + 36, WHITE,
                      center=False, bold=True)

        # konfeti (en ustte)
        for c in self.confetti:
            srf = pygame.Surface((c["w"], c["h"]), pygame.SRCALPHA)
            srf.fill(c["color"])
            srf = pygame.transform.rotate(srf, math.degrees(c["rot"]))
            surface.blit(srf, srf.get_rect(center=(int(c["x"]), int(c["y"]))))

        self.replay_btn.draw(surface)
        self.badges_btn.draw(surface)
        self.exit_btn.draw(surface)

    def _draw_gold_hat(self, surface, cx, cy):
        """Altin sef sapkasi, uzerinde '1' (madde 28-29)."""
        gold, gold_d, gold_l = (245, 200, 80), (200, 156, 52), (255, 226, 132)
        pygame.draw.circle(surface, gold, (cx - 36, cy - 18), 32)
        pygame.draw.circle(surface, gold, (cx + 36, cy - 18), 32)
        pygame.draw.circle(surface, gold, (cx, cy - 46), 38)
        pygame.draw.circle(surface, gold_l, (cx - 12, cy - 52), 14)
        band = pygame.Rect(0, 0, 116, 50)
        band.center = (cx, cy + 10)
        pygame.draw.rect(surface, gold_d, band, border_radius=10)
        pygame.draw.rect(surface, gold, band.inflate(-8, -8), border_radius=8)
        draw_text(surface, "1", 54, cx, cy + 10, (96, 58, 16), bold=True)


# ----------------------------------------------------------------------------
# 5) Siralama (leaderboard) ekrani
# ----------------------------------------------------------------------------
class LeaderboardState(State):
    def __init__(self, game, results):
        super().__init__(game)
        self.ranking = sorted(results, key=lambda r: r["score"], reverse=True)
        self.max_score = max(1, max(r["score"] for r in results)) if results else 1
        self.replay_btn = Button("Tekrar Oyna", (WIDTH // 2, HEIGHT - 70),
                                 size=(300, 72), base_color=GREEN, font_size=34)

    def handle_event(self, event):
        if self.replay_btn.handle_event(event):
            self.game.change(lambda: WelcomeState(self.game))

    def update(self, dt):
        super().update(dt)
        self.replay_btn.update(dt, pygame.mouse.get_pos())

    def draw(self, surface):
        draw_vertical_gradient(surface, (0, 0, WIDTH, HEIGHT), (30, 35, 55), (18, 20, 32))
        draw_text(surface, "Sıralama", 70, WIDTH // 2, 70, WHITE, bold=True)

        winner = self.ranking[0]
        tie = len(self.ranking) > 1 and self.ranking[0]["score"] == self.ranking[1]["score"]
        msg = "Berabere!" if tie else f"Kazanan: {winner['name']} 🏆"
        draw_text(surface, msg, 40, WIDTH // 2, 130, YELLOW, bold=True)

        bar_x = 200
        bar_w_max = WIDTH - 480
        for i, res in enumerate(self.ranking):
            y = 230 + i * 130
            # sira numarasi madalyonu
            medal = [YELLOW, LIGHT_GREY, ORANGE][i] if i < 3 else GREY
            pygame.draw.circle(surface, medal, (bar_x - 60, y + 30), 34)
            draw_text(surface, f"{i + 1}", 44, bar_x - 60, y + 30, BLACK, bold=True)

            draw_text(surface, res["name"], 34, bar_x + 6, y - 6, res["color"],
                      center=False, bold=True)
            # animasyonlu skor cubugu
            grow = min(1.0, self.t * 1.2)
            target = max(0, res["score"]) / self.max_score
            w = int(bar_w_max * target * grow)
            bg = pygame.Rect(bar_x, y + 28, bar_w_max, 44)
            pygame.draw.rect(surface, (50, 52, 64), bg, border_radius=10)
            if w > 0:
                pygame.draw.rect(surface, res["color"],
                                 (bar_x, y + 28, w, 44), border_radius=10)
            draw_text(surface, f"{res['score']} puan", 30,
                      bar_x + bar_w_max + 80, y + 50, WHITE, bold=True)
            draw_text(surface, f"{len(res['served'])} servis", 22,
                      bar_x + 12, y + 50, WHITE, center=False)

        self.replay_btn.draw(surface)
