from datetime import datetime
import json
import os
import time
import math
import concurrent.futures
import numpy as np
import pandas as pd
import pytz
import requests
import yfinance as yf

# --- AYARLAR VE SABİTLER ---
COOLDOWN_SECONDS = 3600  # Aynı hisse için 1 saat bekleme süresi
TZ_TR = pytz.timezone("Europe/Istanbul")

# Ntfy Kanal Ayarı
NTFY_URL = "https://ntfy.sh/borsa_senet"

# Tek Merkezi Hafıza Dosyası
MERKEZI_HAFIZA_DOSYASI = "borsa_hafiza.json"

# BIST Hisseleri
STOCKS = [
    "ACSEL.IS", "ADEL.IS", "ADESE.IS", "ADGYO.IS", "AEFES.IS", "AFYON.IS", "AGESA.IS", "AGHOL.IS", "AGROT.IS",
    "AKBNK.IS", "AKENR.IS", "AKFGY.IS", "AKFYE.IS", "AKGRT.IS", "AKMGY.IS", "AKSA.IS", "AKSEN.IS", "AKSGY.IS", "ALARK.IS",
    "ALBRK.IS", "ALCAR.IS", "ALCTL.IS", "ALFAS.IS", "ALKA.IS", "ALKIM.IS", "ALKLC.IS", "ANELE.IS", "ANGEN.IS",
    "ANHYT.IS", "ANSGR.IS", "ARASE.IS", "ARCLK.IS", "ARDYZ.IS", "ARENA.IS", "ARSAN.IS", "ARTMS.IS", "ARZUM.IS", "ASELS.IS",
    "ASTOR.IS", "ASUZU.IS", "ATAKP.IS", "ATATP.IS", "ATEKS.IS", "ATLAS.IS", "AVGYO.IS", "AVOD.IS", "AVPGY.IS", "AYCES.IS",
    "AYDEM.IS", "AYEN.IS", "AYES.IS", "AYGAZ.IS", "AZTEK.IS", "BAGFS.IS", "BAKAB.IS", "BALAT.IS", "BANVT.IS", "BARMA.IS",
    "BASCM.IS", "BASGZ.IS", "BAYRK.IS", "BEGYO.IS", "BERA.IS", "BEYAZ.IS", "BIENY.IS", "BIGCH.IS", "BIMAS.IS", "BINHO.IS",
    "BIOEN.IS", "BIZIM.IS", "BJKAS.IS", "BLCYT.IS", "BMSCH.IS", "BMSTL.IS", "BNTAS.IS", "BOBET.IS", "BORLS.IS", "BOSSA.IS",
    "BRISA.IS", "BRKO.IS", "BRKSN.IS", "BRLSM.IS", "BRMEN.IS", "BRYAT.IS", "BSOKE.IS", "BTCIM.IS", "BUCIM.IS", "BURCE.IS",
    "BURVA.IS", "BVSAN.IS", "BYDNR.IS", "CANTE.IS", "CCOLA.IS", "CELHA.IS", "CEMAS.IS", "CEMTS.IS", "CEOEM.IS",
    "CGCAM.IS", "CIMSA.IS", "CLEBI.IS", "CMBTN.IS", "CMENT.IS", "CONSE.IS", "COSMO.IS", "CRDFA.IS", "CRFSA.IS", "CUSAN.IS",
    "CVKMD.IS", "CWENE.IS", "DAGI.IS", "DAPGM.IS", "DARDL.IS", "DENGE.IS", "DERHL.IS", "DERIM.IS", "DESA.IS", "DESPC.IS",
    "DEVA.IS", "DIRIT.IS", "DITAS.IS", "DMRGD.IS", "DMSAS.IS", "DNISI.IS", "DOAS.IS", "DOBUR.IS", "DOGUB.IS",
    "DOHOL.IS", "DURDO.IS", "DYOBY.IS", "DZGYO.IS", "EBEBK.IS", "ECILC.IS", "ECZYT.IS", "EDIP.IS",
    "EGEEN.IS", "EGEPO.IS", "EGGUB.IS", "EGPRO.IS", "EGSER.IS", "EKGYO.IS", "EKOS.IS", "EKSUN.IS", "ELITE.IS", "EMKEL.IS",
    "ENERY.IS", "ENKAI.IS", "ENJSA.IS", "EPLAS.IS", "ERBOS.IS", "EREGL.IS", "ERSU.IS", "ESCAR.IS", "ESCOM.IS", "ESEN.IS",
    "ETILR.IS", "EUHOL.IS", "EUKYO.IS", "EUPWR.IS", "EUREN.IS", "EUYO.IS", "EYGYO.IS", "FADE.IS", "FENER.IS", "FLAP.IS",
    "FMIZP.IS", "FONET.IS", "FORMT.IS", "FRIGO.IS", "FROTO.IS", "GARAN.IS", "GARFA.IS", "GEDIK.IS", "GEDZA.IS", "GENIL.IS",
    "GENTS.IS", "GEREL.IS", "GESAN.IS", "GLBMD.IS", "GLCVY.IS", "GLRYH.IS", "GLYHO.IS", "GMTAS.IS", "GOKNR.IS", "GOLTS.IS",
    "GOODY.IS", "GOZDE.IS", "GRNYO.IS", "GRSEL.IS", "GTRGY.IS", "GUBRF.IS", "GWIND.IS", "GZNMI.IS", "HALKB.IS", "HATEK.IS",
    "HATSN.IS", "HEDEF.IS", "HEKTS.IS", "HKTM.IS", "HLGYO.IS", "HTTBT.IS", "HUBVC.IS", "HURGZ.IS", "ICBCT.IS", "IDEAS.IS",
    "IDGYO.IS", "IENTS.IS", "IHEVA.IS", "IHGZT.IS", "IHLAS.IS", "IHLGM.IS", "IMASM.IS", "INDES.IS", "INFO.IS", "INGRM.IS",
    "INTEM.IS", "INVEO.IS", "INVES.IS", "IPEKE.IS", "ISATR.IS", "ISBIR.IS", "ISBTR.IS", "ISCEN.IS", "ISCTR.IS", "ISFIN.IS",
    "ISGSY.IS", "ISGYO.IS", "ISKPL.IS", "ISKUR.IS", "ISMEN.IS", "ISSEN.IS", "IZENR.IS", "IZFAS.IS", "IZINV.IS", "JANTS.IS",
    "KAPLM.IS", "KAREL.IS", "KARSN.IS", "KARTN.IS", "KARYE.IS", "KATMR.IS", "KAYSE.IS", "KBORU.IS", "KCAER.IS", "KCHOL.IS",
    "KENT.IS", "KERVT.IS", "KFEIN.IS", "KGYO.IS", "KIMMR.IS", "KLGYO.IS", "KLKIM.IS", "KLRHO.IS", "KLMSN.IS", "KLSER.IS",
    "KLSYN.IS", "KMPUR.IS", "KNFRT.IS", "KONTR.IS", "KONYA.IS", "KOPOL.IS", "KORDS.IS", "KOTON.IS", "KOZAA.IS", "KOZAL.IS",
    "KRDMD.IS", "KRGYO.IS", "KRONT.IS", "KRPLS.IS", "KRSTL.IS", "KRTEK.IS", "KZBGY.IS", "KZYGZ.IS", "LIDER.IS", "LIDFA.IS",
    "LKMNH.IS", "LMKDC.IS", "LOGO.IS", "LUKSK.IS", "MAALT.IS", "MAKIM.IS", "MAKTK.IS", "MANAS.IS", "MARTI.IS",
    "MAVI.IS", "MEDTR.IS", "MEGAP.IS", "MEKAG.IS", "MEPET.IS", "MERCN.IS", "MERKO.IS", "METUR.IS", "MGROS.IS", "MIATK.IS",
    "MMCAS.IS", "MNDRS.IS", "MNDTR.IS", "MOBTL.IS", "MPARK.IS", "MRGYO.IS", "MTRKS.IS", "MTRYO.IS", "MZHLD.IS", "NATEN.IS",
    "NETAS.IS", "NIBAS.IS", "NTHOL.IS", "NUGYO.IS", "NUHCM.IS", "OBAMS.IS", "OBASE.IS", "ODAS.IS", "OFSYM.IS", "ONCSM.IS",
    "ORCAY.IS", "OYYAT.IS", "OZAKD.IS", "OZGYO.IS", "OZKGY.IS", "OZLTM.IS", "OZRDN.IS", "PAKRD.IS", "PAMEL.IS", "PAPIL.IS",
    "PARSN.IS", "PASEU.IS", "PCILT.IS", "PEKGY.IS", "PENGD.IS", "PENTA.IS", "PETKM.IS", "PETUN.IS", "PGSUS.IS", "PINSU.IS",
    "PKART.IS", "PKENT.IS", "PNSUT.IS", "POLHO.IS", "POLTK.IS", "PRDGS.IS", "PRKME.IS", "PRKAB.IS", "PSGYO.IS", "QNBFB.IS",
    "QNBFL.IS", "QUAGR.IS", "RALYH.IS", "REEDR.IS", "RNPOL.IS", "RODRG.IS", "ROYAL.IS", "RTALB.IS", "RUBNS.IS", "RYGYO.IS",
    "RYSAS.IS", "SAFKR.IS", "SAHOL.IS", "SASA.IS", "SAYAS.IS", "SDTTR.IS", "SEGFO.IS", "SEGYO.IS", "SEKFK.IS", "SEKUR.IS",
    "SELEC.IS", "SELVA.IS", "SEYKM.IS", "SILVR.IS", "SISE.IS", "SKBNK.IS", "SKTAS.IS", "SMART.IS", "SMRTG.IS", "SNGYO.IS",
    "SNICA.IS", "SNPAM.IS", "SODSN.IS", "SOKM.IS", "SONME.IS", "SRVGY.IS", "SUMAS.IS", "SUNTK.IS", "SUWEN.IS", "TABGD.IS",
    "TARKM.IS", "TATEN.IS", "TATGD.IS", "TAVHL.IS", "TBORG.IS", "TCELL.IS", "TCKRC.IS", "TDGYO.IS", "TEKTU.IS", "TETMT.IS",
    "TEZOL.IS", "TGSAS.IS", "THYAO.IS", "TKFEN.IS", "TKNSA.IS", "TMPOL.IS", "TMSN.IS", "TOASO.IS", "TRCAS.IS", "TRGYO.IS",
    "TRMET.IS", "TSKB.IS", "TSPOR.IS", "TTKOM.IS", "TTRAK.IS", "TUCLK.IS", "TUPRS.IS", "TURSG.IS", "UFUK.IS", "ULAS.IS",
    "ULUFA.IS", "ULKER.IS", "ULUUN.IS", "VAKBN.IS", "VAKFN.IS", "VAKGY.IS", "VBTYZ.IS", "VERTU.IS", "VERUS.IS", "VESBE.IS",
    "VESTL.IS", "VKFYO.IS", "VKGYO.IS", "VKING.IS", "YAPRK.IS", "YATAS.IS", "YAYLA.IS", "YBTAS.IS", "YEOTK.IS", "YESIL.IS",
    "YGGYO.IS", "YIGIT.IS", "YKBNK.IS", "YKSL.IS", "YUNSA.IS", "YYAPI.IS", "ZEDUR.IS", "ZOREN.IS", "ZRGYO.IS",
]


