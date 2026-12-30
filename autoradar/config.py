"""Einstellungen: Suchgebiet, Kriterien, Webseiten, Abfrage-Grenzen."""
import re
from datetime import date

TZ = "Atlantic/Canary"
MAX_AGE = 9  # „unter 10 Jahre alt“ → ab Baujahr (aktuelles Jahr − 9); ITV nur alle 2 Jahre

# Grobe Abfrage – großzügiger als die Kriterien, damit Markt und Nicht-Passendes sichtbar bleiben
QUERY = dict(price_min=4000, price_max=20000, year_min=date.today().year - MAX_AGE, km_max=200000)

# Kanaren streng nach Provinz: 35 = Las Palmas, 38 = Santa Cruz de Tenerife (Postleitzahl 35xxx/38xxx)
PROVINCES = ("35", "38")
CANARY_ZIP = re.compile(r"^(35|38)\d{3}$")
ISLANDS = [  # Postleitzahl-Präfix → Insel
    ("35[0-4]", "Gran Canaria"), ("355", "Lanzarote"), ("356", "Fuerteventura"),
    ("38[0-6]", "Teneriffa"), ("387", "La Palma"), ("388", "La Gomera"), ("389", "El Hierro"),
]
CANARY_BOX = (27.55, 29.50, -18.25, -13.30)  # lat_min, lat_max, lon_min, lon_max
WP_CENTERS = [(28.10, -15.45, 120), (28.30, -16.60, 120), (28.70, -13.90, 120)]  # GC, TF, Lanzarote/Fuerteventura (km)
AS_CENTERS = [("Santa Cruz de Tenerife", 200), ("Arrecife", 200)]  # deckt alle Inseln ab


def island(zip_code="", lat=None, lon=None):
    z = str(zip_code or "")
    for pre, name in ISLANDS:
        if re.match(pre, z):
            return name
    return None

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
SAUGER = re.compile(r"\bgdi\b|\bmpi\b|\bdpi\b|\bvti\b|\bsce\b|vvt|i-vtec|skyactiv-?g|\b1\.6 16v|\bvti\b", re.I)
HYBRID = re.compile(r"hybrid|h[íi]brid|\bhev\b|e:hev|\b\d{3}h\b|\be-?tech\b", re.I)
WEAK_HYBRID_HP = 90  # „starker Hybrid“

DARK = re.compile(r"negro|black|oscuro|marr[oó]n|granate|antracita", re.I)
LEATHER = re.compile(r"cuero completo|piel completa|full leather|cuero$|^piel$", re.I)
CARPLAY = re.compile(r"car ?play|android ?auto|mirror ?link", re.I)

# Warnbegriffe im Inseratstext → Warnung am Auto
RED_FLAGS = [
    (re.compile(r"proceden(te|cia) de (alquiler|rent)|ex[- ]?alquiler|veh[ií]culo de alquiler|rent ?a ?car|"
                r"de renting|ex[- ]?renting|flota de alquiler|ex[- ]?rental", re.I), "Ex-Mietwagen (procedente de alquiler)"),
    (re.compile(r"siniestr|accidentad|golpe(ado)?\b|da[ñn]os? estructural|chasis da", re.I), "Unfall/Schaden erwähnt"),
    (re.compile(r"motor (nuevo|cambiado|reconstruido|reparado)|cambio de motor|motor de segunda", re.I), "Motor getauscht/repariert"),
    (re.compile(r"sin itv|itv caducada|no pasa (la )?itv", re.I), "ohne gültige ITV"),
    (re.compile(r"aver[ií]a|no arranca|para piezas|despiece|necesita reparaci", re.I), "Defekt erwähnt"),
    (re.compile(r"\bembargo|reserva de dominio|precinto", re.I), "rechtliche Belastung erwähnt"),
    (re.compile(r"importad[oa]|procedente de (alemania|francia|b[ée]lgica|holanda|pen[ií]nsula)", re.I), "importiert / nicht kanarisch – IGIC/Zulassung prüfen"),
    (re.compile(r"taxi|vtc|uber|cabify", re.I), "ehemaliges Taxi/VTC"),
]

# Barpreis im Text („precio al contado“ u. ä.)
CASH = re.compile(r"(?:precio\s+(?:al\s+)?contado|al\s+contado|pago\s+al\s+contado|sin\s+financiar|"
                  r"precio\s+sin\s+financiaci[oó]n|pvp\s+contado)[^0-9]{0,40}(\d{1,3}(?:[.\s]\d{3})+|\d{4,6})", re.I)

