"""Oyun kolu (gamepad) destegi.

SDL Game Controller API kullanir; boylece PlayStation / Xbox kollarinda dugme
yerlesimi normalize olur ve tek bir eslestirme her kolda dogru calisir:

    - Sol analog cubuk        -> hareket (yon kontrolu)
    - A dugmesi (PS: ✕ / Cross) -> etkilesim (klavyedeki E / Sağ Shift gibi)
    - X dugmesi (PS: □ / Square) -> tarife (menu) listesine tekrar bakma

Kollar baglantili degilse oyun klavyeyle aynen calismaya devam eder; gamepad
destegi tamamen EK bir girdi katmanidir, mevcut kontroller/akis degismez.

Iki oyunculu oyunda baglanan ilk kol 1. oyuncuya, ikinci kol 2. oyuncuya
atanir (baglanma sirasina gore).
"""

import math

import pygame

# Game Controller API istege baglidir; bulunamazsa modul sessizce pasif kalir.
try:
    from pygame._sdl2 import controller as _sdl_controller
    _HAS_CONTROLLER = True
except Exception:
    _sdl_controller = None
    _HAS_CONTROLLER = False


# Sol analog cubukta hareketin baslamasi icin gereken esik (drift'i onler).
DEADZONE = 0.35
# Miktar kutucugunu cubukla ayarlarken bir adim icin gereken esik.
QTY_THRESHOLD = 0.6
_AXIS_MAX = 32768.0

# Normalize edilmis dugme/aks sabitleri (her kolda ayni anlama gelir).
_BTN_A = pygame.CONTROLLER_BUTTON_A          # PS: ✕  -> etkilesim
_BTN_B = pygame.CONTROLLER_BUTTON_B          # PS: ○  -> sepetteki urunu geri birak
_BTN_X = pygame.CONTROLLER_BUTTON_X          # PS: □  -> tarife bak
_BTN_DPAD_UP = pygame.CONTROLLER_BUTTON_DPAD_UP
_BTN_DPAD_DOWN = pygame.CONTROLLER_BUTTON_DPAD_DOWN
_BTN_DPAD_LEFT = pygame.CONTROLLER_BUTTON_DPAD_LEFT
_BTN_DPAD_RIGHT = pygame.CONTROLLER_BUTTON_DPAD_RIGHT
_AXIS_LX = pygame.CONTROLLER_AXIS_LEFTX
_AXIS_LY = pygame.CONTROLLER_AXIS_LEFTY


