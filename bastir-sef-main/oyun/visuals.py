"""Hafif, oyun mekaniginden bagimsiz gorsel efekt yardimcilari.

Bu modul sadece cizim degerlerini (alpha, olcek, renk ve konum) uretir. Oyun
state'lerini, puanlamayi veya input akisini degistirmez; bu sayede efektler
kapatilsa bile oynanis birebir ayni kalir.
"""

import math

import pygame


def clamp01(value):
    return max(0.0, min(1.0, value))


def lerp(start, end, amount):
    return start + (end - start) * clamp01(amount)


def ease_out_cubic(value):
    value = clamp01(value)
    return 1.0 - (1.0 - value) ** 3


def ease_in_out_cubic(value):
    value = clamp01(value)
    if value < 0.5:
        return 4.0 * value ** 3
    return 1.0 - ((-2.0 * value + 2.0) ** 3) / 2.0


def ease_out_back(value, overshoot=1.35):
    """Kontrollu, kucuk bir tasma ile yumusak pop/bounce egirisi."""
    value = clamp01(value)
    c3 = overshoot + 1.0
    return 1.0 + c3 * (value - 1.0) ** 3 + overshoot * (value - 1.0) ** 2


def damp(current, target, speed, dt):
    """FPS'ten bagimsiz, hedefe dogru yumusak yaklasim."""
    return lerp(current, target, 1.0 - math.exp(-max(0.0, speed) * dt))


class VisualValue:
    """Hover/focus gibi gorsel durumlar icin tek degerli yumusatici."""

    def __init__(self, value=0.0, speed=12.0):
        self.value = float(value)
        self.speed = float(speed)

    def update(self, target, dt):
        self.value = damp(self.value, float(target), self.speed, dt)
        return self.value


def blit_scaled_center(surface, image, center, scale=1.0, alpha=255,
                       smooth=True):
    """Bir yuzeyi merkezini koruyarak olcekler ve alpha ile cizer."""
    scale = max(0.01, scale)
    size = (max(1, int(image.get_width() * scale)),
            max(1, int(image.get_height() * scale)))
    transform = pygame.transform.smoothscale if smooth else pygame.transform.scale
    shown = transform(image, size)
    if alpha < 255:
        shown.set_alpha(max(0, min(255, int(alpha))))
    surface.blit(shown, shown.get_rect(center=center))
    return shown.get_rect(center=center)


def draw_shimmer(surface, rect, t, color=(255, 230, 150), alpha=42,
                 period=3.2, width=54):
    """Verilen dikdortgen uzerinden gecen nazik, diyagonal isik bandi."""
    rect = pygame.Rect(rect)
    if rect.width <= 0 or rect.height <= 0:
        return
    phase = (t % period) / period
    x = int(-width * 2 + phase * (rect.width + width * 4))
    layer = pygame.Surface(rect.size, pygame.SRCALPHA)
    points = [(x - width, rect.height), (x, 0),
              (x + width, 0), (x, rect.height)]
    pygame.draw.polygon(layer, (*color, alpha), points)
    # Normal alpha harmanlama kullanilir; ADD, dusuk alpha degerlerinde bile
    # acik renkleri fazla patlatip beyaz bir serit olusturabilir.
    surface.blit(layer, rect.topleft)


_GLOW_CACHE = {}
_VIGNETTE_CACHE = {}


def _radial_glow(radius, color):
    key = (int(radius), tuple(color))
    if key in _GLOW_CACHE:
        return _GLOW_CACHE[key]
    radius = max(8, int(radius))
    glow = pygame.Surface((radius * 2, radius * 2), pygame.SRCALPHA)
    # Az sayida buyuk daire, tam ekranda her kare gradient hesaplamaktan ucuzdur.
    for step in range(12, 0, -1):
        ratio = step / 12.0
        r = max(1, int(radius * ratio))
        a = int(3 + 13 * (1.0 - ratio) ** 1.7)
        pygame.draw.circle(glow, (*color, a), (radius, radius), r)
    _GLOW_CACHE[key] = glow
    return glow


def _vignette(size, strength):
    key = (tuple(size), int(strength))
    if key in _VIGNETTE_CACHE:
        return _VIGNETTE_CACHE[key]
    w, h = size
    layer = pygame.Surface((w, h), pygame.SRCALPHA)
    depth = max(1, min(90, min(w, h) // 7))
    for i in range(depth):
        p = 1.0 - i / depth
        a = max(1, int(strength * p * p / 9))
        pygame.draw.rect(layer, (5, 5, 12, a), (i, i, w - i * 2, h - i * 2), 2)
    _VIGNETTE_CACHE[key] = layer
    return layer


def draw_atmosphere(surface, lights=(), t=0.0, ambient_alpha=24,
                    vignette_strength=42):
    """Sahneye ucuz, web-dostu ortam tonu ve sicak 2D isiklar ekler.

    lights: (x, y, radius, rgb, intensity) kayitlari. Isiklar yalnizca son
    render'a eklenir; collision veya oynanis verisine dokunmaz.
    """
    if ambient_alpha > 0:
        ambient = pygame.Surface(surface.get_size(), pygame.SRCALPHA)
        ambient.fill((10, 12, 24, int(ambient_alpha)))
        surface.blit(ambient, (0, 0))
    for x, y, radius, color, intensity in lights:
        pulse = 1.0 + 0.025 * math.sin(t * 4.2 + x * 0.01)
        glow = _radial_glow(int(radius * pulse), color)
        if intensity != 1.0:
            glow = glow.copy()
            glow.set_alpha(max(0, min(255, int(255 * intensity))))
        # Dusuk alpha ile normal harmanlama daha dogal, yumusak bir sicaklik
        # verir ve pixel-art renklerini beyaza dogru yikamaz.
        surface.blit(glow, glow.get_rect(center=(int(x), int(y))))
    if vignette_strength > 0:
        surface.blit(_vignette(surface.get_size(), vignette_strength), (0, 0))


def draw_cinematic_bars(surface, amount=1.0, height=34, color=(7, 7, 10)):
    """Sinematik ekranlar icin yumusak acilan ust/alt serit."""
    h = max(0, int(height * clamp01(amount)))
    if h:
        pygame.draw.rect(surface, color, (0, 0, surface.get_width(), h))
        pygame.draw.rect(surface, color,
                         (0, surface.get_height() - h, surface.get_width(), h))