# --- Webseiten -----------------------------------------------------------------
# collect: as/wp = Sammler vorhanden; sonst nur Erreichbarkeit prüfen (täglich); url None = nicht geprüft
# dealer: Händlername auf AutoScout24 (zählt, wie viele seiner Autos dort schon erfasst sind)
SITES = [
    dict(name="AutoScout24", kind="Portal", url="https://www.autoscout24.es", collect="as"),
    dict(name="wallapop", kind="Portal", url="https://es.wallapop.com", collect="wp"),
    dict(name="coches.net", kind="Portal", url="https://www.coches.net", collect="cn"),
    dict(name="coches.com", kind="Portal", url="https://www.coches.com", collect="cc"),
    dict(name="buscocoches", kind="Portal", url="https://www.buscocoches.com", collect="bc"),
    dict(name="milanuncios", kind="Portal", url="https://www.milanuncios.com/coches-de-segunda-mano-en-las_palmas/"),
    dict(name="autocasion", kind="Portal", url="https://www.autocasion.com/coches-segunda-mano/las-palmas"),
    dict(name="motor.es", kind="Portal", url="https://www.motor.es/"),
    dict(name="Domingo Alonso Ocasión", kind="Händler", url="https://domingoalonsoocasion.com/ocasion/",
         dealer=r"domingo alonso"),
    dict(name="Autos Roso", kind="Händler", url="https://autosroso.com/coches-segunda-mano/", dealer=r"roso"),
    dict(name="GTCars Canarias", kind="Händler", url="https://www.gtcarscanarias.com/", dealer=r"gt ?cars"),
    dict(name="AboutCars", kind="Händler", url="https://www.aboutcars.es/", dealer=r"about ?cars"),
    dict(name="Orvecame", kind="Händler", url="https://www.orvecame.com/buscar-coche/tipo_vehiculo=N&zona=LPA",
         dealer=r"orvecame"),
    dict(name="Miguel León", kind="Händler", url="https://www.miguelleon.es/", dealer=r"miguel le[oó]n"),
    dict(name="Hyundai Canarias", kind="Händler", url="https://www.hyundai.com/canarias/es/promociones",
         dealer=r"hyundai"),
    dict(name="Kia Canarias", kind="Händler", url="https://www.kiacanarias.es/", dealer=r"kia"),
    dict(name="Caetano Fórmula", kind="Händler", url=None, dealer=r"caetano"),
    dict(name="Flexicar", kind="Händler", url="https://www.flexicar.es/", dealer=r"flexicar"),
    dict(name="OcasionPlus", kind="Händler", url="https://www.ocasionplus.com/", dealer=r"ocasionplus"),
    dict(name="Gestican", kind="Händler", url=None, dealer=r"gestican"),
]
BLOCK_MARKS = re.compile(r"captcha|datadome|access denied|cf-chl|are you a robot|px-captcha|unusual traffic", re.I)

# --- Abfrage-Grenzen ---------------------------------------------------------
AS_DETAILS_PER_RUN = 1500  # Detailseiten (Barpreis, Farbe, Sitze, Polster, Ausstattung) je Lauf
AS_DETAIL_REFRESH_DAYS = 10
WP_MAX_PAGES = 25          # wallapop: 40 Inserate je Seite
GONE_KEEP_DAYS = 60        # verschwundene Inserate (verkauft) für den Marktvergleich behalten
SLEEP = 0.4                # Pause zwischen Abrufen (Sekunden)


# Gemeinden/Orte → Insel (für Portale ohne Postleitzahl); längere Namen zuerst prüfen
_TOWNS = {
    "Gran Canaria": "agaete|agüimes|aguimes|artenara|arucas|firgas|gáldar|galdar|ingenio|mogán|mogan|moya|"
                    "las palmas de gran canaria|las palmas|san bartolomé de tirajana|san bartolome de tirajana|"
                    "santa brígida|santa brigida|santa lucía de tirajana|santa lucia de tirajana|vecindario|"
                    "santa maría de guía|santa maria de guia|guía|tejeda|telde|teror|valsequillo|valleseco|"
                    "vega de san mateo|san mateo|la aldea de san nicolás|maspalomas|playa del inglés|"
                    "arguineguín|arguineguin|puerto rico|carrizal|cruce de arinaga|arinaga|tamaraceite|jinámar",
    "Lanzarote": "arrecife|haría|haria|san bartolomé|san bartolome|teguise|tías|tias|tinajo|yaiza|playa blanca|"
                 "puerto del carmen|costa teguise|playa honda",
    "Fuerteventura": "antigua|betancuria|la oliva|pájara|pajara|puerto del rosario|tuineje|corralejo|"
                     "gran tarajal|morro jable|costa calma|caleta de fuste",
    "Teneriffa": "adeje|arafo|arico|arona|buenavista del norte|candelaria|fasnia|garachico|"
                 "granadilla de abona|granadilla|la guancha|guía de isora|guia de isora|güímar|guimar|"
                 "icod de los vinos|la matanza de acentejo|la orotava|puerto de la cruz|los realejos|el rosario|"
                 "san cristóbal de la laguna|san cristobal de la laguna|la laguna|san juan de la rambla|"
                 "san miguel de abona|santa cruz de tenerife|santa úrsula|santa ursula|santiago del teide|"
                 "el sauzal|los silos|tacoronte|el tanque|tegueste|la victoria de acentejo|vilaflor|"
                 "los cristianos|las américas|costa adeje|el médano|tenerife",
    "La Palma": "barlovento|breña alta|breña baja|fuencaliente|garafía|los llanos de aridane|el paso|puntagorda|"
                "puntallana|san andrés y sauces|santa cruz de la palma|tazacorte|tijarafe|villa de mazo|la palma",
    "La Gomera": "agulo|alajeró|hermigua|san sebastián de la gomera|valle gran rey|vallehermoso|la gomera",
    "El Hierro": "frontera|valverde|el pinar|el hierro",
}
_TOWN_LIST = sorted(((t.strip(), isl) for isl, s in _TOWNS.items() for t in s.split("|")
                     if t.strip()), key=lambda x: -len(x[0]))


def island_by_city(city, prov=None):
    c = (city or "").lower().strip()
    for t, isl in _TOWN_LIST:
        if c == t or c.startswith(t + " ") or c.endswith(" " + t) or f" {t} " in f" {c} ":
            return isl
    return {"35": "Prov. Las Palmas", "38": "Prov. Tenerife"}.get(str(prov or ""))