def calculate_hma(series, period=20):
    try:
        if not isinstance(series, pd.Series) or len(series) < period:
            return pd.Series(dtype=float)
        half_per = period // 2
        sqrt_per = int(np.sqrt(period))

        def wma(s, p):
            weights = np.arange(1, p + 1)
            return s.rolling(p).apply(
                lambda x: np.dot(x, weights) / weights.sum(), raw=True
            )

        wma_half = wma(series, half_per)
        wma_full = wma(series, period)
        raw_hma = 2 * wma_half - wma_full
        return wma(raw_hma, sqrt_per)
    except Exception:
        return pd.Series(dtype=float)


def calculate_mfi(high, low, close, volume, period=14):
    try:
        tp = (high + low + close) / 3.0
        rmf = tp * volume
        delta_tp = tp.diff()
        pos_flow = rmf.where(delta_tp > 0, 0.0).rolling(period).sum()
        neg_flow = rmf.where(delta_tp < 0, 0.0).rolling(period).sum()
        return 100.0 - (100.0 / (1.0 + pos_flow / (neg_flow + 1e-10)))
    except Exception:
        return pd.Series(50.0, index=close.index)


def calculate_cmf(high, low, close, volume, period=20):
    try:
        mf_multiplier = ((close - low) - (high - close)) / (high - low + 1e-10)
        mf_volume = mf_multiplier * volume
        return mf_volume.rolling(period).sum() / (volume.rolling(period).sum() + 1e-10)
    except Exception:
        return pd.Series(0.0, index=close.index)


