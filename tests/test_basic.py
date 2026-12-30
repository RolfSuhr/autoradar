"""Offline-Test mit nachgebauten Portaldaten: Parser, Zusammenführen, Bewertung, Webseite."""
import json, random, subprocess, sys
from pathlib import Path
from autoradar import autoscout, wallapop, rules, collect, cochesnet, cochescom, buscocoches, build
from autoradar.store import State

AS = {"id": "abc-1", "url": "/anuncios/dacia-duster-x-abc-1?src=1", "images": ["https://img/x.jpg"],
      "price": {"priceRaw": 15000, "isConditionalPrice": True},
      "vehicle": {"make": "Dacia", "model": "Duster", "modelVersionInput": "1.5 Blue dCi Expression 85kW",
                  "fuel": "Diésel", "transmission": "manual"},
      "vehicleDetails": [{"data": "85 kW (116 CV)"}],
      "location": {"zip": "35013", "city": "LAS PALMAS DE GRAN CANARIA"},
      "seller": {"type": "Dealer", "companyName": "Caetano"},
      "tracking": {"price": "15000", "mileage": "85908", "firstRegistration": "09-2023"}}
DET = {"listingDetails": {"description": "Precio al contado: 17.000 € IGIC incluido",
                          "vehicle": {"bodyColor": "Blanco", "powerInHp": "116 CV",
                                      "equipment": {"x": [{"id": "Apple CarPlay"}]}}}}
WP = {"id": "zz9", "web_slug": "vw-t-roc-123", "price": {"amount": 16500}, "description": "con carplay",
      "location": {"latitude": 28.1, "longitude": -15.43, "postal_code": "35010", "city": "Las Palmas"},
      "type_attributes": {"brand": "Volkswagen", "model": "T-Roc", "year": 2021, "version": "1.0 TSI 110",
                          "km": 45000, "engine": "gasoline", "gearbox": "manual", "horsepower": 110}}


def test_parsers():
    r = autoscout.parse_listing(AS)
    assert r["hp"] == 116 and r["year"] == 2023 and r["price"] == 15000 and r["cond"] and r["reg"] == "09/2023"
    assert r["url"].endswith("abc-1") and r["zip"] == "35013"
    d = autoscout.parse_detail(DET, 15000)
    assert d["cash"] == 17000 and d["carplay"] and d["hp"] == 116
    w = wallapop.parse_item(WP)
    assert w["km"] == 45000 and w["hp"] == 110 and w["carplay"] and wallapop._canary(w) and w["island"] == "Gran Canaria"
    assert wallapop._canary(dict(w, zip="38400")) and not wallapop._canary(dict(w, zip="28001"))
    assert r["island"] == "Gran Canaria"


CN = {"id": "71323195", "url": "/opel-x-71323195-covo.aspx", "make": "OPEL", "model": "Mokka", "title": "OPEL Mokka 1.2T GS",
      "fuelType": "Gasolina", "price": 15990, "isFinanced": True, "km": 26000, "year": 2023, "hp": 130,
      "isProfessional": True, "location": {"mainProvinceId": 35, "cityLiteral": "Yaiza"}, "img": "https://a/x.jpg"}
CC = {"id": "u1", "visibleId": "RzV", "make": {"name": "LEXUS"}, "model": {"name": "LBX"}, "version": {"name": "E"},
      "fuel": {"name": "Híbrido"}, "mileage": {"amount": 8970}, "price": {"amount": 28990}, "priceOffer": {"amount": 26490},
      "currentProvince": {"id": "38"}, "registration": {"month": "5", "year": "2025"}, "transmission": {"name": "Automática"},
      "measures": {"bodyLength": 4190, "bodySeats": 5}, "color": {"original": "Gris"}, "engine": {"powerCv": 136},
      "dealer": {"name": "Flexicar"}, "showroomList": [{"province": {"id": "35"}, "city": "Arrecife"},
                                                      {"province": {"id": "38"}, "city": "Adeje"}],
      "extraData": {"originalData": {"make": "Lexus", "model": "LBX", "version": "1.5 136cv HEV"}}}
