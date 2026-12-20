"""Einstellungen: Suchgebiet, Kriterien, Abfrage-Grenzen."""
import re

TZ = "Atlantic/Canary"

# Grobe Abfrage (was die Portale liefern sollen) – großzügiger als die Kriterien unten,
# damit die Webseite auch Nicht-Passendes zeigen und den Markt vergleichen kann.
QUERY = dict(price_min=4000, price_max=20000, year_min=2018, km_max=120000)

# Gran Canaria: Postleitzahlen 350xx–354xx (355xx Lanzarote, 356xx Fuerteventura)
GC_ZIP = re.compile(r"^35[0-4]\d\d$")
GC_BOX = (27.72, 28.20, -15.86, -15.34)  # lat_min, lat_max, lon_min, lon_max
GC_CENTER = (27.96, -15.59)

# --- Kriterien („passt“) ---------------------------------------------------
CRIT = dict(price_max=20000, year_min=2018, km_max=100000, hp_min=100)

MAKES = {  # gängige Marken (Teile, Werkstätten auf der Insel)
    "volkswagen", "vw", "seat", "cupra", "skoda", "hyundai", "kia", "toyota", "renault",
    "peugeot", "dacia", "honda", "ford", "mazda", "opel", "citroen", "citroën", "nissan",
    "suzuki", "mg",
}

# Kastenwagen, Hochdachkombis, zu lang (> ca. 4,50 m), zu klein (< 5 Sitze/Kleinstwagen)
BAD_MODELS = re.compile(
    r"^(rifter|partner|berlingo|combo.*|caddy.*|kangoo|townstar|proace.*|doblo|transit.*|tourneo.*|"
    r"expert|jumpy|vivaro|trafic|scudo|crafter|transporter|multivan|california|caravelle|vito|"
    r"5008|508|arkana|austral|espace|talisman|scenic|grand scenic|touran|sharan|alhambra|tarraco|"
    r"kodiaq|superb|passat|arteon|octavia|mondeo|galaxy|s-max|kuga|edge|rav ?4|cx-5|cx-60|"
    r"x-trail|corolla cross|prius.*|c5 aircross|grandland.*|insignia|santa fe|sorento|"
    r"up!?|mii|citigo|aygo.*|i10|picanto|twingo|spring|ka\+?|ami|c1|108|"
    r"beetle|ioniq 5|ioniq 6|id\.\d|born|zoe|e-208|e-2008|ev\d|kona electric)$", re.I)

# Kombis und Langversionen über die Versionsbezeichnung
BAD_VERSION = re.compile(
    r"\b(ST|SW|CW)\b|sportstourer|sports tourer|variant|tourer|grand ?tour|kombi|touring|"
    r"wagon|estate|familiar|sportwagon|combi\b", re.I)

TURBO = re.compile(
    r"t-?gdi|tgdi|\btsi\b|tfsi|\btce\b|ecoboost|puretech|\bthp\b|turbo|\bdci\b|\btdi\b|crdi|"
    r"hdi|bluehdi|blue ?dci|hybrid|h[íi]brid|\bhev\b|e:hev|mhev|phev|e-?tech|eco-?g|\btgi\b|"
    r"etsi|\d\.\dt\b|skyactiv-?d|i-dtec|d-4d|cdti|\d{3}h\b|e-skyactiv|ecotsi", re.I)
SAUGER = re.compile(r"\bgdi\b|\bmpi\b|\bsce\b|vvt|i-vtec|skyactiv-?g|\b1\.6 16v|\bvti\b", re.I)

# --- Abfrage-Grenzen ---------------------------------------------------------
AS_DETAILS_PER_RUN = 300   # Detailseiten (Barpreis, Farbe, Ausstattung) je Lauf
AS_DETAIL_REFRESH_DAYS = 10
WP_MAX_PAGES = 25          # wallapop: 40 Inserate je Seite
GONE_KEEP_DAYS = 60        # verschwundene Inserate (verkauft) so lange für den Marktvergleich behalten
SLEEP = 0.4                # Pause zwischen Abrufen (Sekunden)
