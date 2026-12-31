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
ONCU_HACIM = 2.5  # Öncü Kırılım: son iki 15 dakikalık mumun hacmi normalin en az kaç katı
ONCU_MAX_GUNLUK = 7.0  # Hisse o gün bundan fazla (%) yükseldiyse Öncü Kırılım gelmez
HULL_PENCERE = 3  # Hull Bulut: HMA9, Span A'yı en fazla kaç mum önce kesmiş olabilir
HULL15_MIN_DI = 30.0  # HULL 15 DK: 15 dakikalıkta +DI bundan büyük olmalı
DELIRDI_ERKEN_ESIK = 0.70  # DELİRDİ (ERKEN): kutunun %70'i kırılınca haber verir (asıl sinyal %80)
DALGA26_KUTU = 26  # Dalga 26: kutu uzunluğu (1 saatlik mum)
DALGA26_ONAY_SURESI = 9  # Onay, kırılımdan sonra en fazla kaç mum içinde aranır (1 iş günü)
DIP_ESIK = 0.35  # DİPTEN DÖNÜŞ: 34 mumluk kutunun bu kadarı son 2 mumda yukarı kırılmalı
AZ_OZ = True  # True: yalnızca seçilmiş hisseler mesaj olur. False: her sinyal mesaj olur
AZ_OZ_HACIM = 1.5  # Güçlü DİPTEN DÖNÜŞ dışında, hacim normalin en az kaç katı olmalı
CIFTE_MAX_HISSE = 5  # 👑 ÇİFTE ALARM: her turda hacmi en yüksek kaç hisse gönderilir
ERKEN_MAX_GUNLUK = 2.0  # ERKEN FIRSAT: hisse o gün en çok yüzde kaç yükselmiş olabilir (ekside olan da girer)
ERKEN_MAX_RSI = 70.0  # ERKEN FIRSAT: 1 saatlik RSI en çok kaç olabilir
ERKEN_MIN_TARAMA = 2  # ERKEN FIRSAT: aynı hissede en az kaç tarama birlikte gelmeli
SIKISMA_YATAY = 5.0  # SIKIŞMA: son 2 iş gününde (18 mum) tepe ile dip arası en fazla yüzde kaç
SIKISMA_HACIM = 0.75  # SIKIŞMA: son 1 günün hacmi, önceki 5 günün ortalamasının en fazla kaç katı
SIKISMA_BANT = 0.15  # SIKIŞMA: Bollinger bandı son 10 iş gününün en dar yüzde kaçında (0.15 = %15)
SIKISMA_MAX_HISSE = 10  # SIKIŞMA: bandı en çok daralan kaç hisse gönderilir
SIKISMA_HACIM_GIRDI = 2.0  # HACİM GİRDİ: son iki 15 dakikalık mumun hacmi, aynı saatin olağanının en az kaç katı
SIKISMA_MAX_UZAK = 3.0  # HACİM GİRDİ: fiyat üst sınırı en fazla yüzde kaç geçmiş olabilir (geç kalma sınırı)
LOOKBACK_1H = 2  # 1 saatlikte kırılım en fazla kaç mum önce olabilir (eskiden 3)
TZ_TR = pytz.timezone("Europe/Istanbul")

# Ntfy Kanal Ayarı
NTFY_URL = "https://ntfy.sh/borsa_senet"

# --- GÜNÜN SEKTÖRLERİ ---
MESAJ_MAX_HISSE = 6  # Bir mesajdaki en çok hisse sayısı (👑 dışındakiler)
MESAJ_MAX_BAYT = 3300  # ntfy 4096 bayttan uzun mesajı dosyaya çevirir
SEKTOR_BASLANGIC = (10, 30)  # Açılış yanıltmasın diye sektörler bu saatten sonra seçilir
SEKTOR_YENILEME_SN = 3600  # Sıralama en az bu kadar saniyede bir yenilenir
SEKTOR_MIN_HISSE = 4  # Verisi gelen hisse sayısı bundan azsa sektör yarışmaz
SEKTOR_MIN_FARK = 0.3  # Sektörün ortadaki hissesi piyasadan en az bu kadar (puan) iyi olmalı
SEKTOR_MIN_ARTAN = 60.0  # Sektördeki hisselerin en az yüzde kaçı artıda olmalı
SEKTOR_MIN_PUAN = 40  # Puanı bundan düşük sektör öne çıkmış sayılmaz
SEKTOR_KORUMA = 8.0  # Listedeki sektöre verilen avantaj; sıralama küçük farkla değişmesin
SEKTOR_EK_PUAN = (30, 20, 10)  # 1., 2. ve 3. sektörün hisselerine eklenen puan
HACIM_KADEME = ((3.0, 30), (2.0, 20))  # Öndeki sektörde (hacim katı, ek puan): 💰💰💰 ve 💰💰
SEKTOR_MAX_GUNLUK = 7.0  # Hisse o gün bundan fazla (%) yükseldiyse ek puan almaz
SEKTOR_YARISMAZ = {"Diğer Hizmetler"}  # Birbirine benzemeyen şirketler

