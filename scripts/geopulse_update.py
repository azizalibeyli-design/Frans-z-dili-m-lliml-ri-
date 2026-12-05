#!/usr/bin/env python3
"""GeoPulse Daily: Claude-siz avtomatik yeniləyici.

GitHub Actions bu skripti gündə iki dəfə işlədir. Skript açıq RSS lentlərindən
(Google News, BBC, Al Jazeera, DW, Eurasianet, OC Media, think tank-lar) son
xəbərləri yığır, ingiliscə başlıqları Azərbaycan dilinə maşın tərcüməsi ilə
çevirir və geopulse/data/latest.json faylını yazır. Heç bir API açarı və Claude
limiti tələb etmir. Yalnız Python standart kitabxanasından istifadə edir.
"""
import json, os, re, sys, time, html, hashlib, urllib.request, urllib.parse, urllib.error
import xml.etree.ElementTree as ET
from datetime import datetime, timezone, timedelta
from email.utils import parsedate_to_datetime

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "geopulse", "data")
ARCH = os.path.join(ROOT, "archive")
UA = "Mozilla/5.0 (GeoPulseDaily; +https://github.com/azizalibeyli-design)"
NOW = datetime.now(timezone.utc)
BAKU = NOW + timedelta(hours=4)
MAX_AGE_H = 72

def gnews(q, lang="en"):
    if lang == "az":
        return "https://news.google.com/rss/search?" + urllib.parse.urlencode({"q": q + " when:2d", "hl": "az", "gl": "AZ", "ceid": "AZ:az"})
    return "https://news.google.com/rss/search?" + urllib.parse.urlencode({"q": q + " when:2d", "hl": "en-US", "gl": "US", "ceid": "US:en"})

WORLD_FEEDS = [
    ("Google News", "https://news.google.com/rss/headlines/section/topic/WORLD?hl=en-US&gl=US&ceid=US:en"),
    ("BBC", "https://feeds.bbci.co.uk/news/world/rss.xml"),
    ("Al Jazeera", "https://www.aljazeera.com/xml/rss/all.xml"),
    ("DW", "https://rss.dw.com/rdf/rss-en-world"),
    ("France 24", "https://www.france24.com/en/rss"),
    ("The Guardian", "https://www.theguardian.com/world/rss"),
]
NEIGHBOUR_FEEDS = [
    ("Eurasianet", "https://eurasianet.org/feed"),
    ("OC Media", "https://oc-media.org/feed/"),
    ("Civil.ge", "https://civil.ge/feed"),
    ("Google News", gnews("Azerbaijan")),
    ("Google News", gnews("Armenia Azerbaijan peace")),
    ("Google News", gnews("Georgia Tbilisi government")),
    ("Google News", gnews("Iran")),
    ("Google News", gnews("Turkey Erdogan")),
    ("Google News", gnews("Russia Kremlin")),
    ("Google News", gnews("Middle Corridor OR Caspian")),
]
THINK_FEEDS = [
    ("Crisis Group", "https://www.crisisgroup.org/rss"),
    ("Atlantic Council", "https://www.atlanticcouncil.org/feed/"),
    ("ECFR", "https://ecfr.eu/feed/"),
    ("Brookings", "https://www.brookings.edu/feed/"),
    ("Jamestown", "https://jamestown.org/feed/"),
    ("Stimson", "https://www.stimson.org/feed/"),
    ("War on the Rocks", "https://warontherocks.com/feed/"),
    ("Foreign Policy", "https://foreignpolicy.com/feed/"),
    ("Foreign Affairs", "https://www.foreignaffairs.com/rss.xml"),
    ("Lowy Interpreter", "https://www.lowyinstitute.org/the-interpreter/rss.xml"),
    ("Google News", gnews("\"Chatham House\" OR \"Carnegie Endowment\" OR CSIS OR IISS OR RUSI report")),
]
POLL_FEEDS = [
    ("Google News", gnews("poll survey Pew OR Gallup OR Ipsos OR YouGov foreign policy")),
    ("Google News", gnews("opinion poll war OR election OR NATO OR Ukraine OR Israel")),
]
# Daxili gündəm: Azərbaycan dilində Google News sorğuları və kateqoriyalar
DOMESTIC = [
    ("Prezident", "Prezident İlham Əliyev sərəncam"),
    ("Prezident", "Prezident fərman imzalayıb"),
    ("Hökumət", "Nazirlər Kabineti qərar"),
    ("Kadr dəyişikliyi", "vəzifəsinə təyin edilib"),
    ("Parlament", "Milli Məclis plenar iclas"),
    ("Parlament", "qanun layihəsi Milli Məclis"),
    ("Büdcə və iqtisadiyyat", "dövlət büdcəsi 2027"),
    ("Sosial siyasət", "pensiya əməkhaqqı müavinət artım"),
    ("Qiymət və tarif", "Tarif Şurası qiymət"),
    ("Təhsil siyasəti", "Təhsil Nazirliyi DİM"),
    ("Səhiyyə", "Səhiyyə Nazirliyi icbari tibbi sığorta"),
    ("Məhkəmə-hüquq", "məhkəmə hökm Bakı"),
    ("Qarabağ və Böyük Qayıdış", "Böyük Qayıdış köç Qarabağ"),
    ("Bakı və şəhərsalma", "Bakı söküntü nəqliyyat metro"),
    ("Media siyasəti", "Media İnkişaf Agentliyi jurnalist"),
    ("Partiyalar və vətəndaş cəmiyyəti", "siyasi partiya QHT"),
    ("Regional siyasət", "icra başçısı rayon"),
    ("Xarici siyasət", "Azərbaycan XİN Bayramov"),
]