class GamepadManager:
    """Bagli oyun kollarini acar, oyunculara atar ve girdileri okur.

    Hareket icin her kare cubuk degeri okunur (analog). Etkilesim / tarife bak /
    miktar ayari icin ise 'kenar' (edge) algilamasi yapilir: bir dugme/yon ancak
    BIRAKILIP yeniden basildiginda tekrar tetiklenir (tek basis = tek aksiyon).
    """

    def __init__(self):
        self._pads = []          # baglanti sirasinda Controller nesneleri
        self._by_id = {}         # instance_id -> Controller
        # kenar algilamasi icin onceki durum: instance_id -> {...}
        self._prev = {}
        if not _HAS_CONTROLLER:
            return
        try:
            if not _sdl_controller.get_init():
                _sdl_controller.init()
        except Exception:
            return
        # Acilista zaten takili olan kollari ac.
        try:
            for i in range(_sdl_controller.get_count()):
                if _sdl_controller.is_controller(i):
                    self._open(i)
        except Exception:
            pass

    # ------------------------------------------------------------------
    @property
    def available(self):
        return bool(self._pads)

    def count(self):
        return len(self._pads)

    def _open(self, device_index):
        try:
            pad = _sdl_controller.Controller(device_index)
        except Exception:
            return
        iid = pad.id
        if iid in self._by_id:
            return
        self._by_id[iid] = pad
        self._pads.append(pad)
        self._prev[iid] = {"interact": False, "peek": False, "drop": False,
                           "qty_dir": 0}

    def _close(self, instance_id):
        pad = self._by_id.pop(instance_id, None)
        if pad is None:
            return
        if pad in self._pads:
            self._pads.remove(pad)
        self._prev.pop(instance_id, None)
        try:
            pad.quit()
        except Exception:
            pass

    def handle_event(self, event):
        """Kol tak/cikar olaylarini isler (sicak takma destegi)."""
        if not _HAS_CONTROLLER:
            return
        if event.type == pygame.CONTROLLERDEVICEADDED:
            # device_index: acma icin kullanilir
            self._open(event.device_index)
        elif event.type == pygame.CONTROLLERDEVICEREMOVED:
            self._close(event.instance_id)

    # ------------------------------------------------------------------
    def _pad_for(self, player_idx):
        """Bir oyuncuya atali kolu dondurur (yoksa None)."""
        if 0 <= player_idx < len(self._pads):
            return self._pads[player_idx]
        return None

    @staticmethod
    def _axis(pad, which):
        try:
            return pad.get_axis(which) / _AXIS_MAX
        except Exception:
            return 0.0

    def movement(self, player_idx):
        """Oyuncunun sol analog cubuk yon vektoru (deadzone uygulanmis)."""
        pad = self._pad_for(player_idx)
        if pad is None:
            return (0.0, 0.0)
        x = self._axis(pad, _AXIS_LX)
        y = self._axis(pad, _AXIS_LY)
        if math.hypot(x, y) < DEADZONE:
            return (0.0, 0.0)
        return (x, y)

    def interact_held(self, player_idx):
        """Etkilesim (A / ✕) dugmesi su an BASILI mi? (pisirme icin surekli okuma).

        Pisirme, etkilesim tusunun basili TUTULMASIYLA olur; bu yuzden edge
        algilamasindan ayri olarak anlik basili durumu da gerekir.
        """
        pad = self._pad_for(player_idx)
        if pad is None:
            return False
        try:
            return bool(pad.get_button(_BTN_A))
        except Exception:
            return False

    def poll_actions(self, player_idx):
        """Bir oyuncu icin tek-seferlik (edge) aksiyonlari dondurur.

        Donen sozluk: {"interact": bool, "peek": bool, "qty": -1|0|+1}
        Her cagri kenar durumunu gunceller; bu yuzden her oyuncu icin kare basina
        EN FAZLA BIR kez cagrilmalidir.
        """
        out = {"interact": False, "peek": False, "drop": False, "qty": 0}
        pad = self._pad_for(player_idx)
        if pad is None:
            return out
        prev = self._prev.get(pad.id)
        if prev is None:
            return out

        def btn(b):
            try:
                return bool(pad.get_button(b))
            except Exception:
                return False

        # --- etkilesim (A/✕), tarife bak (X/□), urun birak (B/○): basili kenari ---
        a_now = btn(_BTN_A)
        x_now = btn(_BTN_X)
        b_now = btn(_BTN_B)
        if a_now and not prev["interact"]:
            out["interact"] = True
        if x_now and not prev["peek"]:
            out["peek"] = True
        if b_now and not prev["drop"]:
            out["drop"] = True
        prev["interact"] = a_now
        prev["peek"] = x_now
        prev["drop"] = b_now

        # --- miktar ayari: D-pad veya sol cubuk (yukari/sag +1, asagi/sol -1) ---
        ax = self._axis(pad, _AXIS_LX)
        ay = self._axis(pad, _AXIS_LY)
        qty_dir = 0
        if btn(_BTN_DPAD_UP) or btn(_BTN_DPAD_RIGHT) \
                or ay <= -QTY_THRESHOLD or ax >= QTY_THRESHOLD:
            qty_dir = 1
        elif btn(_BTN_DPAD_DOWN) or btn(_BTN_DPAD_LEFT) \
                or ay >= QTY_THRESHOLD or ax <= -QTY_THRESHOLD:
            qty_dir = -1
        if qty_dir != 0 and prev["qty_dir"] == 0:
            out["qty"] = qty_dir          # notr -> yon: tek adim
        prev["qty_dir"] = qty_dir
        return out