BC = ('<div class="vehiclesItemMainImageWrapper"><a href="/vw-golf-de-segunda-mano-en-las-palmas/life-ref552188.html">'
      '<img src="/data/v/x.jpg"></a></div><div class="vehiclesItemPriceMonthly">209 €</div><div class="vehiclesItemPriceLabel">CUOTA MES</div>'
      '<div class="vehiclesItemPriceBank">14.985 €</div><div class="vehiclesItemPriceLabel">PVP FINANCIADO</div>'
      '<div class="vehiclesItemPriceCash">15.985 €</div><div class="vehiclesItemPriceLabel">PVP CONTADO</div>'
      '<div class="vehiclesItemBrandModelVersion"><b>VOLKSWAGEN GOLF</b> Life 1.0 TSI 81kW (110CV)</div>'
      '<div class="vehiclesItemValues">Julio 2021<br>Gasolina</div><div class="vehiclesItemValues">95.303 km<br>Las Palmas</div>')


def test_new_sources():
    n = cochesnet.parse_item(CN)
    assert n["cond"] and n["island"] == "Lanzarote" and n["version"] == "1.2T GS" and not n["private"]
    c = cochescom.parse_item(CC)
    assert c["cash"] == 28990 and c["price"] == 26490 and c["cond"] and c["gear"] == "A" and c["island"] == "Teneriffa"
    assert c["reg"] == "05/2025" and c["seats"] == 5
    b = buscocoches.parse_card(BC.replace('"', "'"))
    assert b["cash"] == 15985 and b["price"] == 14985 and b["km"] == 95303 and b["year"] == 2021 and b["hp"] == 110
    assert b["reg"] == "07/2021" and b["make"] == "Volkswagen"
    cards = buscocoches._CARD.findall(buscocoches._dq("<div class='vehiclesItemWrapper'>" + BC.replace('"', "'")))
    assert len(cards) == 1
    cash, flags = rules.scan_text("Coche procedente de alquiler. Precio al contado 12.500€", 11500)
    assert cash == 12500 and any("Mietwagen" in f for f in flags)
    w = rules.warnings({"year": 2025, "km": 90000}, 2026)
    assert any("unplausibel" in x for x in w)
    a = dict(id="as-1", src="as", make="Volkswagen", model="Golf", year=2021, km=95000, price=15000, url="u1")
    d = dict(id="bc-1", src="bc", make="VOLKSWAGEN", model="GOLF", year=2021, km=95303, price=14985, cash=15985, url="u2")
    for r in (a, d):
        r["mkey"] = build.mkey(r)
    build.dedupe([a, d])
    assert d.get("dup") is None and a.get("dup") == "bc-1" and d["also"][0]["src"] == "AutoScout24"
    # gleicher Händler, zwei Filialen, gleiches Auto → eins
    p = dict(id="as-2", src="as", make="Volkswagen", model="Polo", year=2022, km=30000, price=14990, url="x",
             seller="DOMINGO ALONSO OCASIÓN TE")
    q = dict(p, id="as-3", km=30050, seller="DOMINGO ALONSO OCASIÓN")
    o = dict(p, id="as-4", km=52000)  # anderes Auto
    for r in (p, q, o):
        r["mkey"] = build.mkey(r)
    build.dedupe([p, q, o])
    assert q.get("dup") == "as-2" and not o.get("dup")