def calculate_dmi(high, low, close, period=14):
    up_move = high.diff()
    down_move = -low.diff()
    plus_dm = up_move.where((up_move > down_move) & (up_move > 0), 0.0)
    minus_dm = down_move.where((down_move > up_move) & (down_move > 0), 0.0)
    tr = pd.concat(
        [
            high - low,
            (high - close.shift()).abs(),
            (low - close.shift()).abs(),
        ],
        axis=1,
    ).max(axis=1)
    tr_sum = tr.rolling(period).sum() + 1e-10
    plus_di = 100.0 * (plus_dm.rolling(period).sum() / tr_sum)
    minus_di = 100.0 * (minus_dm.rolling(period).sum() / tr_sum)
    return plus_di, minus_di


def get_wave_position(df):
    try:
        close = df["Close"].values
        high = df["High"].values
        low = df["Low"].values
        wave_sequence = [4, 8, 5, 8, 9]
        total_cycle = min(sum(wave_sequence), len(high))
        if total_cycle <= 0:
            return 50.0
        recent_high = np.max(high[-total_cycle:])
        recent_low = np.min(low[-total_cycle:])
        margin_range = recent_high - recent_low
        if margin_range == 0:
            return 50.0
        pos = ((close[-1] - recent_low) / margin_range) * 100.0
        return max(0.0, min(100.0, float(pos)))
    except Exception:
        return 50.0


def check_wave_margins(df, lookback=3, threshold_multiplier=0.80):
    try:
        close = df["Close"].values
        high = df["High"].values
        low = df["Low"].values

        if len(close) < 35 or np.isnan(close[-1]):
            return False, 50.0

        wave_sequence = [4, 8, 5, 8, 9]
        total_cycle = sum(wave_sequence)

        recent_high = np.max(high[-total_cycle:])
        recent_low = np.min(low[-total_cycle:])
        margin_range = recent_high - recent_low
        current_pos = get_wave_position(df)

        if margin_range == 0:
            return False, current_pos

        upper_margin_threshold = recent_low + (margin_range * threshold_multiplier)
        triggered = False
        for i in range(-lookback, 0):
            if i - 1 < -len(close):
                continue
            if close[i - 1] <= upper_margin_threshold and close[i] > upper_margin_threshold:
                triggered = True
                break

        return triggered, current_pos
    except Exception:
        return False, 50.0


# =========================================================================
# 🌿 ÇEKİRGE STRATEJİSİ (1s Trend + 15dk Geri Çekilme / Dönüş)
# =========================================================================
def scan_cekirge(df_15m, df_1h, ctx_1h, ctx_15m):
    try:
        if df_15m is None or df_1h is None or len(df_15m) < 35 or len(df_1h) < 35:
            return False

        close_1h = ctx_1h["close"]
        hma20_1h = ctx_1h["hma20"]
        plus_di_1h = ctx_1h["plus_di_curr"]

        if hma20_1h.empty or close_1h.iloc[-1] <= hma20_1h.iloc[-1]:
            return False
        if pd.isna(plus_di_1h) or plus_di_1h <= 25.0:
            return False

        high_np_1h = ctx_1h["high"].values
        low_np_1h = ctx_1h["low"].values
        vol_np_1h = ctx_1h["volume"].values
        total_cycle_1h = 34
        if len(high_np_1h) >= total_cycle_1h:
            margin_range_1h = np.max(high_np_1h[-total_cycle_1h:]) - np.min(low_np_1h[-total_cycle_1h:])
            rvol_series_1h = vol_np_1h / pd.Series(vol_np_1h).rolling(window=20).mean().values
            rvol_curr_1h = rvol_series_1h[-1] if not np.isnan(rvol_series_1h[-1]) and rvol_series_1h[-1] > 0 else 1e-5
            if (margin_range_1h / rvol_curr_1h) <= 0.35:
                return False

        high_15m = ctx_15m["high"]
        low_15m = ctx_15m["low"]
        close_15m = ctx_15m["close"]
        mfi_ser_15m = ctx_15m["mfi"]
        rvol_ser_15m = ctx_15m["rvol"]

        if not (mfi_ser_15m.iloc[-12:] >= 70.0).any():
            return False
        if not (rvol_ser_15m.iloc[-12:] >= 1.2).any():
            return False

        lowest_k_15m = low_15m.rolling(14).min()
        highest_k_15m = high_15m.rolling(14).max()
        stoch_k_15m = 100.0 * (close_15m - lowest_k_15m) / (highest_k_15m - lowest_k_15m + 1e-10)
        stoch_dip = (stoch_k_15m.iloc[-1] <= 25.0) or (stoch_k_15m.iloc[-1] > stoch_k_15m.iloc[-2])
        if not stoch_dip:
            return False

        senkou_span_a = ctx_15m["senkou_span_a"]
        span_b_15m = ctx_15m["span_b"]

        bulut_kalinligi = (senkou_span_a - span_b_15m).abs()
        daralan_bulut = bulut_kalinligi.iloc[-1] < bulut_kalinligi.rolling(20).mean().iloc[-1]

        sma20_15m = close_15m.rolling(20).mean()
        std20_15m = close_15m.rolling(20).std()
        band_width = ((sma20_15m + std20_15m * 2) - (sma20_15m - std20_15m * 2)) / (sma20_15m + 1e-10)
        bb_squeeze = band_width.iloc[-1] < band_width.rolling(20).mean().iloc[-1]
        bb_orta_ustu = close_15m.iloc[-1] >= sma20_15m.iloc[-1]

        if not (bb_squeeze or bb_orta_ustu or daralan_bulut):
            return False

        hma9_15m = ctx_15m["hma9"]
        if hma9_15m.empty:
            return False
        hma9_kesisir = (hma9_15m.iloc[-2] <= senkou_span_a.iloc[-2]) and (hma9_15m.iloc[-1] > senkou_span_a.iloc[-1])
        hma9_ustunde = hma9_15m.iloc[-1] > senkou_span_a.iloc[-1]
        return bool(hma9_kesisir or hma9_ustunde)
    except Exception:
        return False


