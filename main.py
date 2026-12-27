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
VERI_GECIKME_DK = 15  # Yahoo BIST verisinin tahmini gecikmesi (dakika)
MIN_GECEN_DK = 15  # Hacim tahmini en fazla 60/15 = 4 kat büyütülür
GELISMIS_DALGA = False  # True: 1 saatlik taramalarda sabit kutu + dalga puanı şartı aranır
DALGA_MIN_PUAN = 60  # GELISMIS_DALGA açıkken gereken en düşük dalga puanı (0-100)
BULUT_MIN_SART = 3  # Bulut Kırılımı: 4 işaretten en az kaçı tutmalı
BULUT_MAX_GUNLUK = 7.0  # Hisse o gün bundan fazla (%) yükseldiyse Bulut Kırılımı gelmez
DALGA26_KUTU = 26  # Dalga 26: kutu uzunluğu (1 saatlik mum)
DALGA26_ONAY_SURESI = 27  # Onay, kırılımdan sonra en fazla kaç mum içinde aranır (~3 gün)
LOOKBACK_1H = 2  # 1 saatlikte kırılım en fazla kaç mum önce olabilir (eskiden 3)
TZ_TR = pytz.timezone("Europe/Istanbul")

# Ntfy Kanal Ayarı
NTFY_URL = "https://ntfy.sh/borsa_senet"

# Tek Merkezi Hafıza Dosyası
MERKEZI_HAFIZA_DOSYASI = "borsa_hafiza.json"