GEO = {  # açar söz -> (ad, enlik, uzunluq)
 "azerbaijan":("Azərbaycan",40.4,49.9),"baku":("Bakı",40.4,49.9),"karabakh":("Qarabağ",39.8,46.75),
 "armenia":("Ermənistan",40.18,44.51),"yerevan":("Ermənistan",40.18,44.51),"georgia":("Gürcüstan",41.72,44.78),
 "tbilisi":("Gürcüstan",41.72,44.78),"iran":("İran",35.69,51.39),"tehran":("İran",35.69,51.39),
 "turkey":("Türkiyə",39.93,32.86),"türkiye":("Türkiyə",39.93,32.86),"turkiye":("Türkiyə",39.93,32.86),"erdogan":("Türkiyə",39.93,32.86),"ankara":("Türkiyə",39.93,32.86),
 "russia":("Rusiya",55.75,37.62),"moscow":("Rusiya",55.75,37.62),"kremlin":("Rusiya",55.75,37.62),"putin":("Rusiya",55.75,37.62),
 "ukraine":("Ukrayna",50.45,30.52),"kyiv":("Ukrayna",50.45,30.52),"zelensky":("Ukrayna",50.45,30.52),
 "israel":("İsrail",31.77,35.21),"gaza":("Qəzza",31.5,34.47),"west bank":("İordan çayının qərb sahili",31.95,35.3),
 "lebanon":("Livan",33.89,35.5),"hezbollah":("Livan",33.89,35.5),"syria":("Suriya",33.51,36.29),"damascus":("Suriya",33.51,36.29),
 "iraq":("İraq",33.31,44.37),"yemen":("Yəmən",15.37,44.19),"houthi":("Yəmən",15.37,44.19),"saudi":("Səudiyyə Ərəbistanı",24.71,46.68),
 "qatar":("Qətər",25.29,51.53),"egypt":("Misir",30.04,31.24),"jordan":("İordaniya",31.95,35.93),
 "china":("Çin",39.9,116.4),"beijing":("Çin",39.9,116.4),"xi jinping":("Çin",39.9,116.4),"taiwan":("Tayvan",25.03,121.56),
 "japan":("Yaponiya",35.68,139.69),"korea":("Koreya",37.57,126.98),"pyongyang":("Şimali Koreya",39.03,125.75),
 "india":("Hindistan",28.61,77.21),"pakistan":("Pakistan",33.68,73.05),"afghanistan":("Əfqanıstan",34.53,69.17),
 "kazakhstan":("Qazaxıstan",51.17,71.45),"uzbekistan":("Özbəkistan",41.3,69.24),"turkmenistan":("Türkmənistan",37.95,58.38),
 "kyrgyz":("Qırğızıstan",42.87,74.59),"tajikistan":("Tacikistan",38.56,68.79),"caspian":("Xəzər",41.0,51.0),
 "united states":("ABŞ",38.9,-77.04),"washington":("ABŞ",38.9,-77.04),"trump":("ABŞ",38.9,-77.04),"white house":("ABŞ",38.9,-77.04),
 "canada":("Kanada",45.42,-75.7),"mexico":("Meksika",19.43,-99.13),"venezuela":("Venesuela",10.49,-66.88),
 "brazil":("Braziliya",-15.79,-47.88),"argentina":("Argentina",-34.6,-58.38),"colombia":("Kolumbiya",4.71,-74.07),"cuba":("Kuba",23.11,-82.37),
 "european union":("Avropa İttifaqı",50.85,4.35),"brussels":("Avropa İttifaqı",50.85,4.35),"nato":("NATO",50.88,4.42),
 "germany":("Almaniya",52.52,13.4),"berlin":("Almaniya",52.52,13.4),"france":("Fransa",48.86,2.35),"paris":("Fransa",48.86,2.35),"macron":("Fransa",48.86,2.35),
 "britain":("Böyük Britaniya",51.51,-0.13),"london":("Böyük Britaniya",51.51,-0.13),"uk ":("Böyük Britaniya",51.51,-0.13),
 "poland":("Polşa",52.23,21.01),"hungary":("Macarıstan",47.5,19.04),"serbia":("Serbiya",44.79,20.45),"moldova":("Moldova",47.01,28.86),
 "romania":("Rumıniya",44.43,26.1),"italy":("İtaliya",41.9,12.5),"spain":("İspaniya",40.42,-3.7),"greece":("Yunanıstan",37.98,23.73),
 "belarus":("Belarus",53.9,27.57),"baltic":("Baltikyanı",56.95,24.1),"finland":("Finlandiya",60.17,24.94),
 "sudan":("Sudan",15.5,32.56),"ethiopia":("Efiopiya",9.03,38.74),"somalia":("Somali",2.05,45.32),"libya":("Liviya",32.89,13.19),
 "nigeria":("Nigeriya",9.08,7.4),"sahel":("Sahel",14.0,2.0),"mali":("Mali",12.64,-8.0),"niger":("Niger",13.51,2.11),
 "congo":("Konqo",-4.32,15.31),"south africa":("CAR",-25.75,28.19),"kenya":("Keniya",-1.29,36.82),
 "australia":("Avstraliya",-35.28,149.13),"philippines":("Filippin",14.6,120.98),"indonesia":("İndoneziya",-6.21,106.85),
 "myanmar":("Myanma",19.76,96.08),"vietnam":("Vyetnam",21.03,105.85),"thailand":("Tailand",13.76,100.5),
 "united nations":("BMT",40.75,-73.97),"un ":("BMT",40.75,-73.97),
}
NEIGH_KEYS = ["azerbaijan","baku","karabakh","armenia","yerevan","georgia","tbilisi","iran","tehran","turkey","türkiye","turkiye",
              "erdogan","russia","moscow","kremlin","putin","caspian","middle corridor","kazakhstan","turkmenistan","uzbekistan"]

