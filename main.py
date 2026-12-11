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


# =========================================================================
# 🔌 MADDE 1: VERİ SAĞLAYICI KATMANI (DATA PROVIDER)
# =========================================================================
class YFinanceMarketDataProvider:
  """Veri çekme, temizleme ve anlık fiyat işlemlerini izole eden sağlayıcı katmanı."""

  def __init__(self, max_retries=4):
    self.max_retries = max_retries

  def download_batch(self, chunk, interval, period):
    for attempt in range(1, self.max_retries + 1):
      try:
        df_all = yf.download(
            chunk,
            period=period,
            interval=interval,
            group_by="ticker",
            progress=False,
            threads=False,
        )
        if df_all is not None and not df_all.empty:
          return df_all
      except Exception as e:
        print(f"  [Uyarı] İndirme hatası ({interval}, Deneme {attempt}/{self.max_retries}): {e}")
        time.sleep(2 * attempt)
    return pd.DataFrame()

  def extract_ticker_df(self, df_all, clean_ticker, chunk):
    try:
      if df_all is None or df_all.empty:
        return pd.DataFrame()

      sub_df = pd.DataFrame()
      if isinstance(df_all.columns, pd.MultiIndex):
        if clean_ticker in df_all.columns.levels[0]:
          sub_df = df_all[clean_ticker].dropna(how="all")
        else:
          cols = [col for col in df_all.columns if isinstance(col, tuple) and clean_ticker in col]
          if cols:
            sub_df = df_all.xs(clean_ticker, level=0, axis=1).dropna(how="all")
      elif len(chunk) == 1:
        sub_df = df_all.copy()

      if not sub_df.empty and isinstance(sub_df.columns, pd.MultiIndex):
        sub_df.columns = sub_df.columns.get_level_values(0)

      return sub_df
    except Exception as e:
      print(f"  [Uyarı] Veri ayrıştırma hatası ({clean_ticker}): {e}")
      return pd.DataFrame()

  def fetch_chunk_bundle(self, chunk_idx, total_chunks, chunk):
    # MADDE 2: Kullanılmayan 5m indirmesi kaldırıldı; pencereler indikatör ihtiyacına göre optimize edildi.
    print(f"Grup {chunk_idx}/{total_chunks} verileri indiriliyor ({len(chunk)} hisse)...")
    df_1h_all = self.download_batch(chunk, "1h", "1mo")
    df_15m_all = self.download_batch(chunk, "15m", "7d")
    return chunk_idx, chunk, df_1h_all, df_15m_all

  def get_live_price(self, clean_ticker, fallback_price):
    # MADDE 2: Hızlı ana seriden gelen fiyat korunur, yalnızca fast_info uygunsa güncellenir.
    try:
      live_tk = yf.Ticker(clean_ticker)
      live_price = live_tk.fast_info["lastPrice"]
      if live_price is not None and not math.isnan(float(live_price)) and float(live_price) > 0:
        return float(live_price)
    except Exception:
      pass
    return fallback_price


# =========================================================================
# ⚡ MADDE 3: ÖN ELEME (FAST PRE-FILTER)
# =========================================================================
def passes_fast_prefilter(df, min_bars=40):
  """Ağır indikatör hesaplamalarına girmeden önce bar sayısı, NaN ve sıfır hacim kontrolü yapar."""
  if df is None or df.empty or len(df) < min_bars:
    return False
  last_close = df["Close"].iloc[-1]
  last_vol = df["Volume"].iloc[-1]
  if pd.isna(last_close) or pd.isna(last_vol) or last_close <= 0 or last_vol <= 0:
    return False
  return True


# =========================================================================
# 📐 MADDE 4: VEKTÖREL İNDİKATÖR HESAPLAMA VE ZAMAN DİLİMİ BAZLI TEK SEFERLİK ÖNBELLEK
# =========================================================================
def _fast_wma_np(values, period):
  weights = np.arange(1, period + 1, dtype=float)
  weight_sum = weights.sum()
  out = np.full(len(values), np.nan, dtype=float)
  if len(values) < period:
    return out
  windows = np.lib.stride_tricks.sliding_window_view(values, period)
  out[period - 1:] = np.dot(windows, weights) / weight_sum
  return out


def calculate_hma(series, period=20):
  try:
    if not isinstance(series, pd.Series) or len(series) < period:
      return pd.Series(dtype=float)
    half_per = period // 2
    sqrt_per = int(np.sqrt(period))
    vals = series.to_numpy(dtype=float)
    wma_half = _fast_wma_np(vals, half_per)
    wma_full = _fast_wma_np(vals, period)
    raw_hma = 2.0 * wma_half - wma_full
    hma_vals = _fast_wma_np(raw_hma, sqrt_per)
    return pd.Series(hma_vals, index=series.index)
  except Exception:
    return pd.Series(dtype=float)