# BIST Hisseleri - kaynak: KAP Pazarlar sayfası (28.12.2026), 631 pay. Fon, varant ve sertifikalar hariç.
STOCKS = sorted(set([
    # Yıldız Pazar (149)
    "AAGYO.IS", "AEFES.IS", "AGESA.IS", "AGHOL.IS", "AHGAZ.IS", "AKBNK.IS", "AKCNS.IS", "AKFGY.IS", "AKFYE.IS",
    "AKGRT.IS", "AKSA.IS", "AKSEN.IS", "AKSGY.IS", "ALARK.IS", "ALBRK.IS", "ALTNY.IS", "ANHYT.IS", "ANSGR.IS",
    "ARASE.IS", "ARCLK.IS", "ARSAN.IS", "ASELS.IS", "ASTOR.IS", "ASUZU.IS", "ATAKP.IS", "AVPGY.IS", "AYDEM.IS",
    "AYGAZ.IS", "BASGZ.IS", "BERA.IS", "BESLR.IS", "BIMAS.IS", "BINHO.IS", "BOBET.IS", "BRSAN.IS", "BRYAT.IS",
    "BTCIM.IS", "BUCIM.IS", "CANTE.IS", "CCOLA.IS", "CIMSA.IS", "CVKMD.IS", "CWENE.IS", "DEVA.IS", "DOAS.IS",
    "DOHOL.IS", "ECILC.IS", "ECZYT.IS", "EGEEN.IS", "EGGUB.IS", "EGPRO.IS", "EKGYO.IS", "ENERY.IS", "ENJSA.IS",
    "ENKAI.IS", "ENTRA.IS", "EREGL.IS", "EUREN.IS", "FENER.IS", "FROTO.IS", "GARAN.IS", "GLRMK.IS", "GLYHO.IS",
    "GOZDE.IS", "GRSEL.IS", "GUBRF.IS", "GWIND.IS", "HALKB.IS", "HEKTS.IS", "HLGYO.IS", "INDES.IS", "INVEO.IS",
    "ISCTR.IS", "ISDMR.IS", "ISFIN.IS", "ISGYO.IS", "ISMEN.IS", "KARSN.IS", "KATMR.IS", "KAYSE.IS", "KBORU.IS",
    "KCAER.IS", "KCHOL.IS", "KLGYO.IS", "KLKIM.IS", "KOPOL.IS", "KORDS.IS", "KRDMD.IS", "LILAK.IS", "LMKDC.IS",
    "MASFN.IS", "MAVI.IS", "MGROS.IS", "MOBTL.IS", "MOPAS.IS", "MPARK.IS", "NTGAZ.IS", "NTHOL.IS", "NUHCM.IS",
    "OBAMS.IS", "ODAS.IS", "OTKAR.IS", "OYAKC.IS", "OZKGY.IS", "PAHOL.IS", "PARSN.IS", "PETKM.IS", "PGSUS.IS",
    "POLHO.IS", "RGYAS.IS", "RYGYO.IS", "RYSAS.IS", "SAHOL.IS", "SASA.IS", "SISE.IS", "SNGYO.IS", "SOKM.IS",
    "TABGD.IS", "TAVHL.IS", "TCELL.IS", "TCKRC.IS", "THYAO.IS", "TKFEN.IS", "TMSN.IS", "TNZTP.IS", "TOASO.IS",
    "TRALT.IS", "TRCAS.IS", "TRENJ.IS", "TRGYO.IS", "TRMET.IS", "TSKB.IS", "TTKOM.IS", "TTRAK.IS", "TUKAS.IS",
    "TUPRS.IS", "TUREX.IS", "TURSG.IS", "ULKER.IS", "VAKBN.IS", "VAKFA.IS", "VAKFN.IS", "VAKKO.IS", "VESTL.IS",
    "VKGYO.IS", "YGGYO.IS", "YKBNK.IS", "YYLGD.IS", "ZOREN.IS",
    # Ana Pazar (389)
    "A1CAP.IS", "A1YEN.IS", "ACSEL.IS", "ADEL.IS", "ADESE.IS", "ADGYO.IS", "AFYON.IS", "AGROT.IS", "AHSGY.IS",
    "AKENR.IS", "AKFIS.IS", "AKHAN.IS", "AKMGY.IS", "AKSUE.IS", "ALBTN.IS", "ALCAR.IS", "ALCTL.IS", "ALFAS.IS",
    "ALGYO.IS", "ALKA.IS", "ALKIM.IS", "ALKLC.IS", "ANELE.IS", "ANGEN.IS", "ARDYZ.IS", "ARENA.IS", "ARFYE.IS",
    "ARMGD.IS", "ARTMS.IS", "ARZUM.IS", "ASGYO.IS", "ATATP.IS", "ATATR.IS", "AVGYO.IS", "AVHOL.IS", "AVOD.IS",
    "AYCES.IS", "AYEN.IS", "AZTEK.IS", "BAGFS.IS", "BAHKM.IS", "BAKAB.IS", "BALSU.IS", "BANVT.IS", "BAYRK.IS",
    "BEGYO.IS", "BESTE.IS", "BETAE.IS", "BEYAZ.IS", "BFREN.IS", "BIENY.IS", "BIGCH.IS", "BIGEN.IS", "BIGTK.IS",
    "BINBN.IS", "BIOEN.IS", "BIZIM.IS", "BJKAS.IS", "BKRGY.IS", "BLCYT.IS", "BLUME.IS", "BMSCH.IS", "BMSTL.IS",
    "BNTAS.IS", "BORLS.IS", "BORSK.IS", "BRISA.IS", "BRKVY.IS", "BRLSM.IS", "BSOKE.IS", "BULGS.IS", "BURCE.IS",
    "BVSAN.IS", "BYDNR.IS", "CATES.IS", "CELHA.IS", "CEMAS.IS", "CEMTS.IS", "CEMZY.IS", "CEOEM.IS", "CGCAM.IS",
    "CITAS.IS", "CLEBI.IS", "CMBTN.IS", "CONSE.IS", "CRFSA.IS", "CUSAN.IS", "DAGI.IS", "DAPGM.IS", "DARDL.IS",
    "DCTTR.IS", "DENGE.IS", "DERHL.IS", "DERIM.IS", "DESA.IS", "DESPC.IS", "DGATE.IS", "DGNMO.IS", "DITAS.IS",
    "DMRGD.IS", "DMSAS.IS", "DNISI.IS", "DOCO.IS", "DOFER.IS", "DOFRB.IS", "DSTKF.IS", "DUNYH.IS", "DURDO.IS",
    "DURKN.IS", "DYOBY.IS", "DZGYO.IS", "EBEBK.IS", "ECOGR.IS", "EDATA.IS", "EDIP.IS", "EFOR.IS", "EGEGY.IS",
    "EGEPO.IS", "EGSER.IS", "EKDMR.IS", "EKIM.IS", "EKOS.IS", "EKSUN.IS", "ELITE.IS", "EMKEL.IS", "EMPAE.IS",
    "ENDAE.IS", "ENSRI.IS", "EPLAS.IS", "ERBOS.IS", "ERCB.IS", "ESCAR.IS", "ESCOM.IS", "ESEN.IS", "ETILR.IS",
    "EUPWR.IS", "EYGYO.IS", "FADE.IS", "FLAP.IS", "FMIZP.IS", "FONET.IS", "FORMT.IS", "FORTE.IS", "FRIGO.IS",
    "FRMPL.IS", "FZLGY.IS", "GARFA.IS", "GEDIK.IS", "GEDZA.IS", "GENIL.IS", "GENKM.IS", "GENTS.IS", "GEREL.IS",
    "GESAN.IS", "GIPTA.IS", "GLCVY.IS", "GLRYH.IS", "GMTAS.IS", "GOKNR.IS", "GOLDA.IS", "GOLTS.IS", "GOODY.IS",
    "GRTHO.IS", "GSDDE.IS", "GSDHO.IS", "GSRAY.IS", "GZNMI.IS", "HATSN.IS", "HDFGS.IS", "HEDEF.IS", "HKTM.IS",
    "HOROZ.IS", "HRKET.IS", "HTTBT.IS", "HUNER.IS", "HURGZ.IS", "ICBCT.IS", "ICUGS.IS", "IEYHO.IS", "IHAAS.IS",
    "IHGZT.IS", "IHLAS.IS", "IHLGM.IS", "IMASM.IS", "INFO.IS", "INGRM.IS", "INTEM.IS", "INTET.IS", "INVES.IS",
    "ISGSY.IS", "ISKPL.IS", "ISSEN.IS", "ISVEA.IS", "ISYAT.IS", "IZENR.IS", "IZFAS.IS", "IZINV.IS", "IZMDC.IS",
    "JANTS.IS", "KAPLM.IS", "KARCL.IS", "KAREL.IS", "KARTN.IS", "KFEIN.IS", "KGYO.IS", "KIMMR.IS", "KLMSN.IS",
    "KLRHO.IS", "KLSER.IS", "KLSYN.IS", "KLYPV.IS", "KMPUR.IS", "KNFRT.IS", "KOCMT.IS", "KONKA.IS", "KONYA.IS",
    "KOTON.IS", "KPEKS.IS", "KRDMA.IS", "KRDMB.IS", "KRGYO.IS", "KRONT.IS", "KRPLS.IS", "KRSTL.IS", "KRTEK.IS",
    "KRVGD.IS", "KTLEV.IS", "KTSKR.IS", "KUTPO.IS", "KUYAS.IS", "KZBGY.IS", "KZGYO.IS", "LIDER.IS", "LIDFA.IS",
    "LINK.IS", "LKMNH.IS", "LOGO.IS", "LRSHO.IS", "LUKSK.IS", "LXGYO.IS", "LYDHO.IS", "LYDYE.IS", "MAALT.IS",
    "MACKO.IS", "MAGEN.IS", "MAKIM.IS", "MAKTK.IS", "MANAS.IS", "MARBL.IS", "MARMR.IS", "MARTI.IS", "MCARD.IS",
    "MEDTR.IS", "MEGMT.IS", "MEKAG.IS", "MERCN.IS", "MERIT.IS", "MERKO.IS", "METEN.IS", "METRO.IS", "MEYSU.IS",
    "MHRGY.IS", "MIATK.IS", "MNDRS.IS", "MNDTR.IS", "MOGAN.IS", "MRGYO.IS", "MRSHL.IS", "MSGYO.IS", "MTRKS.IS",
    "NATEN.IS", "NETAS.IS", "NETCD.IS", "NETGL.IS", "NIBAS.IS", "NUGYO.IS", "OBASE.IS", "ODINE.IS", "OFSYM.IS",
    "ONCSM.IS", "ONRYT.IS", "ORGE.IS", "ORZAX.IS", "OSMEN.IS", "OSTIM.IS", "OTTO.IS", "OYYAT.IS", "OZATD.IS",
    "OZGYO.IS", "OZSUB.IS", "OZYSR.IS", "PAGYO.IS", "PAMEL.IS", "PAPIL.IS", "PASEU.IS", "PATEK.IS", "PCILT.IS",
    "PENGD.IS", "PENTA.IS", "PETUN.IS", "PINSU.IS", "PKART.IS", "PKENT.IS", "PLTUR.IS", "PNLSN.IS", "PNSUT.IS",
    "POLTK.IS", "PRDGS.IS", "PRKAB.IS", "PRKME.IS", "PSDTC.IS", "PSGYO.IS", "QUAGR.IS", "QUICK.IS", "RAYSG.IS",
    "REEDR.IS", "RTALB.IS", "RUBNS.IS", "RUZYE.IS", "SAFKR.IS", "SANFM.IS", "SANKO.IS", "SARAE.IS", "SARKY.IS",
    "SAYAS.IS", "SDTTR.IS", "SEGMN.IS", "SEGYO.IS", "SEKFK.IS", "SELEC.IS", "SELVA.IS", "SERNT.IS", "SKBNK.IS",
    "SKTAS.IS", "SKYMD.IS", "SMART.IS", "SMRTG.IS", "SMRVA.IS", "SNICA.IS", "SOHOE.IS", "SOKE.IS", "SRVGY.IS",
    "SSAAT.IS", "SUNTK.IS", "SURGY.IS", "SUWEN.IS", "SVGYO.IS", "TARKM.IS", "TATEN.IS", "TATGD.IS", "TBORG.IS",
    "TEHOL.IS", "TEKTU.IS", "TEZOL.IS", "TGSAS.IS", "TKNKA.IS", "TKNSA.IS", "TLMAN.IS", "TMPOL.IS", "TSGYO.IS",
    "TSPOR.IS", "TURGG.IS", "UCAYM.IS", "UFUK.IS", "ULUFA.IS", "ULUSE.IS", "ULUUN.IS", "UNLU.IS", "USHOL.IS",
    "VBTYZ.IS", "VERTU.IS", "VERUS.IS", "VESBE.IS", "VEYAS.IS", "VKING.IS", "VRGYO.IS", "VSNMD.IS", "YAPRK.IS",
    "YATAS.IS", "YAYLA.IS", "YEOTK.IS", "YESIL.IS", "YIGIT.IS", "YKSLN.IS", "YUNSA.IS", "ZEDUR.IS", "ZERGY.IS",
    "ZGYO.IS", "ZRGYO.IS",
    # Alt Pazar (47)
    "AGYO.IS", "AKYHO.IS", "ATAGY.IS", "ATLAS.IS", "AVTUR.IS", "BOSSA.IS", "BRKSN.IS", "BURVA.IS", "COSMO.IS",
    "CRDFA.IS", "DGGYO.IS", "DOGUB.IS", "DOKTA.IS", "ERSU.IS", "ETYAT.IS", "EUKYO.IS", "EUYO.IS", "GLBMD.IS",
    "GRNYO.IS", "HATEK.IS", "HUBVC.IS", "IDGYO.IS", "IHEVA.IS", "IHYAY.IS", "ISATR.IS", "ISBTR.IS", "ISKUR.IS",
    "KUVVA.IS", "MEPET.IS", "MTRYO.IS", "MZHLD.IS", "ORCAY.IS", "OYAYO.IS", "OYLUM.IS", "OZRDN.IS", "RNPOL.IS",
    "RODRG.IS", "SAMAT.IS", "SANEL.IS", "SEYKM.IS", "SILVR.IS", "SKYLP.IS", "SONME.IS", "TDGYO.IS", "ULAS.IS",
    "VANGD.IS", "VKFYO.IS",
    # Yakın İzleme Pazarı (27)
    "ALVES.IS", "ATEKS.IS", "ATSYH.IS", "BARMA.IS", "BRKO.IS", "BRMEN.IS", "CASA.IS", "DIRIT.IS", "EKIZ.IS",
    "EMNIS.IS", "EUHOL.IS", "GATEG.IS", "GUNDG.IS", "KERVN.IS", "KONTR.IS", "MEGAP.IS", "MMCAS.IS", "PEKGY.IS",
    "PRZMA.IS", "RALYH.IS", "SEKUR.IS", "TERA.IS", "TRHOL.IS", "TRILC.IS", "TUCLK.IS", "USAK.IS", "YYAPI.IS",
    # Piyasa Öncesi İşlem Platformu (19)
    "AYES.IS", "BALAT.IS", "BASCM.IS", "CMENT.IS", "ENPRA.IS", "INTEK.IS", "ISBIR.IS", "KENT.IS", "KLNMA.IS",
    "KSTUR.IS", "ORMA.IS", "QNBFK.IS", "QNBTR.IS", "SNPAM.IS", "SODSN.IS", "SUMAS.IS", "UMPAS.IS", "YBTAS.IS",
    "YONGA.IS",
]))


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
    print(f"Grup {chunk_idx}/{total_chunks} verileri indiriliyor ({len(chunk)} hisse)...")
    # 1 saatlik mumlar 15m veriden üretilir (saatlik_mum_uret); ayrıca 1h indirilmez
    df_15m_all = self.download_batch(chunk, "15m", "1mo")
    return chunk_idx, chunk, df_15m_all

  def get_live_price(self, clean_ticker, fallback_price):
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
def son_bos_mumu_at(df):
  """Yahoo'nun hacmi henüz 0/NaN gelen son mumunu atar; hisse komple atlanmasın."""
  if df is None or len(df) < 2 or "Volume" not in df.columns:
    return df
  son = df["Volume"].iloc[-1]
  if pd.isna(son) or son <= 0:
    return df.iloc[:-1]
  return df


