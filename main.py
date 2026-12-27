from datetime import datetime
import json
import os
import time
import math
import numpy as np
import pandas as pd
import pytz
import requests
import yfinance as yf

# --- AYARLAR VE SABİTLER ---
COOLDOWN_SECONDS = 3600  # Aynı hisse+kural için bildirimler arası süre
TZ_TR = pytz.timezone("Europe/Istanbul")
VERI_GECIKMESI_DK = 15  # Yahoo BIST verisi gecikmeli
INDIRME_THREAD = 8

NTFY_URL = "https://ntfy.sh/borsa_senet"
MERKEZI_HAFIZA_DOSYASI = "borsa_hafiza.json"

# BIST hisseleri (Aralık 2026 pazar listeleri)
STOCKS = sorted(set([
    "A1CAP.IS", "A1YEN.IS", "AAGYO.IS", "ACSEL.IS", "ADEL.IS", "ADESE.IS", "ADGYO.IS", "AEFES.IS", "AFYON.IS",
    "AGESA.IS", "AGHOL.IS", "AGROT.IS", "AGYO.IS", "AHGAZ.IS", "AHSGY.IS", "AKBNK.IS", "AKCNS.IS", "AKENR.IS",
    "AKFGY.IS", "AKFIS.IS", "AKFYE.IS", "AKGRT.IS", "AKHAN.IS", "AKMGY.IS", "AKSA.IS", "AKSEN.IS", "AKSGY.IS",
    "AKSUE.IS", "AKYHO.IS", "ALARK.IS", "ALBRK.IS", "ALBTN.IS", "ALCAR.IS", "ALCTL.IS", "ALFAS.IS", "ALGYO.IS",
    "ALKA.IS", "ALKIM.IS", "ALKLC.IS", "ALTNY.IS", "ALVES.IS", "ANELE.IS", "ANGEN.IS", "ANHYT.IS", "ANSGR.IS",
    "ARASE.IS", "ARCLK.IS", "ARDYZ.IS", "ARENA.IS", "ARFYE.IS", "ARMGD.IS", "ARSAN.IS", "ARTMS.IS", "ARZUM.IS",
    "ASELS.IS", "ASGYO.IS", "ASTOR.IS", "ASUZU.IS", "ATAGY.IS", "ATAKP.IS", "ATATP.IS", "ATATR.IS", "ATEKS.IS",
    "ATLAS.IS", "ATSYH.IS", "AVGYO.IS", "AVHOL.IS", "AVOD.IS", "AVPGY.IS", "AVTUR.IS", "AYCES.IS", "AYDEM.IS",
    "AYEN.IS", "AYGAZ.IS", "AZTEK.IS", "BAGFS.IS", "BAHKM.IS", "BAKAB.IS", "BALSU.IS", "BANVT.IS", "BARMA.IS",
    "BASGZ.IS", "BAYRK.IS", "BEGYO.IS", "BERA.IS", "BESLR.IS", "BESTE.IS", "BETAE.IS", "BEYAZ.IS", "BFREN.IS",
    "BIENY.IS", "BIGCH.IS", "BIGEN.IS", "BIGTK.IS", "BIMAS.IS", "BINBN.IS", "BINHO.IS", "BIOEN.IS", "BIZIM.IS",
    "BJKAS.IS", "BKRGY.IS", "BLCYT.IS", "BLUME.IS", "BMSCH.IS", "BMSTL.IS", "BNTAS.IS", "BOBET.IS", "BORLS.IS",
    "BORSK.IS", "BOSSA.IS", "BRISA.IS", "BRKO.IS", "BRKSN.IS", "BRKVY.IS", "BRLSM.IS", "BRMEN.IS", "BRSAN.IS",
    "BRYAT.IS", "BSOKE.IS", "BTCIM.IS", "BUCIM.IS", "BULGS.IS", "BURCE.IS", "BURVA.IS", "BVSAN.IS", "BYDNR.IS",
    "CANTE.IS", "CASA.IS", "CATES.IS", "CCOLA.IS", "CELHA.IS", "CEMAS.IS", "CEMTS.IS", "CEMZY.IS", "CEOEM.IS",
    "CGCAM.IS", "CIMSA.IS", "CITAS.IS", "CLEBI.IS", "CMBTN.IS", "CONSE.IS", "COSMO.IS", "CRDFA.IS", "CRFSA.IS",
    "CUSAN.IS", "CVKMD.IS", "CWENE.IS", "DAGI.IS", "DAPGM.IS", "DARDL.IS", "DCTTR.IS", "DENGE.IS", "DERHL.IS",
    "DERIM.IS", "DESA.IS", "DESPC.IS", "DEVA.IS", "DGATE.IS", "DGGYO.IS", "DGNMO.IS", "DIRIT.IS", "DITAS.IS",
    "DMRGD.IS", "DMSAS.IS", "DNISI.IS", "DOAS.IS", "DOCO.IS", "DOFER.IS", "DOFRB.IS", "DOGUB.IS", "DOHOL.IS",
    "DOKTA.IS", "DSTKF.IS", "DUNYH.IS", "DURDO.IS", "DURKN.IS", "DYOBY.IS", "DZGYO.IS", "EBEBK.IS", "ECILC.IS",
    "ECOGR.IS", "ECZYT.IS", "EDATA.IS", "EDIP.IS", "EFOR.IS", "EGEEN.IS", "EGEGY.IS", "EGEPO.IS", "EGGUB.IS",
    "EGPRO.IS", "EGSER.IS", "EKDMR.IS", "EKGYO.IS", "EKIM.IS", "EKIZ.IS", "EKOS.IS", "EKSUN.IS", "ELITE.IS",
    "EMKEL.IS", "EMNIS.IS", "EMPAE.IS", "ENDAE.IS", "ENERY.IS", "ENJSA.IS", "ENKAI.IS", "ENSRI.IS", "ENTRA.IS",
    "EPLAS.IS", "ERBOS.IS", "ERCB.IS", "EREGL.IS", "ERSU.IS", "ESCAR.IS", "ESCOM.IS", "ESEN.IS", "ETILR.IS",
    "ETYAT.IS", "EUHOL.IS", "EUKYO.IS", "EUPWR.IS", "EUREN.IS", "EUYO.IS", "EYGYO.IS", "FADE.IS", "FENER.IS",
    "FLAP.IS", "FMIZP.IS", "FONET.IS", "FORMT.IS", "FORTE.IS", "FRIGO.IS", "FRMPL.IS", "FROTO.IS", "FZLGY.IS",
    "GARAN.IS", "GARFA.IS", "GATEG.IS", "GEDIK.IS", "GEDZA.IS", "GENIL.IS", "GENKM.IS", "GENTS.IS", "GEREL.IS",
    "GESAN.IS", "GIPTA.IS", "GLBMD.IS", "GLCVY.IS", "GLRMK.IS", "GLRYH.IS", "GLYHO.IS", "GMTAS.IS", "GOKNR.IS",
    "GOLDA.IS", "GOLTS.IS", "GOODY.IS", "GOZDE.IS", "GRNYO.IS", "GRSEL.IS", "GRTHO.IS", "GSDDE.IS", "GSDHO.IS",
    "GSRAY.IS", "GUBRF.IS", "GUNDG.IS", "GWIND.IS", "GZNMI.IS", "HALKB.IS", "HATEK.IS", "HATSN.IS", "HDFGS.IS",
    "HEDEF.IS", "HEKTS.IS", "HKTM.IS", "HLGYO.IS", "HOROZ.IS", "HRKET.IS", "HTTBT.IS", "HUBVC.IS", "HUNER.IS",
    "HURGZ.IS", "ICBCT.IS", "ICUGS.IS", "IDGYO.IS", "IEYHO.IS", "IHAAS.IS", "IHEVA.IS", "IHGZT.IS", "IHLAS.IS",
    "IHLGM.IS", "IHYAY.IS", "IMASM.IS", "INDES.IS", "INFO.IS", "INGRM.IS", "INTEM.IS", "INTET.IS", "INVEO.IS",
    "INVES.IS", "ISATR.IS", "ISBTR.IS", "ISCTR.IS", "ISDMR.IS", "ISFIN.IS", "ISGSY.IS", "ISGYO.IS", "ISKPL.IS",
    "ISKUR.IS", "ISMEN.IS", "ISSEN.IS", "ISVEA.IS", "ISYAT.IS", "IZENR.IS", "IZFAS.IS", "IZINV.IS", "IZMDC.IS",
    "JANTS.IS", "KAPLM.IS", "KARCL.IS", "KAREL.IS", "KARSN.IS", "KARTN.IS", "KATMR.IS", "KAYSE.IS", "KBORU.IS",
    "KCAER.IS", "KCHOL.IS", "KERVN.IS", "KFEIN.IS", "KGYO.IS", "KIMMR.IS", "KLGYO.IS", "KLKIM.IS", "KLMSN.IS",
    "KLRHO.IS", "KLSER.IS", "KLSYN.IS", "KLYPV.IS", "KMPUR.IS", "KNFRT.IS", "KOCMT.IS", "KONKA.IS", "KONTR.IS",
    "KONYA.IS", "KOPOL.IS", "KORDS.IS", "KOTON.IS", "KPEKS.IS", "KRDMA.IS", "KRDMB.IS", "KRDMD.IS", "KRGYO.IS",
    "KRONT.IS", "KRPLS.IS", "KRSTL.IS", "KRTEK.IS", "KRVGD.IS", "KTLEV.IS", "KTSKR.IS", "KUTPO.IS", "KUVVA.IS",
    "KUYAS.IS", "KZBGY.IS", "KZGYO.IS", "LIDER.IS", "LIDFA.IS", "LILAK.IS", "LINK.IS", "LKMNH.IS", "LMKDC.IS",
    "LOGO.IS", "LRSHO.IS", "LUKSK.IS", "LXGYO.IS", "LYDHO.IS", "LYDYE.IS", "MAALT.IS", "MACKO.IS", "MAGEN.IS",
    "MAKIM.IS", "MAKTK.IS", "MANAS.IS", "MARBL.IS", "MARMR.IS", "MARTI.IS", "MASFN.IS", "MAVI.IS", "MCARD.IS",
    "MEDTR.IS", "MEGAP.IS", "MEGMT.IS", "MEKAG.IS", "MEPET.IS", "MERCN.IS", "MERIT.IS", "MERKO.IS", "METEN.IS",
    "METRO.IS", "MEYSU.IS", "MGROS.IS", "MHRGY.IS", "MIATK.IS", "MMCAS.IS", "MNDRS.IS", "MNDTR.IS", "MOBTL.IS",
    "MOGAN.IS", "MOPAS.IS", "MPARK.IS", "MRGYO.IS", "MRSHL.IS", "MSGYO.IS", "MTRKS.IS", "MTRYO.IS", "MZHLD.IS",
    "NATEN.IS", "NETAS.IS", "NETCD.IS", "NETGL.IS", "NIBAS.IS", "NTGAZ.IS", "NTHOL.IS", "NUGYO.IS", "NUHCM.IS",
    "OBAMS.IS", "OBASE.IS", "ODAS.IS", "ODINE.IS", "OFSYM.IS", "ONCSM.IS", "ONRYT.IS", "ORCAY.IS", "ORGE.IS",
    "ORZAX.IS", "OSMEN.IS", "OSTIM.IS", "OTKAR.IS", "OTTO.IS", "OYAKC.IS", "OYAYO.IS", "OYLUM.IS", "OYYAT.IS",
    "OZATD.IS", "OZGYO.IS", "OZKGY.IS", "OZRDN.IS", "OZSUB.IS", "OZYSR.IS", "PAGYO.IS", "PAHOL.IS", "PAMEL.IS",
    "PAPIL.IS", "PARSN.IS", "PASEU.IS", "PATEK.IS", "PCILT.IS", "PEKGY.IS", "PENGD.IS", "PENTA.IS", "PETKM.IS",
    "PETUN.IS", "PGSUS.IS", "PINSU.IS", "PKART.IS", "PKENT.IS", "PLTUR.IS", "PNLSN.IS", "PNSUT.IS", "POLHO.IS",
    "POLTK.IS", "PRDGS.IS", "PRKAB.IS", "PRKME.IS", "PRZMA.IS", "PSDTC.IS", "PSGYO.IS", "QUAGR.IS", "QUICK.IS",
    "RALYH.IS", "RAYSG.IS", "REEDR.IS", "RGYAS.IS", "RNPOL.IS", "RODRG.IS", "RTALB.IS", "RUBNS.IS", "RUZYE.IS",
    "RYGYO.IS", "RYSAS.IS", "SAFKR.IS", "SAHOL.IS", "SAMAT.IS", "SANEL.IS", "SANFM.IS", "SANKO.IS", "SARAE.IS",
    "SARKY.IS", "SASA.IS", "SAYAS.IS", "SDTTR.IS", "SEGMN.IS", "SEGYO.IS", "SEKFK.IS", "SEKUR.IS", "SELEC.IS",
    "SELVA.IS", "SERNT.IS", "SEYKM.IS", "SILVR.IS", "SISE.IS", "SKBNK.IS", "SKTAS.IS", "SKYLP.IS", "SKYMD.IS",
    "SMART.IS", "SMRTG.IS", "SMRVA.IS", "SNGYO.IS", "SNICA.IS", "SOHOE.IS", "SOKE.IS", "SOKM.IS", "SONME.IS",
    "SRVGY.IS", "SSAAT.IS", "SUNTK.IS", "SURGY.IS", "SUWEN.IS", "SVGYO.IS", "TABGD.IS", "TARKM.IS", "TATEN.IS",
    "TATGD.IS", "TAVHL.IS", "TBORG.IS", "TCELL.IS", "TCKRC.IS", "TDGYO.IS", "TEHOL.IS", "TEKTU.IS", "TERA.IS",
    "TEZOL.IS", "TGSAS.IS", "THYAO.IS", "TKFEN.IS", "TKNKA.IS", "TKNSA.IS", "TLMAN.IS", "TMPOL.IS", "TMSN.IS",
    "TNZTP.IS", "TOASO.IS", "TRALT.IS", "TRCAS.IS", "TRENJ.IS", "TRGYO.IS", "TRHOL.IS", "TRILC.IS", "TRMET.IS",
    "TSGYO.IS", "TSKB.IS", "TSPOR.IS", "TTKOM.IS", "TTRAK.IS", "TUCLK.IS", "TUKAS.IS", "TUPRS.IS", "TUREX.IS",
    "TURGG.IS", "TURSG.IS", "UCAYM.IS", "UFUK.IS", "ULAS.IS", "ULKER.IS", "ULUFA.IS", "ULUSE.IS", "ULUUN.IS",
    "UNLU.IS", "USAK.IS", "USHOL.IS", "VAKBN.IS", "VAKFA.IS", "VAKFN.IS", "VAKKO.IS", "VANGD.IS", "VBTYZ.IS",
    "VERTU.IS", "VERUS.IS", "VESBE.IS", "VESTL.IS", "VEYAS.IS", "VKFYO.IS", "VKGYO.IS", "VKING.IS", "VRGYO.IS",
    "VSNMD.IS", "YAPRK.IS", "YATAS.IS", "YAYLA.IS", "YEOTK.IS", "YESIL.IS", "YGGYO.IS", "YIGIT.IS", "YKBNK.IS",
    "YKSLN.IS", "YUNSA.IS", "YYAPI.IS", "YYLGD.IS", "ZEDUR.IS", "ZERGY.IS", "ZGYO.IS", "ZOREN.IS", "ZRGYO.IS",
]))