def calculate_mfi(high, low, close, volume, period=14):
  try:
    tp = (high + low + close) / 3
    rmf = tp * volume
    delta_tp = tp.diff()
    pos_flow = rmf.where(delta_tp > 0, 0).rolling(period).sum()
    neg_flow = rmf.where(delta_tp < 0, 0).rolling(period).sum()
    mfi = 100 - (100 / (1 + pos_flow / (neg_flow + 1e-10)))
    return mfi
  except Exception:
    return pd.Series(50.0, index=close.index)


def calculate_cmf(high, low, close, volume, period=20):
  try:
    mf_multiplier = ((close - low) - (high - close)) / (high - low + 1e-10)
    mf_volume = mf_multiplier * volume
    cmf = mf_volume.rolling(period).sum() / (volume.rolling(period).sum() + 1e-10)
    return cmf
  except Exception:
    return pd.Series(0.0, index=close.index)


def get_wave_position(df):
  try:
    close = df["Close"].values
    high = df["High"].values
    low = df["Low"].values
    wave_sequence = [4, 8, 5, 8, 9]
    total_cycle = sum(wave_sequence)
    if len(high) < total_cycle:
      total_cycle = len(high)
    recent_high = np.max(high[-total_cycle:])
    recent_low = np.min(low[-total_cycle:])
    margin_range = recent_high - recent_low
    if margin_range == 0:
      return 50.0
    current_close = close[-1]
    pos = ((current_close - recent_low) / margin_range) * 100
    return max(0.0, min(100.0, pos))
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
      prev_p = close[i - 1]
      curr_p = close[i]
      if prev_p <= upper_margin_threshold and curr_p > upper_margin_threshold:
        triggered = True
        break

    return triggered, current_pos
  except Exception:
    return False, 50.0


def check_26bar_wave_breakout(df, lookback=3, threshold_multiplier=0.80):
  """DELİRDİ 1 Saat yapısının 26 bar marj kırılımı (Saatlik dalga yeni taraması için)."""
  try:
    close = df["Close"].values
    high = df["High"].values
    low = df["Low"].values

    bars = 26
    if len(close) < bars + 1 or np.isnan(close[-1]):
      return False

    recent_high = np.max(high[-bars:])
    recent_low = np.min(low[-bars:])
    margin_range = recent_high - recent_low

    if margin_range == 0:
      return False

    upper_margin_threshold = recent_low + (margin_range * threshold_multiplier)

    triggered = False
    for i in range(-lookback, 0):
      if i - 1 < -len(close):
        continue
      prev_p = close[i - 1]
      curr_p = close[i]
      if prev_p <= upper_margin_threshold and curr_p > upper_margin_threshold:
        triggered = True
        break

    return triggered
  except Exception:
    return False