REGIONS = {
 "Cənubi Qafqaz":["Azərbaycan","Bakı","Qarabağ","Ermənistan","Gürcüstan"],
 "Yaxın Şərq":["İran","İsrail","Qəzza","İordan çayının qərb sahili","Livan","Suriya","İraq","Yəmən","Səudiyyə Ərəbistanı","Qətər","Misir","İordaniya"],
 "Avropa":["Ukrayna","Rusiya","Avropa İttifaqı","NATO","Almaniya","Fransa","Böyük Britaniya","Polşa","Macarıstan","Serbiya","Moldova","Rumıniya","İtaliya","İspaniya","Yunanıstan","Belarus","Baltikyanı","Finlandiya","Türkiyə"],
 "Asiya-Sakit okean":["Çin","Tayvan","Yaponiya","Koreya","Şimali Koreya","Hindistan","Pakistan","Əfqanıstan","Avstraliya","Filippin","İndoneziya","Myanma","Vyetnam","Tailand","Qazaxıstan","Özbəkistan","Türkmənistan","Qırğızıstan","Tacikistan","Xəzər"],
 "Afrika":["Sudan","Efiopiya","Somali","Liviya","Nigeriya","Sahel","Mali","Niger","Konqo","CAR","Keniya"],
 "Amerika":["ABŞ","Kanada","Meksika","Venesuela","Braziliya","Argentina","Kolumbiya","Kuba"],
}

