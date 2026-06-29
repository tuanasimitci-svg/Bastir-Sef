"""Basit ses efekti yoneticisi (masaustu).

Sesler proje 'sesler/' ya da ~/Desktop/sesler klasorunden yuklenir. Dosya adlari
olay eslemesini belirtir. Uzantilari '.jpeg' gorunse de icerik MP3'tur; pygame
dosyayi icerige gore yukler.

Tek seferlik sesler (alma, yanlis miktar, kayma) play() ile; surekli sesler
(yurume, pisirme) set_loop() ile baslatilir/durdurulur.

Mixer baslatilamazsa (web/headless) tum cagrilar sessizce no-op olur; oyun akisi
hicbir sekilde bozulmaz.
"""

import os

import pygame


_HERE = os.path.dirname(os.path.abspath(__file__))
_PROJECT = os.path.dirname(_HERE)
_SEARCH_DIRS = [
    os.path.join(_PROJECT, "sesler"),
    os.path.join(os.path.expanduser("~"), "Desktop", "sesler"),
]

# olay anahtari -> dosya adi (isimler nerede kullanildigini belirtir)
_FILES = {
    "walk":    "yurume-sesi.jpeg",                  # yurume (surekli)
    "pickup":  "urun-alma-sesi.jpeg",               # markette urun alma (genel)
    "correct": "dogru-urun-alma.jpeg",              # markette DOGRU urun alma
    "wrong":   "yanlis-miktarda-urun-koydu.jpeg",   # tencereye yanlis/eksik-fazla koyma
    "cook":    "yemek-pisirme.jpeg",                # ocakta pisirme (surekli)
    "slip":    "kayma-sesi.jpeg",                   # yagda kayma
    "button":  "buton-sesi.jpeg",                   # menu/buton tiklamasi
    "panhit":  "tava-ile-vurma.jpeg",               # tava ile rakibe carpma
    "timelow": "sure-sesi.jpeg",                     # sure azalinca (sayac kirmizi) uyari
}

# arka plan muzigi (mixer.music ile akis - tek kanal)
_MUSIC_FILE = "oyun-muzigi.jpeg"

# goreli ses seviyeleri (surekli sesler daha kisik)
_VOL = {
    "walk": 0.30, "pickup": 0.6, "correct": 0.7, "wrong": 0.8,
    "cook": 0.45, "slip": 0.9, "button": 0.6, "panhit": 0.85, "timelow": 0.9,
}

_enabled = False
_sounds = {}
_loop_channels = {}   # anahtar -> Channel
_loop_state = {}      # anahtar -> bool (su an caliyor mu)
_music_ok = False     # muzik dosyasi yuklendi mi
_music_started = False

# --- ana ses seviyesi / sessize alma ---
_master = 1.0         # 0.0 - 1.0 arasi genel ses carpani (ses azaltma butonu)
_muted = False        # tamamen sessiz mi (ses kapatma butonu)
_music_base = 0.25    # muzigin temel seviyesi (master ile carpilir)
VOL_STEP = 0.25       # 'ses azaltma' butonunun her basista dustugu kademe


def _find(fname):
    for d in _SEARCH_DIRS:
        p = os.path.join(d, fname)
        if os.path.exists(p):
            return p
    return None


def init():
    """Mixer'i baslatip sesleri yukler. Basarisizsa ses kapali kalir (no-op)."""
    global _enabled
    if _enabled:
        return
    try:
        if pygame.mixer.get_init() is None:
            pygame.mixer.init()
        pygame.mixer.set_num_channels(16)
    except Exception:
        _enabled = False
        return
    for key, fname in _FILES.items():
        path = _find(fname)
        if not path:
            continue
        try:
            s = pygame.mixer.Sound(path)
            s.set_volume(_VOL.get(key, 1.0))
            _sounds[key] = s
        except Exception:
            pass
    # arka plan muzigini hazirla (akis halinde, ayri kanal)
    global _music_ok
    mp = _find(_MUSIC_FILE)
    if mp:
        try:
            pygame.mixer.music.load(mp)
            _music_ok = True
        except Exception:
            _music_ok = False
    _enabled = bool(_sounds) or _music_ok
    _apply_volumes()


# --- ana ses seviyesi / sessize alma ---
def _factor():
    """Tum seslere uygulanacak genel carpan (sessizse 0)."""
    return 0.0 if _muted else _master


def _apply_volumes():
    """Master/mute degerini tum seslere ve muzige uygular."""
    fac = _factor()
    for key, s in _sounds.items():
        v = _VOL.get(key, 1.0) * fac
        try:
            s.set_volume(v)
        except Exception:
            pass
        ch = _loop_channels.get(key)
        if ch is not None and _loop_state.get(key):
            try:
                ch.set_volume(v)
            except Exception:
                pass
    if _music_ok:
        try:
            pygame.mixer.music.set_volume(_music_base * fac)
        except Exception:
            pass


def toggle_mute():
    """Sesi tamamen kapatir/acar (ses kapatma butonu). Yeni durumu dondurur."""
    global _muted
    _muted = not _muted
    _apply_volumes()
    return _muted


def is_muted():
    return _muted


def get_volume():
    """Genel ses seviyesi (0.0 - 1.0)."""
    return _master


def volume_down(step=VOL_STEP):
    """Sesi bir kademe azaltir (ses azaltma butonu).

    En alta (0) inince bir sonraki basista tekrar tam sese doner; boylece tek
    butonla sesi hem kisip hem geri acabilirsiniz. Sessizdeyse once sesi acar.
    """
    global _master, _muted
    _muted = False
    _master = round(_master - step, 3)
    if _master < -1e-6:
        _master = 1.0
    _master = max(0.0, min(1.0, _master))
    _apply_volumes()
    return _master


def play(key):
    """Tek seferlik ses calar (varsa)."""
    if not _enabled:
        return
    s = _sounds.get(key)
    if s is None:
        return
    try:
        s.play()
    except Exception:
        pass


def set_loop(key, active):
    """Surekli sesi (walk/cook) durumuna gore baslatir veya durdurur."""
    if not _enabled:
        return
    s = _sounds.get(key)
    if s is None:
        return
    cur = _loop_state.get(key, False)
    if active and not cur:
        try:
            _loop_channels[key] = s.play(loops=-1)
            _loop_state[key] = True
        except Exception:
            pass
    elif not active and cur:
        ch = _loop_channels.get(key)
        try:
            if ch is not None:
                ch.stop()
        except Exception:
            pass
        _loop_state[key] = False


def stop_all_loops():
    """Tum surekli sesleri durdurur (seviye bitisi/duraklatma/cikis icin)."""
    for key in list(_loop_state):
        set_loop(key, False)


# --- arka plan muzigi ---
def start_music(volume=0.25):
    """Arka plan muzigini bir kez baslatir (sonsuz dongu, kisik seviye)."""
    global _music_started, _music_base
    _music_base = volume
    if not _music_ok or _music_started:
        return
    try:
        pygame.mixer.music.set_volume(_music_base * _factor())
        pygame.mixer.music.play(-1)
        _music_started = True
    except Exception:
        pass


def pause_music():
    """Muzigi gecici durdurur (or. surpriz videosu oynarken)."""
    if not _music_ok or not _music_started:
        return
    try:
        pygame.mixer.music.pause()
    except Exception:
        pass


def resume_music():
    """Duraklatilan muzigi kaldigi yerden surdurur."""
    if not _music_ok or not _music_started:
        return
    try:
        pygame.mixer.music.unpause()
    except Exception:
        pass
