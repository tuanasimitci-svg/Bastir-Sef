"""UI bilesenleri: buton, metin girisi, gecis (transition) animasyonu ve cizim yardimcilari."""

import math
import pygame

from .settings import (
    WIDTH, HEIGHT, WHITE, BLACK, DARK, GREY, LIGHT_GREY, get_font,
)
from . import audio
from .visuals import VisualValue, ease_in_out_cubic


def draw_text(surface, text, size, x, y, color=WHITE, center=True, bold=False):
    """Yardimci metin cizimi. Konumu dondurur."""
    font = get_font(size, bold)
    # Kucuk metinlerde anti-alias kapali: pixel-art sahnede gri/bulanik kenar
    # yerine tek piksellik, yuksek kontrastli harfler uretilir.
    img = font.render(text, size >= 30, color)
    rect = img.get_rect()
    if center:
        rect.center = (x, y)
    else:
        rect.topleft = (x, y)
    # Kucuk ve kalin UI metinlerine 1 px koyu kontur: hareketli/renkli
    # zeminlerde harflerin kenari kaybolmaz, 1280x720 olcekte daha net okunur.
    if size < 30 and bold:
        outline = font.render(text, False, (12, 12, 18))
        for ox, oy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            surface.blit(outline, rect.move(ox, oy))
    surface.blit(img, rect)
    return rect


def draw_round_rect(surface, rect, color, radius=12, width=0):
    pygame.draw.rect(surface, color, rect, width, border_radius=radius)


class Button:
    """Animasyonlu, hover efektli buton."""

    def __init__(self, text, center, size=(280, 70), base_color=(235, 110, 90),
                 font_size=36):
        self.text = text
        self.rect = pygame.Rect(0, 0, *size)
        self.rect.center = center
        self.base_color = base_color
        self.font_size = font_size
        self.hover = False
        self._t = 0.0
        self._hover_fx = VisualValue(0.0, speed=14.0)
        self._press_fx = VisualValue(0.0, speed=18.0)
        self._pressed = False
        self.enabled = True

    def update(self, dt, mouse_pos):
        self.hover = self.enabled and self.rect.collidepoint(mouse_pos)
        self._t += dt
        self._hover_fx.update(1.0 if self.hover else 0.0, dt)
        self._press_fx.update(1.0 if self._pressed else 0.0, dt)
        # Tiklama izi yalnizca gorseldir; input sonucu ayni karede donmeye devam eder.
        self._pressed = False

    def handle_event(self, event):
        """Tikla -> True dondurur."""
        if not self.enabled:
            return False
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self.rect.collidepoint(event.pos):
                self._pressed = True
                self._press_fx.value = 1.0
                audio.play("button")
                return True
        return False

    def draw(self, surface):
        # Hover ve tiklama gecisleri FPS'ten bagimsiz yumusak degerlerle akar.
        hover = self._hover_fx.value
        press = self._press_fx.value
        breathe = math.sin(self._t * 4.5) * 0.006 * hover
        scale = 1.0 + 0.035 * hover + breathe - 0.025 * press
        w = int(self.rect.width * scale)
        h = int(self.rect.height * scale)
        r = pygame.Rect(0, 0, w, h)
        r.center = self.rect.center

        col = self.base_color
        if not self.enabled:
            col = GREY
        elif hover > 0:
            col = tuple(min(255, int(c + 28 * hover)) for c in self.base_color)

        # golge
        shadow = pygame.Surface((r.width + 20, r.height + 22), pygame.SRCALPHA)
        pygame.draw.rect(shadow, (0, 0, 0, int(76 - 16 * hover)),
                         (10, 10, r.width, r.height), border_radius=16)
        surface.blit(shadow, (r.x - 10, r.y - 4 + int(press * 3)))
        draw_round_rect(surface, r, col, radius=16)
        draw_round_rect(surface, r, tuple(max(0, c - 50) for c in col), radius=16, width=3)
        if hover > 0.01:
            hi = tuple(min(255, int(c + 54 * hover)) for c in col)
            pygame.draw.line(surface, hi, (r.left + 18, r.top + 7),
                             (r.right - 18, r.top + 7), 2)
        draw_text(surface, self.text, self.font_size, r.centerx, r.centery,
                  WHITE if self.enabled else LIGHT_GREY, bold=True)


