"""Offline maç istatistikleri, skor ve rozet sistemi.

Bu modul YALNIZCA 'Skor Tablosu & Rozetler' ekranina veri saglar. Oyunun
mevcut mekaniklerine (hareket, tarif, pisirme, yanma, tava, sure, skor, level,
collision, sprite, game loop, ana menu, kazanan ekrani) HICBIR sekilde dokunmaz.

Tamamen OFFLINE'dir: Turkiye siralamasi, online leaderboard, il/ulke genel sira
ve internete baglanan hicbir sistem YOKTUR. Podyumu 3 kisiye tamamlamak icin
kullanilan rakipler tamamen yerel (fake) sabit isimlerdir.

Istatistikler proje kokundeki 'player_stats.json' dosyasinda saklanir; dosya
yoksa olusturulur, bozuksa oyun cokmeden varsayilanla devam eder.
"""

import json
import os

# JSON dosyasi proje kok dizininde (oyun paketinin bir ustu) tutulur.
_HERE = os.path.dirname(os.path.abspath(__file__))
_PROJECT = os.path.dirname(_HERE)
STATS_PATH = os.path.join(_PROJECT, "player_stats.json")

MAX_LAST_RESULTS = 10

# Rozet adlari (ekranda bu sirayla gosterilir).
BADGE_NAMES = ["Acemi Çaylak", "Tava Hokeycisi", "Temiz Pati",
               "Tombul Ayak", "Yanık Fırın"]

# Rozet meta verileri: ad / sart / aciklama (komik). Ekran bunlari kullanir.
BADGE_DEFS = [
    {"name": "Acemi Çaylak",
     "requirement": "Level 1'de en hızlı bitiren",
     "description": "Daha işin başında ama maşallahı var, "
                    "bizim Beyranı kapış kapış ettirdi!"},
    {"name": "Tava Hokeycisi",
     "requirement": "Level 2'de arkadaşına 3+ tava atan",
     "description": "Mutfakta yemek mi yapıyor, şut mu çekiyor belli değil! "
                    "Pası adrese teslim."},
    {"name": "Temiz Pati",
     "requirement": "Level 3'te yağa hiç basmadan bitiren",
     "description": "Yerdeki yağı resmen görmezden geldi, "
                    "sanki mutfakta uçuyor mübarek!"},
    {"name": "Tombul Ayak",
     "requirement": "Level 3'te yağa 3+ kez basan",
     "description": "Mutfakta dans mı ediyorsun, paten mi yapıyorsun? "
                    "Her bastığın yer kayıyor, yavaş ol!"},
    {"name": "Yanık Fırın",
     "requirement": "Yemeği yakan",
     "description": "Yav şefim bu yemeği ateşte unutup nereye gittin? "
                    "Kömürden farkı kalmamış, müşteri bunu yerse "
                    "bizi dükkandan kovar!"},
]

# Hangi oyun metriklerinin GERCEKTEN takip edildigi.
#
# Mevcut oyunda tava-vurma / yaga-basma / yanik-yemek icin sayac YOKTUR ve
# EN ONEMLI KURAL geregi mekaniklere zorla sayac eklenmemistir. Bu yuzden ilgili
# rozetler (Tava Hokeycisi, Temiz Pati, Tombul Ayak, Yanik Firin) KAPALI kalir;
# fakat altyapi tamamen hazirdir. Ileride biri gercek veriye baglanip asagidaki
# bayrak True yapilirsa, ilgili rozet hicbir ek kod gerektirmeden calisir.
METRICS_TRACKED = {
    "pan_hits": False,
    "oil_steps": False,
    "burned_food_count": False,
}

# Offline (yerel) fake rakipler: podyumu 3 kisiye tamamlamak icindir. Gercek
# oyuncularin skoru yuksekse bunlari gecer (sadece skora gore siralanir).
FAKE_PLAYERS = [
    ("ChefKral34", 760), ("TavaUstasi27", 620), ("BaharatReis06", 510),
    ("LahmacunLordu", 430), ("BaklavaBoss", 370), ("FirinCanavari", 310),
    ("KebapciRuhu", 260), ("SosUstasi", 220),
]


def _default_stat():
    return {
        "wins": 0,
        "losses": 0,
        "total_matches": 0,
        "current_streak": 0,
        "best_streak": 0,
        "last_results": [],
        "pan_hits": 0,
        "oil_steps": 0,
        "burned_food_count": 0,
        "fastest_level1_finish": False,
        "level3_completed": False,
        "badges": {b: False for b in BADGE_NAMES},
    }


