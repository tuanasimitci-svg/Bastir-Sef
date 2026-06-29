"""3. seviyeye ozel kaygan zemin: yag dokuntuleri.

Sik kullanilan rotalara 3 adet yag dokuntusu yerlesir. Uzerine basan oyuncu
gitmek istedigi yonun tersine 2 saniye savrulur. Dokuntuler oyun sirasinda
ansizin yer degistirir (madde 13-21).
"""

import math
import random

import pygame

from . import audio


OIL_COUNT = 5            # toplam yag dokuntusu (iki oyuncu icin ortak)
OIL_RADIUS = 38          # uzerine basma (savrulma tetikleme) yaricapi
RELOCATE = (4.5, 7.0)    # ansizin yer degistirme araligi (saniye)


# Sik kullanilan rota noktalari: ocak<->servis yollari ve merkez gecisi.
_CANDIDATES = [
    (320, 470), (320, 555), (440, 500),
    (640, 455), (560, 545), (720, 545),
    (960, 470), (960, 555), (840, 500),
    (500, 600), (780, 600), (640, 600),
]


class OilSystem:
    """Yag dokuntulerini olusturur, savrulmayi tetikler ve cizer."""

    def __init__(self, players):
        self.players = players
        self.spots = random.sample(_CANDIDATES, OIL_COUNT)
        self.timer = random.uniform(*RELOCATE)
        self.anim = 0.0

    def _relocate(self):
        # Oyuncunun tam dibinde belirip aninda savurmamaya calis.
        for _ in range(8):
            spots = random.sample(_CANDIDATES, OIL_COUNT)
            ok = all(all(math.hypot(p.x - x, p.y - y) > 70 for p in self.players)
                     for (x, y) in spots)
            if ok:
                self.spots = spots
                return
        self.spots = random.sample(_CANDIDATES, OIL_COUNT)

    def update(self, dt):
        self.anim += dt
        self.timer -= dt
        if self.timer <= 0:
            self._relocate()                    # ansizin yer degistir (madde 20)
            self.timer = random.uniform(*RELOCATE)
        # oyuncu yag uzerinde mi? (iki oyuncu da etkilenir - madde 16)
        for p in self.players:
            if p.block_timer > 0 or p.slip_timer > 0:
                continue
            for (x, y) in self.spots:
                if math.hypot(p.x - x, p.y - y) <= OIL_RADIUS:
                    if p.start_slip():        # yeni savrulma basladiysa kayma sesi
                        audio.play("slip")
                    break

    def draw(self, surface):
        for i, (x, y) in enumerate(self.spots):
            self._draw_oil(surface, x, y, i)

    def _draw_oil(self, surface, x, y, i):
        """Tema uyumlu, zeminde belli olan parlak yag birikintisi."""
        pulse = 1.0 + 0.05 * math.sin(self.anim * 3 + i * 1.3)
        rx, ry = int(42 * pulse), int(25 * pulse)
        pad = 24
        s = pygame.Surface((rx * 2 + pad * 2, ry * 2 + pad * 2), pygame.SRCALPHA)
        cx, cy = rx + pad, ry + pad
        # organik birikinti (birkac elips, koyu amber)
        for dx, dy, sx, sy in [(-14, 5, rx // 2, ry // 2), (16, -4, rx // 2, ry // 3),
                               (8, 9, rx // 3, ry // 3)]:
            pygame.draw.ellipse(s, (46, 33, 14, 150),
                                (cx + dx - sx, cy + dy - sy, sx * 2, sy * 2))
        pygame.draw.ellipse(s, (66, 48, 20, 210), (cx - rx, cy - ry, rx * 2, ry * 2))
        pygame.draw.ellipse(s, (104, 78, 34, 230), (cx - rx, cy - ry, rx * 2, ry * 2), 3)
        # parlak sari yansima (yag oldugu belli olsun)
        pygame.draw.ellipse(s, (235, 205, 120, 170),
                            (cx - rx // 2, cy - ry // 2, rx // 2, ry // 3))
        pygame.draw.ellipse(s, (255, 240, 190, 130),
                            (cx + 4, cy + 2, rx // 4, ry // 4))
        surface.blit(s, (x - cx, y - cy))
        # kucuk 'kaygan' uyari isareti (sari)
        wob = int(math.sin(self.anim * 4 + i) * 2)
        pygame.draw.line(surface, (250, 220, 90), (x - 7, y - ry - 8 + wob),
                         (x + 7, y - ry - 8 + wob), 3)
        pygame.draw.line(surface, (250, 220, 90), (x, y - ry - 14 + wob),
                         (x, y - ry - 5 + wob), 3)