def saatlik_mum_uret(df_15m):
  """15 dakikalık veriden 10:00, 11:00 ... 17:00 başlangıçlı 1 saatlik mumlar üretir.

  Yahoo'nun hazır 1h verisi günün ilk mumunda hacmi 0 veriyor; 15m veride bu hacim var.
  10:00 öncesi (açılış eşleşmesi) 10:00 mumuna, 18:00 kapanış kaydı 17:00 mumuna katılır.
  """
  if df_15m is None or df_15m.empty or "Close" not in df_15m.columns:
    return pd.DataFrame()
  df = df_15m.dropna(subset=["Open", "High", "Low", "Close"])
  if df.empty:
    return pd.DataFrame()
  zaman = pd.DatetimeIndex(df.index)
  zaman = (zaman.tz_localize("UTC") if zaman.tz is None else zaman).tz_convert(TZ_TR)
  saat = np.clip(zaman.hour, 10, 17)
  mum = zaman.normalize() + pd.to_timedelta(saat, unit="h")
  return df.groupby(mum).agg(
      {"Open": "first", "High": "max", "Low": "min", "Close": "last", "Volume": "sum"}
  )


def mum_zamani(df):
  """Son mumun başlangıcını UTC olarak döndürür."""
  ts = pd.Timestamp(df.index[-1])
  return ts.tz_localize("UTC") if ts.tzinfo is None else ts.tz_convert("UTC")