# --- yukleme / kaydetme ---------------------------------------------------
def load_player_stats():
    """JSON'dan istatistikleri yukler. Dosya yoksa/bozuksa bos sozluk doner."""
    try:
        with open(STATS_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except FileNotFoundError:
        return {}
    except Exception as e:                       # bozuk JSON -> oyun cokmesin
        print(f"[player_stats] Kayit okunamadi, varsayilan kullaniliyor: {e}")
        return {}


def save_player_stats(stats):
    """Istatistikleri JSON'a yazar. Hata olursa oyun cokmez, uyari basar."""
    try:
        with open(STATS_PATH, "w", encoding="utf-8") as f:
            json.dump(stats, f, ensure_ascii=False, indent=2)
        return True
    except Exception as e:
        print(f"[player_stats] Kayit yazilamadi: {e}")
        return False


def ensure_player_stats(stats, player_name):
    """Oyuncu kaydini garanti eder ve eksik/yeni alanlari tamamlar."""
    if not player_name:
        player_name = "Şef"
    cur = stats.get(player_name)
    base = _default_stat()
    if not isinstance(cur, dict):
        stats[player_name] = base
        return stats[player_name]
    for k, v in base.items():
        cur.setdefault(k, v)
    if not isinstance(cur.get("badges"), dict):
        cur["badges"] = dict(base["badges"])
    else:
        for b in BADGE_NAMES:
            cur["badges"].setdefault(b, False)
    return cur


# --- mac kaydi ------------------------------------------------------------
def record_match_result(winner_name, loser_name,
                        winner_metrics=None, loser_metrics=None):
    """Bir mac sonucunu kalici olarak kaydeder.

    ONEMLI: Bu fonksiyon her mac icin YALNIZCA BIR KEZ cagrilmalidir. Cagiran
    taraf (kazanan ekrani) 'match_recorded' bayragi ile mukerrer kaydi onler.
    Beraberlikte cagrilmaz (winner_name None ise hicbir sey yapilmaz).
    """
    if not winner_name or not loser_name:
        return None
    stats = load_player_stats()
    w = ensure_player_stats(stats, winner_name)
    l = ensure_player_stats(stats, loser_name)

    # kazanan
    w["wins"] += 1
    w["total_matches"] += 1
    w["last_results"].append("W")
    w["current_streak"] = w["current_streak"] + 1 if w["current_streak"] > 0 else 1
    if w["current_streak"] > w["best_streak"]:
        w["best_streak"] = w["current_streak"]

    # kaybeden
    l["losses"] += 1
    l["total_matches"] += 1
    l["last_results"].append("L")
    l["current_streak"] = l["current_streak"] - 1 if l["current_streak"] < 0 else -1

    # son 10 mac
    for p in (w, l):
        if len(p["last_results"]) > MAX_LAST_RESULTS:
            p["last_results"] = p["last_results"][-MAX_LAST_RESULTS:]

    # opsiyonel oyun metrikleri (mevcut oyunda yok; ileride baglanabilir)
    _apply_metrics(w, winner_metrics)
    _apply_metrics(l, loser_metrics)

    update_badges(w)
    update_badges(l)

    save_player_stats(stats)
    return stats


def _apply_metrics(pstat, metrics):
    if not metrics:
        return
    for key in ("pan_hits", "oil_steps", "burned_food_count"):
        if key in metrics:
            try:
                pstat[key] = max(pstat.get(key, 0), int(metrics[key]))
            except (TypeError, ValueError):
                pass
    for key in ("fastest_level1_finish", "level3_completed"):
        if key in metrics:
            pstat[key] = bool(metrics[key]) or pstat.get(key, False)


# --- hesaplamalar ---------------------------------------------------------
def calculate_player_score(pstat):
    """leaderboard_score = wins*100 - losses*35 + best*25 + max(0,streak)*15."""
    score = (pstat.get("wins", 0) * 100
             - pstat.get("losses", 0) * 35
             + pstat.get("best_streak", 0) * 25
             + max(0, pstat.get("current_streak", 0)) * 15)
    return max(0, score)


def calculate_win_rate(pstat):
    """Kazanma orani (0-100)."""
    tm = pstat.get("total_matches", 0)
    if tm == 0:
        return 0.0
    return pstat.get("wins", 0) / tm * 100.0


def calculate_streak_text(pstat):
    s = pstat.get("current_streak", 0)
    if s > 0:
        return f"{s} maçlık kazanma serisi"
    if s < 0:
        return f"{abs(s)} maçlık kaybetme serisi"
    return "Seri yok"


def update_badges(pstat):
    """Rozet durumlarini gunceller. Acilan rozet kapanmaz.

    Yalnizca GERCEKTEN takip edilen metriklere bagli rozetler acilabilir; takip
    edilmeyenler (METRICS_TRACKED False) kapali kalir (altyapi hazir).
    """
    b = pstat["badges"]
    # 1) Acemi Caylak: en az 1 mac kazandiysa (her zaman takip edilir)
    if pstat.get("wins", 0) >= 1:
        b["Acemi Çaylak"] = True
    # 2) Tava Hokeycisi: tava atma verisi varsa ve >= 3
    if METRICS_TRACKED["pan_hits"] and pstat.get("pan_hits", 0) >= 3:
        b["Tava Hokeycisi"] = True
    # 3) Temiz Pati: oil verisi varsa, level3 bitti ve hic yaga basmadi
    if (METRICS_TRACKED["oil_steps"] and pstat.get("level3_completed")
            and pstat.get("oil_steps", 0) == 0):
        b["Temiz Pati"] = True
    # 4) Tombul Ayak: oil verisi varsa ve >= 3
    if METRICS_TRACKED["oil_steps"] and pstat.get("oil_steps", 0) >= 3:
        b["Tombul Ayak"] = True
    # 5) Yanik Firin: yanik yemek verisi varsa ve >= 1
    if (METRICS_TRACKED["burned_food_count"]
            and pstat.get("burned_food_count", 0) >= 1):
        b["Yanık Fırın"] = True
    return b


# --- ekran icin yardimcilar ----------------------------------------------
def build_leaderboard(real_player_names):
    """Gercek oyuncular + fake offline rakipleri skora gore siralar (buyuk->kucuk).

    Her giris: {name, score, streak_text, is_real}. Ekran ilk 3'u podyumda gosterir.
    """
    stats = load_player_stats()
    entries = []
    seen = set()
    for name in real_player_names:
        if not name or name in seen:
            continue
        seen.add(name)
        ps = ensure_player_stats(stats, name)
        entries.append({
            "name": name,
            "score": calculate_player_score(ps),
            "streak_text": calculate_streak_text(ps),
            "is_real": True,
        })
    for fname, fscore in FAKE_PLAYERS:
        if fname in seen:
            continue
        entries.append({
            "name": fname,
            "score": fscore,
            "streak_text": "Çevrimdışı rakip",
            "is_real": False,
        })
    entries.sort(key=lambda e: e["score"], reverse=True)
    return entries


def get_match_summary(winner_name, loser_name, winner_score=None):
    """'Maç Özeti' karti icin offline ozet sozlugu uretir."""
    if not winner_name:                          # beraberlik
        return {
            "tie": True,
            "title": "Beraberlik!",
            "motivation": "Bu maç seriyi bozmadı.",
        }
    stats = load_player_stats()
    w = ensure_player_stats(stats, winner_name)
    l = ensure_player_stats(stats, loser_name) if loser_name else None
    score = winner_score if winner_score is not None else calculate_player_score(w)
    return {
        "tie": False,
        "winner_name": winner_name,
        "loser_name": loser_name or "-",
        "winner_score": score,
        "winner_streak_text": calculate_streak_text(w),
        "winner_total_matches": w.get("total_matches", 0),
        "motivation": _summary_motivation(w, l),
    }


def _summary_motivation(winner_stat, loser_stat):
    ws = winner_stat.get("current_streak", 0)
    ls = loser_stat.get("current_streak", 0) if loser_stat else 0
    if ws >= 3:
        return "Seri alev aldı şef! Rakiplerin kaşığı titretiyor!"
    if ls <= -2:
        return "Pes etmek yok şef! Bir tabakla seri döner."
    if ws > 0:
        return "Harika oynadın şef! Bu mutfakta kaşık senin elinde."
    return "Lezzet savaşında her tabak yeni bir şans!"


def get_offline_motivation_message(pstat):
    """Tek bir oyuncu icin offline motivasyon mesaji (seriye gore)."""
    s = pstat.get("current_streak", 0)
    if s >= 3:
        return "Seri büyüyor! Rakip artık tabağa değil sana bakıyor."
    if s > 0:
        return "Harika oynadın şef! Bu mutfakta kaşık senin elinde."
    if s <= -2:
        return "Pes etmek yok şef! Bir sonraki tabakta işler değişir."
    return "Bugün mutfağın yıldızı sensin!"


def get_chef_message(winner_stat=None, loser_stat=None):
    """Sag taraftaki sef konusma balonu icin offline mesaj (2 satir)."""
    ws = winner_stat.get("current_streak", 0) if winner_stat else 0
    ls = loser_stat.get("current_streak", 0) if loser_stat else 0
    if ws >= 3:
        return "Şef coştu!\nBu seri mutfağı sallıyor!"
    if ws > 0:
        return "Harika gidiyorsun şef!\nKaşık sende, mutfak sende!"
    if ls <= -2:
        return "Pes etmek yok şef!\nSonraki tabakta işler değişir!"
    return "Hazır ol şef!\nYeni kapışma birazdan başlıyor!"


def get_player_stat(player_name):
    """Tek oyuncunun (garanti edilmis) istatistik sozlugunu doner."""
    stats = load_player_stats()
    return ensure_player_stats(stats, player_name)