# =========================================================================
# 🦅 KARTAL 15dk MOTORU (Birleştirilmiş Tek Kartal Kurgusu)
# =========================================================================
def scan_kartal_15dk(df_15m, df_1h, ctx_1h, ctx_15m):
    try:
        if df_15m is None or df_1h is None or len(df_15m) < 35 or len(df_1h) < 35:
            return False

        close_1h = ctx_1h["close"]
        hma20_1h = ctx_1h["hma20"]
        if hma20_1h.empty or close_1h.iloc[-1] <= hma20_1h.iloc[-1]:
            return False

        plus_di_1h = ctx_1h["plus_di_curr"]
        minus_di_1h = ctx_1h["minus_di_curr"]
        plus_di_ser_1h = ctx_1h["plus_di"]
        minus_di_ser_1h = ctx_1h["minus_di"]

        di_plus_value_check = plus_di_1h > 25.0
        di_crossover = (plus_di_ser_1h.iloc[-2] <= minus_di_ser_1h.iloc[-2]) and (plus_di_1h > minus_di_1h)
        di_above = plus_di_1h > minus_di_1h
        if not (di_plus_value_check and (di_crossover or di_above)):
            return False

        wave_triggered = ctx_15m["wave_breakout"]
        if not wave_triggered:
            return False

        high_15m = ctx_15m["high"]
        low_15m = ctx_15m["low"]
        close_15m = ctx_15m["close"]
        if len(close_15m) < 34:
            return False

        margin_range = high_15m.iloc[-34:].max() - low_15m.iloc[-34:].min()
        rvol_curr = ctx_15m["rvol_curr"] if ctx_15m["rvol_curr"] > 0 else 1e-5
        wave_efficiency = margin_range / rvol_curr
        mfi_check = (ctx_15m["mfi"].iloc[-12:] >= 70.0).any()

        return bool(wave_triggered and (rvol_curr >= 0.6) and (wave_efficiency > 0.35) and mfi_check)
    except Exception:
        return False


def hafiza_yukle():
    hafiza = {"kayitlar": {}}
    if os.path.exists(MERKEZI_HAFIZA_DOSYASI):
        try:
            with open(MERKEZI_HAFIZA_DOSYASI, "r") as f:
                data = json.load(f)
                if isinstance(data, dict):
                    hafiza = data if "kayitlar" in data else {"kayitlar": data}
        except Exception:
            hafiza = {"kayitlar": {}}

    simdi_epoch = time.time()
    on_gun_sn = 10 * 24 * 3600
    temiz_kayitlar = {}

    for kural, hisseler in hafiza.get("kayitlar", {}).items():
        temiz_kayitlar[kural] = {}
        if isinstance(hisseler, dict):
            for hisse, detay in hisseler.items():
                zaman = detay.get("zaman", 0) if isinstance(detay, dict) else detay
                if simdi_epoch - zaman <= on_gun_sn:
                    temiz_kayitlar[kural][hisse] = (
                        detay
                        if isinstance(detay, dict)
                        else {"zaman": zaman, "ilk_fiyat": 0.0, "tekrar_sayisi": 1}
                    )

    return {"kayitlar": temiz_kayitlar}


def hafiza_kaydet(hafiza):
    with open(MERKEZI_HAFIZA_DOSYASI, "w") as f:
        json.dump(hafiza, f, indent=4)


def piyasa_zaman_kontrolu():
    if os.environ.get("FORCE_RUN", "false").lower() == "true":
        return True

    simdi = datetime.now(TZ_TR)
    if simdi.weekday() >= 5:
        return False

    baslangic = simdi.replace(hour=9, minute=30, second=0, microsecond=0)
    bitis = simdi.replace(hour=18, minute=35, second=0, microsecond=0)
    return baslangic <= simdi <= bitis


def send_ntfy(message, baslik):
    try:
        safe_baslik = baslik.encode("ascii", "ignore").decode("ascii")
        headers = {"Title": safe_baslik, "Priority": "high"}
        res = requests.post(
            NTFY_URL, data=message.encode("utf-8"), headers=headers, timeout=10
        )
        print(f"Ntfy Yanıtı ({safe_baslik}): {res.status_code}")
    except Exception as e:
        print(f"Ntfy Mesaj Hatası: {e}")


def download_with_retry(chunk, interval, period, max_retries=4):
    for attempt in range(1, max_retries + 1):
        try:
            df_all = yf.download(
                chunk, period=period, interval=interval, group_by="ticker", progress=False, threads=False
            )
            if df_all is not None and not df_all.empty:
                return df_all
        except Exception as e:
            print(f"  [Uyarı] İndirme hatası ({interval}, Deneme {attempt}/{max_retries}): {e}")
            time.sleep(2 * attempt)
    return pd.DataFrame()


def extract_ticker_df(df_all, clean_ticker, chunk):
    try:
        if df_all is None or df_all.empty:
            return pd.DataFrame()

        if isinstance(df_all.columns, pd.MultiIndex):
            if clean_ticker in df_all.columns.levels[0]:
                sub_df = df_all[clean_ticker].dropna(how="all")
                if not sub_df.empty:
                    return sub_df

        if len(chunk) == 1:
            return df_all.copy()

        cols = [col for col in df_all.columns if isinstance(col, tuple) and clean_ticker in col]
        if cols:
            sub_df = df_all.xs(clean_ticker, level=0, axis=1).dropna(how="all")
            if not sub_df.empty:
                return sub_df
    except Exception:
        pass
    return pd.DataFrame()


def build_1h_context(df_1h):
    work = df_1h.copy()
    if isinstance(work.columns, pd.MultiIndex):
        work.columns = work.columns.get_level_values(0)

    close = work["Close"]
    high = work["High"]
    low = work["Low"]
    volume = work["Volume"]

    delta = close.diff()
    gain = delta.where(delta > 0, 0.0).rolling(14).mean()
    loss = (-delta.where(delta < 0, 0.0)).rolling(14).mean()
    rsi_ser = 100.0 - (100.0 / (1.0 + gain / (loss + 1e-10)))

    mfi_ser = calculate_mfi(high, low, close, volume, 14)
    plus_di_ser, minus_di_ser = calculate_dmi(high, low, close, 14)
    rvol_ser = volume / volume.rolling(20).mean()
    wave_breakout, wave_pos = check_wave_margins(work, lookback=3, threshold_multiplier=0.80)
    hma20_ser = calculate_hma(close, 20)

    return {
        "close": close,
        "high": high,
        "low": low,
        "volume": volume,
        "close_curr": close.iloc[-1],
        "rsi_curr": rsi_ser.iloc[-1],
        "mfi": mfi_ser,
        "mfi_curr": mfi_ser.iloc[-1],
        "plus_di": plus_di_ser,
        "minus_di": minus_di_ser,
        "plus_di_curr": plus_di_ser.iloc[-1],
        "minus_di_curr": minus_di_ser.iloc[-1],
        "rvol_curr": rvol_ser.iloc[-1],
        "wave_breakout": wave_breakout,
        "wave_pos": wave_pos,
        "hma20": hma20_ser,
        "hma20_curr": hma20_ser.iloc[-1] if not hma20_ser.empty else 0.0,
    }