def veri_bugunun_mu(df, simdi=None):
  """Dünden kalan mumlardan sabah bayat sinyal üretilmesini engeller."""
  simdi = simdi or datetime.now(TZ_TR)
  return mum_zamani(df).tz_convert(TZ_TR).date() == simdi.date()


def hacim_carpani_1h(df, simdi=None):
  """Kapanmamış 1 saatlik mumun hacmini tam saate oranlayan çarpan (1.0 - 4.0)."""
  simdi = pd.Timestamp(simdi or datetime.now(TZ_TR)).tz_convert("UTC")
  gecen_dk = (simdi - mum_zamani(df)).total_seconds() / 60 - VERI_GECIKME_DK
  return 60.0 / min(60.0, max(float(MIN_GECEN_DK), gecen_dk))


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


def wilder_ort(series, period=14):
  """TradingView'in RSI ve DMI'da kullandığı Wilder ortalaması (RMA)."""
  return series.ewm(alpha=1 / period, adjust=False).mean()


def calculate_rsi(close, period=14):
  delta = close.diff()
  kazanc = wilder_ort(delta.where(delta > 0, 0.0), period)
  kayip = wilder_ort(-delta.where(delta < 0, 0.0), period)
  return 100 - (100 / (1 + kazanc / (kayip + 1e-10)))


def calculate_di(high, low, close, period=14):
  """(+DI, -DI) serilerini TradingView DMI ile aynı yöntemle hesaplar."""
  yukari = high.diff()
  asagi = -low.diff()
  arti_dm = yukari.where((yukari > asagi) & (yukari > 0), 0.0)
  eksi_dm = asagi.where((asagi > yukari) & (asagi > 0), 0.0)
  onceki = close.shift(1)
  tr = pd.concat([high - low, (high - onceki).abs(), (low - onceki).abs()], axis=1).max(axis=1)
  atr = wilder_ort(tr, period) + 1e-10
  return 100 * wilder_ort(arti_dm, period) / atr, 100 * wilder_ort(eksi_dm, period) / atr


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


def dalga_analizi(df, rvol=0.0, lookback=2, esik=0.80):
  """Gelişmiş dalga marjı: (tetik, puan 0-100).

  Kutu, son mum(lar) hariç önceki 34 mumdan kurulur; böylece direnç fiyatla birlikte kaymaz.
  """
  try:
    high = df["High"].to_numpy(dtype=float)
    low = df["Low"].to_numpy(dtype=float)
    close = df["Close"].to_numpy(dtype=float)
    dalga = [4, 8, 5, 8, 9]
    toplam = sum(dalga)
    if len(close) < toplam + lookback + 1 or np.isnan(close[-1]):
      return False, 0.0

    kutu_h = high[-toplam - lookback:-lookback]
    kutu_l = low[-toplam - lookback:-lookback]
    tepe, dip = kutu_h.max(), kutu_l.min()
    genislik = tepe - dip
    onceki = close[:-1]
    tr = np.maximum(high[1:], onceki) - np.minimum(low[1:], onceki)
    atr = tr[-14 - lookback:-lookback].mean()
    if genislik <= 0 or atr <= 0:
      return False, 0.0

    seviye = dip + genislik * esik
    tetik = close[-1] > seviye and close[-lookback - 1] <= seviye

    # 4-8-5-8-9 parçalarının dipleri: son üç dalgada yükselen dip var mı?
    sinir = np.cumsum([0] + dalga)
    dipler = [kutu_l[a:b].min() for a, b in zip(sinir[:-1], sinir[1:])]
    son_dalga = kutu_h[-9:].max() - kutu_l[-9:].min()

    puan = 0.0
    puan += 30 if close[-1] > tepe else 0  # Gerçek direnç kırılımı
    puan += 20 if dipler[2] < dipler[3] < dipler[4] else 0  # Yükselen dipler
    puan += 15 if son_dalga <= 0.60 * genislik else 0  # Kırılım öncesi sıkışma
    puan += 15 if genislik >= 3 * atr else 0  # Kutu, normal oynaklıktan geniş
    puan += 20 if rvol >= 1.5 else 0  # Hacim onayı
    puan -= 20 if close[-1] > tepe + 1.5 * atr else 0  # Fiyat fazla uzaklaşmış
    return bool(tetik), max(0.0, puan)
  except Exception as e:
    print(f"  [Hata] dalga_analizi: {e}")
    return False, 0.0


