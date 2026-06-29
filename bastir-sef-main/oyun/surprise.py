"""Surpriz Kutu Sistemi (tum seviyeler).

Oyun sirasinda rastgele bir anda ortak alana animasyonlu tek bir kapali surpriz
kutu iner. Icinde o tarifin surpriz malzemelerinden rastgele biri bulunur.
Etkilesim tusuyla acan ilk oyuncu urunu eline alir; kutu kaybolur (tek kullanim).
Urun normal puanlamayi etkilemez; servis edilince sefin ozel puanini uygular.
"""

import math
import random

import pygame

from .settings import get_font
from .recipes import SURPRISE_PAIRS
from .kitchen import draw_surprise_item


# Ortak alanda kutunun inebilecegi aday konumlar (her oyunda biri rastgele secilir)
_SPOTS = [
    (520, 372), (760, 372), (520, 456), (760, 456),
    (560, 300), (720, 300), (640, 256),
]


class SurpriseBoxSystem:
    """Tek kullanimlik surpriz kutu: rastgele anda iner, acilinca urun verir."""

    DROP_TIME = 0.6

    def __init__(self, recipe_name, players, level_time):
        self.players = players
        pair = SURPRISE_PAIRS.get(recipe_name)
        self.active = pair is not None
        self.item = random.choice(list(pair)) if pair else None   # icindeki urun rastgele
        self.x, self.y = random.choice(_SPOTS)                    # konum her oyunda farkli
        self.opened = False
        self.opened_by = None     # kutuyu acan oyuncu (video yazisi icin)
        self.spawned = False
        self.t = 0.0
        self.drop_t = 0.0
        self.anim = 0.0
        # Oyun ortasinda, rastgele bir anda belirir (oyun basinda olmak zorunda degil)
        hi = max(7.0, min(level_time * 0.5, 22.0))
        self.spawn_at = random.uniform(4.0, hi)

    def update(self, dt):
        if not self.active:
            return
        self.t += dt
        self.anim += dt
        if not self.spawned and self.t >= self.spawn_at:
            self.spawned = True
        if self.spawned and not self.opened:
            self.drop_t = min(self.DROP_TIME + 1.0, self.drop_t + dt)

    @property
    def landed(self):
        return self.spawned and not self.opened and self.drop_t >= self.DROP_TIME

    def near(self, player, radius=72):
        return self.landed and math.hypot(player.x - self.x, player.y - self.y) <= radius

    def open(self, player):
        """Acan ILK oyuncu urunu alir; kutu kaybolur. Basari -> urun adi."""
        if not self.landed or player.surprise_held is not None:
            return None
        self.opened = True
        self.opened_by = player
        player.surprise_held = self.item
        return self.item

    # --- cizim ---
    def _render_y(self):
        p = min(1.0, self.drop_t / self.DROP_TIME)
        ease = 1 - (1 - p) ** 3
        if p >= 1.0:
            return self.y + math.sin(self.anim * 3) * 3      # hafif salinim
        return self.y - (1 - ease) * 470                     # yukaridan dususu

    def draw(self, surface):
        if not self.active or not self.spawned or self.opened:
            return
        ry = int(self._render_y())
        prog = min(1.0, self.drop_t / self.DROP_TIME)
        # golge (yere yaklastikca buyur)
        sw = int(34 + 22 * prog)
        sh = pygame.Surface((sw * 2, 22), pygame.SRCALPHA)
        pygame.draw.ellipse(sh, (0, 0, 0, int(40 + 60 * prog)), sh.get_rect())
        surface.blit(sh, (self.x - sw, self.y + 18))
        self._draw_box(surface, self.x, ry)
        # 'Aç' ipucu (yakindaki oyuncuya)
        if self.landed:
            for pl in self.players:
                if math.hypot(pl.x - self.x, pl.y - self.y) <= 72:
                    key = {pygame.K_e: "E", pygame.K_RSHIFT: "Shift"}.get(
                        pl.controls["interact"], "")
                    img = get_font(18, True).render(f"[{key}] Sürpriz Aç", True, (40, 40, 50))
                    r = img.get_rect(center=(int(pl.x), int(pl.y) - 74))
                    bg = r.inflate(14, 9)
                    pygame.draw.rect(surface, (250, 215, 90), bg, border_radius=7)
                    pygame.draw.rect(surface, (40, 40, 50), bg, 2, border_radius=7)
                    surface.blit(img, r)
                    break

    def _draw_box(self, surface, cx, cy):
        """Temaya uygun ahsap surpriz kutu + altin kurdele + parildayan '?'."""
        w, h = 56, 50
        body = pygame.Rect(0, 0, w, h)
        body.center = (cx, cy)
        pygame.draw.rect(surface, (152, 102, 60), body, border_radius=8)
        pygame.draw.rect(surface, (110, 72, 42), body, 4, border_radius=8)
        # kapak
        lid = pygame.Rect(0, 0, w + 8, 16)
        lid.midbottom = (cx, body.top + 6)
        pygame.draw.rect(surface, (170, 118, 72), lid, border_radius=6)
        pygame.draw.rect(surface, (110, 72, 42), lid, 3, border_radius=6)
        # altin kurdele (hac)
        pygame.draw.rect(surface, (245, 205, 90), (cx - 5, body.top, 10, h))
        pygame.draw.rect(surface, (245, 205, 90), (body.left, cy - 5, w, 10))
        pygame.draw.circle(surface, (250, 222, 120), (cx, body.top + 2), 7)
        # parildayan '?'
        glow = (255, 240, 175) if int(self.anim * 4) % 2 == 0 else (250, 220, 120)
        q = get_font(30, True).render("?", True, glow)
        surface.blit(q, q.get_rect(center=(cx, cy + 3)))
        # inis pariltisi (kisa sure)
        if self.DROP_TIME <= self.drop_t < self.DROP_TIME + 0.35:
            rr = int((self.drop_t - self.DROP_TIME) * 150) + 14
            for i in range(8):
                ang = i * math.tau / 8
                px = cx + int(math.cos(ang) * rr)
                py = cy + int(math.sin(ang) * rr)
                pygame.draw.circle(surface, (255, 240, 170), (px, py), 3)