def build_15m_context(df_15m):
    work = df_15m.copy()
    if isinstance(work.columns, pd.MultiIndex):
        work.columns = work.columns.get_level_values(0)

    close = work["Close"]
    high = work["High"]
    low = work["Low"]
    volume = work["Volume"]

    mfi_ser = calculate_mfi(high, low, close, volume, 14)
    rvol_ser = volume / volume.rolling(20).mean()
    plus_di_ser, minus_di_ser = calculate_dmi(high, low, close, 14)
    cmf_ser = calculate_cmf(high, low, close, volume, 20)
    wave_breakout, wave_pos = check_wave_margins(work, lookback=3, threshold_multiplier=0.80)

    tenkan_9 = (high.rolling(9).max() + low.rolling(9).min()) / 2.0
    kijun_26 = (high.rolling(26).max() + low.rolling(26).min()) / 2.0
    senkou_span_a = (tenkan_9 + kijun_26) / 2.0
    span_b = (high.rolling(52).max() + low.rolling(52).min()) / 2.0
    hma9_ser = calculate_hma(close, 9)

    return {
        "close": close,
        "high": high,
        "low": low,
        "volume": volume,
        "close_curr": close.iloc[-1],
        "mfi": mfi_ser,
        "mfi_curr": mfi_ser.iloc[-1],
        "rvol": rvol_ser,
        "rvol_curr": rvol_ser.iloc[-1] if not pd.isna(rvol_ser.iloc[-1]) else 1.0,
        "plus_di": plus_di_ser,
        "minus_di": minus_di_ser,
        "plus_di_curr": plus_di_ser.iloc[-1],
        "minus_di_curr": minus_di_ser.iloc[-1],
        "cmf_curr": cmf_ser.iloc[-1],
        "wave_breakout": wave_breakout,
        "wave_pos": wave_pos,
        "senkou_span_a": senkou_span_a,
        "span_b": span_b,
        "hma9": hma9_ser,
    }