def build_1h_indicators(df_1h):
  """1 saatlik zaman dilimi indikatörlerini tek seferde hesaplar (15m ile karışmaz)."""
  close_1h = df_1h["Close"]
  high_1h = df_1h["High"]
  low_1h = df_1h["Low"]
  volume_1h = df_1h["Volume"]

  delta_1h = close_1h.diff()
  gain_1h = (delta_1h.where(delta_1h > 0, 0)).rolling(14).mean()
  loss_1h = (-delta_1h.where(delta_1h < 0, 0)).rolling(14).mean()
  rs_1h = gain_1h / (loss_1h + 1e-10)
  rsi_1h = (100 - (100 / (1 + rs_1h))).iloc[-1]

  mfi_ser_1h = calculate_mfi(high_1h, low_1h, close_1h, volume_1h, 14)
  mfi_1h = mfi_ser_1h.iloc[-1]

  up_move_1h = high_1h.diff()
  down_move_1h = -low_1h.diff()
  plus_dm_1h = up_move_1h.where((up_move_1h > down_move_1h) & (up_move_1h > 0), 0)
  minus_dm_1h = down_move_1h.where((down_move_1h > up_move_1h) & (down_move_1h > 0), 0)
  tr_1h = pd.concat(
      [high_1h - low_1h, (high_1h - close_1h.shift()).abs(), (low_1h - close_1h.shift()).abs()],
      axis=1,
  ).max(axis=1)

  tr_sum_1h = tr_1h.rolling(14).sum() + 1e-10
  plus_di_ser_1h = 100 * (plus_dm_1h.rolling(14).sum() / tr_sum_1h)
  minus_di_ser_1h = 100 * (minus_dm_1h.rolling(14).sum() / tr_sum_1h)

  plus_di_1h = plus_di_ser_1h.iloc[-1]
  minus_di_1h = minus_di_ser_1h.iloc[-1]

  rvol_1h = (volume_1h / volume_1h.rolling(20).mean()).iloc[-1]
  wave_breakout_1h, konum_1h = check_wave_margins(df_1h, lookback=3, threshold_multiplier=0.80)
  wave_breakout_26_1h = check_26bar_wave_breakout(df_1h, lookback=3, threshold_multiplier=0.80)

  hma20_1h = calculate_hma(close_1h, 20)
  hma20_1h_curr = hma20_1h.iloc[-1] if not hma20_1h.empty else np.nan

  wave_sequence = [4, 8, 5, 8, 9]
  total_cycle = sum(wave_sequence)
  recent_high_1h = high_1h.iloc[-total_cycle:].max()
  recent_low_1h = low_1h.iloc[-total_cycle:].min()
  margin_range_1h = recent_high_1h - recent_low_1h
  efficiency_1h = margin_range_1h / (rvol_1h + 1e-5)

  return {
      "close": close_1h,
      "high": high_1h,
      "low": low_1h,
      "volume": volume_1h,
      "close_curr": close_1h.iloc[-1],
      "rsi": rsi_1h,
      "mfi_ser": mfi_ser_1h,
      "mfi": mfi_1h,
      "plus_di_ser": plus_di_ser_1h,
      "minus_di_ser": minus_di_ser_1h,
      "plus_di": plus_di_1h,
      "minus_di": minus_di_1h,
      "rvol": rvol_1h,
      "wave_breakout": wave_breakout_1h,
      "wave_breakout_26": wave_breakout_26_1h,
      "konum": konum_1h,
      "hma20": hma20_1h,
      "hma20_curr": hma20_1h_curr,
      "efficiency": efficiency_1h,
  }


def build_15m_indicators(df_15m):
  """15 dakikalık zaman dilimi indikatörlerini tek seferde hesaplar (1h ile karışmaz)."""
  close_15m = df_15m["Close"]
  high_15m = df_15m["High"]
  low_15m = df_15m["Low"]
  volume_15m = df_15m["Volume"]

  mfi_ser_15m = calculate_mfi(high_15m, low_15m, close_15m, volume_15m, 14)
  mfi_15m = mfi_ser_15m.iloc[-1]

  rvol_ser_15m = volume_15m / volume_15m.rolling(window=20).mean()
  rvol_15m = rvol_ser_15m.iloc[-1] if not pd.isna(rvol_ser_15m.iloc[-1]) else 1.0

  up_move_15m = high_15m.diff()
  down_move_15m = -low_15m.diff()
  plus_dm_15m = up_move_15m.where((up_move_15m > down_move_15m) & (up_move_15m > 0), 0)
  minus_dm_15m = down_move_15m.where((down_move_15m > up_move_15m) & (down_move_15m > 0), 0)
  tr_15m = pd.concat(
      [high_15m - low_15m, (high_15m - close_15m.shift()).abs(), (low_15m - close_15m.shift()).abs()],
      axis=1,
  ).max(axis=1)

  tr_sum_15m = tr_15m.rolling(14).sum() + 1e-10
  plus_di_ser_15m = 100 * (plus_dm_15m.rolling(14).sum() / tr_sum_15m)
  minus_di_ser_15m = 100 * (minus_dm_15m.rolling(14).sum() / tr_sum_15m)
  plus_di_15m = plus_di_ser_15m.iloc[-1]
  minus_di_15m = minus_di_ser_15m.iloc[-1]

  cmf_15m = calculate_cmf(high_15m, low_15m, close_15m, volume_15m, 20)
  son_cmf = cmf_15m.iloc[-1]

  hma9_15m = calculate_hma(close_15m, 9)
  hma20_15m = calculate_hma(close_15m, 20)

  tenkan_9 = (high_15m.rolling(9).max() + low_15m.rolling(9).min()) / 2
  kijun_26 = (high_15m.rolling(26).max() + low_15m.rolling(26).min()) / 2
  senkou_span_a = (tenkan_9 + kijun_26) / 2
  senkou_span_b = (high_15m.rolling(52).max() + low_15m.rolling(52).min()) / 2

  wave_triggered_15m, _ = check_wave_margins(df_15m, lookback=3, threshold_multiplier=0.80)

  wave_sequence = [4, 8, 5, 8, 9]
  total_cycle = sum(wave_sequence)
  recent_high_15m = high_15m.iloc[-total_cycle:].max()
  recent_low_15m = low_15m.iloc[-total_cycle:].min()
  margin_range_15m = recent_high_15m - recent_low_15m
  rvol_eff_curr = rvol_15m if rvol_15m > 0 else 1e-5
  wave_efficiency_15m = margin_range_15m / rvol_eff_curr

  return {
      "close": close_15m,
      "high": high_15m,
      "low": low_15m,
      "volume": volume_15m,
      "close_curr": close_15m.iloc[-1],
      "mfi_ser": mfi_ser_15m,
      "mfi": mfi_15m,
      "rvol": rvol_15m,
      "plus_di_ser": plus_di_ser_15m,
      "minus_di_ser": minus_di_ser_15m,
      "plus_di": plus_di_15m,
      "minus_di": minus_di_15m,
      "cmf": son_cmf,
      "hma9": hma9_15m,
      "hma20": hma20_15m,
      "span_a": senkou_span_a,
      "span_b": senkou_span_b,
      "wave_triggered": wave_triggered_15m,
      "wave_efficiency": wave_efficiency_15m,
  }