# Geosiyasi lüğət: termin -> (ingiliscə izah, azərbaycanca qarşılıq)
GLOSSARY = {
 "ceasefire":("an agreement to stop fighting","atəşkəs"),"truce":("a temporary pause in fighting","müvəqqəti barışıq"),
 "sanctions":("penalties imposed on a state to change its behaviour","sanksiyalar"),"tariff":("a tax on imported goods","gömrük rüsumu, tarif"),
 "summit":("a meeting of top leaders","sammit, zirvə görüşü"),"talks":("formal discussions to reach agreement","danışıqlar"),
 "peace deal":("an agreement that ends a conflict","sülh sazişi"),"peace treaty":("a formal agreement ending a war","sülh müqaviləsi"),
 "negotiations":("discussions aimed at reaching a deal","danışıqlar"),"envoy":("an official sent on a diplomatic mission","xüsusi nümayəndə, elçi"),
 "airstrike":("an attack by military aircraft","hava zərbəsi"),"drone":("an unmanned aircraft","pilotsuz uçuş aparatı, dron"),
 "missile":("a guided weapon fired over a distance","raket"),"offensive":("a large military attack","hücum əməliyyatı"),
 "hostage":("a person held to force demands","girov"),"humanitarian":("concerned with reducing suffering","humanitar"),
 "refugees":("people forced to flee their country","qaçqınlar"),"displaced":("forced to leave home","məcburi köçkün"),
 "annexation":("forcible takeover of territory","ilhaq"),"sovereignty":("a state's supreme authority over its territory","suverenlik"),
 "territorial integrity":("the principle that borders must not be changed by force","ərazi bütövlüyü"),
 "border":("the line separating two countries","sərhəd"),"delimitation":("defining a border line on paper","delimitasiya"),
 "demarcation":("marking a border on the ground","demarkasiya"),"corridor":("a route connecting regions","dəhliz"),
 "pipeline":("a long pipe that carries oil or gas","boru kəməri"),"energy security":("reliable access to energy","enerji təhlükəsizliyi"),
 "liquefied natural gas":("natural gas cooled to liquid form","mayeləşdirilmiş təbii qaz"),"lng":("liquefied natural gas","mayeləşdirilmiş təbii qaz"),
 "opec":("the oil exporters' cartel","OPEK, neft ixracatçıları təşkilatı"),"embargo":("an official ban on trade","embarqo"),
 "election":("a vote to choose leaders","seçki"),"referendum":("a direct public vote on an issue","referendum"),
 "coalition":("an alliance of parties or states","koalisiya"),"opposition":("parties not in government","müxalifət"),
 "parliament":("the elected law-making body","parlament"),"cabinet":("the group of senior ministers","nazirlər kabineti"),
 "prime minister":("head of government","baş nazir"),"foreign minister":("minister in charge of foreign affairs","xarici işlər naziri"),
 "defence minister":("minister in charge of the armed forces","müdafiə naziri"),"defense minister":("minister in charge of the armed forces","müdafiə naziri"),
 "nuclear":("relating to atomic energy or weapons","nüvə"),"enrichment":("increasing the share of fissile uranium","zənginləşdirmə"),
 "iaea":("the UN nuclear watchdog","MAQATE"),"security council":("the UN body for peace and security","Təhlükəsizlik Şurası"),
 "resolution":("a formal decision of an assembly","qətnamə"),"veto":("the power to block a decision","veto"),
 "alliance":("a formal partnership of states","ittifaq"),"deterrence":("preventing attack by threat of retaliation","çəkindirmə"),
 "escalation":("an increase in intensity of a conflict","eskalasiya, gərginliyin artması"),"de-escalation":("reducing the intensity of a conflict","gərginliyin azaldılması"),
 "mediation":("help by a third party to settle a dispute","vasitəçilik"),"mediator":("a neutral go-between in a dispute","vasitəçi"),
 "occupation":("military control of foreign territory","işğal"),"insurgency":("an armed rebellion against a government","üsyan, silahlı qiyam"),
 "militia":("an irregular armed group","silahlı dəstə, milis"),"coup":("an illegal seizure of power","dövlət çevrilişi"),
 "junta":("a military government","hərbi xunta"),"martial law":("rule by the military in an emergency","hərbi vəziyyət"),
 "aid package":("a bundle of financial or military help","yardım paketi"),"military aid":("weapons or support given to an army","hərbi yardım"),
 "frozen assets":("property blocked by authorities","dondurulmuş aktivlər"),"diplomatic":("relating to relations between states","diplomatik"),
 "ambassador":("a country's top diplomat abroad","səfir"),"bilateral":("involving two sides","ikitərəfli"),
 "multilateral":("involving several countries","çoxtərəfli"),"geopolitical":("relating to power and geography","geosiyasi"),
 "trade war":("a conflict of rising tariffs","ticarət müharibəsi"),"supply chain":("the network that produces and delivers goods","təchizat zənciri"),
 "inflation":("a general rise in prices","inflyasiya"),"recession":("a period of economic decline","tənəzzül, resessiya"),
 "interest rate":("the cost of borrowing money","faiz dərəcəsi"),"budget":("a plan of income and spending","büdcə"),
 "migration":("movement of people between places","miqrasiya"),"asylum":("protection given to refugees","sığınacaq"),
 "genocide":("deliberate destruction of a people","soyqırımı"),"war crimes":("serious violations of the laws of war","hərbi cinayətlər"),
 "icc":("the International Criminal Court","Beynəlxalq Cinayət Məhkəməsi"),"icj":("the UN's top court","BMT Beynəlxalq Ədalət Məhkəməsi"),
 "landmine":("an explosive hidden in the ground","mina"),"cyberattack":("an attack on computer systems","kiberhücum"),
 "disinformation":("deliberately false information","dezinformasiya"),"propaganda":("biased information used to persuade","təbliğat"),
 "protest":("a public show of objection","etiraz aksiyası"),"crackdown":("harsh action against opponents","sərt təzyiq, repressiya"),
 "constitution":("a country's basic law","konstitusiya"),"impeachment":("formal charges against an official","impiçment"),
 "middle corridor":("the trade route from China to Europe via the Caspian and the Caucasus","Orta Dəhliz"),
 "zangezur":("the planned route linking mainland Azerbaijan and Nakhchivan","Zəngəzur dəhlizi"),
 "normalisation":("restoring normal relations","normallaşma"),"normalization":("restoring normal relations","normallaşma"),
 "peacekeepers":("troops sent to maintain peace","sülhməramlılar"),"blockade":("cutting off access to a place","blokada"),
 "stalemate":("a situation where neither side can win","dalan, pat vəziyyəti"),"frontline":("the line where armies meet","cəbhə xətti"),
 "mobilisation":("calling up troops for war","səfərbərlik"),"mobilization":("calling up troops for war","səfərbərlik"),
 "arms deal":("an agreement to sell weapons","silah sazişi"),"grain":("cereal crops traded as food","taxıl"),
 "shipping":("transport of goods by sea","dəniz daşımaları"),"strait":("a narrow sea passage","boğaz"),
 "rare earths":("minerals vital for electronics","nadir torpaq metalları"),"semiconductors":("chips used in electronics","yarımkeçiricilər"),
}