# Hisse -> sektör. Kaynak: KAP Sektörler sayfası (29.12.2026); bazı gruplar birleştirildi.
SEKTORLER = {
    "Savunma": (
        "ALTNY ASELS ONRYT SDTTR OTKAR FORTE PAPIL KATMR "
    ),
    "Sağlık ve İlaç": (
        "LKMNH MPARK EGEPO TNZTP ANGEN DEVA MEDTR ONCSM ORZAX RTALB TRILC GENIL SELEC ECILC "
    ),
    "Gıda ve Tarım": (
        "AVOD AKHAN ALKLC AEFES ARMGD ATAKP BALSU BANVT BESLR BORSK CEMZY CCOLA DARDL DMRGD DURKN "
        "EFOR EKIZ EKSUN ELITE ERSU FADE FRIGO GOLDA GOKNR GUNDG KAYSE KENT KRVGD KRSTL KTSKR "
        "MERKO MEYSU OBAMS OFSYM ORCAY OYLUM PENGD PETUN PINSU PNSUT SEGMN SELVA SOKE TATGD TUKAS "
        "TBORG ULUUN ULKER VANGD YYLGD AGROT KNFRT OZSUB YAPRK "
    ),
    "Tekstil": (
        "ATEKS ARTMS BLCYT BRKO BRMEN BOSSA DERIM DESA DIRIT ENSRI HATEK ISSEN KRTEK KORDS LUKSK "
        "MEGAP MNDRS RODRG RUBNS SOHOE SKTAS SNPAM SUNTK YATAS YUNSA "
    ),
    "Kağıt ve Mobilya": (
        "DGNMO GENTS KLSYN ORMA SUMAS YONGA ALKA BAKAB BARMA DURDO TEZOL GIPTA KAPLM KARTN KONKA "
        "LILAK MNDTR PRZMA SAMAT VKING ADEL "
    ),
    "Kimya, Petrol ve Plastik": (
        "ACSEL AKSA ALKIM AYGAZ BAGFS BAHKM BAYRK BRKSN BRISA DNISI DYOBY EGGUB EPLAS EGPRO EMNIS "
        "EUREN FRMPL GEDZA GENKM GOODY GUBRF HEKTS ISKPL IZFAS KPEKS KMPUR KRPLS KOPOL KBORU "
        "MARMR MRSHL MERCN NETGL OZRDN PETKM POLTK RNPOL SANFM SASA SEKUR SEYKM SODSN TARKM TKNKA "
        "TMPOL TUPRS "
    ),
    "Çimento ve Seramik": (
        "AFYON AKCNS ALBTN BASCM BTCIM BSOKE BIENY BOBET BUCIM CGCAM CMBTN CMENT CIMSA DOGUB "
        "EGSER GOLTS ISVEA KLKIM KLSER KONYA KUTPO LMKDC NIBAS NUHCM OYAKC QUAGR SERNT MARBL USAK "
        "YBTAS "
    ),
    "Demir Çelik ve Metal": (
        "AYES BLUME BMSTL BMSCH BRSAN BURCE BURVA CELHA CEMAS CEMTS CUSAN DMSAS DOFER DOKTA EKDMR "
        "ERBOS ERCB EREGL ISDMR IZMDC KARCL KRDMA KRDMB KRDMD TCKRC KCAER KOCMT MEGMT OZYSR PNLSN "
        "SARKY TUCLK YKSLN "
    ),
    "Otomotiv": (
        "ASUZU BALAT BFREN DITAS EGEEN FMIZP FROTO JANTS KARSN PARSN TOASO TMSN TTRAK DOAS "
    ),
    "Makine ve Elektrikli Cihaz": (
        "ALCAR ALVES ARCLK ASTOR BNTAS BETAE BVSAN EKOS EMKEL EUPWR FORMT GEREL HATSN HKTM IHEVA "
        "IMASM KLMSN MAKIM MAKTK MEKAG OZATD SAFKR SNICA SAYAS SILVR SARAE PRKAB ULUSE VESBE "
        "VESTL YIGIT "
    ),
    "Enerji": (
        "A1YEN AHGAZ AKENR AKFYE AKSEN AKSUE ALFAS ARFYE AYDEM AYEN BESTE BIOEN BIGEN CONSE CWENE "
        "CANTE CATES ARASE ECOGR ENDAE ENJSA ENERY ESEN GWIND HUNER ENTRA IZENR KLYPV LYDYE MAGEN "
        "MASFN METEN MOGAN NTGAZ NATEN ODAS PAMEL SMRTG TATEN VEYAS ZEDUR ZOREN "
    ),
    "Madencilik": (
        "CVKMD PRKME RUZYE TRMET TRENJ TRALT VSNMD "
    ),
    "İnşaat": (
        "AKFIS ANELE BRLSM DAPGM EDIP ENKAI GESAN GLRMK KUYAS ORGE SANEL TURGG UCAYM YAYLA YYAPI "
    ),
    "Gayrimenkul (GYO)": (
        "ADGYO AAGYO AHSGY AKFGY AKSGY AKMGY ALGYO ASGYO ATAGY AGYO AVGYO AVPGY BKRGY BASGZ BEGYO "
        "DZGYO DGGYO EGEGY EKGYO EYGYO FZLGY HLGYO IDGYO ISGYO KZBGY KLGYO KGYO KRGYO KZGYO LXGYO "
        "MRGYO MHRGY MSGYO NUGYO OZKGY OZGYO PAGYO PSGYO PEKGY RYGYO SVGYO SRVGY SNGYO SURGY "
        "SEGYO TRGYO TDGYO TSGYO VKGYO VRGYO YGGYO ZERGY ZGYO ZRGYO ADESE IHLGM RGYAS SONME "
    ),
    "Perakende ve Ticaret": (
        "ARZUM BEYAZ DCTTR INTEM KUVVA PSDTC SANKO TGSAS BIMAS BIZIM CRFSA CASA CITAS DAGI EBEBK "
        "KIMMR GMTAS KOTON MAVI MEPET MGROS MOPAS SSAAT SUWEN SOKM TKNSA VAKKO "
    ),
    "Ulaştırma": (
        "CLEBI GSDDE GRSEL HRKET HOROZ PASEU PGSUS RYSAS TLMAN TUREX THYAO "
    ),
    "Banka": (
        "AKBNK ALBRK ENPRA ICBCT QNBTR SKBNK GARAN HALKB ISATR ISBTR ISCTR ISKUR KLNMA TSKB VAKBN "
        "YKBNK "
    ),
    "Sigorta": (
        "AGESA AKGRT ANSGR ANHYT QUICK RAYSG TURSG "
    ),
    "Aracı Kurum": (
        "A1CAP GEDIK GLBMD INFO ISMEN OSMEN OYYAT SKYMD TERA "
    ),
    "Leasing, Faktoring ve Varlık": (
        "KTLEV BRKVY GLCVY SMRVA CRDFA DSTKF GARFA ISFIN LIDFA QNBFK SEKFK ULUFA VAKFA VAKFN "
    ),
    "Holding": (
        "BINHO AGHOL AKYHO ALARK ARSAN ATSYH AVHOL BERA BRYAT COSMO DENGE DERHL DOHOL DUNYH ECZYT "
        "EUHOL GLYHO GRTHO GSDHO GLRYH SAHOL HEDEF INVEO INVES IEYHO IHLAS IHYAY ISBIR IZINV "
        "KERVN KLRHO KCHOL LRSHO LYDHO MZHLD METRO MMCAS NTHOL OSTIM OTTO PAHOL POLHO RALYH TAVHL "
        "TKFEN TRHOL TEHOL TRCAS SISE UFUK UMPAS USHOL UNLU VERUS YESIL "
    ),
    "Yatırım Ortaklığı": (
        "ATLAS EUKYO EUYO ETYAT GRNYO ISYAT MTRYO OYAYO VKFYO BULGS GOZDE HDFGS HUBVC ICUGS ISGSY "
        "PRDGS VERTU "
    ),
    "Bilişim ve Teknoloji": (
        "ALCTL ARDYZ ARENA ATATP AZTEK BINBN DGATE DESPC DOFRB EDATA EMPAE ESCOM FONET HTTBT "
        "INGRM INDES INTEK INTET KFEIN KAREL KRONT LINK LOGO MANAS MTRKS MCARD MIATK MOBTL NETAS "
        "NETCD OBASE ODINE PATEK PENTA PKART REEDR SMART VBTYZ "
    ),
    "Spor": (
        "BJKAS FENER GSRAY TSPOR "
    ),
    "Turizm ve Restoran": (
        "AYCES ATATR AVTUR BYDNR BIGCH DOCO ETILR KSTUR MAALT MARTI MERIT PKENT TABGD TEKTU ULAS "
        "GZNMI "
    ),
    "İletişim ve Medya": (
        "BIGTK HURGZ IHGZT IHAAS TCELL TTKOM "
    ),
    "Diğer Hizmetler": (
        "GATEG MACKO KONTR YEOTK PCILT SKYLP BORLS CEOEM EKIM ESCAR FLAP LIDER PLTUR "
    ),
}
HISSE_SEKTORU = {hisse: ad for ad, hisseler in SEKTORLER.items() for hisse in hisseler.split()}

# Tek Merkezi Hafıza Dosyası
# Her zaman botun kendi klasöründe durur; cron başka klasörden çalıştırsa da hafıza kaybolmaz
MERKEZI_HAFIZA_DOSYASI = os.path.join(os.path.dirname(os.path.abspath(__file__)), "borsa_hafiza.json")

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
        print(f"  [Uyarı] Yahoo boş veri döndürdü ({interval}, Deneme {attempt}/{self.max_retries})")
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
  saatlik = df.groupby(mum).agg(
      {"Open": "first", "High": "max", "Low": "min", "Close": "last", "Volume": "sum"}
  )

  # TradingView'de günde 9 mum var; Yahoo geçmiş günlerin 18:00 kapanış mumunu vermiyor.
  # Bulut kaymasın diye biten günlere son fiyatla, hacimsiz bir 18:00 mumu eklenir.
  gun = saatlik.index.normalize()
  son_fiyat = saatlik["Close"].groupby(gun).last().iloc[:-1]
  if len(son_fiyat):
    kapanis = pd.DataFrame({k: son_fiyat for k in ("Open", "High", "Low", "Close")})
    kapanis["Volume"] = 0.0
    kapanis.index = son_fiyat.index + pd.Timedelta(hours=18)
    saatlik = pd.concat([saatlik, kapanis]).sort_index()
  return saatlik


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


def saat_ici_hacim_orani(ham_15m, mum_sayisi=None):
  """Hacmi, aynı hissenin önceki günlerde AYNI saatteki olağan hacmiyle kıyaslar.

  Açılışta hacim her gün yüksektir; günün geri kalanına bölünürse her hisse patlamış görünür.
  mum_sayisi verilmezse içinde bulunulan saatin başından son 15 dakikalık muma kadar olan hacim,
  verilirse son mum_sayisi adet mum kıyaslanır. Yeterli geçmiş yoksa None döner.
  """
  q = onbes_dk_duzenle(ham_15m)
  q = q[q["Volume"] > 0]
  if q.empty:
    return None
  son = q.index[-1]
  gun = q.index.normalize()
  dakika = q.index.hour * 60 + q.index.minute
  bitis = son.hour * 60 + son.minute
  bas = son.hour * 60 if mum_sayisi is None else max(600, bitis - 15 * (mum_sayisi - 1))
  dilim = q["Volume"][(dakika >= bas) & (dakika <= bitis)]
  toplam = dilim.groupby(gun[(dakika >= bas) & (dakika <= bitis)]).sum()
  gecmis = toplam[toplam.index < son.normalize()].iloc[-20:]
  if len(gecmis) < 3 or gecmis.median() <= 0:
    return None
  return float(toplam.iloc[-1] / gecmis.median())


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


def ayni_hareket_mi(eski, yeni):
  """Aynı gün, aynı ya da bitişik mumdaki kırılım aynı yükselişin devamı sayılır."""
  if not eski:
    return False
  if eski == yeni:
    return True
  try:
    a, b = pd.Timestamp(eski), pd.Timestamp(yeni)
    return a.date() == b.date() and b - a <= pd.Timedelta(hours=1)
  except Exception:
    return False