# =========================================================================
# 🌿 ÇEKİRGE STRATEJİSİ (Ön Hesaplanmış 15m + 1h İndikatörleri Kullanır)
# =========================================================================
def scan_cekirge(ind_15m, ind_1h):
  try:
    if ind_15m is None or ind_1h is None:
      return False

    hma20_1h = ind_1h["hma20"]
    if hma20_1h.empty or pd.isna(ind_1h["hma20_curr"]):
      return False

    makro_onay = (
        (ind_1h["efficiency"] > 0.35)
        and (ind_1h["plus_di"] > 25.0)
        and (ind_1h["close_curr"] > ind_1h["hma20_curr"])
    )
    if not makro_onay:
      return False

    close_15m = ind_15m["close"]
    high_15m = ind_15m["high"]
    low_15m = ind_15m["low"]
    mfi_15m = ind_15m["mfi_ser"]

    mfi_60_sarti = (mfi_15m.iloc[-12:] > 60.0).any()

    lowest_k = low_15m.rolling(14).min()
    highest_k = high_15m.rolling(14).max()
    stoch_k = 100 * (close_15m - lowest_k) / (highest_k - lowest_k + 1e-10)
    stoch_esnek = (stoch_k.iloc[-1] <= 25.0) or (stoch_k.iloc[-1] > stoch_k.iloc[-2])

    hma9_15m = ind_15m["hma9"]
    if hma9_15m.empty or len(hma9_15m) < 2:
      return False

    span_a = ind_15m["span_a"]
    span_b = ind_15m["span_b"]

    hma_span_a = (
        (hma9_15m.iloc[-2] <= span_a.iloc[-2] and hma9_15m.iloc[-1] > span_a.iloc[-1])
        or (hma9_15m.iloc[-1] > span_a.iloc[-1])
    )

    bulut_kalinligi = (span_a - span_b).abs()
    daralan_bulut = bulut_kalinligi.iloc[-1] < bulut_kalinligi.rolling(20).mean().iloc[-1]

    sma20 = close_15m.rolling(20).mean()
    std20 = close_15m.rolling(20).std()
    band_width = ((sma20 + (std20 * 2)) - (sma20 - (std20 * 2))) / (sma20 + 1e-10)
    bb_squeeze = band_width.iloc[-1] < band_width.rolling(20).mean().iloc[-1]
    bb_orta_ustu = close_15m.iloc[-1] >= sma20.iloc[-1]

    mikro_tetik = (bb_squeeze or bb_orta_ustu or daralan_bulut) and hma_span_a and mfi_60_sarti and stoch_esnek
    return makro_onay and mikro_tetik
  except Exception as e:
    print(f"  [Hata] scan_cekirge: {e}")
    return False


