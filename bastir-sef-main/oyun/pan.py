"""2. seviyeye ozel 'tava' mekanigi.

Ortak alanda bir tava masasi bulunur. Oyuncular market etkilesim tusuyla tavayi
alir; tekrar basinca tavayi rakibe firlatir. Carpan rakip 3 saniye bloke olur.
Tava masaya doner; atan oyuncu, rakip tavayi en az bir kez alana kadar tekrar
kullanamaz. Bu sistem yalnizca 2. seviyede aktiftir.
"""

import math
import pygame

from .settings import get_font, WHITE
from . import audio


PAN_BLOCK_TIME = 3.0     # bloke suresi (saniye)
PAN_SPEED = 760          # firlatilan tavanin hizi (px/sn)
PAN_HIT_RADIUS = 30      # carpma mesafesi
PICK_RADIUS = 74         # tava masasindan alma mesafesi


def draw_pan(surface, cx, cy, angle=0.0, scale=1.0):
    """Basit ama temaya uygun bir tava cizer (kafa + sap), istege bagli donus."""
    cx, cy = int(cx), int(cy)
    r = max(6, int(20 * scale))
    handle_len = int(30 * scale)
    # sap (kafanin kenarindan disa dogru)
    ex = cx + math.cos(angle) * r
    ey = cy + math.sin(angle) * r
    hx = cx + math.cos(angle) * (r + handle_len)
    hy = cy + math.sin(angle) * (r + handle_len)
    pygame.draw.line(surface, (70, 50, 38), (ex, ey), (hx, hy), max(4, int(8 * scale)))
    pygame.draw.circle(surface, (40, 25, 18), (int(hx), int(hy)), max(3, int(5 * scale)))
    # tava kafasi
    pygame.draw.circle(surface, (44, 44, 52), (cx, cy), r)
    pygame.draw.circle(surface, (72, 72, 84), (cx, cy), r, max(2, int(3 * scale)))
    pygame.draw.circle(surface, (95, 95, 108),
                       (int(cx - r * 0.3), int(cy - r * 0.3)), max(2, int(r * 0.32)))


class Pan:
    """Tava nesnesi. players = [p0, p1] (sol/sag oyuncu)."""

    def __init__(self, players, table_pos):
        self.players = players
        self.table_pos = table_pos
        self.state = "table"        # "table" | "carried" | "flying"
        self.carrier = None         # tasiyan oyuncu indeksi
        self.target = None          # ucusta hedef oyuncu indeksi
        self.thrower = None         # firlatan oyuncu (ucus sirasinda)
        self.locked = None          # bu oyuncu rakip alana kadar tekrar alamaz
        self.pos = [table_pos[0], table_pos[1]]
        self.spin = 0.0
        self.bob = 0.0

    # --- durum/etkilesim ---
    def near_table(self, player, radius=PICK_RADIUS):
        return math.hypot(player.x - self.table_pos[0],
                          player.y - self.table_pos[1]) <= radius

    def can_pick(self, idx):
        """Masadaki tavayi bu oyuncu alabilir mi? (atan, rakip alana kadar bekler)"""
        return self.state == "table" and idx != self.locked

    def pickup(self, idx):
        self.carrier = idx
        self.state = "carried"
        self.locked = None          # izinli oyuncu aldi -> kilit kalkar (madde 19)
        self.players[idx].carrying_pan = True

    def throw(self):
        if self.state != "carried" or self.carrier is None:
            return
        idx = self.carrier
        self.players[idx].carrying_pan = False
        self.thrower = idx
        self.target = 1 - idx
        p = self.players[idx]
        self.pos = [p.x, p.y - 28]
        self.carrier = None
        self.state = "flying"

    # --- guncelleme ---
    def update(self, dt):
        self.bob += dt
        if self.state != "flying":
            return
        self.spin += dt * 16
        tp = self.players[self.target]
        dx, dy = tp.x - self.pos[0], tp.y - self.pos[1]
        dist = math.hypot(dx, dy)
        if dist <= PAN_HIT_RADIUS or dist < 1:
            # rakibe carpti -> 3 sn bloke; tava masaya doner
            audio.play("panhit")            # tava ile vurma sesi
            tp.block_timer = PAN_BLOCK_TIME
            self.state = "table"
            self.pos = [self.table_pos[0], self.table_pos[1]]
            self.locked = self.thrower      # atan, rakip alana kadar bekler (madde 18)
            self.thrower = None
            self.target = None
            return
        self.pos[0] += dx / dist * PAN_SPEED * dt
        self.pos[1] += dy / dist * PAN_SPEED * dt

    # --- cizim ---
    def draw_table(self, surface):
        """Ortak tava masasi (ve uzerinde tava, sadece masadayken)."""
        tx, ty = self.table_pos
        table = pygame.Rect(tx - 46, ty - 16, 92, 46)
        pygame.draw.rect(surface, (150, 100, 60), table, border_radius=10)
        pygame.draw.rect(surface, (110, 72, 42), table, 4, border_radius=10)
        lbl = get_font(18, True).render("TAVA", True, WHITE)
        surface.blit(lbl, lbl.get_rect(center=(tx, ty - 28)))
        if self.state == "table":
            bob = math.sin(self.bob * 3) * 2
            draw_pan(surface, tx, ty + 2 + bob, angle=-0.5, scale=1.0)

    def draw_overlay(self, surface):
        """Tasinan tava (oyuncunun yaninda) ve ucan tava (animasyonlu)."""
        if self.state == "carried":
            p = self.players[self.carrier]
            draw_pan(surface, p.x + 24, p.y - 50, angle=-0.6, scale=0.85)
        elif self.state == "flying":
            draw_pan(surface, self.pos[0], self.pos[1], angle=self.spin, scale=1.05)