def build_1h_indicators(df_1h):
  """1 saatlik zaman dilimi indikatörlerini tek seferde hesaplar (15m ile karışmaz)."""
  close_1h = df_1h["Close"]
  high_1h = df_1h["High"]
  low_1h = df_1h["Low"]
  volume_1h = df_1h["Volume"]

  rsi_1h = calculate_rsi(close_1h).iloc[-1]

  mfi_ser_1h = calculate_mfi(high_1h, low_1h, close_1h, volume_1h, 14)
  mfi_1h = mfi_ser_1h.iloc[-1]

  plus_di_ser_1h, minus_di_ser_1h = calculate_di(high_1h, low_1h, close_1h)
  plus_di_1h = plus_di_ser_1h.iloc[-1]
  minus_di_1h = minus_di_ser_1h.iloc[-1]

  rvol_1h = (volume_1h / volume_1h.rolling(20).mean()).iloc[-1]
  # Kapanmamış mum: hacmi tam saate oranla, önceki 20 mumun ortalamasıyla kıyasla
  rvol_tahmini_1h = (
      volume_1h.iloc[-1] * hacim_carpani_1h(df_1h) / (volume_1h.iloc[-21:-1].mean() + 1e-10)
  )
  wave_breakout_1h, konum_1h = check_wave_margins(df_1h, lookback=LOOKBACK_1H, threshold_multiplier=0.80)
  dalga_tetik, dalga_puan = dalga_analizi(df_1h, rvol_tahmini_1h, LOOKBACK_1H)
  if GELISMIS_DALGA:
    wave_breakout_1h = dalga_tetik and dalga_puan >= DALGA_MIN_PUAN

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
      "rvol_tahmini": rvol_tahmini_1h,
      "wave_breakout": wave_breakout_1h,
      "dalga_puan": dalga_puan,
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

  rsi_15m = calculate_rsi(close_15m).iloc[-1]

  mfi_ser_15m = calculate_mfi(high_15m, low_15m, close_15m, volume_15m, 14)
  mfi_15m = mfi_ser_15m.iloc[-1]

  rvol_ser_15m = volume_15m / volume_15m.rolling(window=20).mean()
  rvol_15m = rvol_ser_15m.iloc[-1] if not pd.isna(rvol_ser_15m.iloc[-1]) else 1.0

  plus_di_ser_15m, minus_di_ser_15m = calculate_di(high_15m, low_15m, close_15m)
  plus_di_15m = plus_di_ser_15m.iloc[-1]
  minus_di_15m = minus_di_ser_15m.iloc[-1]

  cmf_15m = calculate_cmf(high_15m, low_15m, close_15m, volume_15m, 20)
  son_cmf = cmf_15m.iloc[-1]

  hma5_15m = calculate_hma(close_15m, 5)
  hma9_15m = calculate_hma(close_15m, 9)
  hma20_15m = calculate_hma(close_15m, 20)
  hma20_15m_curr = hma20_15m.iloc[-1] if not hma20_15m.empty else np.nan

  tenkan_9 = (high_15m.rolling(9).max() + low_15m.rolling(9).min()) / 2
  kijun_26 = (high_15m.rolling(26).max() + low_15m.rolling(26).min()) / 2
  senkou_span_a = (tenkan_9 + kijun_26) / 2
  senkou_span_b = (high_15m.rolling(52).max() + low_15m.rolling(52).min()) / 2

  wave_triggered_15m, konum_15m = check_wave_margins(df_15m, lookback=3, threshold_multiplier=0.80)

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
      "rsi": rsi_15m,
      "mfi_ser": mfi_ser_15m,
      "mfi": mfi_15m,
      "rvol": rvol_15m,
      "plus_di_ser": plus_di_ser_15m,
      "minus_di_ser": minus_di_ser_15m,
      "plus_di": plus_di_15m,
      "minus_di": minus_di_15m,
      "cmf": son_cmf,
      "hma5": hma5_15m,
      "hma9": hma9_15m,
      "hma20": hma20_15m,
      "hma20_curr": hma20_15m_curr,
      "span_a": senkou_span_a,
      "span_b": senkou_span_b,
      "wave_triggered": wave_triggered_15m,
      "konum": konum_15m,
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
# ☁️ BULUT KIRILIMI (1 saatlik: 34 mumluk kutu + bulut, Span A, DI, MFI)
# =========================================================================
def scan_bulut_kirilimi(df, pencere=3):
  """Zorunlu: fiyat önceki 34 mumluk kutunun %80'inin üstünde. Ayrıca 4 işaretten en az BULUT_MIN_SART'ı.

  Sinyal varsa {"sart", "kutu", "gunluk"} döner, yoksa None.
  """
  try:
    if len(df) < 95:
      return None
    h, l, c, v = df["High"], df["Low"], df["Close"], df["Volume"]
    fiyat = float(c.iloc[-1])

    # Zorunlu şart: son mum hariç 34 mumluk kutunun %80'i
    tepe, dip = float(h.iloc[-35:-1].max()), float(l.iloc[-35:-1].min())
    if tepe <= dip:
      return None
    kutu = (fiyat - dip) / (tepe - dip) * 100
    if kutu <= 80.0:
      return None

    # Geç kalma koruması: önceki günün kapanışına göre artış
    zaman = pd.DatetimeIndex(df.index)
    zaman = zaman.tz_localize("UTC") if zaman.tz is None else zaman
    gun = zaman.tz_convert(TZ_TR).date
    onceki = c[gun != gun[-1]]
    if onceki.empty:
      return None
    gunluk = (fiyat / float(onceki.iloc[-1]) - 1) * 100
    if gunluk > BULUT_MAX_GUNLUK:
      return None

    def son(x):
      return bool(x.iloc[-pencere:].any())

    def kesis(x, y):
      return (x > y) & (x.shift(1) <= y.shift(1))

    def orta(k):
      return (h.rolling(k).max() + l.rolling(k).min()) / 2

    span_a = (orta(9) + orta(26)) / 2
    kalinlik = (span_a - orta(52)).abs().shift(1)
    span_a_grafik = span_a.shift(25)  # Grafikte fiyatın hizasında görünen Span A
    daralma = son(kalinlik <= 0.5 * kalinlik.rolling(15).max())
    span_ok = son(kesis(c, span_a_grafik)) and fiyat > span_a_grafik.iloc[-1]

    yuk, dus = h.diff(), -l.diff()
    arti = yuk.where((yuk > dus) & (yuk > 0), 0.0).ewm(alpha=1 / 14, adjust=False).mean()
    eksi = dus.where((dus > yuk) & (dus > 0), 0.0).ewm(alpha=1 / 14, adjust=False).mean()
    di_ok = son(kesis(arti, eksi)) and arti.iloc[-1] > eksi.iloc[-1]

    mfi = calculate_mfi(h, l, c, v, 14)
    mfi_ok = son((mfi > 50) & (mfi.shift(1) <= 50)) and mfi.iloc[-1] > 50

    sart = sum(bool(x) for x in (daralma, span_ok, di_ok, mfi_ok))
    if sart < BULUT_MIN_SART:
      return None
    return {"sart": sart, "kutu": kutu, "gunluk": gunluk}
  except Exception as e:
    print(f"  [Hata] scan_bulut_kirilimi: {e}")
    return None