# ================= VERİ SAĞLAYICI =================
class YFinanceMarketDataProvider:
  def __init__(self, max_retries=3):
    self.max_retries = max_retries

  def download_batch(self, chunk, interval, period):
    for attempt in range(1, self.max_retries + 1):
      try:
        df_all = yf.download(chunk, period=period, interval=interval, group_by="ticker",
                             progress=False, threads=INDIRME_THREAD)
        if df_all is not None and not df_all.empty:
          return df_all
      except Exception as e:
        print(f"  [Uyarı] İndirme hatası ({interval}, Deneme {attempt}/{self.max_retries}): {e}")
      if attempt < self.max_retries:
        time.sleep(2 * attempt)
    return pd.DataFrame()

  def extract_ticker_df(self, df_all, clean_ticker, chunk):
    try:
      if df_all is None or df_all.empty:
        return pd.DataFrame()
      sub_df = pd.DataFrame()
      if isinstance(df_all.columns, pd.MultiIndex):
        if clean_ticker in df_all.columns.get_level_values(0):
          sub_df = df_all[clean_ticker].dropna(how="all")
      elif len(chunk) == 1:
        sub_df = df_all.copy()
      return sub_df
    except Exception as e:
      print(f"  [Uyarı] Veri ayrıştırma hatası ({clean_ticker}): {e}")
      return pd.DataFrame()

  def fetch_chunk_bundle(self, chunk_idx, total_chunks, chunk):
    print(f"Grup {chunk_idx}/{total_chunks} verileri indiriliyor ({len(chunk)} hisse)...")
    return (self.download_batch(chunk, "1h", "1mo"),
            self.download_batch(chunk, "15m", "7d"))

  def get_live_price(self, clean_ticker, fallback_price):
    try:
      price = yf.Ticker(clean_ticker).fast_info["lastPrice"]
      if price is not None and not math.isnan(float(price)) and float(price) > 0:
        return float(price)
    except Exception:
      pass
    return fallback_price