def test_rules():
    ok, why = rules.check(dict(autoscout.parse_listing(AS), cash=17000), 2026)
    assert ok, why
    bad = dict(autoscout.parse_listing(AS), model="Kangoo")
    assert not rules.check(bad, 2026)[0]
    s = dict(autoscout.parse_listing(AS), make="Hyundai", model="Tucson", version="1.6 GDi 132")
    assert "sauger" in rules.check(s, 2026)[1]
    p = dict(autoscout.parse_listing(AS), make="Peugeot", model="2008", version="1.2 PureTech 100")
    assert any("PureTech" in n for n in rules.notes(p))
    k = dict(autoscout.parse_listing(AS), model="Octavia", make="Skoda")
    assert not rules.check(k, 2026)[0]
    assert rules.check(dict(autoscout.parse_listing(AS), make="Volkswagen", model="Multivan", version="2.0 TDI"), 2026)[0]
    assert "brand" in rules.check(dict(autoscout.parse_listing(AS), make="Ford", model="Puma"), 2026)[1]
    assert rules.check(dict(autoscout.parse_listing(AS), make="Seat", model="Arona", version="1.0 TSI 95", hp=95), 2026)[0]
    assert "age" in rules.check(dict(autoscout.parse_listing(AS), year=2016), 2026)[1]
    c = dict(autoscout.parse_listing(AS), version="1.0 TSI Variant", model="Golf", make="Volkswagen")
    assert "kombi" in rules.check(c, 2026)[1]
    assert rules.clean_seats(2) is None and rules.clean_seats(5) == 5 and rules.clean_seats(4) == 4
    assert rules.infer_gear({"model": "Polo", "version": "1.0 TSI 95 DSG7", "gear": "M"}) == "A"
    assert rules.fails({"model": "C3", "version": "1.2 PureTech 82", "fuel": "Gasolina", "hp": 82}) == ["sauger"]
    assert build.canon_make("CITROEN BERLINGO") == ("Citroën", "Berlingo") and build.canon_make("Land-Rover")[0] == "Land Rover"
    assert build.canon_make("CITROEN")[0] == "Citroën" and build.mkey({"make": "Citroën", "model": "C3"}) == \
        build.mkey({"make": "CITROEN", "model": "c3"})


def test_pipeline(tmp_path):
    st = State(tmp_path)
    random.seed(1)
    fresh = {}
    for i in range(30):  # Markt für die Regression
        y = random.choice([2019, 2020, 2021, 2022, 2023])
        km = (20 + 3 * i) * 1000 + random.randint(0, 900)
        r = autoscout.parse_listing(AS)
        r.update(id=f"as-{i}", price=int(22000 - (2026 - y) * 1200 - km * 0.04), year=y, km=km)
        fresh[r["id"]] = r
    n, c, g = collect.merge(st, "as", fresh, "2026-12-01T10:00Z")
    assert n == 30 and c == 0 and g == 0
    fresh2 = {k: dict(v) for k, v in list(fresh.items())[:29]}
    fresh2["as-0"]["price"] -= 500
    n, c, g = collect.merge(st, "as", fresh2, "2026-12-02T10:00Z")
    assert (n, c, g) == (0, 1, 0) and len(st.items["as-0"]["hist"]) == 2 and st.items["as-29"]["miss"] == 1
    collect.merge(st, "as", fresh2, "2026-12-03T10:00Z")
    collect.merge(st, "as", fresh2, "2026-12-04T10:00Z")
    assert st.items["as-29"]["gone"] == "2026-12-02T10:00Z"  # erst nach 3 verpassten Läufen, Datum des ersten Fehlens
    # wieder eingestellt unter neuer ID → alter Eintrag geht im neuen auf
    re29 = dict(fresh["as-29"], id="as-99")
    collect.merge(st, "as", dict(fresh2, **{"as-99": re29}), "2026-12-05T10:00Z")
    assert collect.relink(st, lambda m: None) == 1
    assert "as-29" not in st.items and st.items["as-99"]["first"] == "2026-12-01T10:00Z" and st.items["as-99"]["prev"] == ["as-29"]
    fresh2["as-99"] = re29
    w = wallapop.parse_item(WP)
    collect.merge(st, "wp", {w["id"]: w}, "2026-12-02T10:00Z")
    st.items["as-1"]["det"] = autoscout.parse_detail(DET, st.items["as-1"]["price"])
    st.status["run"] = "2026-12-02T10:00Z"
    st.save()
    out = tmp_path / "_site"
    subprocess.run([sys.executable, "-m", "autoradar.build", "--store", str(tmp_path), "--out", str(out)], check=True,
                   cwd=Path(__file__).resolve().parent.parent)
    d = json.loads((out / "data" / "listings.json").read_text())
    assert d["meta"]["active"] == 31 and (out / "index.html").exists() and (out / "feed.xml").exists()
    x0 = next(x for x in d["items"] if x["id"] == "as-0")
    assert x0["drop"] == 500 and x0["exp"] and x0["score"] is not None
    assert json.loads((out / "data" / "gone.json").read_text()) == []
    assert any(s["name"] == "coches.net" for s in d["meta"]["sites"]) and "probe" not in d["meta"]["status"]