def fetch(url, timeout=20):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/rss+xml, application/xml, text/xml, */*"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()

def clean(t):
    t = html.unescape(re.sub(r"<[^>]+>", " ", t or ""))
    return re.sub(r"\s+", " ", t).strip()

def parse_date(s):
    if not s: return None
    try:
        d = parsedate_to_datetime(s)
    except Exception:
        try:
            d = datetime.fromisoformat(s.strip().replace("Z", "+00:00"))
        except Exception:
            return None
    if d.tzinfo is None: d = d.replace(tzinfo=timezone.utc)
    return d.astimezone(timezone.utc)

def parse_feed(raw, default_source):
    out = []
    try:
        root = ET.fromstring(raw)
    except ET.ParseError:
        return out
    for el in root.iter():
        tag = el.tag.split("}")[-1]
        if tag not in ("item", "entry"): continue
        f = {}
        for c in el:
            ct = c.tag.split("}")[-1]
            if ct == "link":
                if not f.get("link") and c.attrib.get("rel", "alternate") == "alternate":
                    f["link"] = (c.text or "").strip() or c.attrib.get("href", "")
            elif ct == "source":
                f["source"] = clean(c.text)
            elif ct in ("title", "description", "summary", "pubDate", "published", "updated", "date", "creator"):
                f.setdefault(ct, c.text or "")
        title = clean(f.get("title"))
        link = (f.get("link") or "").strip()
        if not title or not link.startswith("http"): continue
        source = f.get("source") or default_source
        if default_source == "Google News" and " - " in title:
            title, _, src = title.rpartition(" - ")
            source = f.get("source") or src
        summary = clean(f.get("description") or f.get("summary"))
        if default_source == "Google News" or summary.lower().startswith(title.lower()[:40]):
            summary = ""
        d = parse_date(f.get("pubDate") or f.get("published") or f.get("updated") or f.get("date"))
        out.append({"title": title, "url": link, "source": source, "summary": summary[:420],
                    "date": d.isoformat() if d else "", "_d": d, "author": clean(f.get("creator"))})
    return out

def collect(feeds, max_age=MAX_AGE_H, label=""):
    items, status = [], []
    for name, url in feeds:
        try:
            got = parse_feed(fetch(url), name)
            status.append({"feed": name, "ok": True, "n": len(got)})
            items += got
        except Exception as e:
            status.append({"feed": name, "ok": False, "err": str(e)[:80]})
        time.sleep(0.4)
    fresh = [i for i in items if i["_d"] is None or (NOW - i["_d"]) <= timedelta(hours=max_age)]
    return dedupe(fresh), status

def norm(t):
    return re.sub(r"[^a-z0-9əğıöşüç ]", "", t.lower())[:70]

def dedupe(items):
    seen, out = set(), []
    items.sort(key=lambda i: i["_d"] or datetime(1970, 1, 1, tzinfo=timezone.utc), reverse=True)
    for i in items:
        k = norm(i["title"])
        words = set(k.split())
        dup = False
        for s in seen:
            sw = set(s.split())
            if k == s or (len(words) > 4 and len(words & sw) / max(1, len(words | sw)) > 0.6):
                dup = True; break
        if not dup:
            seen.add(k); out.append(i)
    return out

def locate(text):
    t = " " + text.lower() + " "
    for k, v in GEO.items():
        if k in t:
            return v
    return None

def region_of(place):
    for r, names in REGIONS.items():
        if place in names: return r
    return "Qlobal"

def score(item, all_items):
    # Bir neçə mənbədə təkrarlanan mövzu daha vacibdir
    words = set(w for w in norm(item["title"]).split() if len(w) > 4)
    hits = sum(1 for o in all_items if o is not item and len(words & set(norm(o["title"]).split())) >= 2)
    age_h = ((NOW - item["_d"]).total_seconds() / 3600) if item["_d"] else 48
    return hits * 3 - age_h / 8

# ---------- Tərcümə (pulsuz, açarsız) ----------
_cache = {}
def translate_batch(texts, sl="en", tl="az"):
    res = []
    for t in texts:
        if not t:
            res.append(""); continue
        if (t, tl) in _cache:
            res.append(_cache[(t, tl)]); continue
        out = ""
        try:
            u = "https://translate.googleapis.com/translate_a/single?" + urllib.parse.urlencode({"client": "gtx", "sl": sl, "tl": tl, "dt": "t", "q": t[:1800]})
            data = json.loads(fetch(u, 15))
            out = "".join(seg[0] for seg in data[0] if seg and seg[0])
        except Exception:
            try:
                u = "https://api.mymemory.translated.net/get?" + urllib.parse.urlencode({"q": t[:450], "langpair": f"{sl}|{tl}"})
                out = json.loads(fetch(u, 15)).get("responseData", {}).get("translatedText", "")
            except Exception:
                out = ""
        _cache[(t, tl)] = out
        res.append(out)
        time.sleep(0.15)
    return res

def finalize(items, translate=True, sl="en", tl="az"):
    if translate:
        tt = translate_batch([i["title"] for i in items], sl, tl)
        ss = translate_batch([i["summary"] for i in items], sl, tl)
    for n, i in enumerate(items):
        key = "_az" if tl == "az" else "_en"
        if translate:
            i["title" + key] = tt[n]; i["summary" + key] = ss[n]
        i["id"] = hashlib.md5(i["url"].encode()).hexdigest()[:10]
        i.pop("_d", None)
    return items

def glossary_for(texts, limit=24):
    blob = " " + " ".join(texts).lower() + " "
    found = []
    for term, (d, az) in GLOSSARY.items():
        if re.search(r"(?<![a-z])" + re.escape(term) + r"(?![a-z])", blob):
            ex = next((t for t in texts if re.search(r"(?i)(?<![a-z])" + re.escape(term) + r"(?![a-z])", t)), "")
            found.append({"term": term, "def": d, "az": az, "example": ex})
    return found[:limit]


# ---------- Dərin təhlil: pulsuz Gemini API (Claude yox) ----------
GEMINI_KEY = os.environ.get("GEMINI_API_KEY", "").strip()
GEMINI_MODEL = os.environ.get("GEMINI_MODEL", "").strip()
_API = "https://generativelanguage.googleapis.com/v1beta"
_models = []

def pick_models():
    """Açarın görə bildiyi modelləri soruşur: köhnəlmiş ad səbəbindən 404 olmasın."""
    global _models
    if _models: return _models
    found = []
    try:
        with urllib.request.urlopen(f"{_API}/models?pageSize=200&key={GEMINI_KEY}", timeout=60) as r:
            for m in json.loads(r.read()).get("models", []):
                if "generateContent" in m.get("supportedGenerationMethods", []):
                    found.append(m["name"].split("/")[-1])
    except Exception as e:
        print("Model siyahısı alınmadı:", str(e)[:150], file=sys.stderr)
    def score(n):
        l = n.lower()
        if any(x in l for x in ("tts", "image", "embed", "live", "audio", "robotics", "computer", "thinking-exp", "learnlm", "gemma", "preview-0", "-exp")): return None
        v = re.search(r"gemini-(\d+(?:\.\d+)?)", l)
        ver = float(v.group(1)) if v else 0
        tier = 3 if "flash" in l and "lite" not in l else 2 if "flash-lite" in l else 1 if "pro" in l else 0
        # pulsuz limit üçün flash üstündür, daha yeni versiya daha yaxşıdır
        return (tier == 3, ver, tier, "latest" in l)
    ranked = sorted([(score(n), n) for n in found if score(n)], reverse=True)
    names = [n for _, n in ranked]
    # pulsuz limiti olan köhnə və yüngül modellər də ehtiyat kimi siyahıya düşsün
    for extra in ("gemini-2.5-flash", "gemini-2.5-flash-lite", "gemini-2.0-flash", "gemini-flash-latest", "gemini-flash-lite-latest"):
        if extra in found and extra not in names: names.append(extra)
    _models = ([GEMINI_MODEL] if GEMINI_MODEL else []) + names[:10]
    if not _models: _models = ["gemini-flash-latest", "gemini-2.5-flash", "gemini-2.0-flash"]
    print("Gemini modelləri:", _models, file=sys.stderr)
    return _models

_good = {}

def gemini(prompt, grounded=True):
    if not GEMINI_KEY: return None
    combos = []
    for m in pick_models():
        if grounded: combos.append((m, True))
        combos.append((m, False))
    if _good.get(grounded) in combos:                      # əvvəl işləyən kombinasiyadan başla
        combos.remove(_good[grounded]); combos.insert(0, _good[grounded])
    note = "" if grounded else "\n(Web search is unavailable: rely on the headlines above and well-established background; use an empty string for any URL you cannot be sure of.)"
    for model, use_ground in combos:
        for attempt in range(2):
            body = {"contents": [{"parts": [{"text": prompt + (note if not use_ground else "")}]}], "generationConfig": {"temperature": 0.3, "maxOutputTokens": 60000}}
            if use_ground: body["tools"] = [{"google_search": {}}]
            url = f"{_API}/models/{model}:generateContent?key={GEMINI_KEY}"
            try:
                req = urllib.request.Request(url, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
                with urllib.request.urlopen(req, timeout=240) as r:
                    out = json.loads(r.read())
                text = "".join(p.get("text", "") for p in out["candidates"][0]["content"]["parts"])
                text = re.sub(r"^```(?:json)?|```$", "", text.strip(), flags=re.M)
                a, b = text.find("{"), text.rfind("}")
                res = json.loads(text[a:b + 1])
                _good[grounded] = (model, use_ground)
                print(f"Gemini işlədi: {model}, axtarışlı={use_ground}", file=sys.stderr)
                return res
            except urllib.error.HTTPError as e:
                detail = ""
                try: detail = e.read().decode().replace("\n", " ")[:160]
                except Exception: pass
                print(f"Gemini xətası ({model}, axtarışlı={use_ground}): HTTP {e.code} {detail}", file=sys.stderr)
                if e.code in (400, 403, 404, 429): time.sleep(3 if e.code == 429 else 0); break   # növbəti kombinasiya
                time.sleep(15)
            except Exception as e:
                print(f"Gemini xətası ({model}):", str(e)[:200], file=sys.stderr)
                time.sleep(10)
    return None

STYLE = ("Azerbaijani: natural literary Latin script, translate meaning; never use 'həm... həm də', 'eyni zamanda', 'yanaşı', "
         "'X deyil, Y' contrasts or em dashes. English: clean editorial B2-C1. Use only facts you can verify with Google Search today; "
         "never invent URLs, quotes or numbers; give only real https URLs you found. Return ONLY one JSON object, no prose.")

def deep_analysis(world, neigh, dom, think, polls):
    today = BAKU.strftime("%d %B %Y")
    heads = "\n".join(f"- {i['title']} ({i['source']})" for i in (world[:25] + neigh[:15]))
    res = {}
    r1 = gemini(f"""Today is {today} (Baku time {BAKU.strftime('%H:%M')}). You are the editor of GeoPulse Daily, a bilingual geopolitical brief for an Azerbaijani political scientist learning English.
Today's headlines:\n{heads}\n
Pick 8 hotspots: 5-6 biggest world developments of the last 24h and 2-3 'Azerbaijan and neighbours' stories (Azerbaijan, Armenia, Georgia, Russia, Iran, Türkiye, Caspian, Middle Corridor). Research each with Google Search.
JSON: {{"briefs":[{{"id":"b1","region":"Middle East|South Caucasus|Europe|Indo-Pacific|Africa|Americas|Global","azNeighbours":bool,"date":"YYYY-MM-DD","place":"","lat":0,"lng":0,
"headline":"","headline_az":"","situation":"3-4 sentences","situation_az":"","actors":["..."],"actors_az":["same count"],"interests":"","interests_az":"","impact":"","impact_az":"",
"scenarios":[{{"label":"","text":"","label_az":"","text_az":""}} x3],"history":"","history_az":"","timeline":[{{"year":"","event":"","event_az":""}} x4-6],
"latestNews":[{{"date":"","title":"","source":"","url":""}} x3-5],"officialSources":[{{"name":"","url":""}}],"expertViews":[{{"name":"","affiliation":"","date":"","view":"paraphrase","view_az":"","url":""}} x1-3],
"glossary":[{{"term":"","def":"","az":"","example":""}} x6]}}],
"analyses":[{{"id":"a1","title":"","title_az":"","summary":"","summary_az":"","keyPoints":["3-5"],"keyPoints_az":["same count"],"sources":[{{"name":"","url":""}}]}} x3],
"posts":[{{"author":"","role":"","date":"","summary":"","summary_az":"","url":"news article or x.com link you found"}} x6-10 significant recent X posts by leaders/ministers/analysts]}}
{STYLE}""")
    if r1: res.update(r1)
    dheads = "\n".join(f"- [{i.get('cat','')}] {i['title']} ({i['source']})" for i in dom[:30])
    r2 = gemini(f"""Bu gün {today}. Azərbaycanın daxili siyasi gündəmi üzrə son 24-48 saatın xəbərləri:\n{dheads}\n
Google Search ilə yoxla və bir jurnalist-analitik üçün bu gün işlənəcək 15-20 daxili siyasi mövzu seç (prezident sərəncamları, hökumət qərarları, Milli Məclis, təyinatlar, sosial siyasət, qiymət və tarif, təhsil, səhiyyə, məhkəmə, Qarabağ və Böyük Qayıdış, Bakı şəhərsalma, media siyasəti, partiyalar). Xarici siyasət yox.
JSON: {{"domestic":[{{"id":"d1","cat":"qısa kateqoriya","title":"","date":"YYYY-MM-DD","status":"təsdiqlənib | rəsmi qərar yoxdur | iddia, təsdiqlənməyib","why":"1-2 cümlə niyə indi vacibdir","angle":"1-2 cümlə necə işləmək olar: kimdən soruşmaq, hansı rəqəmlər, hansı format","sources":[{{"name":"","url":""}}]}}]}}
Hamısı azərbaycanca. {STYLE}""")
    if r2: res.update(r2)
    tl = "\n".join(f"- {i['title']} ({i['source']}) {i['url']}" for i in think[:15])
    pl = "\n".join(f"- {i['title']} ({i['source']}) {i['url']}" for i in polls[:12])
    r3 = gemini(f"""Today is {today}. Think-tank pieces:\n{tl}\nPoll news:\n{pl}\n
JSON: {{"thinktanks":[{{"org":"","title":"","title_az":"","author":"","date":"","summary":"1-2 sentence paraphrase","summary_az":"","url":""}} x8-12 newest],
"polls":[{{"title":"","title_az":"","org":"","country":"","date":"","finding":"","finding_az":"","url":"","chart":{{"type":"bar","title":"","title_az":"","unit":"%","labels":[],"values":[]}} or null}} x6-10, chart only with numbers stated in the source]}}
{STYLE}""")
    if r3: res.update(r3)
    return res

def main():
    os.makedirs(ARCH, exist_ok=True)
    status = []
    world, s1 = collect(WORLD_FEEDS, 36); status += s1
    neigh, s2 = collect(NEIGHBOUR_FEEDS, 48); status += s2
    think, s3 = collect(THINK_FEEDS, 24 * 14); status += s3
    polls, s4 = collect(POLL_FEEDS, 24 * 7); status += s4

    # Dünya: ən çox təkrarlanan və təzə xəbərlər, xəritə nöqtəsi ilə
    for i in world: i["_s"] = score(i, world)
    world.sort(key=lambda i: i["_s"], reverse=True)
    world_sel, places = [], {}
    for i in world:
        loc = locate(i["title"] + " " + i["summary"])
        if loc:
            place, lat, lng = loc
            if places.get(place, 0) >= 3: continue
            places[place] = places.get(place, 0) + 1
            i.update(place=place, lat=lat, lng=lng, region=region_of(place))
        else:
            i.update(place="", lat=None, lng=None, region="Qlobal")
        i["neighbours"] = any(k in (" " + i["title"].lower()) for k in NEIGH_KEYS)
        i.pop("_s", None)
        world_sel.append(i)
        if len(world_sel) >= 40: break

    neigh_sel = []
    for i in neigh:
        loc = locate(i["title"] + " " + i["summary"]) or ("Cənubi Qafqaz", 41.0, 45.5)
        i.update(place=loc[0], lat=loc[1], lng=loc[2], region=region_of(loc[0]), neighbours=True)
        neigh_sel.append(i)
        if len(neigh_sel) >= 30: break

    think_sel = think[:24]
    polls_sel = [p for p in polls if re.search(r"(?i)poll|survey|sorğu", p["title"])][:12]

    # Daxili gündəm
    dom, sd = [], []
    for cat, q in DOMESTIC:
        try:
            got = parse_feed(fetch(gnews(q, "az")), "Google News")
            sd.append({"feed": "AZ: " + cat, "ok": True, "n": len(got)})
        except Exception as e:
            got = []; sd.append({"feed": "AZ: " + cat, "ok": False, "err": str(e)[:80]})
        got = [g for g in got if g["_d"] is None or (NOW - g["_d"]) <= timedelta(hours=48)]
        for g in got[:4]:
            g["cat"] = cat
        dom += got[:4]
        time.sleep(0.4)
    status += sd
    dom = dedupe(dom)[:30]

    finalize(world_sel); finalize(neigh_sel); finalize(think_sel); finalize(polls_sel)
    finalize(dom, translate=True, sl="az", tl="en")

    deep = deep_analysis(world_sel, neigh_sel, dom, think_sel, polls_sel) if GEMINI_KEY else {}
    all_titles = [i["title"] for i in world_sel + neigh_sel + think_sel]
    edition = "am" if BAKU.hour < 14 else "pm"
    data = {
        "generated": NOW.isoformat(timespec="seconds"),
        "generated_baku": BAKU.strftime("%d.%m.%Y %H:%M"),
        "edition": "Səhər buraxılışı" if edition == "am" else "Axşam buraxılışı",
        "world": world_sel, "neighbours": neigh_sel, "domestic": dom,
        "thinktanks": think_sel, "polls": polls_sel,
        "glossary": glossary_for(all_titles + [i["summary"] for i in world_sel]),
        "feeds": status,
        "briefs": deep.get("briefs", []), "analyses": deep.get("analyses", []), "posts": deep.get("posts", []),
        "domestic_deep": deep.get("domestic", []), "thinktanks_deep": deep.get("thinktanks", []), "polls_deep": deep.get("polls", []),
        "ai": "Gemini" if deep else "",
    }
    total = len(world_sel) + len(neigh_sel) + len(dom)
    if total < 8:
        print("Çox az xəbər gəldi, köhnə buraxılış saxlanılır", file=sys.stderr)
        sys.exit(0)

    with open(os.path.join(ROOT, "latest.json"), "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, separators=(",", ":"))
    name = BAKU.strftime("%Y-%m-%d") + "-" + edition + ".json"
    with open(os.path.join(ARCH, name), "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, separators=(",", ":"))
    idx_p = os.path.join(ARCH, "index.json")
    try:
        idx = json.load(open(idx_p, encoding="utf-8"))
    except Exception:
        idx = []
    idx = [e for e in idx if e.get("file") != name]
    idx.insert(0, {"file": name, "label": BAKU.strftime("%d.%m.%Y") + (", səhər" if edition == "am" else ", axşam"), "generated": data["generated"]})
    idx.sort(key=lambda e: e["generated"], reverse=True)
    keep = idx[:60]
    for e in idx[60:]:
        try: os.remove(os.path.join(ARCH, e["file"]))
        except OSError: pass
    json.dump(keep, open(idx_p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    top = (world_sel[0].get("title_az") or world_sel[0]["title"]) if world_sel else ""
    with open(os.path.join(ROOT, "..", "..", "notify.txt"), "w", encoding="utf-8") as f:
        f.write(f"GeoPulse yeniləndi: {data['edition'].lower()}. {top}\n"
                f"Dünya: {len(world_sel)}, Azərbaycan və qonşular: {len(neigh_sel)}, Daxili gündəm: {len(dom)}")
    print(json.dumps({"world": len(world_sel), "neighbours": len(neigh_sel), "domestic": len(dom),
                      "thinktanks": len(think_sel), "polls": len(polls_sel), "glossary": len(data["glossary"])}, ensure_ascii=False))

if __name__ == "__main__":
    main()