# =========================================================================
# 🌊 DALGA 26 (1 saatlik, iki aşamalı: Hazırlanıyor -> Onaylandı)
# =========================================================================
def scan_dalga26(df, pencere=2):
  """HAZIRLANIYOR: 26 mumluk kutunun %80'i yukarı kırıldı, fiyat Span A üstünde, +DI > 20.
  ONAYLANDI: son kırılımdan sonra fiyat Span B'nin de üstünde ve MFI > 60.

  {"hazir": mum, "onay": mum, "kutu", "gunluk", "di", "mfi"} döner. Aşama yoksa mum None'dır.
  """
  try:
    if len(df) < 80:
      return None
    h, l, c, v = df["High"], df["Low"], df["Close"], df["Volume"]

    def orta(k):
      return (h.rolling(k).max() + l.rolling(k).min()) / 2

    # Kutu son mumu içermez; fiyat yükselince sınır kaymaz
    tepe = h.rolling(DALGA26_KUTU).max().shift(1)
    dip = l.rolling(DALGA26_KUTU).min().shift(1)
    sinir = dip + 0.80 * (tepe - dip)
    span_a = ((orta(9) + orta(26)) / 2).shift(25)  # Grafikteki hizada
    span_b = orta(52).shift(25)
    arti, _ = calculate_di(h, l, c)
    mfi = calculate_mfi(h, l, c, v, 14)

    hazir = (c > sinir) & (c.shift(1) <= sinir) & (c > span_a) & (arti > 20)
    ust = (c > span_a) & (c > span_b) & (arti > 20) & (mfi > 60)
    yakin_kirilim = hazir.astype(float).rolling(DALGA26_ONAY_SURESI, min_periods=1).max() > 0
    onay = ust & yakin_kirilim
    onay = onay & ~onay.shift(1, fill_value=False)  # Yalnızca onayın ilk oluştuğu mum

    def son_mum(x):
      yer = np.flatnonzero(x.iloc[-pencere:].to_numpy())
      return str(df.index[len(df) - min(pencere, len(df)) + yer[-1]]) if len(yer) else None

    # Kırılımdan geri düşmüşse (son fiyat Span A altında) bildirme
    if c.iloc[-1] <= span_a.iloc[-1]:
      return None
    sonuc = {"hazir": son_mum(hazir), "onay": son_mum(onay)}
    if not sonuc["hazir"] and not sonuc["onay"]:
      return None

    zaman = pd.DatetimeIndex(df.index)
    zaman = zaman.tz_localize("UTC") if zaman.tz is None else zaman
    gun = zaman.tz_convert(TZ_TR).date
    onceki = c[gun != gun[-1]]
    fiyat = float(c.iloc[-1])
    genislik = float(tepe.iloc[-1] - dip.iloc[-1])
    sonuc["kutu"] = (fiyat - float(dip.iloc[-1])) / genislik * 100 if genislik > 0 else 100.0
    sonuc["gunluk"] = (fiyat / float(onceki.iloc[-1]) - 1) * 100 if len(onceki) else 0.0
    sonuc["di"] = float(arti.iloc[-1])
    sonuc["mfi"] = float(mfi.iloc[-1])
    return sonuc
  except Exception as e:
    print(f"  [Hata] scan_dalga26: {e}")
    return None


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


