"""Einstellungen: Suchgebiet, Kriterien, Webseiten, Abfrage-Grenzen."""
import re
from datetime import date

TZ = "Atlantic/Canary"
MAX_AGE = 9  # „unter 10 Jahre alt“ → ab Baujahr (aktuelles Jahr − 9); ITV nur alle 2 Jahre

# Grobe Abfrage – großzügiger als die Kriterien, damit Markt und Nicht-Passendes sichtbar bleiben
QUERY = dict(price_min=4000, price_max=20000, year_min=date.today().year - MAX_AGE, km_max=200000)

# Gran Canaria: Postleitzahlen 350xx–354xx (355xx Lanzarote, 356xx Fuerteventura)
GC_ZIP = re.compile(r"^35[0-4]\d\d$")
GC_BOX = (27.72, 28.20, -15.86, -15.34)  # lat_min, lat_max, lon_min, lon_max
GC_CENTER = (27.96, -15.59)

# --- Kriterien (aus der Absprache) -------------------------------------------
# hart = „passt nicht“, weich = Hinweis am Inserat
CRIT = dict(price_max=20000, max_age=MAX_AGE, seats_min=5)

MAKES = {  # gängige Marken (genannt: VW, Seat, Skoda, Hyundai, Kia, Toyota, Renault, Peugeot; dazu Cupra, Dacia, Honda)
    "volkswagen", "vw", "seat", "cupra", "skoda", "hyundai", "kia", "toyota", "renault", "peugeot",
    "dacia", "honda",
}

# Bulli ausdrücklich erlaubt (trotz Länge über 4,50 m)
BULLI = re.compile(r"^(multivan|california|caravelle|t[5-7].*multivan|t[5-7].*california)$", re.I)

# Kastenwagen/Hochdachkombis, zu lang (> ca. 4,50 m), Kleinstwagen (< 5 Sitze)
BAD_MODELS = re.compile(
    r"^(rifter|partner|berlingo|combo.*|caddy.*|kangoo|townstar|proace.*|doblo|transit.*|tourneo.*|"
    r"expert|jumpy|vivaro|trafic|scudo|crafter|transporter|vito|"
    r"5008|508|arkana|austral|espace|talisman|scenic|grand scenic|touran|sharan|alhambra|tarraco|"
    r"kodiaq|superb|passat|arteon|octavia|mondeo|galaxy|s-max|kuga|edge|rav ?4|cx-5|cx-60|"
    r"x-trail|corolla cross|prius.*|c5 aircross|grandland.*|insignia|santa fe|sorento|"
    r"up!?|mii|citigo|aygo.*|i10|picanto|twingo|spring|ka\+?|ami|c1|108|beetle)$", re.I)

# Kombis und Langversionen über die Versionsbezeichnung
BAD_VERSION = re.compile(
    r"\b(ST|SW|CW)\b|sportstourer|sports tourer|variant|tourer|grand ?tour|kombi|touring|"
    r"wagon|estate|familiar|sportwagon|combi\b", re.I)

TURBO = re.compile(
    r"t-?gdi|tgdi|\btsi\b|tfsi|\btce\b|ecoboost|puretech|\bthp\b|turbo|\bdci\b|\btdi\b|crdi|"
    r"hdi|bluehdi|blue ?dci|hybrid|h[íi]brid|\bhev\b|e:hev|mhev|phev|e-?tech|eco-?g|\btgi\b|"
    r"etsi|\d\.\dt\b|skyactiv-?d|i-dtec|d-4d|cdti|\d{3}h\b|e-skyactiv|ecotsi", re.I)
SAUGER = re.compile(r"\bgdi\b|\bmpi\b|\bsce\b|vvt|i-vtec|skyactiv-?g|\b1\.6 16v|\bvti\b", re.I)
HYBRID = re.compile(r"hybrid|h[íi]brid|\bhev\b|e:hev|\d{3}h\b|e-?tech", re.I)
WEAK_HYBRID_HP = 90  # „starker Hybrid“

DARK = re.compile(r"negro|black|oscuro|marr[oó]n|granate|antracita", re.I)
LEATHER = re.compile(r"cuero completo|piel completa|full leather|cuero$|^piel$", re.I)
CARPLAY = re.compile(r"car ?play|android ?auto|mirror ?link", re.I)

# --- Webseiten -----------------------------------------------------------------
# collect: as/wp = Sammler vorhanden; sonst nur Erreichbarkeit prüfen (täglich); url None = nicht geprüft
# dealer: Händlername auf AutoScout24 (zählt, wie viele seiner Autos dort schon erfasst sind)
SITES = [
    dict(name="AutoScout24", kind="Portal", url="https://www.autoscout24.es", collect="as"),
    dict(name="wallapop", kind="Portal", url="https://es.wallapop.com", collect="wp"),
    dict(name="coches.net", kind="Portal", url="https://www.coches.net/segunda-mano/?arrProvince=35"),
    dict(name="milanuncios", kind="Portal", url="https://www.milanuncios.com/coches-de-segunda-mano-en-las_palmas/"),
    dict(name="autocasion", kind="Portal", url="https://www.autocasion.com/coches-segunda-mano/las-palmas"),
    dict(name="coches.com", kind="Portal", url="https://www.coches.com/coches-segunda-mano/las-palmas.htm"),
    dict(name="motor.es", kind="Portal", url="https://www.motor.es/coches-segunda-mano/"),
    dict(name="Orvecame", kind="Händler", url="https://www.orvecame.com/buscar-coche/tipo_vehiculo=N&zona=LPA",
         dealer=r"orvecame"),
    dict(name="Domingo Alonso", kind="Händler", url="https://www.domingoalonsogroup.com/", dealer=r"domingo alonso"),
    dict(name="Miguel León", kind="Händler", url="https://www.miguelleon.es/", dealer=r"miguel le[oó]n"),
    dict(name="Hyundai Canarias", kind="Händler", url="https://www.hyundai.com/canarias/es/promociones",
         dealer=r"hyundai"),
    dict(name="Kia Canarias", kind="Händler", url="https://www.kiacanarias.es/", dealer=r"kia"),
    dict(name="Caetano Fórmula", kind="Händler", url=None, dealer=r"caetano"),
    dict(name="Flexicar", kind="Händler", url="https://www.flexicar.es/", dealer=r"flexicar"),
    dict(name="OcasionPlus", kind="Händler", url="https://www.ocasionplus.com/", dealer=r"ocasionplus"),
    dict(name="Gestican", kind="Händler", url=None, dealer=r"gestican"),
    dict(name="Autos Roso", kind="Händler", url=None, dealer=r"roso"),
]
BLOCK_MARKS = re.compile(r"captcha|datadome|access denied|cf-chl|are you a robot|px-captcha|unusual traffic", re.I)

# --- Abfrage-Grenzen ---------------------------------------------------------
AS_DETAILS_PER_RUN = 900   # Detailseiten (Barpreis, Farbe, Sitze, Polster, Ausstattung) je Lauf
AS_DETAIL_REFRESH_DAYS = 10
WP_MAX_PAGES = 25          # wallapop: 40 Inserate je Seite
GONE_KEEP_DAYS = 60        # verschwundene Inserate (verkauft) für den Marktvergleich behalten
SLEEP = 0.4                # Pause zwischen Abrufen (Sekunden)