def passes_fast_prefilter(df, min_bars=40):
  if df is None or df.empty or len(df) < min_bars:
    return False
  c, v = df["Close"].iloc[-1], df["Volume"].iloc[-1]
  return not (pd.isna(c) or pd.isna(v) or c <= 0 or v <= 0)


def tahmini_rvol(df, bar_dakika):
  """Yarım mumun hacmini, geçen süreye göre beklenen hacimle kıyaslar."""
  ort = df["Volume"].iloc[-21:-1].mean()
  if not ort > 0:
    return 0.0
  gecen = (pd.Timestamp.now(tz=df.index.tz) - df.index[-1]).total_seconds() / 60 - VERI_GECIKMESI_DK
  oran = min(max(gecen / bar_dakika, 0.33), 1.0)
  return float(df["Volume"].iloc[-1] / (ort * oran))


# ================= İNDİKATÖRLER =================
def _fast_wma_np(values, period):
  weights = np.arange(1, period + 1, dtype=float)
  out = np.full(len(values), np.nan)
  if len(values) >= period:
    windows = np.lib.stride_tricks.sliding_window_view(values, period)
    out[period - 1:] = np.dot(windows, weights) / weights.sum()
  return out


def calculate_hma(series, period=20):
  if len(series) < period:
    return pd.Series(dtype=float)
  vals = series.to_numpy(dtype=float)
  raw = 2.0 * _fast_wma_np(vals, period // 2) - _fast_wma_np(vals, period)
  return pd.Series(_fast_wma_np(raw, int(np.sqrt(period))), index=series.index)


def calculate_mfi(high, low, close, volume, period=14):
  tp = (high + low + close) / 3
  rmf = tp * volume
  d = tp.diff()
  pos = rmf.where(d > 0, 0).rolling(period).sum()
  neg = rmf.where(d < 0, 0).rolling(period).sum()
  return 100 - (100 / (1 + pos / (neg + 1e-10)))


def calculate_cmf(high, low, close, volume, period=20):
  mult = ((close - low) - (high - close)) / (high - low + 1e-10)
  return (mult * volume).rolling(period).sum() / (volume.rolling(period).sum() + 1e-10)


def get_wave_position(df):
  high, low, close = df["High"].values, df["Low"].values, df["Close"].values
  n = min(34, len(high))
  hi, lo = np.max(high[-n:]), np.min(low[-n:])
  if hi == lo:
    return 50.0
  return max(0.0, min(100.0, (close[-1] - lo) / (hi - lo) * 100))


def check_wave_margins(df, lookback=3, threshold_multiplier=0.80):
  close, high, low = df["Close"].values, df["High"].values, df["Low"].values
  if len(close) < 35 or np.isnan(close[-1]):
    return False, 50.0
  hi, lo = np.max(high[-34:]), np.min(low[-34:])
  pos = get_wave_position(df)
  if hi == lo:
    return False, pos
  esik = lo + (hi - lo) * threshold_multiplier
  triggered = any(close[i - 1] <= esik and close[i] > esik for i in range(-lookback, 0))
  return triggered, pos


def scan_mum_uclu(ind):
  """Yutan Boğa + Sabah Yıldızı + Boğa Harami."""
  if ind is None or len(ind["close"]) < 4:
    return False, ""
  o = ind["open"].to_numpy(dtype=float)
  c = ind["close"].to_numpy(dtype=float)
  if np.isnan(o[-3:]).any() or np.isnan(c[-3:]).any():
    return False, ""
  etiketler = []
  if (o[-2] > c[-2] * 1.002 and c[-1] > o[-1] and o[-1] <= c[-2] * 1.001
      and c[-1] >= o[-2] and (c[-1] - o[-1]) > (o[-2] - c[-2]) * 1.2):
    etiketler.append("Yutan Boğa")
  if (o[-3] > c[-3] * 1.003 and abs(o[-2] - c[-2]) < (o[-3] - c[-3]) * 0.3
      and c[-1] > o[-1] and c[-1] > (o[-3] + c[-3]) / 2.0):
    etiketler.append("Sabah Yıldızı")
  if (o[-2] > c[-2] * 1.003 and c[-1] > o[-1] and o[-1] > c[-2]
      and c[-1] < o[-2] and (o[-2] - c[-2]) > (c[-1] - o[-1]) * 2.0):
    etiketler.append("Boğa Harami")
  return bool(etiketler), "+".join(etiketler)


def _ortak_indikatorler(df):
  o, h, l, c, v = df["Open"], df["High"], df["Low"], df["Close"], df["Volume"]
  delta = c.diff()
  gain = delta.where(delta > 0, 0).rolling(14).mean()
  loss = (-delta.where(delta < 0, 0)).rolling(14).mean()
  rsi = (100 - (100 / (1 + gain / (loss + 1e-10)))).iloc[-1]
  mfi_ser = calculate_mfi(h, l, c, v, 14)
  up, down = h.diff(), -l.diff()
  plus_dm = up.where((up > down) & (up > 0), 0)
  minus_dm = down.where((down > up) & (down > 0), 0)
  tr = pd.concat([h - l, (h - c.shift(1)).abs(), (l - c.shift(1)).abs()], axis=1).max(axis=1)
  tr_sum = tr.rolling(14).sum() + 1e-10
  plus_di = 100 * (plus_dm.rolling(14).sum() / tr_sum)
  minus_di = 100 * (minus_dm.rolling(14).sum() / tr_sum)
  rvol = (v / v.rolling(20).mean()).iloc[-1]
  breakout, konum = check_wave_margins(df)
  hma20 = calculate_hma(c, 20)
  return {
      "open": o, "close": c, "high": h, "low": l, "volume": v,
      "close_curr": c.iloc[-1], "rsi": rsi,
      "mfi_ser": mfi_ser, "mfi": mfi_ser.iloc[-1],
      "plus_di_ser": plus_di, "minus_di_ser": minus_di,
      "plus_di": plus_di.iloc[-1], "minus_di": minus_di.iloc[-1],
      "rvol": rvol, "konum": konum, "breakout": breakout,
      "hma20": hma20, "hma20_curr": hma20.iloc[-1] if not hma20.empty else np.nan,
      "range34": h.iloc[-34:].max() - l.iloc[-34:].min(),
      "son_mum": df.index[-1],
  }


def build_1h_indicators(df):
  ind = _ortak_indikatorler(df)
  ind["rvol_tahmini"] = tahmini_rvol(df, 60)
  ind["efficiency"] = ind["range34"] / (ind["rvol"] + 1e-5)
  return ind


def build_15m_indicators(df):
  ind = _ortak_indikatorler(df)
  h, l, c = ind["high"], ind["low"], ind["close"]
  if pd.isna(ind["rvol"]):
    ind["rvol"] = 1.0
  ind["rvol_tahmini"] = tahmini_rvol(df, 15)
  ind["cmf"] = calculate_cmf(h, l, c, ind["volume"], 20).iloc[-1]
  ind["hma9"] = calculate_hma(c, 9)
  tenkan = (h.rolling(9).max() + l.rolling(9).min()) / 2
  kijun = (h.rolling(26).max() + l.rolling(26).min()) / 2
  ind["span_a"] = (tenkan + kijun) / 2
  ind["span_b"] = (h.rolling(52).max() + l.rolling(52).min()) / 2
  return ind


def scan_cekirge(i15, i1h):
  try:
    if i15 is None or i1h is None or pd.isna(i1h["hma20_curr"]):
      return False
    if not (i1h["efficiency"] > 0.35 and i1h["plus_di"] > 25.0 and i1h["close_curr"] > i1h["hma20_curr"]):
      return False
    c, h, l = i15["close"], i15["high"], i15["low"]
    mfi_sarti = (i15["mfi_ser"].iloc[-12:] > 60.0).any()
    lowest, highest = l.rolling(14).min(), h.rolling(14).max()
    k = 100 * (c - lowest) / (highest - lowest + 1e-10)
    stoch = k.iloc[-1] <= 25.0 or k.iloc[-1] > k.iloc[-2]
    hma9, a, b = i15["hma9"], i15["span_a"], i15["span_b"]
    if len(hma9) < 2:
      return False
    hma_ustu = hma9.iloc[-1] > a.iloc[-1]
    kalinlik = (a - b).abs()
    daralan = kalinlik.iloc[-1] < kalinlik.rolling(20).mean().iloc[-1]
    sma, std = c.rolling(20).mean(), c.rolling(20).std()
    width = (4 * std) / (sma + 1e-10)
    squeeze = width.iloc[-1] < width.rolling(20).mean().iloc[-1]
    orta_ustu = c.iloc[-1] >= sma.iloc[-1]
    return bool((squeeze or orta_ustu or daralan) and hma_ustu and mfi_sarti and stoch)
  except Exception as e:
    print(f"  [Hata] scan_cekirge: {e}")
    return False


# ================= HAFIZA, ZAMAN, BİLDİRİM =================
def hafiza_yukle():
  data = {}
  if os.path.exists(MERKEZI_HAFIZA_DOSYASI):
    try:
      with open(MERKEZI_HAFIZA_DOSYASI) as f:
        data = json.load(f)
    except Exception:
      data = {}
  if not isinstance(data, dict):
    data = {}
  kayitlar = data.get("kayitlar", data)
  sinir = time.time() - 10 * 24 * 3600
  temiz = {}
  for kural, hisseler in kayitlar.items():
    temiz[kural] = {}
    if not isinstance(hisseler, dict):
      continue
    for hisse, d in hisseler.items():
      if not isinstance(d, dict):
        d = {"zaman": d, "ilk_fiyat": 0.0, "tekrar_sayisi": 1}
      if max(d.get("zaman", 0), d.get("son_bildirim", 0)) >= sinir:
        temiz[kural][hisse] = d
  return {"kayitlar": temiz}


def hafiza_kaydet(hafiza):
  with open(MERKEZI_HAFIZA_DOSYASI, "w") as f:
    json.dump(hafiza, f, indent=4)


def piyasa_zaman_kontrolu():
  if os.environ.get("FORCE_RUN", "false").lower() == "true":
    return True
  simdi = datetime.now(TZ_TR)
  if simdi.weekday() >= 5:
    return False
  return (9, 30) <= (simdi.hour, simdi.minute) <= (18, 35)


def send_ntfy(message, baslik):
  try:
    safe = baslik.encode("ascii", "ignore").decode("ascii")
    res = requests.post(NTFY_URL, data=message.encode("utf-8"),
                        headers={"Title": safe, "Priority": "high"}, timeout=10)
    print(f"Ntfy Yanıtı ({safe}): {res.status_code}")
  except Exception as e:
    print(f"Ntfy Mesaj Hatası: {e}")


# ================= TARAMA =================
def hisse_tara(ticker, df_1h, df_15m, kayit_guncelle):
  """Bir hisseyi tarar; (strateji listesi, i1h, i15, mum etiketleri) döner."""
  sinyal, i1h, i15, etiket_1h, etiket_15m = [], None, None, "", ""
  fiyat = 0.0

  def ekle(kural, ad, puan):
    if kayit_guncelle(kural, ticker, fiyat):
      sinyal.append((ad, puan))

  if passes_fast_prefilter(df_1h):
    i1h = build_1h_indicators(df_1h)
    fiyat = i1h["close_curr"]
    hma = i1h["hma20_curr"]
    ustunde = not pd.isna(hma) and fiyat > hma

    if ustunde and i1h["rsi"] > 50 and i1h["plus_di"] > 25 and i1h["breakout"]:
      ekle("1h_dalga_gorsel", "1 Saat Yakala", 25)
    if ustunde and i1h["rvol_tahmini"] >= 2.0 and i1h["breakout"]:
      ekle("deli_gitan_1h", "DELİRDİ 1 Saat", 35)
    if not pd.isna(hma) and fiyat >= hma and i1h["plus_di"] >= 35 and i1h["mfi"] >= 60:
      ekle("aslan_1h", "Aslan 1 saat", 30)
    ok, etiket_1h = scan_mum_uclu(i1h)
    if ok:
      ekle("mum_uclu_1h", "Mum Üçlü 1S", 25)

  if passes_fast_prefilter(df_15m):
    i15 = build_15m_indicators(df_15m)
    c = i15["close_curr"]
    if fiyat == 0.0:
      fiyat = c
    hma, hma_ser = i15["hma20_curr"], i15["hma20"]
    ustunde = not pd.isna(hma) and c > hma
    lo, hi = float(i15["low"].iloc[-1]), float(i15["high"].iloc[-1])
    mum_ici = (float(c) - lo) / max(hi - lo, 1e-10)

    if (ustunde and hma > hma_ser.iloc[-2] and i15["rsi"] > 55 and i15["plus_di"] > 25
        and i15["plus_di"] > i15["minus_di"] and i15["breakout"] and mum_ici >= 0.5):
      ekle("15m_dalga_gorsel", "yakala 15", 20)
    if ustunde and i15["rvol_tahmini"] >= 2.0 and i15["breakout"]:
      ekle("deli_gitan_15m", "delirdi 15 dk", 35)
    ok, etiket_15m = scan_mum_uclu(i15)
    if ok and i15["plus_di"] > 30 and i15["mfi"] > 60:
      ekle("mum_uclu_15m", "Mum Üçlü 15D", 25)
    if i1h is not None and scan_cekirge(i15, i1h):
      ekle("cekirge_15m", "ÇEKİRGE", 45)

    # TEHLİKELİ HİBRİT
    hma9, a = i15["hma9"], i15["span_a"]
    if i1h is not None and i1h["plus_di"] > 25 and len(hma9) >= 2:
      p, m, mfi = i15["plus_di_ser"], i15["minus_di_ser"], i15["mfi_ser"]
      kesisim = p.iloc[-2] <= m.iloc[-2] and p.iloc[-1] > m.iloc[-1]
      mfi_onay = (mfi.iloc[-12:] > 70).any() and (mfi.iloc[-4:] > 50).all()
      if (hma9.iloc[-1] > a.iloc[-1] and (i15["plus_di"] > 20 or kesisim)
          and mfi_onay and i15["rvol"] >= 0.6):
        ekle("dip_hibrit", "TEHLİKELİ HİBRİT", 30)

  return sinyal, fiyat, i1h, i15, etiket_1h, etiket_15m


def sinyal_satiri(strat, i1h, i15, e1h, e15):
  def g(ind, key, d=0.0):
    return ind[key] if ind else d
  s = {
      "yakala 15": lambda: f"🪤🪤🪤 {strat} (15d RSI:{g(i15,'rsi'):.1f} | 15d Konum:%{g(i15,'konum'):.1f})",
      "delirdi 15 dk": lambda: f"⚡⚡⚡ {strat} (15d RVOL~{g(i15,'rvol_tahmini'):.2f} | 15d RSI:{g(i15,'rsi'):.1f} | 15d Konum:%{g(i15,'konum'):.1f})",
      "Mum Üçlü 15D": lambda: f"🔥🕯️🔥 {strat} ({e15} | MFI:{g(i15,'mfi'):.1f} | +DI:{g(i15,'plus_di'):.1f})",
      "Mum Üçlü 1S": lambda: f"🕯️🕯️🕯️ {strat} ({e1h} | 1s RSI:{g(i1h,'rsi'):.1f})",
      "ÇEKİRGE": lambda: f"🌿🚀🐕 {strat} (MFI:{g(i15,'mfi'):.1f} | RVOL:{g(i15,'rvol'):.1f} | +DI:{g(i15,'plus_di'):.1f})",
      "TEHLİKELİ HİBRİT": lambda: f"🟢🟢🟢 {strat} (MFI:{g(i15,'mfi'):.1f} | CMF:{g(i15,'cmf'):.2f} | Konum:%{g(i1h,'konum'):.1f})",
      "DELİRDİ 1 Saat": lambda: f"💥💥💥 {strat} (1s RVOL~{g(i1h,'rvol_tahmini'):.2f} | 1s RSI:{g(i1h,'rsi'):.1f} | 1s Konum:%{g(i1h,'konum'):.1f})",
      "1 Saat Yakala": lambda: f"⚫⚫⚫ {strat} (1s RSI:{g(i1h,'rsi'):.1f} | 1s Konum:%{g(i1h,'konum'):.1f})",
      "Aslan 1 saat": lambda: f"🦁🦁🦁 {strat} (1s MFI:{g(i1h,'mfi'):.1f} | 1s +DI:{g(i1h,'plus_di'):.1f})",
  }
  return "• " + s[strat]()


def sinyalleri_gonder(sinyaller):
  sinyaller.sort(key=lambda x: x["sira"])
  for i in range(0, len(sinyaller), 3):
    satirlar = ["-" * 40]
    for item in sinyaller[i:i + 3]:
      satirlar += item["satirlar"] + ["-" * 40]
    send_ntfy("\n".join(satirlar), "BIST Sinyal Raporu")
    time.sleep(0.4)


def run_scanner(provider=None):
  if not piyasa_zaman_kontrolu():
    print("Seans dışı (FORCE_RUN aktif değil). Tarama atlanıyor.")
    return
  provider = provider or YFinanceMarketDataProvider()
  manuel = os.environ.get("FORCE_RUN", "false").lower() == "true"
  hafiza = hafiza_yukle()

  def kayit_guncelle(kural, ticker, fiyat):
    simdi = time.time()
    kurallar = hafiza["kayitlar"].setdefault(kural, {})
    kayit = kurallar.get(ticker)
    if kayit is None:
      kayit = kurallar[ticker] = {"zaman": simdi, "ilk_fiyat": fiyat, "tekrar_sayisi": 0}
    kayit["son_fiyat"] = fiyat
    kayit["tekrar_sayisi"] = kayit.get("tekrar_sayisi", 0) + 1
    gonder = manuel or simdi - kayit.get("son_bildirim", 0) >= COOLDOWN_SECONDS
    if gonder:
      kayit["son_bildirim"] = simdi
    return gonder

  chunks = [STOCKS[i:i + 40] for i in range(0, len(STOCKS), 40)]
  for idx, chunk in enumerate(chunks, 1):
    df_1h_all, df_15m_all = provider.fetch_chunk_bundle(idx, len(chunks), chunk)
    bulunan = []
    for ticker in chunk:
      try:
        sinyal, fiyat, i1h, i15, e1h, e15 = hisse_tara(
            ticker,
            provider.extract_ticker_df(df_1h_all, ticker, chunk),
            provider.extract_ticker_df(df_15m_all, ticker, chunk),
            kayit_guncelle)
        if not sinyal:
          continue
        fiyat = provider.get_live_price(ticker, fiyat)
        adlar = [a for a, _ in sinyal]
        cifte = "1 Saat Yakala" in adlar and "DELİRDİ 1 Saat" in adlar
        if cifte:
          prefix = "👑🚨 DİKKAT: 1S ÇİFTE ALARM 👑🚨"
        else:
          prefix = "🚀" * min(len(adlar), 3) + " Hisse:"
        satirlar = [f"{prefix} 🟦 {ticker[:-3]} 🟦 | Fiyat: ₺{fiyat:.2f}"]
        son = (i15 or i1h)["son_mum"]
        satirlar.append(f"Son mum başlangıcı: {son:%d.%m %H:%M}")
        satirlar += [sinyal_satiri(a, i1h, i15, e1h, e15) for a in adlar]
        oncelik = 4 if cifte else (2 if len(adlar) >= 2 else 1)
        bulunan.append({"sira": (oncelik, len(adlar), sum(p for _, p in sinyal)),
                        "satirlar": satirlar})
        print(f"  > {ticker} 🎯 {', '.join(adlar)}")
      except Exception as e:
        print(f"  > Hata oluştu ({ticker}): {e}")

    # Her grubu beklemeden gönder ve hafızayı kaydet
    sinyalleri_gonder(bulunan)
    hafiza_kaydet(hafiza)

  print("\nTüm hisseler tarandı.")


if __name__ == "__main__":
  print("Tarama Sistemi başlatıldı...")
  run_scanner()