def run_scanner():
    if not piyasa_zaman_kontrolu():
        print("Manuel tetikleme algılanmadı veya seans dışı (FORCE_RUN aktif değil). Tarama atlanıyor.")
        return

    simdi_epoch = time.time()
    is_manual_run = os.environ.get("FORCE_RUN", "false").lower() == "true"

    print(
        f"[{datetime.now(TZ_TR).strftime('%Y-%m-%d %H:%M:%S')}] Yenilenmiş Tarama Sistemi Başlatıldı... (Manuel Mod: {is_manual_run})"
    )

    tum_hafiza = hafiza_yukle()
    toplanan_sinyaller = []

    chunk_size = 40
    stock_chunks = [STOCKS[i : i + chunk_size] for i in range(0, len(STOCKS), chunk_size)]

    def fetch_chunk_data(chunk_idx, chunk):
        print(f"Grup {chunk_idx}/{len(stock_chunks)} verileri indiriliyor ({len(chunk)} hisse)...")
        df_1h_all = download_with_retry(chunk, "1h", "2mo")
        df_15m_all = download_with_retry(chunk, "15m", "10d")
        return chunk_idx, chunk, df_1h_all, df_15m_all

    chunk_results = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as executor:
        futures = [executor.submit(fetch_chunk_data, idx, ch) for idx, ch in enumerate(stock_chunks, 1)]
        for future in concurrent.futures.as_completed(futures):
            try:
                chunk_results.append(future.result())
            except Exception as exc:
                print(f"Grup indirme sırasında hata: {exc}")

    chunk_results.sort(key=lambda x: x[0])

    for _, chunk, df_1h_all, df_15m_all in chunk_results:
        for clean_ticker in chunk:
            temiz_isim = clean_ticker.replace(".IS", "")
            tetiklenen_str = []
            guncel_fiyat = 0.0
            toplam_puan = 0.0

            rsi_1h = 0.0
            mfi_1h = 50.0
            plus_di_1h = 0.0
            konum_1h = 50.0
            rvol_1h = 0.0

            mfi_15m = 50.0
            plus_di_15m = 0.0
            son_cmf = 0.0
            rvol_15m = 1.0

            try:
                def kayit_guncelle(kural_adi):
                    if kural_adi not in tum_hafiza["kayitlar"]:
                        tum_hafiza["kayitlar"][kural_adi] = {}

                    mevcut_kayit = tum_hafiza["kayitlar"][kural_adi].get(clean_ticker)
                    if mevcut_kayit:
                        mevcut_kayit["son_fiyat"] = guncel_fiyat
                        mevcut_kayit["tekrar_sayisi"] = mevcut_kayit.get("tekrar_sayisi", 1) + 1
                        son_zaman = mevcut_kayit.get("zaman", simdi_epoch)
                    else:
                        tum_hafiza["kayitlar"][kural_adi][clean_ticker] = {
                            "zaman": simdi_epoch,
                            "ilk_fiyat": guncel_fiyat,
                            "son_fiyat": guncel_fiyat,
                            "tekrar_sayisi": 1,
                        }
                        son_zaman = simdi_epoch

                    if is_manual_run:
                        return True
                    return simdi_epoch - son_zaman > COOLDOWN_SECONDS

                df_1h = extract_ticker_df(df_1h_all, clean_ticker, chunk)
                ctx_1h = None
                if not df_1h.empty and len(df_1h) >= 40:
                    ctx_1h = build_1h_context(df_1h)
                    if not pd.isna(ctx_1h["close_curr"]) and not pd.isna(ctx_1h["volume"].iloc[-1]):
                        guncel_fiyat = float(ctx_1h["close_curr"])
                        rsi_1h = float(ctx_1h["rsi_curr"]) if not pd.isna(ctx_1h["rsi_curr"]) else 0.0
                        mfi_1h = float(ctx_1h["mfi_curr"]) if not pd.isna(ctx_1h["mfi_curr"]) else 50.0
                        plus_di_1h = float(ctx_1h["plus_di_curr"]) if not pd.isna(ctx_1h["plus_di_curr"]) else 0.0
                        konum_1h = float(ctx_1h["wave_pos"])
                        rvol_1h = float(ctx_1h["rvol_curr"]) if not pd.isna(ctx_1h["rvol_curr"]) else 0.0

                        close_1h = ctx_1h["close"]
                        high_1h = ctx_1h["high"]
                        low_1h = ctx_1h["low"]
                        hma20_1h = ctx_1h["hma20"]
                        hma20_1h_curr = ctx_1h["hma20_curr"]
                        plus_di_ser_1h = ctx_1h["plus_di"]
                        minus_di_ser_1h = ctx_1h["minus_di"]
                        minus_di_1h = ctx_1h["minus_di_curr"]
                        mfi_ser_1h = ctx_1h["mfi"]

                        if hma20_1h_curr and (guncel_fiyat > hma20_1h_curr) and (rsi_1h > 50) and (plus_di_1h > 25) and ctx_1h["wave_breakout"]:
                            if kayit_guncelle("1h_dalga_gorsel"):
                                tetiklenen_str.append("1 Saat Yakala")
                                toplam_puan += 25.0

                        if hma20_1h_curr and (guncel_fiyat > hma20_1h_curr) and (rvol_1h >= 2.0) and ctx_1h["wave_breakout"]:
                            if kayit_guncelle("deli_gitan_1h"):
                                tetiklenen_str.append("DELİRDİ 1 Saat")
                                toplam_puan += 35.0

                        # 🦁 ASLAN 1 SAAT
                        try:
                            if (not hma20_1h.empty) and (len(hma20_1h) >= 2) and (not pd.isna(hma20_1h_curr)) and (not pd.isna(hma20_1h.iloc[-2])):
                                hma20_fiyatin_altinda = guncel_fiyat >= hma20_1h_curr
                                hma20_yeni_kesis = (close_1h.iloc[-2] <= hma20_1h.iloc[-2]) and (guncel_fiyat > hma20_1h_curr)
                                if (plus_di_1h >= 30.0) and (mfi_1h >= 60.0) and (hma20_fiyatin_altinda or hma20_yeni_kesis):
                                    if kayit_guncelle("aslan_1h"):
                                        tetiklenen_str.append("Aslan 1 saat")
                                        toplam_puan += 30.0
                        except Exception:
                            pass

                        # 🎯 SÜPER 5 CROSS (+DI > 20 ve -DI Keser/Üstünde, MFI > 69 / Keser, HMA 20 Altında / Keser)
                        try:
                            di_plus_gt_20_ve_ustunde = (
                                (not pd.isna(plus_di_1h))
                                and (not pd.isna(minus_di_1h))
                                and (len(plus_di_ser_1h) >= 2)
                                and (len(minus_di_ser_1h) >= 2)
                                and (not pd.isna(plus_di_ser_1h.iloc[-2]))
                                and (not pd.isna(minus_di_ser_1h.iloc[-2]))
                                and (plus_di_1h > 20.0)
                                and (
                                    ((plus_di_ser_1h.iloc[-2] <= minus_di_ser_1h.iloc[-2]) and (plus_di_1h > minus_di_1h))
                                    or (plus_di_1h > minus_di_1h)
                                )
                            )

                            mfi_69_veya_kesis = (
                                (len(mfi_ser_1h) >= 2)
                                and (not pd.isna(mfi_1h))
                                and (not pd.isna(mfi_ser_1h.iloc[-2]))
                                and (
                                    (mfi_1h > 69.0)
                                    or ((mfi_ser_1h.iloc[-2] <= 69.0) and (mfi_1h > 69.0))
                                )
                            )

                            hma20_1h_sarti = (
                                (not hma20_1h.empty)
                                and (len(hma20_1h) >= 2)
                                and (not pd.isna(hma20_1h_curr))
                                and (not pd.isna(hma20_1h.iloc[-2]))
                                and (
                                    (guncel_fiyat >= hma20_1h_curr)
                                    or ((close_1h.iloc[-2] <= hma20_1h.iloc[-2]) and (guncel_fiyat > hma20_1h_curr))
                                )
                            )

                            if di_plus_gt_20_ve_ustunde and mfi_69_veya_kesis and hma20_1h_sarti:
                                if kayit_guncelle("super_5_bb_cross"):
                                    tetiklenen_str.append("SÜPER 5 CROSS (Marj Teyitli)")
                                    toplam_puan += 45.0
                        except Exception:
                            pass

                        # 🧪 ÖZEL DENEY (1 Saatlik: 1 Saat Yakala + SÜPER 5 CROSS + 22 Bar Zirve/Orta/MA Kırılımı)
                        try:
                            ozel_hma20_ok = (
                                (not hma20_1h.empty)
                                and (len(hma20_1h) >= 2)
                                and (not pd.isna(hma20_1h_curr))
                                and (not pd.isna(hma20_1h.iloc[-2]))
                                and (
                                    (guncel_fiyat >= hma20_1h_curr)
                                    or ((close_1h.iloc[-2] <= hma20_1h.iloc[-2]) and (guncel_fiyat > hma20_1h_curr))
                                )
                            )
                            ozel_rsi_ok = (not pd.isna(rsi_1h)) and (rsi_1h > 50.0)
                            ozel_di_ok = (
                                (not pd.isna(plus_di_1h))
                                and (not pd.isna(minus_di_1h))
                                and (len(plus_di_ser_1h) >= 2)
                                and (len(minus_di_ser_1h) >= 2)
                                and (not pd.isna(plus_di_ser_1h.iloc[-2]))
                                and (not pd.isna(minus_di_ser_1h.iloc[-2]))
                                and (plus_di_1h > 24.0)
                                and (plus_di_ser_1h.iloc[-2] <= minus_di_ser_1h.iloc[-2])
                                and (plus_di_1h > minus_di_1h)
                            )
                            ozel_mfi_ok = (
                                (len(mfi_ser_1h) >= 2)
                                and (not pd.isna(mfi_1h))
                                and (not pd.isna(mfi_ser_1h.iloc[-2]))
                                and (
                                    (mfi_1h >= 50.0)
                                    or ((mfi_ser_1h.iloc[-2] < 50.0) and (mfi_1h >= 50.0))
                                )
                            )

                            hhv22_prev = high_1h.rolling(22).max().shift(1)
                            llv22_curr = low_1h.rolling(22).min()
                            hhv22_curr = high_1h.rolling(22).max()
                            mid22_curr = (hhv22_curr + llv22_curr) / 2.0

                            ozel_hhv22_cross = (
                                (len(hhv22_prev) >= 2)
                                and (not pd.isna(hhv22_prev.iloc[-2]))
                                and (not pd.isna(hhv22_prev.iloc[-1]))
                                and (close_1h.iloc[-2] <= hhv22_prev.iloc[-2])
                                and (guncel_fiyat > hhv22_prev.iloc[-1])
                            )
                            ozel_mid22_ok = (
                                (len(mid22_curr) >= 2)
                                and (not pd.isna(mid22_curr.iloc[-2]))
                                and (not pd.isna(mid22_curr.iloc[-1]))
                                and (
                                    (guncel_fiyat >= mid22_curr.iloc[-1])
                                    or ((close_1h.iloc[-2] <= mid22_curr.iloc[-2]) and (guncel_fiyat > mid22_curr.iloc[-1]))
                                )
                            )

                            sma5_1h = close_1h.rolling(5).mean()
                            sma22_1h = close_1h.rolling(22).mean()
                            ozel_ma5_22_cross = (
                                (len(sma5_1h) >= 2)
                                and (len(sma22_1h) >= 2)
                                and (not pd.isna(sma5_1h.iloc[-2]))
                                and (not pd.isna(sma22_1h.iloc[-2]))
                                and (not pd.isna(sma5_1h.iloc[-1]))
                                and (not pd.isna(sma22_1h.iloc[-1]))
                                and (sma5_1h.iloc[-2] <= sma22_1h.iloc[-2])
                                and (sma5_1h.iloc[-1] > sma22_1h.iloc[-1])
                            )

                            if ozel_hma20_ok and ozel_rsi_ok and ozel_di_ok and ozel_mfi_ok and (ozel_hhv22_cross or ozel_mid22_ok or ozel_ma5_22_cross):
                                if kayit_guncelle("ozel_deney"):
                                    tetiklenen_str.append("Özel deney")
                                    toplam_puan += 40.0
                        except Exception:
                            pass

                df_15m = extract_ticker_df(df_15m_all, clean_ticker, chunk)
                if not df_15m.empty and len(df_15m) >= 40:
                    ctx_15m = build_15m_context(df_15m)
                    if not pd.isna(ctx_15m["close_curr"]) and not pd.isna(ctx_15m["volume"].iloc[-1]):
                        if guncel_fiyat == 0.0:
                            guncel_fiyat = float(ctx_15m["close_curr"])
                        mfi_15m = float(ctx_15m["mfi_curr"]) if not pd.isna(ctx_15m["mfi_curr"]) else 50.0
                        rvol_15m = float(ctx_15m["rvol_curr"])
                        plus_di_15m = float(ctx_15m["plus_di_curr"]) if not pd.isna(ctx_15m["plus_di_curr"]) else 0.0
                        son_cmf = float(ctx_15m["cmf_curr"]) if not pd.isna(ctx_15m["cmf_curr"]) else 0.0

                        close_15m = ctx_15m["close"]
                        minus_di_15m = ctx_15m["minus_di_curr"]
                        senkou_span_a = ctx_15m["senkou_span_a"]
                        span_b_15m = ctx_15m["span_b"]

                        # 🤪 MANYAK 1 SAAT
                        try:
                            bb_mid_15m = close_15m.rolling(20).mean()
                            cond_15m_manyak = (
                                ctx_15m["wave_breakout"]
                                and (rvol_15m >= 1.2)
                                and (mfi_15m > 60.0)
                                and (plus_di_15m > 20.0)
                                and (plus_di_15m > minus_di_15m)
                                and (not pd.isna(bb_mid_15m.iloc[-1]))
                                and (close_15m.iloc[-1] > bb_mid_15m.iloc[-1])
                            )
                            cond_1h_manyak = (
                                ctx_1h is not None
                                and bool(ctx_1h["hma20_curr"])
                                and (not pd.isna(ctx_1h["close_curr"]))
                                and (not pd.isna(ctx_1h["hma20_curr"]))
                                and (ctx_1h["close_curr"] > ctx_1h["hma20_curr"])
                                and (rsi_1h > 50.0)
                                and (plus_di_1h > 24.0)
                            )
                            if cond_15m_manyak and cond_1h_manyak:
                                if kayit_guncelle("manyak_1h"):
                                    tetiklenen_str.append("MANYAK 1 Saat")
                                    toplam_puan += 30.0
                        except Exception:
                            pass

                        # 🌿 ÇEKİRGE
                        if ctx_1h is not None and scan_cekirge(df_15m, df_1h, ctx_1h, ctx_15m):
                            if kayit_guncelle("cekirge_15m"):
                                tetiklenen_str.append("ÇEKİRGE")
                                toplam_puan += 45.0

                        # 🦅 KARTAL 15DK
                        if ctx_1h is not None and scan_kartal_15dk(df_15m, df_1h, ctx_1h, ctx_15m):
                            if kayit_guncelle("kartal_15dk"):
                                tetiklenen_str.append("KARTAL 15dk")
                                toplam_puan += 45.0

                        # 🟢 TEHLİKELİ HİBRİT
                        try:
                            konum_yuzde_1h_curr = ctx_1h["wave_pos"] if ctx_1h is not None else get_wave_position(df_15m)
                            bulut_kalinligi = (senkou_span_a - span_b_15m).abs()
                            daralan_bulut = bulut_kalinligi.iloc[-1] < bulut_kalinligi.rolling(20).mean().iloc[-1]

                            hma9_15m = ctx_15m["hma9"]
                            if not hma9_15m.empty and len(hma9_15m) >= 2 and len(senkou_span_a) >= 2:
                                hma9_span_a_kesisim = (hma9_15m.iloc[-2] <= senkou_span_a.iloc[-2]) and (hma9_15m.iloc[-1] > senkou_span_a.iloc[-1])
                                hma9_span_a_ustunde = hma9_15m.iloc[-1] >= senkou_span_a.iloc[-1]
                                hull_span_trigger = hma9_span_a_kesisim or hma9_span_a_ustunde
                            else:
                                hull_span_trigger = False

                            if (0.0 <= konum_yuzde_1h_curr <= 15.0) and (mfi_15m > 50.0) and (plus_di_15m > 20.0) and (son_cmf > 0.0) and daralan_bulut and hull_span_trigger:
                                if kayit_guncelle("dip_hibrit"):
                                    tetiklenen_str.append("TEHLİKELİ HİBRİT")
                                    toplam_puan += 30.0
                        except Exception:
                            pass

                if tetiklenen_str:
                    if toplam_puan == 0:
                        toplam_puan = 25.0

                    try:
                        live_tk = yf.Ticker(clean_ticker)
                        live_price = live_tk.fast_info["lastPrice"]
                        if live_price is not None and not math.isnan(float(live_price)) and float(live_price) > 0:
                            guncel_fiyat = float(live_price)
                    except Exception:
                        pass

                    strats_upper_chk = [s.upper() for s in tetiklenen_str]
                    has_both_1h_chk = ("1 SAAT YAKALA" in strats_upper_chk) and ("DELİRDİ 1 SAAT" in strats_upper_chk)
                    has_kartal15_chk = "KARTAL 15DK" in strats_upper_chk
                    strat_count_chk = len(tetiklenen_str)

                    if has_both_1h_chk:
                        ozel_oncelik = 4
                    elif has_kartal15_chk or strat_count_chk >= 2:
                        ozel_oncelik = 2
                    else:
                        ozel_oncelik = 1

                    toplanan_sinyaller.append({
                        "temiz_isim": temiz_isim,
                        "fiyat": guncel_fiyat,
                        "puan": toplam_puan,
                        "ozel_oncelik": ozel_oncelik,
                        "stratejiler": tetiklenen_str,
                        "rsi_1h": rsi_1h,
                        "mfi_1h": mfi_1h,
                        "plus_di_1h": plus_di_1h,
                        "rvol_1h": rvol_1h,
                        "konum_1h": konum_1h,
                        "mfi_15m": mfi_15m,
                        "plus_di_15m": plus_di_15m,
                        "cmf": son_cmf,
                        "rvol_15m": rvol_15m,
                    })
                    hafiza_kaydet(tum_hafiza)
                    print(f"  > {clean_ticker} inceleniyor... 🎯 Sinyal Yakalandı! (Fiyat: ₺{guncel_fiyat:.2f})")
                else:
                    print(f"  > {clean_ticker} inceleniyor... [Temiz]")

            except Exception as e:
                print(f"  > Hata oluştu ({clean_ticker}): {e}")
                continue

    if toplanan_sinyaller:
        toplanan_sinyaller.sort(key=lambda x: (x["ozel_oncelik"], len(x["stratejiler"]), x["puan"]), reverse=True)

        grup_boyutu = 3
        for i in range(0, len(toplanan_sinyaller), grup_boyutu):
            alt_grup = toplanan_sinyaller[i : i + grup_boyutu]
            mesaj_satirlari = ["----------------------------------------"]

            for item in alt_grup:
                strats_upper = [s.upper() for s in item["stratejiler"]]
                has_both_1h = ("1 SAAT YAKALA" in strats_upper) and ("DELİRDİ 1 SAAT" in strats_upper)
                strat_count = len(item["stratejiler"])

                if has_both_1h:
                    prefix = "👑🚨 DİKKAT: 1S ÇİFTE ALARM 👑🚨"
                elif strat_count >= 3:
                    prefix = "🚀🚀🚀 Hisse:"
                elif strat_count == 2:
                    prefix = "🚀🚀 Hisse:"
                else:
                    prefix = "🚀 Hisse:"

                mesaj_satirlari.append(f"{prefix} 🟦 {item['temiz_isim']} 🟦 | Fiyat: ₺{item['fiyat']:.2f}")

                for strat in item["stratejiler"]:
                    strat_upper = strat.upper()
                    if "SÜPER 5 CROSS" in strat_upper:
                        mesaj_satirlari.append(f"• 🎯🎯 {strat} (1s MFI:{item['mfi_1h']:.1f} | 1s +DI:{item['plus_di_1h']:.1f})")
                    elif "ÖZEL DENEY" in strat_upper:
                        mesaj_satirlari.append(f"• 🧪✨ {strat} (1s MFI:{item['mfi_1h']:.1f} | 1s +DI:{item['plus_di_1h']:.1f} | 1s RSI:{item['rsi_1h']:.1f})")
                    elif "KARTAL 15DK" in strat_upper:
                        mesaj_satirlari.append(f"• 🦅⚡ {strat} (MFI:{item['mfi_15m']:.1f} | +DI:{item['plus_di_15m']:.1f})")
                    elif "ÇEKİRGE" in strat_upper:
                        mesaj_satirlari.append(f"• 🌿🚀🐕 {strat} (MFI:{item['mfi_15m']:.1f} | RVOL:{item['rvol_15m']:.1f} | +DI:{item['plus_di_15m']:.1f})")
                    elif "TEHLİKELİ HİBRİT" in strat_upper:
                        mesaj_satirlari.append(f"• 🟢🟢🟢 {strat} (MFI:{item['mfi_15m']:.1f} | CMF:{item['cmf']:.2f} | Konum:%{item['konum_1h']:.1f})")
                    elif "DELİRDİ" in strat_upper and "1 SAAT" in strat_upper:
                        mesaj_satirlari.append(f"• 💥💥💥 {strat} (1s RVOL:{item['rvol_1h']:.2f} | 1s RSI:{item['rsi_1h']:.1f} | 1s Konum:%{item['konum_1h']:.1f})")
                    elif "MANYAK" in strat_upper and "1 SAAT" in strat_upper:
                        mesaj_satirlari.append(f"• 🤪🤪🤪 {strat} (1s RVOL:{item['rvol_1h']:.2f} | 1s RSI:{item['rsi_1h']:.1f} | 1s Konum:%{item['konum_1h']:.1f})")
                    elif "1 SAAT YAKALA" in strat_upper:
                        mesaj_satirlari.append(f"• ⚫⚫⚫ {strat} (1s RSI:{item['rsi_1h']:.1f} | 1s Konum:%{item['konum_1h']:.1f})")
                    elif "ASLAN 1 SAAT" in strat_upper:
                        mesaj_satirlari.append(f"• 🦁🦁🦁 {strat} (1s MFI:{item['mfi_1h']:.1f} | 1s +DI:{item['plus_di_1h']:.1f})")
                    else:
                        mesaj_satirlari.append(f"• 🟣 {strat}")

                mesaj_satirlari.append("----------------------------------------")

            final_mesaj = "\n".join(mesaj_satirlari)
            send_ntfy(final_mesaj, "BIST Sinyal Raporu")
            time.sleep(0.4)

    print("\nTüm Hisseler tarandı ve süreç tamamlandı.")


if __name__ == "__main__":
    print("Tarama Sistemi başlatıldı...")
    run_scanner()