# =========================================================================
# 🦅 KARTAL DALGASI (15DK - 1S DI/HMA20 YAPILI + SON 12 BAR MFI 70+ MODÜL)
# =========================================================================
def scan_kartal_dalgasi(ind_15m, ind_1h):
  try:
    if ind_15m is None or ind_1h is None:
      return False

    if ind_1h["hma20"].empty or pd.isna(ind_1h["hma20_curr"]) or ind_1h["close_curr"] <= ind_1h["hma20_curr"]:
      return False

    plus_di_ser_1h = ind_1h["plus_di_ser"]
    minus_di_ser_1h = ind_1h["minus_di_ser"]
    plus_di_1h = float(ind_1h["plus_di"])
    minus_di_1h = float(ind_1h["minus_di"])

    di_plus_value_check = plus_di_1h > 25.0
    di_crossover = bool((plus_di_ser_1h.iloc[-2] <= minus_di_ser_1h.iloc[-2]) and (plus_di_1h > minus_di_1h))
    di_above = bool(plus_di_1h > minus_di_1h)

    if not (di_plus_value_check and (di_crossover or di_above)):
      return False

    if not bool(ind_15m["wave_triggered"]):
      return False

    rvol_check = bool(ind_15m["rvol"] >= 0.6)
    efficiency_check = bool(ind_15m["wave_efficiency"] > 0.35)
    mfi_spike_check = bool((ind_15m["mfi_ser"].iloc[-12:] >= 70.0).any())

    return bool(rvol_check and efficiency_check and mfi_spike_check)
  except Exception as e:
    print(f"  [Hata] scan_kartal_dalgasi: {e}")
    return False


def hafiza_yukle():
  hafiza = {"kayitlar": {}}
  if os.path.exists(MERKEZI_HAFIZA_DOSYASI):
    try:
      with open(MERKEZI_HAFIZA_DOSYASI, "r") as f:
        data = json.load(f)
        if isinstance(data, dict):
          if "kayitlar" in data:
            hafiza = data
          else:
            hafiza = {"kayitlar": data}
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

  if baslangic <= simdi <= bitis:
    return True
  return False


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