def kirilim_mumu(df, lookback, oran=0.80):
  """check_wave_margins'in yakaladığı en son kırılımın mumu (tekrar bildirimi önlemek için)."""
  close = df["Close"].to_numpy(dtype=float)
  tepe, dip = df["High"].iloc[-34:].max(), df["Low"].iloc[-34:].min()
  esik = dip + (tepe - dip) * oran
  for i in range(1, lookback + 1):
    if len(close) > i and close[-i - 1] <= esik < close[-i]:
      return str(df.index[-i])
  return None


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
  onceki_hacim = volume_1h.iloc[:-1]
  onceki_hacim = onceki_hacim[onceki_hacim > 0].iloc[-20:]  # Hacimsiz 18:00 mumları ortalamayı düşürmesin
  rvol_tahmini_1h = (
      volume_1h.iloc[-1] * hacim_carpani_1h(df_1h) / (onceki_hacim.mean() + 1e-10)
      if len(onceki_hacim) else 0.0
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
# 🟩 HULL BULUT (1 saatlik: HMA9, Span A'yı yukarı keser)
# =========================================================================
def scan_hull_bulut(df):
  """HMA9 son HULL_PENCERE mumda Span A'yı yukarı kesti, fiyat Span A üstünde,
  +DI > 20 ve +DI > -DI, MFI > 60. Span A, TradingView grafiğindeki hizadadır.

  Sinyal varsa {"mum", "hma", "span_a", "di", "mfi"} döner, yoksa None.
  """
  try:
    if len(df) < 60:
      return None
    h, l, c, v = df["High"], df["Low"], df["Close"], df["Volume"]

    def orta(k):
      return (h.rolling(k).max() + l.rolling(k).min()) / 2

    span_a = ((orta(9) + orta(26)) / 2).shift(25)
    hma = calculate_hma(c, 9)
    kesis = ((hma > span_a) & (hma.shift(1) <= span_a.shift(1))).to_numpy()
    yer = np.flatnonzero(kesis[-HULL_PENCERE:])
    if not len(yer):
      return None
    a, m = float(span_a.iloc[-1]), float(hma.iloc[-1])
    if not (m > a and float(c.iloc[-1]) > a):
      return None

    arti, eksi = calculate_di(h, l, c)
    mfi = float(calculate_mfi(h, l, c, v, 14).iloc[-1])
    di = float(arti.iloc[-1])
    if not (di > 20 and di > float(eksi.iloc[-1]) and mfi > 60):
      return None
    mum = str(df.index[len(df) - HULL_PENCERE + yer[-1]])
    return {"mum": mum, "hma": m, "span_a": a, "di": di, "mfi": mfi}
  except Exception as e:
    print(f"  [Hata] scan_hull_bulut: {e}")
    return None


# =========================================================================
# 🚀 ÖNCÜ KIRILIM (1 saatlik kırılımı 15 dakikalık hacimle erken yakalar)
# =========================================================================
def onbes_dk_duzenle(df_15m):
  """TradingView düzeni: açılış eşleşmesi 10:00 mumuna katılır, biten günlere 18:00 mumu eklenir."""
  df = df_15m.dropna(subset=["Open", "High", "Low", "Close"])
  zaman = pd.DatetimeIndex(df.index)
  zaman = (zaman.tz_localize("UTC") if zaman.tz is None else zaman).tz_convert(TZ_TR)
  gun = zaman.normalize()
  dakika = np.clip(zaman.hour * 60 + zaman.minute, 600, 1065)
  mum = gun + pd.to_timedelta(dakika, unit="min")
  q = df.groupby(mum).agg(
      {"Open": "first", "High": "max", "Low": "min", "Close": "last", "Volume": "sum"}
  )
  son_fiyat = q["Close"].groupby(q.index.normalize()).last().iloc[:-1]
  if len(son_fiyat):
    kapanis = pd.DataFrame({k: son_fiyat for k in ("Open", "High", "Low", "Close")})
    kapanis["Volume"] = 0.0
    kapanis.index = son_fiyat.index + pd.Timedelta(hours=18)
    q = pd.concat([q, kapanis]).sort_index()
  return q


def scan_oncu_kirilim(ham_15m, df_1h):
  """Fiyat, 1 saatlik 34 mumluk kutunun %80'ini ya da tepesini son 30 dakikada kırdı; hacim
  normalin ONCU_HACIM katı, fiyat 1 saatlik Span A üstünde, mum üst yarısında kapandı.

  Son ve bir önceki 15 dakikalık muma bakar. Sinyal varsa dict, yoksa None döner.
  """
  try:
    q = onbes_dk_duzenle(ham_15m)
    if len(q) < 60 or len(df_1h) < 60:
      return None
    h1, l1 = df_1h["High"], df_1h["Low"]

    def orta(k):
      return (h1.rolling(k).max() + l1.rolling(k).min()) / 2

    span_a = ((orta(9) + orta(26)) / 2).shift(25).to_numpy()
    tepe_s = h1.rolling(34).max().to_numpy()
    dip_s = l1.rolling(34).min().to_numpy()
    bitis_1h = df_1h.index + pd.Timedelta(hours=1)
    c, h, l, v = (q[k].to_numpy(dtype=float) for k in ("Close", "High", "Low", "Volume"))
    gun = q.index.normalize()

    for geri in (1, 2):
      n = len(q) - geri
      if gun[n] != gun[-1]:
        continue
      k = bitis_1h.searchsorted(q.index[n] + pd.Timedelta(minutes=15), side="right") - 1
      if k < 59 or np.isnan(span_a[k]):
        continue
      sinir = dip_s[k] + 0.80 * (tepe_s[k] - dip_s[k])
      kirdi = (c[n] > sinir and c[n - 2] <= sinir) or (c[n] > tepe_s[k] and c[n - 2] <= tepe_s[k])
      if not kirdi or c[n] <= span_a[k] or c[-1] <= max(sinir, span_a[k]):
        continue
      if (c[n] - l[n]) / max(h[n] - l[n], 1e-9) < 0.5:
        continue
      eski = v[max(0, n - 34):n - 1]
      eski = eski[eski > 0]
      if len(eski) < 12:
        continue
      hacim = (v[n] + v[n - 1]) / 2 / eski.mean()
      saat_orani = saat_ici_hacim_orani(q.iloc[:n + 1], 2)
      if saat_orani is not None:
        hacim = min(hacim, saat_orani)
      onceki = c[gun < gun[n]]
      gunluk = (c[n] / onceki[-1] - 1) * 100 if len(onceki) else 0.0
      if hacim < ONCU_HACIM or gunluk > ONCU_MAX_GUNLUK:
        continue
      return {"mum": str(q.index[n].floor("h")), "hacim": hacim, "gunluk": gunluk, "sinir": sinir}
    return None
  except Exception as e:
    print(f"  [Hata] scan_oncu_kirilim: {e}")
    return None


def scan_hull_15dk(ham_15m, df_1h):
  """HULL kuralının 15 dakikalık hali: HMA9 son 3 mumda Span A'yı yukarı kesti, fiyat Span A üstünde,
  +DI > HULL15_MIN_DI ve > -DI, MFI > 60. Ayrıca fiyat 1 saatlik Span A'nın da üstünde olmalı."""
  try:
    sonuc = scan_hull_bulut(onbes_dk_duzenle(ham_15m))
    if not sonuc or sonuc["di"] <= HULL15_MIN_DI:
      return None
    h, l = df_1h["High"], df_1h["Low"]

    def orta(k):
      return (h.rolling(k).max() + l.rolling(k).min()) / 2

    span_1h = ((orta(9) + orta(26)) / 2).shift(25).iloc[-1]
    return sonuc if float(df_1h["Close"].iloc[-1]) > span_1h else None
  except Exception as e:
    print(f"  [Hata] scan_hull_15dk: {e}")
    return None


# =========================================================================
# 🌊 DALGA 26 ONAYLANDI (1 saatlik)
# =========================================================================
def scan_dalga26(df, pencere=2):
  """Önce 26 mumluk kutunun %80'i yukarı kırılır (fiyat Span A üstünde, +DI > 20). Son
  DALGA26_ONAY_SURESI mum içinde fiyat Span A ve B üstünde, +DI > 20 ve MFI > 60 olunca onaylanır.

  Sinyal varsa {"mum", "kutu", "gunluk", "di", "mfi"} döner, yoksa None.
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
    sonuc = {"mum": son_mum(onay)}
    if not sonuc["mum"]:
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


# =========================================================================
# 🎯 DİPTEN DÖNÜŞ (1 saatlik: kutunun %35'i kırılır, bulut daralır, fiyat Span A üstünde)
# =========================================================================
def scan_dipten_donus(df, pencere=2):
  """Fiyat son 2 mumda 34 mumluk kutunun %35'ini yukarı kırdı; +DI > 20, MFI > 50, bulut
  daralıyor, fiyat Span A üstünde. MFI > 60 ve +DI > 25 ise güçlüdür.

  Sinyal varsa {"mum", "kutu", "di", "mfi", "guclu", "yeni_kesti"} döner, yoksa None.
  """
  try:
    if len(df) < 95:
      return None
    h, l, c, v = df["High"], df["Low"], df["Close"], df["Volume"]

    def orta(k):
      return (h.rolling(k).max() + l.rolling(k).min()) / 2

    # Kutu son mumu içermez; fiyat yükselince sınır kaymaz
    tepe, dip = h.rolling(34).max().shift(1), l.rolling(34).min().shift(1)
    sinir = dip + DIP_ESIK * (tepe - dip)
    yer = np.flatnonzero(((c > sinir) & (c.shift(1) <= sinir)).iloc[-pencere:].to_numpy())
    if not len(yer) or c.iloc[-1] <= sinir.iloc[-1]:
      return None

    span_a = (orta(9) + orta(26)) / 2
    kalinlik = (span_a - orta(52)).abs().shift(1)
    daralma = (kalinlik <= 0.5 * kalinlik.rolling(15).max()).iloc[-3:].any()
    span_grafik = span_a.shift(25)  # Grafikte fiyatın hizasında görünen Span A
    if not daralma or not c.iloc[-1] > span_grafik.iloc[-1]:
      return None

    di = float(calculate_di(h, l, c)[0].iloc[-1])
    mfi = float(calculate_mfi(h, l, c, v, 14).iloc[-1])
    if not (di > 20 and mfi > 50):
      return None
    yeni_kesti = ((c > span_grafik) & (c.shift(1) <= span_grafik.shift(1))).iloc[-3:].any()
    return {
        "mum": str(df.index[len(df) - pencere + yer[-1]]),
        "kutu": float((c.iloc[-1] - dip.iloc[-1]) / (tepe.iloc[-1] - dip.iloc[-1]) * 100),
        "di": di, "mfi": mfi, "guclu": di > 25 and mfi > 60, "yeni_kesti": bool(yeni_kesti),
    }
  except Exception as e:
    print(f"  [Hata] scan_dipten_donus: {e}")
    return None


# =========================================================================
# 🧨 SIKIŞMA (1 saatlik: hacim düşer, fiyat yataya sarar, bant daralır; kalkmadan önce haber verir)
# =========================================================================
def scan_sikisma(df):
  """Biten mumlara bakar; fiyat hâlâ yatay aralığın içindeyse {"ust", "alt", "hacim", "darlik"} döner."""
  try:
    if len(df) < 112:
      return None
    d = df.iloc[:-1]  # Süren mumun hacmi eksik olduğu için sayılmaz
    c, v = d["Close"], d["Volume"]
    ust, alt = float(d["High"].iloc[-18:].max()), float(d["Low"].iloc[-18:].min())
    genislik = (ust / alt - 1) * 100
    if not 0.5 <= genislik <= SIKISMA_YATAY:  # %0,5'ten dar aralık: işlem görmeyen ya da kilitli hisse
      return None
    onceki = float(v.iloc[-54:-9].mean())
    hacim = float(v.iloc[-9:].mean()) / onceki if onceki > 0 else 1.0
    if hacim > SIKISMA_HACIM:
      return None
    bant = (c.rolling(20).std() / c.rolling(20).mean()).iloc[-90:]
    if not bant.iloc[-1] <= bant.quantile(SIKISMA_BANT):
      return None
    return {"ust": ust, "alt": alt, "hacim": hacim, "darlik": float(bant.iloc[-1] / bant.median())}
  except Exception as e:
    print(f"  [Hata] scan_sikisma: {e}")
    return None


def sikismaya_hacim_girdi_mi(x, ham_15m):
  """Sıkışan hissede fiyat aralığın üst yarısında ya da üst sınırı yeni geçmişken hacim geldiyse katını döner."""
  if not (x["ust"] + x["alt"]) / 2 <= x["fiyat"] <= x["ust"] * (1 + SIKISMA_MAX_UZAK / 100):
    return None
  oran = saat_ici_hacim_orani(ham_15m, 2)
  return oran if oran is not None and oran >= SIKISMA_HACIM_GIRDI else None


def sikisma_sec(sikisanlar, kayitlar, hepsi=False):
  """Bandı en çok daralan SIKISMA_MAX_HISSE hisseden daha önce bildirilmeyenleri döner.

  Aynı gün ya da fiyat bildirilen aralığın içinde kaldıkça hisse tekrar gönderilmez.
  """
  secilen, bugun = [], datetime.now(TZ_TR).date()
  sikisanlar = [x for x in sikisanlar if x["alt"] <= x["fiyat"] <= x["ust"]]
  for x in sorted(sikisanlar, key=lambda x: x["darlik"])[:SIKISMA_MAX_HISSE]:
    eski = kayitlar.get(x["ticker"])
    ayni = eski and (
        datetime.fromtimestamp(eski["zaman"], TZ_TR).date() == bugun or eski["alt"] <= x["fiyat"] <= eski["ust"]
    )
    if hepsi or not ayni:
      secilen.append(x)
  return secilen


def hacim_girdi_mesaji(liste):
  satirlar = ["🧨💰 HACİM GİRDİ - sıkışan hisse hareketleniyor", ""]
  for x in sorted(liste, key=lambda x: -x["girdi"]):
    durum = "⬆️ ÜSTÜ GEÇTİ" if x["fiyat"] > x["ust"] else "üst sınıra yakın"
    satirlar.append(f"🟦 {x['temiz_isim']} 🟦 | Fiyat: ₺{x['fiyat']:.2f} | {durum}")
    satirlar.append(f"💰 15d Hacim:{x['girdi']:.1f}x | ⬆️ Üst: ₺{x['ust']:.2f} | ⬇️ Alt: ₺{x['alt']:.2f}")
    satirlar.append("")
  return "\n".join(satirlar)


def sikisma_mesaji(secilen):
  satirlar = ["🧨 SIKIŞANLAR (1 saatlik) - henüz kalkmadı, izle", ""]
  for x in secilen:
    satirlar.append(f"🟦 {x['temiz_isim']} 🟦 | Fiyat: ₺{x['fiyat']:.2f}" + (" | ⬆️ ÜSTÜ GEÇTİ" if x["fiyat"] > x["ust"] else ""))
    satirlar.append(f"⬆️ Üst: ₺{x['ust']:.2f} | ⬇️ Alt: ₺{x['alt']:.2f} | Hacim:{x['hacim']:.1f}x")
    satirlar.append("")
  return "\n".join(satirlar)


# =========================================================================
# 🔥 GÜNÜN SEKTÖRLERİ
# =========================================================================
def hisse_gun_ozeti(ham_15m, simdi=None):
  """(gün içi % değişim, hacmin önceki günlerin aynı saatine oranı) döner; bugünün verisi yoksa None."""
  try:
    q = onbes_dk_duzenle(ham_15m)
    if q.empty:
      return None
    gun = q.index.normalize()
    bugun = gun[-1]
    simdi = simdi or datetime.now(TZ_TR)
    eski = q[gun < bugun]
    if bugun.date() != simdi.date() or eski.empty:
      return None
    degisim = (float(q["Close"].iloc[-1]) / float(eski["Close"].iloc[-1]) - 1) * 100
    if not np.isfinite(degisim) or abs(degisim) > 11:  # Bölünme gibi bozuk veri sektörü şaşırtmasın
      return None
    dakika = q.index.hour * 60 + q.index.minute
    ayni_saat = q["Volume"][dakika <= dakika[-1]].groupby(gun[dakika <= dakika[-1]]).sum()
    gecmis = ayni_saat.iloc[:-1].iloc[-20:].median()
    return degisim, (float(ayni_saat.iloc[-1] / gecmis) if gecmis > 0 else 1.0)
  except Exception:
    return None


def sektor_puanlari(ozetler):
  """Güçlü sektörlerin {ad: 0-100 puan} sözlüğü. Şartları tutmayan sektör listeye girmez."""
  if len(ozetler) < 50:
    return {}
  piyasa = float(np.median([x[0] for x in ozetler.values()]))
  gruplar = {}
  for hisse, ozet in ozetler.items():
    gruplar.setdefault(HISSE_SEKTORU.get(hisse), []).append(ozet)
  puanlar = {}
  for ad, grup in gruplar.items():
    if ad is None or ad in SEKTOR_YARISMAZ or len(grup) < SEKTOR_MIN_HISSE:
      continue
    ortanca = float(np.median([x[0] for x in grup]))
    artan = 100.0 * sum(x[0] > 0 for x in grup) / len(grup)
    hacim = float(np.median([x[1] for x in grup]))
    if ortanca <= 0 or ortanca - piyasa < SEKTOR_MIN_FARK or artan < SEKTOR_MIN_ARTAN:
      continue
    puanlar[ad] = (
        50 * min(1.0, (ortanca - piyasa) / 3.0)
        + 25 * min(1.0, (artan - 50) / 50)
        + 25 * min(1.0, max(0.0, hacim - 1.0))
    )
  return {ad: puan for ad, puan in puanlar.items() if puan >= SEKTOR_MIN_PUAN}


def sektorleri_guncelle(durum, ozetler, simdi=None):
  """Günün ilk 3 sektörünü seçer: gün değişince sıfırlar, gün içinde saatte bir yeniler."""
  simdi = simdi or datetime.now(TZ_TR)
  bugun = str(simdi.date())
  if not isinstance(durum, dict) or durum.get("gun") != bugun:
    durum = {"gun": bugun, "zaman": 0, "liste": []}
  if (simdi.hour, simdi.minute) < SEKTOR_BASLANGIC:
    return durum
  if durum["liste"] and simdi.timestamp() - durum["zaman"] < SEKTOR_YENILEME_SN:
    return durum
  puanlar = sektor_puanlari(ozetler)
  if not puanlar and len(ozetler) < 50:
    return durum  # Veri gelmediyse eldeki liste korunur
  eski = [x["ad"] for x in durum["liste"]]
  sirali = sorted(puanlar, key=lambda ad: puanlar[ad] + (SEKTOR_KORUMA if ad in eski else 0), reverse=True)[:3]
  liste = []
  for sira, ad in enumerate(sirali):
    if not eski:
      ok = ""
    elif ad not in eski:
      ok = " 🆕"
    else:
      ok = " ⬆️" if sira < eski.index(ad) else " ⬇️" if sira > eski.index(ad) else ""
    liste.append({"ad": ad, "puan": round(puanlar[ad]), "ok": ok})
  return {"gun": bugun, "zaman": simdi.timestamp(), "liste": liste}


def sektor_etiketi(sira, ozet):
  """(kademe, emoji, ek puan) döner. Kademe: 3 = 🔥💰💰💰, 2 = 🔥💰💰, 1 = 🔥, 0 = diğerleri.

  Hacim, önceki günlerin aynı saatine göredir. Hisse o gün artıda değilse 💰 almaz.
  """
  gunluk, hacim = ozet or (0.0, 1.0)
  gec = gunluk > SEKTOR_MAX_GUNLUK
  hacimli = gunluk > 0 and hacim >= HACIM_KADEME[1][0]
  if sira is None:
    return 0, "💰" if hacimli else "🏷️", 0
  sektor_puani = SEKTOR_EK_PUAN[sira]
  if not hacimli:
    return 1, "🔥", 0 if gec else sektor_puani
  cok = hacim >= HACIM_KADEME[0][0]
  puan = sektor_puani + HACIM_KADEME[0 if cok else 1][1]
  return (3, "🔥💰💰💰", 0 if gec else puan) if cok else (2, "🔥💰💰", 0 if gec else puan)


def sektor_basligi(durum):
  if not durum.get("zaman"):
    return "🔥 GÜNÜN SEKTÖRLERİ: hesaplanıyor (10:30'da belli olur)"
  if not durum["liste"]:
    return "🔥 GÜNÜN SEKTÖRLERİ: şu an öne çıkan sektör yok"
  return "🔥 GÜNÜN SEKTÖRLERİ: " + " | ".join(
      f"{i}. {x['ad']} ({x['puan']}){x['ok']}" for i, x in enumerate(durum["liste"], 1)
  )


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

  return {"kayitlar": temiz_kayitlar, "sektor": hafiza.get("sektor", {})}


def hafiza_kaydet(hafiza):
  # Önce geçici dosyaya yazılır; yazarken kesilirse eski hafıza bozulmaz
  gecici = f"{MERKEZI_HAFIZA_DOSYASI}.{os.getpid()}.tmp"
  with open(gecici, "w") as f:
    json.dump(hafiza, f, indent=4)
  os.replace(gecici, MERKEZI_HAFIZA_DOSYASI)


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


def elle_liste_zamani():
  """Hafta sonu ya da 09:30-19:00 dışındaysa True (son otomatik turlar 19:00'dan önce biter)."""
  simdi = datetime.now(TZ_TR)
  return simdi.weekday() >= 5 or not (9, 30) <= (simdi.hour, simdi.minute) < (19, 0)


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


def tarama_satirlari(item):
  """Hissede tetiklenen taramaların mesaj satırları."""
  satirlar = []
  for strat in item["stratejiler"]:
    strat_upper = strat.upper()
    if "BULUT KIRILIMI" in strat_upper:
      b = item["bulut"]
      satirlar.append(f"• ⚡⚡⚡ {strat} ({b['sart']}/4 | Kutu:%{b['kutu']:.0f} | Gün:%{b['gunluk']:+.1f})")
    elif "HULL BULUT" in strat_upper:
      b = item["hull"]
      satirlar.append(f"• 🟩🟩🟩 {strat} (HMA9:{b['hma']:.2f} | Span A:{b['span_a']:.2f} | +DI:{b['di']:.0f} | MFI:{b['mfi']:.0f})")
    elif "DALGA 26" in strat_upper:
      b = item["dalga26"]
      satirlar.append(f"• 🌊🌊🌊 {strat} (Kutu:%{b['kutu']:.0f} | +DI:{b['di']:.0f} | MFI:{b['mfi']:.0f} | Gün:%{b['gunluk']:+.1f})")
    elif "DİPTEN DÖNÜŞ" in strat_upper:
      b = item["dipten"]
      ek = (" | GÜÇLÜ" if b["guclu"] else "") + (" | SPAN A YENİ KESTİ" if b["yeni_kesti"] else "")
      satirlar.append(f"• 🎯🎯🎯 {strat} (Kutu:%{b['kutu']:.0f} | +DI:{b['di']:.0f} | MFI:{b['mfi']:.0f}{ek})")
    elif "ÖNCÜ KIRILIM" in strat_upper:
      b = item["oncu"]
      satirlar.append(f"• 🚀🚀🚀 {strat} (15d Hacim:{b['hacim']:.1f}x | Gün:%{b['gunluk']:+.1f} | Sınır:{b['sinir']:.2f})")
    elif "DELİRDİ" in strat_upper and "1 SAAT" in strat_upper:
      satirlar.append(f"• 💥💥💥 {strat} (1s RVOL:{item['rvol_1h']:.2f} | 1s RSI:{item['rsi_1h']:.1f} | 1s Konum:%{item['konum_1h']:.1f} | Dalga Puanı:{item['dalga_puan']:.0f})")
    elif "1 SAAT YAKALA" in strat_upper:
      satirlar.append(f"• ⚫⚫⚫ {strat} (1s RSI:{item['rsi_1h']:.1f} | 1s Konum:%{item['konum_1h']:.1f} | Dalga Puanı:{item['dalga_puan']:.0f})")
    else:
      satirlar.append(f"• 🟣 {strat}")
  return satirlar


def cifte_alarm_mi(item):
  """👑 yalnızca 1 Saat Yakala ve DELİRDİ 1 Saat birlikte geldiğinde yanar."""
  adlar = [s.upper() for s in item["stratejiler"]]
  return ("DELİRDİ 1 SAAT" in adlar) and ("1 SAAT YAKALA" in adlar)


def bulut_hull_mi(item):
  return bool(item["bulut"]) and bool(item["hull"])


def erken_firsat_mi(item):
  """Hisse henüz fazla yükselmemişken en az ERKEN_MIN_TARAMA tarama birlikte tutuyor. Hacim aranmaz."""
  if item["gun_degisim"] is None or item["gun_degisim"] > ERKEN_MAX_GUNLUK or item["rsi_1h"] > ERKEN_MAX_RSI:
    return False
  return len(item["stratejiler"]) >= ERKEN_MIN_TARAMA or bulut_hull_mi(item)


def erken_firsat_mesajlari(sinyaller):
  """BULUT ile HULL'ın birlikte tuttuğu hisseler başta, sonra tarama sayısı ve puana göre. [(mesaj, hisseler)]"""
  isaret = {
      "1 Saat Yakala": "⚫", "DELİRDİ 1 Saat": "💥", "DELİRDİ 1 Saat (ERKEN)": "💥", "ÖNCÜ KIRILIM": "🚀",
      "BULUT KIRILIMI": "⚡", "HULL BULUT": "🟩", "DALGA 26 ONAYLANDI": "🌊", "DİPTEN DÖNÜŞ": "📍",
  }
  sirali = sorted(sinyaller, key=lambda x: (not bulut_hull_mi(x), -len(x["stratejiler"]), -x["puan"], x["temiz_isim"]))
  mesajlar = []
  for i in range(0, len(sirali), 10):
    satirlar = ["━━━━━━━━━━━━━━━━", "🎯 ERKEN FIRSAT" + (" (devam)" if i else ""),
                f"Gün en çok %{ERKEN_MAX_GUNLUK:g} | RSI en çok {ERKEN_MAX_RSI:g} | en az {ERKEN_MIN_TARAMA} tarama", ""]
    for no, x in enumerate(sirali[i:i + 10], i + 1):
      adlar = list(x["stratejiler"])
      if bulut_hull_mi(x):
        adlar += [ad for ad in ("BULUT KIRILIMI", "HULL BULUT") if ad not in adlar]
      satirlar.append(f"{no}. 🟦 {x['temiz_isim']} 🟦 | Fiyat: ₺{x['fiyat']:.2f} | Gün:%{x['gun_degisim']:+.1f}")
      satirlar.append(f"{x['sektor']} | RSI:{x['rsi_1h']:.0f} | Hacim:{x['gun_hacim']:.1f}x")
      satirlar.append("• " + " + ".join(f"{isaret.get(ad, '')} {ad}".strip() for ad in adlar))
      satirlar.append("")
    mesajlar.append(("\n".join(satirlar), sirali[i:i + 10]))
  return mesajlar[::-1]


def mesaja_deger_mi(item):
  """AZ_OZ süzgeci: güçlü DİPTEN DÖNÜŞ her zaman geçer. ÇİFTE ALARM dahil diğerlerinde DELİRDİ, ÖNCÜ,
  BULUT ya da HULL'dan biri ile AZ_OZ_HACIM katı hacim birlikte aranır."""
  if not AZ_OZ:
    return True
  if "DİPTEN DÖNÜŞ" in item["stratejiler"] and item["dipten"]["guclu"]:
    return True
  zayif = {"1 Saat Yakala", "DALGA 26 ONAYLANDI", "DİPTEN DÖNÜŞ"}
  return not set(item["stratejiler"]) <= zayif and (item["gun_hacim"] or 0.0) >= AZ_OZ_HACIM


def cifte_sec(sinyaller):
  """(gönderilecek 👑 hisseler, sınırı aşanlar). Hacmi en yüksek CIFTE_MAX_HISSE hisse seçilir."""
  if not AZ_OZ:
    return [x for x in sinyaller if cifte_alarm_mi(x)], []
  uygun = [x for x in sinyaller if cifte_alarm_mi(x) and (x["gun_hacim"] or 0.0) >= AZ_OZ_HACIM]
  uygun.sort(key=lambda x: (-x["gun_hacim"], x["temiz_isim"]))
  return uygun[:CIFTE_MAX_HISSE], uygun[CIFTE_MAX_HISSE:]


def cifte_alarm_mesajlari(sinyaller):
  """👑 mesajları; sırası ve görünümü önceki düzenle aynıdır. [(mesaj, hisseler)] döner."""
  mesajlar = []
  for i in range(0, len(sinyaller), 3):
    grup = sinyaller[i:i + 3]
    satirlar = ["----------------------------------------"]
    for item in grup:
      satirlar.append(f"👑🚨 DİKKAT: 1S ÇİFTE ALARM 👑🚨 🟦 {item['temiz_isim']} 🟦 | Fiyat: ₺{item['fiyat']:.2f}")
      yazi = f"{item['sektor_emoji']} {item['sektor']}"
      if item["sektor_sira"] is not None:
        yazi += f" {item['sektor_sira'] + 1}."
      if item["gun_hacim"] is not None:
        yazi += f" | Hacim:{item['gun_hacim']:.1f}x"
      satirlar.append(f"{yazi} | Puan:{item['puan'] + item['sektor_puan']:.0f}")
      satirlar.extend(tarama_satirlari(item))
      satirlar.append("----------------------------------------")
    mesajlar.append(("\n".join(satirlar), grup))
  return mesajlar


def sektor_mesajlari(sinyaller, durum, ozetler):
  """👑 dışındaki sinyalleri sektör başlıkları altında en iyiden en kötüye dizer.

  Önce günün sektörleri (1, 2, 3), sonra diğerleri. [(mesaj, hisseler)] döner; ilk mesaj en önemlisidir.
  """
  def en_iyi_once(item):
    return (-(item["puan"] + item["sektor_puan"]), -(item["gun_degisim"] or 0.0), item["temiz_isim"])

  bolumler = []
  for sira, x in enumerate(durum.get("liste", [])):
    grup = sorted((s for s in sinyaller if s["sektor_sira"] == sira), key=en_iyi_once)
    if not grup:
      continue
    baslik = [f"🔥 {sira + 1}. {x['ad']} ({x['puan']})"]
    artanlar = sorted(
        ((ozet[0], hisse) for hisse, ozet in ozetler.items() if HISSE_SEKTORU.get(hisse) == x["ad"] and ozet[0] > 0),
        reverse=True,
    )[:3]
    if artanlar:
      baslik.append("📈 Sektörün en iyileri: " + " | ".join(f"{hisse} %{d:+.1f}" for d, hisse in artanlar))
    bolumler.append((baslik, grup, True))
  diger = sorted((s for s in sinyaller if s["sektor_sira"] is None), key=en_iyi_once)
  if diger:
    bolumler.append((["📋 DİĞER SEKTÖRLER"], diger, False))

  cizgi = "━━━━━━━━━━━━━━━━"
  mesajlar, satirlar, hisseler = [], [], []

  def bitir():
    nonlocal satirlar, hisseler
    if hisseler:
      mesajlar.append(("\n".join(satirlar), hisseler))
    satirlar, hisseler = [], []

  for baslik, grup, onde in bolumler:
    basladi = False
    for no, item in enumerate(grup):
      madalya = ("🥇", "🥈", "🥉")[no] if onde and no < 3 else f"{no + 1}." if onde else "🚀"
      yazi = f"{madalya} 🟦 {item['temiz_isim']} 🟦 | Fiyat: ₺{item['fiyat']:.2f}"
      if item["gun_degisim"] is not None:
        yazi += f" | Gün:%{item['gun_degisim']:+.1f}"
      para = item["sektor_emoji"].replace("🔥", "").replace("🏷️", "")
      alt = [] if onde else [item["sektor"]]
      if item["gun_hacim"] is not None:
        alt.append(f"{para} Hacim:{item['gun_hacim']:.1f}x".strip())
      alt.append(f"Puan:{item['puan'] + item['sektor_puan']:.0f}")
      parca = [yazi, " | ".join(alt)] + tarama_satirlari(item) + [""]
      if hisseler and (len(hisseler) >= MESAJ_MAX_HISSE or len("\n".join(satirlar + baslik + parca).encode("utf-8")) > MESAJ_MAX_BAYT):
        bitir()
        satirlar += [cizgi, baslik[0] + (" (devam)" if basladi else "")] + ([] if basladi else baslik[1:])
      elif not basladi:
        satirlar += [cizgi] + baslik
      basladi = True
      satirlar += parca
      hisseler.append(item)
  bitir()
  return mesajlar


def hull_mesajlarini_gonder(provider, hafiza, adaylar, simdi_epoch):
  """Şartı süren HULL'ları her turda gönderir; bu listeye ilk kez girenler 🆕 ile başta durur."""
  if not adaylar:
    return
  kayit = hafiza["kayitlar"].setdefault("hull_ust_liste", {})
  with concurrent.futures.ThreadPoolExecutor(max_workers=8) as executor:
    fiyatlar = list(executor.map(lambda x: provider.get_live_price(x["ticker"], x["fiyat"]), adaylar))
  for x, fiyat in zip(adaylar, fiyatlar):
    x["fiyat"] = fiyat
    x["yeni"] = not ayni_hareket_mi(kayit.get(x["ticker"], {}).get("mum"), x["hull"]["mum"])
  adaylar = sorted(adaylar, key=lambda x: (not x["yeni"], -(x["gun_hacim"] or 0.0), x["temiz_isim"]))
  gruplar = [adaylar[i:i + 10] for i in range(0, len(adaylar), 10)]
  for no in range(len(gruplar) - 1, -1, -1):  # İlk grup en son gider, telefonda en üstte durur
    satirlar = ["🟢🔔🟢 HULL BULUT 🟢🔔🟢" + (" (devam)" if no else ""), ""]
    for x in gruplar[no]:
      h = x["hull"]
      gun = f" | Gün:%{x['gun_degisim']:+.1f}" if x["gun_degisim"] is not None else ""
      hacim = f" | Hacim:{x['gun_hacim']:.1f}x" if x["gun_hacim"] is not None else ""
      satirlar.append(f"{'🆕 ' if x['yeni'] else ''}🟦 {x['temiz_isim']} 🟦 | Fiyat: ₺{x['fiyat']:.2f}{gun}")
      satirlar.append(f"{x['sektor']}{hacim}")
      satirlar.append(f"🟩 HMA9:{h['hma']:.2f} | Span A:{h['span_a']:.2f} | +DI:{h['di']:.0f} | MFI:{h['mfi']:.0f}")
      satirlar.append("")
    if send_ntfy("\n".join(satirlar), "BIST Hull Bulut"):
      for x in gruplar[no]:
        kayit[x["ticker"]] = {"zaman": simdi_epoch, "mum": x["hull"]["mum"], "ilk_fiyat": x["fiyat"], "tekrar_sayisi": 1}
    time.sleep(1.1)
  hafiza_kaydet(hafiza)


def hull15_mesajlarini_gonder(provider, hafiza, adaylar, simdi_epoch, hepsi=False):
  """15 dakikalık HULL'lar; aynı kesişim bir kez gider (seans dışında elle çalıştırınca hepsi)."""
  kayit = hafiza["kayitlar"].setdefault("hull_15dk", {})

  def ayni_kesisim(x):
    eski = kayit.get(x["ticker"], {}).get("mum")
    return bool(eski) and pd.Timestamp(x["hull"]["mum"]) - pd.Timestamp(eski) <= pd.Timedelta(minutes=45)

  yeniler = [x for x in adaylar if hepsi or not ayni_kesisim(x)]
  for x in yeniler:
    x["fiyat"] = provider.get_live_price(x["ticker"], x["fiyat"])
  yeniler.sort(key=lambda x: (-(x["gun_hacim"] or 0.0), x["temiz_isim"]))
  gruplar = [yeniler[i:i + 10] for i in range(0, len(yeniler), 10)]
  for no in range(len(gruplar) - 1, -1, -1):
    satirlar = ["⚡🟢 HULL 15 DK 🟢⚡" + (" (devam)" if no else ""), ""]
    for x in gruplar[no]:
      h = x["hull"]
      gun = f" | Gün:%{x['gun_degisim']:+.1f}" if x["gun_degisim"] is not None else ""
      hacim = f" | Hacim:{x['gun_hacim']:.1f}x" if x["gun_hacim"] is not None else ""
      satirlar.append(f"🟦 {x['temiz_isim']} 🟦 | Fiyat: ₺{x['fiyat']:.2f}{gun}")
      satirlar.append(f"{x['sektor']}{hacim}")
      satirlar.append(f"⚡ 15d HMA9:{h['hma']:.2f} | Span A:{h['span_a']:.2f} | +DI:{h['di']:.0f} | MFI:{h['mfi']:.0f}")
      satirlar.append("")
    if send_ntfy("\n".join(satirlar), "BIST Hull 15dk"):
      for x in gruplar[no]:
        kayit[x["ticker"]] = {"zaman": simdi_epoch, "mum": x["hull"]["mum"], "ilk_fiyat": x["fiyat"], "tekrar_sayisi": 1}
      hafiza_kaydet(hafiza)
    time.sleep(1.1)


def gunun_sektorleri_mesaji(durum, ozetler):
  """Öne çıkan ilk 3 sektör ve o gün en çok yükselen 3'er hissesi. Sinyal değildir, bilgi içindir."""
  satirlar = ["🔥 GÜNÜN SEKTÖRLERİ", ""]
  for sira, x in enumerate(durum["liste"], 1):
    satirlar.append(f"{sira}. {x['ad']} ({x['puan']}){x['ok']}")
    artanlar = sorted(
        ((ozet[0], hisse) for hisse, ozet in ozetler.items() if HISSE_SEKTORU.get(hisse) == x["ad"] and ozet[0] > 0),
        reverse=True,
    )[:3]
    satirlar.append("📈 " + " | ".join(f"{hisse} %{deg:+.1f}" for deg, hisse in artanlar))
    satirlar.append("")
  return "\n".join(satirlar)


def run_scanner(provider=None):
  if not piyasa_zaman_kontrolu():
    print("Manuel tetikleme algılanmadı veya seans dışı (FORCE_RUN aktif değil). Tarama atlanıyor.")
    return

  if provider is None:
    provider = YFinanceMarketDataProvider(max_retries=4)

  simdi_epoch = time.time()
  is_manual_run = os.environ.get("FORCE_RUN", "false").lower() == "true"
  # FORCE_RUN her saatte çalışır. Seans dışında güncel listenin tamamını gönderir;
  # seans içinde yalnızca yeni sinyalleri gönderir (15 dakikada bir aynı hisseler gelmesin).
  tekrar_serbest = is_manual_run and elle_liste_zamani()

  print(
      f"[{datetime.now(TZ_TR).strftime('%Y-%m-%d %H:%M:%S')}] Erken Avcı Sistemi Başlatıldı... (Manuel Mod: {is_manual_run})"
  )

  tum_hafiza = hafiza_yukle()
  toplanan_sinyaller = []
  hafiza_degisti = False
  verisiz = []
  gun_ozetleri = {}
  sikisanlar = []
  hacim_girenler = []
  erken_adaylar = []
  hull_adaylar = []
  hull15_adaylar = []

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
      hull = None
      dalga26 = None
      dipten = None
      oncu = None
      onceki_kayitlar = {}
      guncel_fiyat = 0.0
      toplam_puan = 0.0

      ind_1h = None

      try:
        def kayit_guncelle(kural_adi, mum=None):
          nonlocal hafiza_degisti
          if kural_adi not in tum_hafiza["kayitlar"]:
            tum_hafiza["kayitlar"][kural_adi] = {}

          # "zaman" = son bildirim zamanı. Yeni sinyal hemen bildirilir,
          # aynı sinyal COOLDOWN_SECONDS dolmadan tekrar edilmez.
          mevcut_kayit = tum_hafiza["kayitlar"][kural_adi].get(clean_ticker)
          onceki_kayitlar[kural_adi] = dict(mevcut_kayit) if mevcut_kayit else None
          hafiza_degisti = True
          if mevcut_kayit:
            mevcut_kayit["son_fiyat"] = guncel_fiyat
            mevcut_kayit["tekrar_sayisi"] = mevcut_kayit.get("tekrar_sayisi", 1) + 1
            if mum is not None:
              # Aynı hareket tekrar gönderilmez, yeni kırılım/kesişim beklemeden gönderilir
              eski_mum = mevcut_kayit.get("mum")
              ayni = ayni_hareket_mi(eski_mum, mum)
              mevcut_kayit["mum"] = max(eski_mum, mum) if ayni else mum
              if ayni and not tekrar_serbest:
                return False
            elif not tekrar_serbest and simdi_epoch - mevcut_kayit.get("zaman", 0) <= COOLDOWN_SECONDS:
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
        if ham_15m.empty:
          verisiz.append(temiz_isim)
          print(f"  > {clean_ticker} inceleniyor... [VERİ YOK]")
          continue
        ozet = hisse_gun_ozeti(ham_15m)
        if ozet:
          gun_ozetleri[temiz_isim] = ozet
        df_1h = son_bos_mumu_at(saatlik_mum_uret(ham_15m))
        if passes_fast_prefilter(df_1h, min_bars=40) and (is_manual_run or veri_bugunun_mu(df_1h)):
          ind_1h = build_1h_indicators(df_1h)
          close_curr_1h = ind_1h["close_curr"]
          guncel_fiyat = close_curr_1h

          rsi_1h = ind_1h["rsi"]
          plus_di_1h = ind_1h["plus_di"]
          # Hacim hem son 20 saate hem de önceki günlerin aynı saatine göre yüksek olmalı
          saat_orani = saat_ici_hacim_orani(ham_15m)
          if saat_orani is not None:
            ind_1h["rvol_tahmini"] = min(ind_1h["rvol_tahmini"], saat_orani)
          rvol_1h = ind_1h["rvol_tahmini"]
          wave_breakout_1h = ind_1h["wave_breakout"]
          hma20_1h_curr = ind_1h["hma20_curr"]

          # Aynı kırılım bir kez bildirilir; yeni kırılım beklemeden bildirilir
          kirilim = kirilim_mumu(df_1h, LOOKBACK_1H)

          # 1 Saat Yakala
          yakala_var = bool((not pd.isna(hma20_1h_curr)) and (close_curr_1h > hma20_1h_curr) and (rsi_1h > 50) and (plus_di_1h > 25) and wave_breakout_1h)
          # DELİRDİ 1 Saat
          delirdi_var = bool((not pd.isna(hma20_1h_curr)) and (close_curr_1h > hma20_1h_curr) and (rvol_1h >= 2.0) and wave_breakout_1h)

          # 🚀 ÖNCÜ KIRILIM
          oncu = scan_oncu_kirilim(ham_15m, df_1h)
          oncu_yeni = bool(oncu) and kayit_guncelle("oncu_kirilim", oncu["mum"])

          yakala_yeni = yakala_var and kayit_guncelle("1h_dalga_gorsel", kirilim)
          delirdi_yeni = delirdi_var and kayit_guncelle("deli_gitan_1h", kirilim)
          # Biri yeni geldiğinde diğeri de hâlâ geçerliyse birlikte yazılır (ÇİFTE ALARM)
          if yakala_yeni or (delirdi_yeni and yakala_var):
            tetiklenen_str.append("1 Saat Yakala")
            toplam_puan += 25.0
          if delirdi_yeni or ((yakala_yeni or oncu_yeni) and delirdi_var):
            tetiklenen_str.append("DELİRDİ 1 Saat")
            toplam_puan += 35.0
          # DELİRDİ (ERKEN): aynı hacim şartı, %80 yerine %70 kırılımı. %80 sinyali varsa ya da
          # aynı hareket için zaten gönderildiyse yazılmaz. ÇİFTE ALARM'a sayılmaz.
          if (not delirdi_var) and (not pd.isna(hma20_1h_curr)) and (close_curr_1h > hma20_1h_curr) and (rvol_1h >= 2.0):
            erken_mum = kirilim_mumu(df_1h, LOOKBACK_1H, DELIRDI_ERKEN_ESIK)
            onceki_deli = tum_hafiza["kayitlar"].get("deli_gitan_1h", {}).get(clean_ticker, {}).get("mum")
            if erken_mum and not ayni_hareket_mi(onceki_deli, erken_mum) and kayit_guncelle("deli_gitan_1h_erken", erken_mum):
              tetiklenen_str.append("DELİRDİ 1 Saat (ERKEN)")
              toplam_puan += 30.0
          if oncu_yeni or (delirdi_yeni and oncu):
            tetiklenen_str.append("ÖNCÜ KIRILIM")
            toplam_puan += 40.0

          # ☁️ BULUT KIRILIMI
          bulut = scan_bulut_kirilimi(df_1h)
          if bulut and kayit_guncelle("bulut_kirilimi_1h", str(df_1h.index[-1])):  # Süren sinyal tekrarlanmaz
            tetiklenen_str.append("BULUT KIRILIMI")
            toplam_puan += 40.0

          # 🟩 HULL BULUT
          hull = scan_hull_bulut(df_1h)
          if hull and kayit_guncelle("hull_bulut_1h", hull["mum"]):
            tetiklenen_str.append("HULL BULUT")
            toplam_puan += 25.0

          # 🟢🔔🟢 En üstteki HULL listesi: 1 Saat Yakala'sı olmayan, şartı süren her HULL (hacim aranmaz)
          if hull and not yakala_var:
            hull_adaylar.append({
                "temiz_isim": temiz_isim, "ticker": clean_ticker, "fiyat": float(guncel_fiyat), "hull": hull,
            })

          # ⚡🟢 HULL 15 DK (ayrı mesaj; 1 saatlik HULL listesindeki hisse burada yazılmaz)
          if not (hull and not yakala_var):
            hull15 = scan_hull_15dk(ham_15m, df_1h)
            if hull15:
              hull15_adaylar.append({
                  "temiz_isim": temiz_isim, "ticker": clean_ticker, "fiyat": float(guncel_fiyat), "hull": hull15,
              })

          # 🌊 DALGA 26 ONAYLANDI
          dalga26 = scan_dalga26(df_1h)
          if dalga26 and kayit_guncelle("dalga26_onay", dalga26["mum"]):
            tetiklenen_str.append("DALGA 26 ONAYLANDI")
            toplam_puan += 25.0

          # 🧨 SIKIŞMA (ayrı mesajla gider; diğer taramaları ve puanları etkilemez)
          sikisma = scan_sikisma(df_1h)
          if sikisma:
            sikisanlar.append({"temiz_isim": temiz_isim, "ticker": clean_ticker, "fiyat": float(guncel_fiyat), **sikisma})
          # Şu an sıkışan ya da son 4 günde bildirilmiş sıkışmaya hacim girdi mi?
          eski_sik = tum_hafiza["kayitlar"].get("sikisma_1h", {}).get(clean_ticker)
          if eski_sik and simdi_epoch - eski_sik["zaman"] > 4 * 24 * 3600:
            eski_sik = None
          aralik = sikisma or eski_sik
          if aralik and (tekrar_serbest or not (eski_sik and eski_sik.get("hacim_girdi"))):
            aday = {"temiz_isim": temiz_isim, "ticker": clean_ticker, "fiyat": float(guncel_fiyat), "ust": aralik["ust"], "alt": aralik["alt"]}
            aday["girdi"] = sikismaya_hacim_girdi_mi(aday, ham_15m)
            if aday["girdi"]:
              hacim_girenler.append(aday)

          # 🎯 DİPTEN DÖNÜŞ
          dipten = scan_dipten_donus(df_1h)
          if dipten and kayit_guncelle("dipten_donus_1h", dipten["mum"]):
            tetiklenen_str.append("DİPTEN DÖNÜŞ")
            toplam_puan += 40.0 if dipten["guclu"] else 20.0

          # 🎯 ERKEN FIRSAT adayı: yeni olsun olmasın, şu an tutan bütün taramalar
          deli_erken = (
              not delirdi_var and not pd.isna(hma20_1h_curr) and close_curr_1h > hma20_1h_curr and rvol_1h >= 2.0
              and kirilim_mumu(df_1h, LOOKBACK_1H, DELIRDI_ERKEN_ESIK) is not None
          )
          tutan = [(ad, puan) for ad, puan, var in (
              ("1 Saat Yakala", 25, yakala_var), ("DELİRDİ 1 Saat", 35, delirdi_var), ("DELİRDİ 1 Saat (ERKEN)", 30, deli_erken),
              ("ÖNCÜ KIRILIM", 40, oncu), ("BULUT KIRILIMI", 40, bulut), ("HULL BULUT", 25, hull),
              ("DALGA 26 ONAYLANDI", 25, dalga26), ("DİPTEN DÖNÜŞ", 40, dipten)) if var]
          if len(tutan) >= ERKEN_MIN_TARAMA:
            erken_adaylar.append({
                "temiz_isim": temiz_isim, "ticker": clean_ticker, "fiyat": float(guncel_fiyat), "kurallar": [],
                "stratejiler": [ad for ad, _ in tutan], "puan": sum(puan for _, puan in tutan),
                "rsi_1h": ind_1h["rsi"], "bulut": bulut, "hull": hull,
            })

        if tetiklenen_str:
          if toplam_puan == 0:
            toplam_puan = 25.0

          guncel_fiyat = provider.get_live_price(clean_ticker, guncel_fiyat)

          strats_upper_chk = [s.upper() for s in tetiklenen_str]
          has_both_1h_chk = ("DELİRDİ 1 SAAT" in strats_upper_chk) and ("1 SAAT YAKALA" in strats_upper_chk)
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
              "hull": hull,
              "dalga26": dalga26,
              "dipten": dipten,
              "onceki_kayitlar": onceki_kayitlar,
              "oncu": oncu,
              "dalga_puan": ind_1h["dalga_puan"] if ind_1h else 0.0,
              "konum_1h": ind_1h["konum"] if ind_1h else 50.0,
          })
          print(f"  > {clean_ticker} inceleniyor... 🎯 Sinyal Yakalandı! (Fiyat: ₺{guncel_fiyat:.2f})")
        else:
          print(f"  > {clean_ticker} inceleniyor... [Temiz]")

      except Exception as e:
        print(f"  > Hata oluştu ({clean_ticker}): {e}")
        continue

  if verisiz:
    print(f"\n[Uyarı] {len(verisiz)} hissenin verisi alınamadı, taranmadı: {', '.join(verisiz)}")

  # Sektörler tarama kurallarını etkilemez; yalnızca başlık, etiket ve sıralama içindir
  try:
    yeni_durum = sektorleri_guncelle(tum_hafiza.get("sektor"), gun_ozetleri)
    if yeni_durum != tum_hafiza.get("sektor"):
      tum_hafiza["sektor"] = yeni_durum
      hafiza_degisti = True
    sektor_sirasi = {x["ad"]: i for i, x in enumerate(yeni_durum["liste"])}
    print(sektor_basligi(yeni_durum))  # Yalnızca ekrana/log'a yazılır, mesajlara eklenmez
  except Exception as e:
    print(f"[Hata] Günün sektörleri: {e}")
    sektor_sirasi, yeni_durum = {}, {}
  for item in toplanan_sinyaller + erken_adaylar + hull_adaylar + hull15_adaylar:
    item["sektor"] = HISSE_SEKTORU.get(item["temiz_isim"], "Belirsiz")
    item["sektor_sira"] = sektor_sirasi.get(item["sektor"])
    ozet = gun_ozetleri.get(item["temiz_isim"])
    item["gun_hacim"] = ozet[1] if ozet else None
    item["gun_degisim"] = ozet[0] if ozet else None
    item["sektor_kademe"], item["sektor_emoji"], item["sektor_puan"] = sektor_etiketi(item["sektor_sira"], ozet)

  # Elenen sinyal "gönderildi" sayılmaz: hacmi artar ya da güçlenirse sonraki taramada mesaj olur
  # ERKEN FIRSAT kendi listesinde gider ve az-öz süzgecine takılmaz
  # Şartları tuttuğu sürece hisse her turda bu listede gelir
  erkenler = [x for x in erken_adaylar if erken_firsat_mi(x)]
  for x in erkenler:
    x["fiyat"] = provider.get_live_price(x["ticker"], x["fiyat"])
  erken_adlar = {x["ticker"] for x in erkenler}
  elenenler = [x for x in toplanan_sinyaller if x["ticker"] not in erken_adlar and not mesaja_deger_mi(x)]
  toplanan_sinyaller = [x for x in toplanan_sinyaller if x["ticker"] in erken_adlar or mesaja_deger_mi(x)]
  for item in elenenler:
    for kural in item["kurallar"]:
      onceki = item["onceki_kayitlar"].get(kural)
      if onceki:
        tum_hafiza["kayitlar"][kural][item["ticker"]] = onceki
      else:
        tum_hafiza["kayitlar"][kural].pop(item["ticker"], None)
  if elenenler:
    print(f"\n[Az Öz] {len(elenenler)} zayıf sinyal elendi, {len(toplanan_sinyaller)} hisse gönderilecek.")

  if hafiza_degisti:
    hafiza_kaydet(tum_hafiza)

  sikisma_kayit = tum_hafiza["kayitlar"].setdefault("sikisma_1h", {})
  girenler = {x["ticker"] for x in hacim_girenler}
  yeni_sikisan = sikisma_sec([x for x in sikisanlar if x["ticker"] not in girenler], sikisma_kayit, tekrar_serbest)
  for x in yeni_sikisan:
    x["fiyat"] = provider.get_live_price(x["ticker"], x["fiyat"])
  yeni_sikisan = [x for x in yeni_sikisan if x["fiyat"] >= x["alt"]]  # Aşağı kırmışsa gönderilmez
  if yeni_sikisan and send_ntfy(sikisma_mesaji(yeni_sikisan), "BIST Sikisma"):
    for x in yeni_sikisan:
      sikisma_kayit[x["ticker"]] = {"zaman": simdi_epoch, "ust": x["ust"], "alt": x["alt"], "ilk_fiyat": x["fiyat"], "tekrar_sayisi": 1}
    hafiza_kaydet(tum_hafiza)
    time.sleep(1.1)

  # 🔥 Sektör özeti: sıralama her yenilendiğinde (en çok saatte bir) bir kez gider
  if yeni_durum.get("liste") and not yeni_durum.get("gonderildi"):
    if send_ntfy(gunun_sektorleri_mesaji(yeni_durum, gun_ozetleri), "BIST Gunun Sektorleri"):
      yeni_durum["gonderildi"] = True
      hafiza_kaydet(tum_hafiza)
    time.sleep(1.1)

  sektor_listeleri, ust_mesajlar = [], []
  if toplanan_sinyaller or erkenler:
    toplanan_sinyaller.sort(key=lambda x: (x["ozel_oncelik"] == 4, x["sektor_kademe"], x["sektor_puan"], x["ozel_oncelik"], len(x["stratejiler"]), x["puan"]), reverse=False)
    cifteler, fazla = cifte_sec(toplanan_sinyaller)  # Sınırı aşanlar sonraki turlarda sıraya girmez
    if fazla:
      print(f"[Çifte Alarm] Hacmi ilk {CIFTE_MAX_HISSE} dışında kalan {len(fazla)} hisse gönderilmedi.")
    ayrilan = {x["ticker"] for x in cifteler + fazla} | erken_adlar
    digerleri = [x for x in toplanan_sinyaller if x["ticker"] not in ayrilan]

    sektor_listeleri = sektor_mesajlari(digerleri, yeni_durum, gun_ozetleri)[::-1]
    ust_mesajlar = erken_firsat_mesajlari(erkenler)
    ust_mesajlar += cifte_alarm_mesajlari(cifteler)[::-1]  # Hacmi en yüksek olan en üstte

  def rapor_gonder(gonderilecek):
    for final_mesaj, alt_grup in gonderilecek:
      if not send_ntfy(final_mesaj, "BIST Sinyal Raporu"):
        # Gitmeyen bildirimi hafızadan sil ki sonraki taramada yeniden denensin
        for item in alt_grup:
          for kural in item["kurallar"]:
            tum_hafiza["kayitlar"].get(kural, {}).pop(item["ticker"], None)
        hafiza_kaydet(tum_hafiza)
      time.sleep(1.1)  # ntfy saniyeye göre sıralar; mesajların sırası karışmasın

  # Telefonda en son gelen en üstte durur. Yukarıdan aşağıya: HULL, ÇİFTE ALARM, ERKEN FIRSAT, HACİM GİRDİ, sektörler
  rapor_gonder(sektor_listeleri)

  # 🧨💰 HACİM GİRDİ: telefonda ERKEN FIRSAT'ın altında durur
  for x in hacim_girenler:
    x["fiyat"] = provider.get_live_price(x["ticker"], x["fiyat"])
  hacim_girenler = [x for x in hacim_girenler if x["fiyat"] >= x["alt"]]
  if hacim_girenler and send_ntfy(hacim_girdi_mesaji(hacim_girenler), "BIST Hacim Girdi"):
    for x in hacim_girenler:
      sikisma_kayit[x["ticker"]] = {
          "zaman": simdi_epoch, "ust": x["ust"], "alt": x["alt"], "ilk_fiyat": x["fiyat"], "tekrar_sayisi": 1, "hacim_girdi": True,
      }
    hafiza_kaydet(tum_hafiza)
    time.sleep(1.1)

  rapor_gonder(ust_mesajlar)
  hull15_mesajlarini_gonder(provider, tum_hafiza, hull15_adaylar, simdi_epoch, tekrar_serbest)
  hull_mesajlarini_gonder(provider, tum_hafiza, hull_adaylar, simdi_epoch)  # En son gider, telefonda en üstte durur

  print("\nTüm Hisseler tarandı ve süreç tamamlandı.")


if __name__ == "__main__":
  print("Tarama Sistemi başlatıldı...")
  run_scanner()