def send_ntfy(message, baslik, deneme=3):
  """Başarılıysa True döner; hata olursa birkaç kez yeniden dener."""
  safe_baslik = baslik.encode("ascii", "ignore").decode("ascii")
  headers = {"Title": safe_baslik, "Priority": "high"}
  for i in range(1, deneme + 1):
    try:
      res = requests.post(
          NTFY_URL, data=message.encode("utf-8"), headers=headers, timeout=10
      )
      print(f"Ntfy Yanıtı ({safe_baslik}): {res.status_code}")
      if res.ok:
        return True
    except Exception as e:
      print(f"Ntfy Mesaj Hatası: {e}")
    if i < deneme:
      time.sleep(2 * i)
  return False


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

  for chunk_idx, chunk, df_15m_all in chunk_results:
    for clean_ticker in chunk:
      temiz_isim = clean_ticker.replace(".IS", "")
      tetiklenen_str = []
      tetiklenen_kurallar = []
      bulut = None
      dalga26 = None
      guncel_fiyat = 0.0
      toplam_puan = 0.0

      ind_1h = None
      ind_15m = None

      try:
        def kayit_guncelle(kural_adi, mum=None):
          nonlocal hafiza_degisti
          if kural_adi not in tum_hafiza["kayitlar"]:
            tum_hafiza["kayitlar"][kural_adi] = {}

          # "zaman" = son bildirim zamanı. Yeni sinyal hemen bildirilir,
          # aynı sinyal COOLDOWN_SECONDS dolmadan tekrar edilmez.
          mevcut_kayit = tum_hafiza["kayitlar"][kural_adi].get(clean_ticker)
          hafiza_degisti = True
          if mevcut_kayit:
            mevcut_kayit["son_fiyat"] = guncel_fiyat
            mevcut_kayit["tekrar_sayisi"] = mevcut_kayit.get("tekrar_sayisi", 1) + 1
            if mum is not None:
              # Aynı kırılım tekrar gönderilmez, yeni kırılım beklemeden gönderilir
              if not is_manual_run and mevcut_kayit.get("mum") == mum:
                return False
              mevcut_kayit["mum"] = mum
            elif not is_manual_run and simdi_epoch - mevcut_kayit.get("zaman", 0) <= COOLDOWN_SECONDS:
              return False
            mevcut_kayit["zaman"] = simdi_epoch
          else:
            tum_hafiza["kayitlar"][kural_adi][clean_ticker] = {
                "zaman": simdi_epoch,
                "ilk_fiyat": guncel_fiyat,
                "son_fiyat": guncel_fiyat,
                "tekrar_sayisi": 1,
            }
            if mum is not None:
              tum_hafiza["kayitlar"][kural_adi][clean_ticker]["mum"] = mum
          tetiklenen_kurallar.append(kural_adi)
          return True

        ham_15m = provider.extract_ticker_df(df_15m_all, clean_ticker, chunk)
        df_1h = son_bos_mumu_at(saatlik_mum_uret(ham_15m))
        if passes_fast_prefilter(df_1h, min_bars=40) and (is_manual_run or veri_bugunun_mu(df_1h)):
          ind_1h = build_1h_indicators(df_1h)
          close_curr_1h = ind_1h["close_curr"]
          guncel_fiyat = close_curr_1h

          rsi_1h = ind_1h["rsi"]
          mfi_1h = ind_1h["mfi"]
          plus_di_1h = ind_1h["plus_di"]
          rvol_1h = ind_1h["rvol_tahmini"]
          wave_breakout_1h = ind_1h["wave_breakout"]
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

          # ☁️ BULUT KIRILIMI
          bulut = scan_bulut_kirilimi(df_1h)
          if bulut and kayit_guncelle("bulut_kirilimi_1h"):
            tetiklenen_str.append("BULUT KIRILIMI")
            toplam_puan += 40.0

          # 🌊 DALGA 26
          dalga26 = scan_dalga26(df_1h)
          if dalga26:
            if dalga26["hazir"] and kayit_guncelle("dalga26_hazir", dalga26["hazir"]):
              tetiklenen_str.append("DALGA 26 HAZIRLANIYOR")
              toplam_puan += 25.0
            if dalga26["onay"] and kayit_guncelle("dalga26_onay", dalga26["onay"]):
              tetiklenen_str.append("DALGA 26 ONAYLANDI")
              toplam_puan += 40.0

        df_15m = son_bos_mumu_at(ham_15m.iloc[-240:])  # 15m taramaları eskisi gibi son ~7 günü kullanır
        if passes_fast_prefilter(df_15m, min_bars=40) and (is_manual_run or veri_bugunun_mu(df_15m)):
          ind_15m = build_15m_indicators(df_15m)
          if guncel_fiyat == 0.0:
            guncel_fiyat = ind_15m["close_curr"]

          close_curr_15m = ind_15m["close_curr"]
          mfi_15m = ind_15m["mfi"]
          mfi_ser_15m = ind_15m["mfi_ser"]
          plus_di_15m = ind_15m["plus_di"]
          plus_di_ser_15m = ind_15m["plus_di_ser"]
          minus_di_ser_15m = ind_15m["minus_di_ser"]
          rvol_15m = ind_15m["rvol"]
          wave_triggered_15m = ind_15m["wave_triggered"]
          hma9_15m = ind_15m["hma9"]
          senkou_span_a = ind_15m["span_a"]

          bar_high_15m = float(ind_15m["high"].iloc[-1])
          bar_low_15m = float(ind_15m["low"].iloc[-1])
          bar_range_15m = max(bar_high_15m - bar_low_15m, 1e-10)
          pos_in_bar_15m = (float(close_curr_15m) - bar_low_15m) / bar_range_15m

          # ⏰ ERKEN UYARI: 1 saatlik sinyal oluşmadan 15m kırılımıyla haber verir
          if ind_1h is not None and not ({"1h_dalga_gorsel", "deli_gitan_1h"} & set(tetiklenen_kurallar)):
            if (
                (not pd.isna(ind_1h["hma20_curr"]))
                and (ind_1h["close_curr"] > ind_1h["hma20_curr"])
                and (ind_1h["rsi"] > 50)
                and (ind_1h["plus_di"] > ind_1h["minus_di"])
                and (50.0 <= ind_1h["konum"] <= 80.0)
                and wave_triggered_15m
                and (rvol_15m >= 1.5)
                and (pos_in_bar_15m >= 0.50)
            ):
              if kayit_guncelle("erken_uyari_1h"):
                tetiklenen_str.append("Erken Uyarı")
                toplam_puan += 15.0

          # 🌿 ÇEKİRGE KONTROLÜ
          if ind_1h is not None:
            if scan_cekirge(ind_15m, ind_1h):
              if kayit_guncelle("cekirge_15m"):
                tetiklenen_str.append("ÇEKİRGE")
                toplam_puan += 45.0

          # 🟢 TEHLİKELİ HİBRİT KONTROLÜ
          try:
            if ind_1h is not None:
              if ind_1h["plus_di"] > 25.0:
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
              "ticker": clean_ticker,
              "kurallar": tetiklenen_kurallar,
              "fiyat": guncel_fiyat,
              "puan": toplam_puan,
              "ozel_oncelik": ozel_oncelik,
              "stratejiler": tetiklenen_str,
              "rsi_1h": ind_1h["rsi"] if ind_1h else 0.0,
              "mfi_1h": ind_1h["mfi"] if ind_1h else 50.0,
              "plus_di_1h": ind_1h["plus_di"] if ind_1h else 0.0,
              "rvol_1h": ind_1h["rvol_tahmini"] if ind_1h else 0.0,
              "bulut": bulut,
              "dalga26": dalga26,
              "dalga_puan": ind_1h["dalga_puan"] if ind_1h else 0.0,
              "konum_1h": ind_1h["konum"] if ind_1h else 50.0,
              "rsi_15m": ind_15m["rsi"] if ind_15m else 0.0,
              "konum_15m": ind_15m["konum"] if ind_15m else 50.0,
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
          if "DALGA 26" in strat_upper:
            b = item["dalga26"]
            simge = "🟢🟢🟢" if "ONAYLANDI" in strat_upper else "🟡🟡🟡"
            mesaj_satirlari.append(f"• {simge} {strat} (Kutu:%{b['kutu']:.0f} | +DI:{b['di']:.0f} | MFI:{b['mfi']:.0f} | Gün:%{b['gunluk']:+.1f})")
          elif "BULUT KIRILIMI" in strat_upper:
            b = item["bulut"]
            mesaj_satirlari.append(f"• ☁️☁️☁️ {strat} ({b['sart']}/4 | Kutu:%{b['kutu']:.0f} | Gün:%{b['gunluk']:+.1f})")
          elif "ERKEN UYARI" in strat_upper:
            mesaj_satirlari.append(f"• ⏰⏰⏰ {strat} (1s Konum:%{item['konum_1h']:.1f} | 1s RSI:{item['rsi_1h']:.1f} | 15d RVOL:{item['rvol_15m']:.2f})")
          elif "ÇEKİRGE" in strat_upper:
            mesaj_satirlari.append(f"• 🌿🚀🐕 {strat} (MFI:{item['mfi_15m']:.1f} | RVOL:{item['rvol_15m']:.1f} | +DI:{item['plus_di_15m']:.1f})")
          elif "TEHLİKELİ HİBRİT" in strat_upper:
            mesaj_satirlari.append(f"• 🟢🟢🟢 {strat} (MFI:{item['mfi_15m']:.1f} | CMF:{item['cmf']:.2f} | Konum:%{item['konum_1h']:.1f})")
          elif "DELİRDİ" in strat_upper and "1 SAAT" in strat_upper:
            mesaj_satirlari.append(f"• 💥💥💥 {strat} (1s RVOL:{item['rvol_1h']:.2f} | 1s RSI:{item['rsi_1h']:.1f} | 1s Konum:%{item['konum_1h']:.1f} | Dalga Puanı:{item['dalga_puan']:.0f})")
          elif "1 SAAT YAKALA" in strat_upper:
            mesaj_satirlari.append(f"• ⚫⚫⚫ {strat} (1s RSI:{item['rsi_1h']:.1f} | 1s Konum:%{item['konum_1h']:.1f} | Dalga Puanı:{item['dalga_puan']:.0f})")
          elif "ASLAN 1 SAAT" in strat_upper:
            mesaj_satirlari.append(f"• 🦁🦁🦁 {strat} (1s MFI:{item['mfi_1h']:.1f} | 1s +DI:{item['plus_di_1h']:.1f})")
          else:
            mesaj_satirlari.append(f"• 🟣 {strat}")

        mesaj_satirlari.append("----------------------------------------")

      final_mesaj = "\n".join(mesaj_satirlari)
      if not send_ntfy(final_mesaj, "BIST Sinyal Raporu"):
        # Gitmeyen bildirimi hafızadan sil ki sonraki taramada yeniden denensin
        for item in alt_grup:
          for kural in item["kurallar"]:
            tum_hafiza["kayitlar"].get(kural, {}).pop(item["ticker"], None)
        hafiza_kaydet(tum_hafiza)
      time.sleep(0.4)

  print("\nTüm Hisseler tarandı ve süreç tamamlandı.")


if __name__ == "__main__":
  print("Tarama Sistemi başlatıldı...")
  run_scanner()