class TextInput:
    """Tek satirli metin giris kutusu (oyuncu adi icin)."""

    def __init__(self, center, size=(420, 64), placeholder="", max_len=14,
                 accent=(235, 110, 90)):
        self.rect = pygame.Rect(0, 0, *size)
        self.rect.center = center
        self.text = ""
        self.placeholder = placeholder
        self.max_len = max_len
        self.active = False
        self.accent = accent
        self._caret = 0.0
        self._focus_fx = VisualValue(0.0, speed=12.0)

    def handle_event(self, event):
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            self.active = self.rect.collidepoint(event.pos)
        elif event.type == pygame.KEYDOWN and self.active:
            if event.key == pygame.K_BACKSPACE:
                self.text = self.text[:-1]
            elif event.key in (pygame.K_RETURN, pygame.K_TAB):
                self.active = False
            elif event.unicode and event.unicode.isprintable():
                if len(self.text) < self.max_len:
                    self.text += event.unicode

    def update(self, dt):
        self._caret += dt
        self._focus_fx.update(1.0 if self.active else 0.0, dt)

    def draw(self, surface):
        bg = (255, 255, 255)
        draw_round_rect(surface, self.rect, bg, radius=12)
        focus = self._focus_fx.value
        border = tuple(int(GREY[i] + (self.accent[i] - GREY[i]) * focus)
                       for i in range(3))
        if focus > 0.01:
            glow = pygame.Surface((self.rect.width + 18, self.rect.height + 18),
                                  pygame.SRCALPHA)
            pygame.draw.rect(glow, (*self.accent, int(44 * focus)), glow.get_rect(),
                             5, border_radius=17)
            surface.blit(glow, (self.rect.x - 9, self.rect.y - 9))
        draw_round_rect(surface, self.rect, border, radius=12, width=3)

        show = self.text if self.text else self.placeholder
        color = (40, 40, 50) if self.text else (160, 160, 170)
        img = get_font(34).render(show, True, color)
        surface.blit(img, (self.rect.x + 16, self.rect.centery - img.get_height() // 2))

        # imlec
        if self.active and int(self._caret * 2) % 2 == 0:
            tw = get_font(34).size(self.text)[0]
            cx = self.rect.x + 16 + tw + 2
            pygame.draw.line(surface, (40, 40, 50),
                             (cx, self.rect.y + 14), (cx, self.rect.bottom - 14), 2)


class Transition:
    """Ekranlar arasi siyah perde gecis animasyonu (fade out -> fade in)."""

    IDLE, OUT, IN = 0, 1, 2

    def __init__(self, duration=0.45):
        self.duration = duration
        self.state = self.IDLE
        self.t = 0.0
        self._callback = None
        self.surface = pygame.Surface((WIDTH, HEIGHT))
        self.surface.fill(BLACK)

    def start(self, callback):
        """Gecisi baslatir; perde kapaninca callback cagrilir."""
        if self.state != self.IDLE:
            return
        self.state = self.OUT
        self.t = 0.0
        self._callback = callback

    @property
    def busy(self):
        return self.state != self.IDLE

    def update(self, dt):
        if self.state == self.IDLE:
            return
        self.t += dt
        if self.state == self.OUT and self.t >= self.duration:
            # perde tamamen kapali -> ekrani degistir
            if self._callback:
                self._callback()
                self._callback = None
            self.state = self.IN
            self.t = 0.0
        elif self.state == self.IN and self.t >= self.duration:
            self.state = self.IDLE
            self.t = 0.0

    def draw(self, surface):
        if self.state == self.IDLE:
            return
        p = ease_in_out_cubic(min(1.0, self.t / self.duration))
        if self.state == self.OUT:
            alpha = int(255 * p)
        else:  # IN
            alpha = int(255 * (1 - p))
        self.surface.set_alpha(alpha)
        surface.blit(self.surface, (0, 0))
        # Perde kapanirken kisa sinematik bant; state degisim zamanini etkilemez.
        band = int(20 * (alpha / 255.0))
        if band:
            pygame.draw.rect(surface, BLACK, (0, 0, WIDTH, band))
            pygame.draw.rect(surface, BLACK, (0, HEIGHT - band, WIDTH, band))


class AudioControls:
    """Her ekranda sag-ust kosede duran ses kontrolleri.

    Iki kucuk buton: SES KAPATMA (mute, ac/kapa) ve SES AZALTMA (her basista bir
    kademe kisar; en altta tek basista tekrar tam sese doner). Tum ekranlarda
    ayni yerde durur ve oyun yoneticisi (Game) tarafindan cizilip islenir.
    """

    SIZE = 38
    GAP = 8

    def __init__(self):
        x2 = WIDTH - 10 - self.SIZE                 # en sagdaki buton (mute)
        x1 = x2 - self.GAP - self.SIZE              # solundaki buton (azalt)
        y = 8
        self.vol_btn = pygame.Rect(x1, y, self.SIZE, self.SIZE)
        self.mute_btn = pygame.Rect(x2, y, self.SIZE, self.SIZE)

    def set_position(self, x_right, y_top):
        """Butonlari verilen sag-ust kosesine yerlestirir (mute en sagda)."""
        self.mute_btn = pygame.Rect(x_right - self.SIZE, y_top, self.SIZE, self.SIZE)
        self.vol_btn = pygame.Rect(self.mute_btn.left - self.GAP - self.SIZE, y_top,
                                   self.SIZE, self.SIZE)

    def handle_event(self, event):
        """Bir butona tiklandiysa ilgili islemi yapar ve True dondurur."""
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self.mute_btn.collidepoint(event.pos):
                audio.toggle_mute()
                return True
            if self.vol_btn.collidepoint(event.pos):
                audio.volume_down()
                return True
        return False

    def _panel(self, surface, rect, mp):
        hover = rect.collidepoint(mp)
        sh = pygame.Surface((rect.width, rect.height), pygame.SRCALPHA)
        pygame.draw.rect(sh, (0, 0, 0, 90), sh.get_rect().move(0, 0), border_radius=10)
        surface.blit(sh, (rect.x, rect.y + 3))
        pygame.draw.rect(surface, (52, 56, 70) if hover else (34, 36, 48), rect,
                         border_radius=10)
        pygame.draw.rect(surface, (232, 180, 80) if hover else (96, 100, 116), rect,
                         2, border_radius=10)
        return hover

    def _speaker(self, surface, cx, cy, waves, muted, color):
        # hoparlor govdesi + konisi
        pygame.draw.rect(surface, color, (cx - 10, cy - 5, 6, 10))
        pygame.draw.polygon(surface, color,
                            [(cx - 4, cy - 5), (cx + 1, cy - 10),
                             (cx + 1, cy + 10), (cx - 4, cy + 5)])
        if muted:
            pygame.draw.line(surface, (232, 72, 60), (cx + 4, cy - 9),
                             (cx + 14, cy + 9), 3)
        else:
            for i in range(waves):
                r = 5 + i * 4
                pygame.draw.arc(surface, color,
                                pygame.Rect(cx + 1 - r, cy - r, r * 2, r * 2),
                                -0.6, 0.6, 2)

    def draw(self, surface):
        mp = pygame.mouse.get_pos()
        muted = audio.is_muted()
        vol = audio.get_volume()

        # 1) SES AZALTMA butonu: mevcut seviyeye gore dalga + '-' isareti
        self._panel(surface, self.vol_btn, mp)
        r = self.vol_btn
        waves = 0 if (muted or vol <= 0.01) else max(1, int(round(vol * 3)))
        self._speaker(surface, r.centerx - 1, r.centery - 2, waves, False,
                      (236, 238, 245))
        # alt kenarda seviye cubugu (0-1 dolu)
        bar = pygame.Rect(r.left + 7, r.bottom - 8, r.width - 14, 3)
        pygame.draw.rect(surface, (70, 74, 88), bar, border_radius=2)
        fillw = int(bar.width * (0 if muted else vol))
        if fillw > 0:
            pygame.draw.rect(surface, (232, 180, 80),
                             (bar.x, bar.y, fillw, bar.height), border_radius=2)
        # '-' rozeti (sag ust)
        pygame.draw.line(surface, (236, 238, 245), (r.right - 13, r.top + 9),
                         (r.right - 6, r.top + 9), 2)

        # 2) SES KAPATMA butonu: mute durumunda kirmizi cizgi
        self._panel(surface, self.mute_btn, mp)
        r = self.mute_btn
        self._speaker(surface, r.centerx - 1, r.centery, 0 if muted else 3, muted,
                      (236, 238, 245) if not muted else (236, 200, 200))


def draw_vertical_gradient(surface, rect, top_color, bottom_color):
    """Dikey degrade arka plan cizer."""
    x, y, w, h = rect
    for i in range(h):
        ratio = i / max(1, h - 1)
        col = tuple(int(top_color[c] + (bottom_color[c] - top_color[c]) * ratio)
                    for c in range(3))
        pygame.draw.line(surface, col, (x, y + i), (x + w, y + i))
