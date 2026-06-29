"""Mutfak Yarışı — giriş noktası.

Hem masaüstünde (python main.py) hem de pygbag ile web tarayıcısında çalışır.
Pygbag, ana döngünün asenkron olmasını ve her karede `await asyncio.sleep(0)`
çağrılmasını gerektirir; bu dosya bu kurala uyacak şekilde yazılmıştır.
"""

import asyncio
import pygame

from oyun.settings import WIDTH, HEIGHT, FPS, TITLE
from oyun.ui import Transition
from oyun.states import StudioSplashState
from oyun.gamepad import GamepadManager


class Game:
    """Ekranlar (state) arasinda gecisi yoneten ana yonetici."""

    def __init__(self, screen):
        self.screen = screen
        self.transition = Transition(duration=0.45)
        # Oyun kolu (gamepad) yoneticisi: tum ekranlar boyunca yasar. Kol takili
        # degilse pasif kalir; oyun klavyeyle aynen calisir.
        self.gamepad = GamepadManager()
        # Ana giristen once stüdyo acilis animasyonu (Kahke Games)
        self.state = StudioSplashState(self)

    def change(self, factory):
        """Animasyonlu gecisle yeni bir state'e gecer.

        factory: yeni state ornegini olusturan fonksiyon (perde kapaninca cagrilir).
        """
        self.transition.start(lambda: setattr(self, "state", factory()))

    def handle_event(self, event):
        # Kol tak/cikar olaylari her zaman islenir (gecis sirasinda dahi)
        self.gamepad.handle_event(event)
        # Gecis sirasinda girisleri yok say (cift tiklamayi onler)
        if self.transition.busy:
            return
        self.state.handle_event(event)

    def update(self, dt):
        self.transition.update(dt)
        self.state.update(dt)

    def draw(self):
        self.state.draw(self.screen)
        self.transition.draw(self.screen)


async def main():
    pygame.init()
    # Ses efektlerini hazirla (masaustu). Mixer baslatilamazsa (or. web) ses
    # sistemi kendini kapatir ve oyun sessiz calismaya devam eder.
    try:
        from oyun import audio
        audio.init()
        audio.start_music()      # arka plan muzigi (akis halinde, kisik)
    except Exception:
        pass

    # Tam ekran baslat: SCALED ile oyun mantiksal 1280x720'de cizilir, ekran
    # cozunurlugune en-boy orani korunarak olceklenir (fare konumlari da otomatik
    # cevrildigi icin butonlar dogru calisir). Tam ekran acilamazsa pencereye duser.
    try:
        screen = pygame.display.set_mode((WIDTH, HEIGHT),
                                         pygame.FULLSCREEN | pygame.SCALED)
    except Exception:
        screen = pygame.display.set_mode((WIDTH, HEIGHT))
    pygame.display.set_caption(TITLE)
    clock = pygame.time.Clock()

    game = Game(screen)
    running = True

    while running:
        dt = clock.tick(FPS) / 1000.0
        dt = min(dt, 0.05)  # buyuk sicramalari sinirla (sekme arka plana alininca)

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            else:
                # ESC dahil tum girisler state'e gider (ESC oyun icinde duraklatir).
                # Cikis, ekranlardaki 'Çıkış' butonlari veya pencere kapatma ile yapilir.
                game.handle_event(event)

        game.update(dt)
        game.draw()

        pygame.display.flip()
        await asyncio.sleep(0)   # pygbag icin zorunlu: tarayiciya kontrolu birak

    pygame.quit()


if __name__ == "__main__":
    asyncio.run(main())