def run_scanner(provider=None):
  if not piyasa_zaman_kontrolu():
    print("Manuel tetikleme algılanmadı veya seans dışı (FORCE_RUN aktif değil). Tarama atlanıyor.")
    return

  if provider is None:
    provider = YFinanceMarketDataProvider(max_retries=4)

  simdi_epoch = time.time()
  is_manual_run = os.environ.get("FORCE_RUN", "false").lower() == "true"

  print(
      f"[{datetime.now(TZ_TR).strftime('%Y-%m-%d %H:%M:%S')}] Erken Avcı Sistemi Başlatıldı... (Manuel Mod: {is_manual_run})"
  )

  tum_hafiza = hafiza_yukle()
  toplanan_sinyaller = []
  hafiza_degisti = False

  chunk_size = 40
  stock_chunks = [STOCKS[i:i + chunk_size] for i in range(0, len(STOCKS), chunk_size)]

  chunk_results = []
  with concurrent.futures.ThreadPoolExecutor(max_workers=4) as executor:
    futures = [
        executor.submit(provider.fetch_chunk_bundle, idx, len(stock_chunks), ch)
        for idx, ch in enumerate(stock_chunks, 1)
    ]
    for future in concurrent.futures.as_completed(futures):
      try:
        chunk_results.append(future.result())
      except Exception as exc:
        print(f"Grup indirme sırasında hata: {exc}")

  chunk_results.sort(key=lambda x: x[0])

  for chunk_idx, chunk, df_1h_all, df_15m_all in chunk_results:
    for clean_ticker in chunk:
      temiz_isim = clean_ticker.replace(".IS", "")
      tetiklenen_str = []
      guncel_fiyat = 0.0
      toplam_puan = 0.0

      ind_1h = None
      ind_15m = None

      try:
        def kayit_guncelle(kural_adi):
          nonlocal hafiza_degisti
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

          hafiza_degisti = True
          if is_manual_run:
            return True
          return simdi_epoch - son_zaman > COOLDOWN_SECONDS

        df_1h = provider.extract_ticker_df(df_1h_all, clean_ticker, chunk)
        if passes_fast_prefilter(df_1h, min_bars=40):
          ind_1h = build_1h_indicators(df_1h)
          close_curr_1h = ind_1h["close_curr"]
          guncel_fiyat = close_curr_1h

          rsi_1h = ind_1h["rsi"]
          mfi_1h = ind_1h["mfi"]
          mfi_ser_1h = ind_1h["mfi_ser"]
          plus_di_1h = ind_1h["plus_di"]
          minus_di_1h = ind_1h["minus_di"]
          plus_di_ser_1h = ind_1h["plus_di_ser"]
          minus_di_ser_1h = ind_1h["minus_di_ser"]
          rvol_1h = ind_1h["rvol"]
          wave_breakout_1h = ind_1h["wave_breakout"]
          wave_breakout_26_1h = ind_1h["wave_breakout_26"]
          hma20_1h = ind_1h["hma20"]
          hma20_1h_curr = ind_1h["hma20_curr"]
          close_1h = ind_1h["close"]

          # 1 Saat Yakala
          if (not pd.isna(hma20_1h_curr)) and (close_curr_1h > hma20_1h_curr) and (rsi_1h > 50) and (plus_di_1h > 25) and wave_breakout_1h:
            if kayit_guncelle("1h_dalga_gorsel"):
              tetiklenen_str.append("1 Saat Yakala")
              toplam_puan += 25.0

          # DELİRDİ 1 Saat
          if (not pd.isna(hma20_1h_curr)) and (close_curr_1h > hma20_1h_curr) and (rvol_1h >= 2.0) and wave_breakout_1h:
            if kayit_guncelle("deli_gitan_1h"):
              tetiklenen_str.append("DELİRDİ 1 Saat")
              toplam_puan += 35.0

          # 🌊 SAATLİK DALGA (DELİRDİ 1 Saat Yapısının 26 Bar Marj Uyarlaması)
          if (not pd.isna(hma20_1h_curr)) and (close_curr_1h > hma20_1h_curr) and (rvol_1h >= 2.0) and wave_breakout_26_1h:
            if kayit_guncelle("saatlik_dalga"):
              tetiklenen_str.append("Saatlik dalga")
              toplam_puan += 35.0

          # 🤪 MANYAK 1 SAAT KONTROLÜ (DELİRDİ 1 Saat Yapısı - RVOL >= 0.6 - 26 Bar Marj)
          if (not pd.isna(hma20_1h_curr)) and (close_curr_1h > hma20_1h_curr) and (rvol_1h >= 0.6) and wave_breakout_26_1h:
            if kayit_guncelle("manyak_1h"):
              tetiklenen_str.append("MANYAK 1 Saat")
              toplam_puan += 30.0

          # 🦁 ASLAN 1 SAAT KONTROLÜ (+DI>=35, MFI>=60, HMA20)
          try:
            if (not hma20_1h.empty) and (len(hma20_1h) >= 2) and (not pd.isna(hma20_1h_curr)) and (not pd.isna(hma20_1h.iloc[-2])):
              hma20_fiyatin_altinda = close_curr_1h >= hma20_1h_curr
              hma20_yeni_kesis = (close_1h.iloc[-2] <= hma20_1h.iloc[-2]) and (close_curr_1h > hma20_1h_curr)
              aslan_hma20_ok = hma20_fiyatin_altinda or hma20_yeni_kesis

              aslan_di_ok = (not pd.isna(plus_di_1h)) and (plus_di_1h >= 35.0)
              aslan_mfi_ok = (not pd.isna(mfi_1h)) and (mfi_1h >= 60.0)

              if aslan_di_ok and aslan_mfi_ok and aslan_hma20_ok:
                if kayit_guncelle("aslan_1h"):
                  tetiklenen_str.append("Aslan 1 saat")
                  toplam_puan += 30.0
          except Exception as e:
            print(f"  [Hata] Aslan 1h ({clean_ticker}): {e}")

          # 🎯 SÜPER 5 CROSS (1 Saatlik: +DI > 20 ve -DI Keser/Üstünde, MFI > 69 / 69 Keser, HMA 20 Altında / Keser)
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
                    (close_curr_1h >= hma20_1h_curr)
                    or ((close_1h.iloc[-2] <= hma20_1h.iloc[-2]) and (close_curr_1h > hma20_1h_curr))
                )
            )

            if di_plus_gt_20_ve_ustunde and mfi_69_veya_kesis and hma20_1h_sarti:
              if kayit_guncelle("super_5_bb_cross"):
                tetiklenen_str.append("SÜPER 5 CROSS (Marj Teyitli)")
                toplam_puan += 45.0
          except Exception as e:
            print(f"  [Hata] Süper 5 Cross ({clean_ticker}): {e}")

        df_15m = provider.extract_ticker_df(df_15m_all, clean_ticker, chunk)
        if passes_fast_prefilter(df_15m, min_bars=40):
          ind_15m = build_15m_indicators(df_15m)
          if guncel_fiyat == 0.0:
            guncel_fiyat = ind_15m["close_curr"]

          close_15m = ind_15m["close"]
          mfi_15m = ind_15m["mfi"]
          mfi_ser_15m = ind_15m["mfi_ser"]
          plus_di_15m = ind_15m["plus_di"]
          plus_di_ser_15m = ind_15m["plus_di_ser"]
          minus_di_ser_15m = ind_15m["minus_di_ser"]
          son_cmf = ind_15m["cmf"]
          rvol_15m = ind_15m["rvol"]
          hma9_15m = ind_15m["hma9"]
          hma20_15m = ind_15m["hma20"]
          senkou_span_a = ind_15m["span_a"]

          # 🧪 ÖZEL DENEY KONTROLÜ (15dk HMA20 + +DI>30 + MFI>70 + CMF>0)
          try:
            if (not hma20_15m.empty) and (not pd.isna(hma20_15m.iloc[-1])):
              kosul_hma20_15m = close_15m.iloc[-1] > hma20_15m.iloc[-1]
              kosul_plus_di_15m = (not pd.isna(plus_di_15m)) and (plus_di_15m > 30.0)
              kosul_mfi_15m = (not pd.isna(mfi_15m)) and (mfi_15m > 70.0)
              kosul_cmf_15m = (not pd.isna(son_cmf)) and (son_cmf > 0.0)

              if kosul_hma20_15m and kosul_plus_di_15m and kosul_mfi_15m and kosul_cmf_15m:
                if kayit_guncelle("ozel_deney"):
                  tetiklenen_str.append("Özel deney")
                  toplam_puan += 40.0
          except Exception as e:
            print(f"  [Hata] Özel deney ({clean_ticker}): {e}")

          # 🌿 ÇEKİRGE KONTROLÜ
          if ind_1h is not None:
            if scan_cekirge(ind_15m, ind_1h):
              if kayit_guncelle("cekirge_15m"):
                tetiklenen_str.append("ÇEKİRGE")
                toplam_puan += 45.0

          # 🦅 KARTAL DALGASI KONTROLÜ
          if ind_1h is not None:
            if scan_kartal_dalgasi(ind_15m, ind_1h):
              if kayit_guncelle("kartal_dalgasi"):
                tetiklenen_str.append("KARTAL DALGASI")
                toplam_puan += 35.0

          # 🟢 TEHLİKELİ HİBRİT KONTROLÜ
          try:
            if ind_1h is not None:
              up_move_1h_th = ind_1h["high"].diff()
              down_move_1h_th = -ind_1h["low"].diff()
              plus_dm_1h_th = np.where((up_move_1h_th > down_move_1h_th) & (up_move_1h_th > 0), up_move_1h_th, 0.0)
              tr_1h_th = pd.concat(
                  [
                      ind_1h["high"] - ind_1h["low"],
                      (ind_1h["high"] - ind_1h["close"].shift(1)).abs(),
                      (ind_1h["low"] - ind_1h["close"].shift(1)).abs(),
                  ],
                  axis=1,
              ).max(axis=1)
              plus_di_1h_th = (
                  pd.Series(plus_dm_1h_th, index=ind_1h["close"].index).rolling(14).mean()
                  / (tr_1h_th.rolling(14).mean() + 1e-10)
              ) * 100

              if plus_di_1h_th.iloc[-1] > 25.0:
                if not hma9_15m.empty and len(hma9_15m) >= 2 and len(senkou_span_a) >= 2:
                  hma9_esnek = (
                      (hma9_15m.iloc[-2] <= senkou_span_a.iloc[-2] and hma9_15m.iloc[-1] > senkou_span_a.iloc[-1])
                      or (hma9_15m.iloc[-1] > senkou_span_a.iloc[-1])
                  )
                  di_kesisim_15m = (
                      (plus_di_ser_15m.iloc[-2] <= minus_di_ser_15m.iloc[-2])
                      and (plus_di_ser_15m.iloc[-1] > minus_di_ser_15m.iloc[-1])
                  )
                  di_15m_kosul = (plus_di_15m > 20.0) or di_kesisim_15m
                  hibrit_mfi_onay = (
                      (mfi_ser_15m.iloc[-12:] > 70).any()
                      and (mfi_ser_15m.iloc[-4:] > 50).all()
                      and (mfi_15m > 50)
                  )

                  if hma9_esnek and di_15m_kosul and hibrit_mfi_onay and (rvol_15m >= 0.6):
                    if kayit_guncelle("dip_hibrit"):
                      tetiklenen_str.append("TEHLİKELİ HİBRİT")
                      toplam_puan += 30.0
          except Exception as e:
            print(f"  [Hata] Tehlikeli Hibrit ({clean_ticker}): {e}")

        if tetiklenen_str:
          if toplam_puan == 0:
            toplam_puan = 25.0

          guncel_fiyat = provider.get_live_price(clean_ticker, guncel_fiyat)

          strats_upper_chk = [s.upper() for s in tetiklenen_str]
          has_both_1h_chk = ("1 SAAT YAKALA" in strats_upper_chk) and ("DELİRDİ 1 SAAT" in strats_upper_chk)
          strat_count_chk = len(tetiklenen_str)

          if has_both_1h_chk:
            ozel_oncelik = 4
          elif strat_count_chk >= 2:
            ozel_oncelik = 2
          else:
            ozel_oncelik = 1

          toplanan_sinyaller.append({
              "temiz_isim": temiz_isim,
              "fiyat": guncel_fiyat,
              "puan": toplam_puan,
              "ozel_oncelik": ozel_oncelik,
              "stratejiler": tetiklenen_str,
              "rsi_1h": ind_1h["rsi"] if ind_1h else 0.0,
              "mfi_1h": ind_1h["mfi"] if ind_1h else 50.0,
              "plus_di_1h": ind_1h["plus_di"] if ind_1h else 0.0,
              "rvol_1h": ind_1h["rvol"] if ind_1h else 0.0,
              "konum_1h": ind_1h["konum"] if ind_1h else 50.0,
              "mfi_15m": ind_15m["mfi"] if ind_15m else 50.0,
              "plus_di_15m": ind_15m["plus_di"] if ind_15m else 0.0,
              "roc": 0.0,
              "cmf": ind_15m["cmf"] if ind_15m else 0.0,
              "rvol_15m": ind_15m["rvol"] if ind_15m else 1.0,
          })
          print(f"  > {clean_ticker} inceleniyor... 🎯 Sinyal Yakalandı! (Fiyat: ₺{guncel_fiyat:.2f})")
        else:
          print(f"  > {clean_ticker} inceleniyor... [Temiz]")

      except Exception as e:
        print(f"  > Hata oluştu ({clean_ticker}): {e}")
        continue

  if hafiza_degisti:
    hafiza_kaydet(tum_hafiza)

  if toplanan_sinyaller:
    toplanan_sinyaller.sort(key=lambda x: (x["ozel_oncelik"], len(x["stratejiler"]), x["puan"]), reverse=False)

    grup_boyutu = 3
    for i in range(0, len(toplanan_sinyaller), grup_boyutu):
      alt_grup = toplanan_sinyaller[i:i + grup_boyutu]
      mesaj_satirlari = ["----------------------------------------"]

      for item in alt_grup:
        strats_upper = [s.upper() for s in item["stratejiler"]]
        has_both_1h = ("1 SAAT YAKALA" in strats_upper) and ("DELİRDİ 1 SAAT" in strats_upper)
        has_ozel_deney = any("ÖZEL DENEY" in s for s in strats_upper)
        strat_count = len(item["stratejiler"])

        if has_ozel_deney and not has_both_1h:
          prefix = "⚡🧬💥 Hisse:"
        elif has_both_1h:
          prefix = "👑🚨 DİKKAT: 1S ÇİFTE ALARM 👑🚨"
        elif strat_count >= 3:
          prefix = "🚀🚀🚀 Hisse:"
        elif strat_count == 2:
          prefix = "🚀🚀 Hisse:"
        else:
          prefix = "🚀 Hisse:"

        ozel_deney_ek = " [Özel deney]" if has_ozel_deney else ""
        mesaj_satirlari.append(f"{prefix} 🟦 {item['temiz_isim']} 🟦{ozel_deney_ek} | Fiyat: ₺{item['fiyat']:.2f}")

        for strat in item["stratejiler"]:
          strat_upper = strat.upper()
          if "SÜPER 5 CROSS" in strat_upper:
            mesaj_satirlari.append(f"• 🎯🎯 {strat} (1s MFI:{item['mfi_1h']:.1f} | 1s +DI:{item['plus_di_1h']:.1f})")
          elif "ÖZEL DENEY" in strat_upper:
            mesaj_satirlari.append(f"• 🧪✨ {strat} (MFI:{item['mfi_15m']:.1f} | +DI:{item['plus_di_15m']:.1f} | CMF:{item['cmf']:.2f})")
          elif "KARTAL DALGASI" in strat_upper:
            mesaj_satirlari.append(f"• 🦅📊 {strat} (MFI:{item['mfi_15m']:.1f} | +DI:{item['plus_di_15m']:.1f})")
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
          elif "SAATLİK DALGA" in strat_upper:
            mesaj_satirlari.append(f"• 🌊🌊🌊 {strat} (1s RVOL:{item['rvol_1h']:.2f} | 1s RSI:{item['rsi_1h']:.1f} | 1s Konum:%{item['konum_1h']:.1f})")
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
