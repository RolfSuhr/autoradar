"""Offline-Test mit nachgebauten Portaldaten: Parser, Zusammenführen, Bewertung, Webseite."""
import json, random, subprocess, sys
from datetime import datetime, timezone
from pathlib import Path
from autoradar import (aboutcars, autoscout, autosroso, build, cochescom, collect, domingoalonso, flexicar, gtcars, motores, net,
                       ocasionplus, orvecame, rules, wallapop, webdata)
from autoradar import config as C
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


CC = {"id": "u1", "visibleId": "RzV", "make": {"name": "LEXUS"}, "model": {"name": "LBX"}, "version": {"name": "E"},
      "fuel": {"name": "Híbrido"}, "mileage": {"amount": 8970}, "price": {"amount": 28990}, "priceOffer": {"amount": 26490},
      "currentProvince": {"id": "38"}, "registration": {"month": "5", "year": "2025"}, "transmission": {"name": "Automática"},
      "measures": {"bodyLength": 4190, "bodySeats": 5}, "color": {"original": "Gris"}, "engine": {"powerCv": 136},
      "dealer": {"name": "Flexicar"}, "showroomList": [{"province": {"id": "35"}, "city": "Arrecife"},
                                                      {"province": {"id": "38"}, "city": "Adeje"}],
      "extraData": {"originalData": {"make": "Lexus", "model": "LBX", "version": "1.5 136cv HEV"}}}


def test_cochescom_and_rules():
    c = cochescom.parse_item(CC)
    assert c["cash"] == 28990 and c["price"] == 26490 and c["cond"] and c["gear"] == "A" and c["island"] == "Teneriffa"
    assert c["reg"] == "05/2025" and c["seats"] == 5
    cash, flags = rules.scan_text("Coche procedente de alquiler. Precio al contado 12.500€", 11500)
    assert cash == 12500 and any("Mietwagen" in f for f in flags)
    assert rules.scan_text("Vehículo particular, ¡NUNCA DE ALQUILER! (NO RENT A CAR), sin golpes, garantía de averías, VTCAR")[1] == \
        [C.RENT_NO]
    for t in ("nunca utilizado como Rent a Car", "no ha sido de alquiler", "NO RENT-A-CAR", "nunca procedente de Rent a Car"):
        assert rules.scan_text(t)[1] == [C.RENT_NO], t
    assert rules.scan_text("sin golpes")[1] == [] and rules.scan_text("no negociable, ex rent a car")[1] == [C.RENT_YES]
    assert rules.scan_text("sin garantía, procedente de alquiler y con avería de motor")[1] == \
        [C.RENT_YES, "Defekt erwähnt"]
    w = rules.warnings({"year": 2025, "km": 90000}, 2026)
    assert any("unplausibel" in x for x in w)


# --- Händlerseiten (nachgebaute Ausschnitte) -------------------------------------
def test_webdata():
    chunk = json.dumps('x:{"vehicleList":{"data":[{"a":"}]"}],"page":{"total":2}},"z":1}')
    h = f"<script>self.__next_f.push([1,{chunk}])</script>"
    assert webdata.pluck(webdata.flight(h), '"vehicleList":')["page"]["total"] == 2
    assert [webdata.num(x) for x in ("17.900,00 €", "68 000 km", 12450.0, "90CV", "")] == [17900, 68000, 12450, 90, None]
    assert webdata.fin(15000, 14000) == dict(price=14000, cash=15000, cond=True)
    assert webdata.fin(15000, 15000) == dict(price=15000, cash=15000, cond=False)
    assert webdata.gear("Automático") == "A" and webdata.gear("MANUAL") == "M" and webdata.gear(None) is None


def test_robots():
    txt = ("User-agent: BadBot\nDisallow: /\n\nUser-agent: *\nDisallow: /api/\nDisallow: /lst?\nDisallow: /*cp=\nDisallow: /*.pdf$\n"
           "Allow: /api/public\nSitemap: https://x/s.xml\n")
    r = net.robots_rules(txt)
    ok = lambda p: net.robots_ok(r, p)  # noqa: E731
    assert ok("/coches?page=2") and ok("/lst/cit_arrecife?zipr=200") and ok("/api/public/x") and ok("/a.pdf?x=1")
    assert not ok("/api/v1") and not ok("/lst?zip=1") and not ok("/c.html?cp=2") and not ok("/a.pdf")
    assert not net.robots_ok(net.robots_rules("User-agent: AutoradarBot\nDisallow: /\nUser-agent: *\nAllow: /"), "/x")
    assert net.robots_ok(net.robots_rules("User-agent: *\nDisallow:"), "/x")


OV = ('<div class="itemresultadocoche" id="elemento_grupo11708"><a href="venta-coche/grupo11708"><img src="https://www.orvecame.com/fotos/1.jpg">'
      '<h3>Varias unidades de Fiat 500c Dolcevita 1.0 Hibrid 51Kw</h3><p>Coches segunda mano - Gran Canaria<br />Rojo. junio-2021</p><h4>8.395,00 €</h4></a></div>')
OVD = ('<div id="vendido" class=" pull-left"></div><a name="marca" id="FI" title="Fiat">Fiat</a><a name="modelo" id="500C" title="500C">500C</a>'
       '<span id="preciocantidad">8.395,00 €</span><p class="lead">Color<br><span id="chkcolor"><strong></strong></span>'
       '<span id="chkcoloresgrupo"><strong>Bordeaux<Br></strong></span></p><p class="lead">Motor<br><strong>Híbrido</strong></p>'
       '<p class="lead">Transmisión<br><strong>Manual</strong></p><p class="lead">Potencia<br><strong>70 <span>cv</span></strong></p>'
       '<p class="lead">Fecha matriculación<br><span id="chkfechamatriculacion"><strong>junio 2021</strong></span></p>'
       '<div class="opcion">Android Auto</div><div class="opcion">Asistente salida en cuesta</div>'
       '<div class="alert info_adicional">%s</div><div class="well tarjetaConcesionario"><h3>Cicar Gran Canaria</h3><p>C/X, 3. 35508 - Las Palmas</p></div>'
       "<script>if (('%s' != '0,00') && ('%s' != '')) {}</script>")


def test_orvecame():
    (key, c), = orvecame._CARD.findall(OV)
    r = orvecame.parse_card(key, c, None)
    assert (r["id"], r["price"], r["cash"], r["km"], r["reg"], r["year"], r["island"], r["color"], r["multi"]) == \
        ("ov-grupo11708", 8395, None, None, "06/2021", 2021, "Gran Canaria", "Rojo", True)
    d = orvecame.parse_detail(OVD % ("", "", ""), r)
    assert d["make"] == "Fiat" and d["model"] == "500C" and d["version"] == "Dolcevita 1.0 Hibrid 51Kw" and d["cash"] == 8395
    assert d["carplay"] and d["hill"] and d["hp"] == 70 and d["gear"] == "M" and d["color"] == "Bordeaux" and not d["reserved"]
    assert d["flags"] == ["Ex-Mietwagen (Cicar)"] and d["zip"] == "35508"
    x = orvecame.parse_detail(OVD % ("*Oferta sujeta a financiación + entrega de vehículo", "", ""), r)
    assert x["cond"] and x["trade"] and "cash" not in x
    y = orvecame.parse_detail(OVD % ("", "9.395,00", "9.395,00"), r)
    assert y["cash"] == 9395 and y["cond"]
    r["det"] = d
    e = build._eff(r)
    assert e["cash"] == 8395 and e["make"] == "Fiat" and any("Kilometerstand" in n for n in rules.notes(e))
    assert orvecame._version("Seat IBIZA 5p.IBIZA 1.0 TSI 85KW (115CV) STYLE + 115cv 6v.", "Seat", "Ibiza") == "1.0 TSI 85KW (115CV) STYLE"


def test_dealer_sites():
    o = ocasionplus.parse_item({
        "slug": "renault-captur-intens-tce-con-81922km-2021-m9vjxqab", "type": "CAR", "status": "READY", "brand": "Renault", "model": "Captur",
        "description": {"short": "Renault Captur Intens TCe (100 CV)"}, "dealer": {"city": "Las Palmas de Gran Canaria", "zip": "35008"},
        "price": {"cash": 12450, "withFinancing": 11319}, "images": [{"thumb": "https://i/x"}], "publicationDate": "2026-11-20T00:00:00.000Z",
        "characteristics": {"kms": 82016, "engine": {"cv": 100, "fuel": "Gasolina", "transmission": "MANUAL"},
                            "registrationDate": "2021-01-13T00:00:00.000Z"}})
    assert (o["id"], o["price"], o["cash"], o["cond"], o["km"], o["reg"], o["gear"], o["version"], o["island"], o["listed"]) == \
        ("op-m9vjxqab", 11319, 12450, True, 82016, "01/2021", "M", "Intens TCe (100 CV)", "Gran Canaria", "2026-11-20")
    V = {"id": 9, "brand": "Mitsubishi", "model": "ASX", "version": "160 MPI", "carDealership": "Lanzarote", "carDealershipSlug": "lanzarote",
         "fuel": "Gasolina", "km": 146186, "price": 9990, "cashPrice": 11990, "slug": "mitsubishi-asx_9", "transmission": "Manual", "year": 2018,
         "month": 6, "hp": 117, "seats": 5, "multimedia": ["Apple CarPlay"], "security": ["Asistente de arranque en pendiente"]}
    f = flexicar.parse_item(V, {"lanzarote": {"zipCode": "35500"}})
    assert f["price"] == 9990 and f["cash"] == 11990 and f["island"] == "Lanzarote" and f["reg"] == "06/2018"
    fd = flexicar.parse_detail(V)
    assert fd["carplay"] and fd["hill"] and fd["eq_known"] and fd["seats"] == 5
    a = autosroso.parse_item({"id": "1749-3826341-0", "make": "Citroën", "model": "C3", "version": "PureTech 83", "registrationDate": "2022-11-01",
                              "kilometers": 74000, "pictures": ["https://i/a.jpg"], "prices": {"price": 7490, "financingPrice": 6990},
                              "characteristics": {"power": 82, "transmission": "Manual"}, "consumption": {"fuel": "Gasolina"}},
                             {"/coche/citroen-c3-2022-3826341-0/"})
    assert a["id"] == "ar-3826341" and a["url"].endswith("/coche/citroen-c3-2022-3826341-0/") and a["cash"] == 7490 and a["price"] == 6990
    g = gtcars.parse_item({"id": 5, "nombre": "180 AMG", "potencia": 136, "precio": 21900, "precio_oferta": 19900, "color": "NEGRO", "year": "2018",
                           "kilometros": 79000, "plazas": 5, "url": "/vehiculo/x-5", "marca": {"nombre": "Mercedes-Benz"}, "modelo": {"nombre": "Clase A"},
                           "cambio": {"nombre": "Automático"}, "combustible": {"nombre": "Diesel"}})
    assert g["price"] == 19900 == g["cash"] and g["gear"] == "A" and g["year"] == 2018
    m = motores.parse_item({"id": 7, "marca": {"nombre": "Seat"}, "modelo": {"nombre": "Arona"}, "version": "1.0 TSI", "publicado": 1798654795,
                            "potencia": 110, "kilometros": 51707, "imagen": "https://i/m.jpg", "url": "https://www.motor.es/segunda-mano/anuncio/7",
                            "precio": {"venta": 15985}, "financiacion": {"precio": 14985}, "matriculacion": {"anno": 2023, "mes": 4},
                            "combustible": "Gasolina", "vendedor": {"id": 45431, "poblacion": "Telde"}}, "35")
    assert m["cash"] == 15985 and m["price"] == 14985 and m["seller"] == "Miguel León" and m["island"] == "Gran Canaria" and m["reg"] == "04/2023"


AC = ("<h1 class=\"h2\" data-name=\"Dacia Sandero Stepway&nbsp;1.0 TCe 90CV\"><div class=\"%s headercarsticker\">x</div></h1>"
      "<script>fbq('x',{postal_code: '35660', make: 'Dacia', model: 'Sandero', year: '2022', exterior_color: 'Azul', transmission: 'Manual', fuel_type: 'Gasolina'})</script>"
      "<div class=\"current-price\"> 14 900 € </div><div class=\"car-extra-info\"><p>Vehículo disponible en Fuerteventura</p><p>PRECIO FINANCIADO: 13.900 €</p>"
      "<p>¡NUNCA DE ALQUILER! (NO RENT A CAR)</p></div><div class=\"feature\"><img src=\"k.png\" alt=\"km\" /> <p>20 000 km</p></div>"
      "<img alt=\"kw\" /> <p>90CV</p><ul><li>5 plazas</li></ul>")
DA = ('<script type="application/ld+json">{"@type":"Car","brand":{"name":"VOLKSWAGEN"},"model":"Polo","vehicleConfiguration":"Polo Connect 1.0 TSI DSG7",'
      '"offers":{"price":16490,"availability":"https://schema.org/InStock"},"mileageFromOdometer":{"value":72256},"dateVehicleFirstRegistered":"2024-01-31",'
      '"fuelType":"Gasoline","vehicleTransmission":"https://schema.org/AutomaticTransmission","enginePower":{"value":95}}</script><p>Descuento al financiar</p> -700 €')


def test_page_sites(tmp_path, monkeypatch):
    r = aboutcars.parse_page(AC % "automatic", "https://aboutcars.es/es/cars/dacia-7/")
    assert (r["id"], r["cash"], r["price"], r["km"], r["hp"], r["seats"], r["island"], r["flags"]) == \
        ("ac-dacia-7", 14900, 13900, 20000, 90, 5, "Fuerteventura", [C.RENT_NO])
    assert aboutcars.parse_page(AC % "sold", "https://aboutcars.es/es/cars/x/") is None
    d = domingoalonso.parse_page(DA, "https://domingoalonsoocasion.com/volkswagen/polo-1/")
    assert d["cash"] == 16490 and d["price"] == 15790 and d["version"] == "Connect 1.0 TSI DSG7" and d["reg"] == "01/2024" and d["gear"] == "A"
    # begrenzt je Lauf, Bekanntes bleibt, Verschwundenes fällt heraus
    urls = [f"https://domingoalonsoocasion.com/volkswagen/polo-{i}/" for i in range(5)] + ["https://domingoalonsoocasion.com/yamaha/mt-1/"]
    pages = {}

    class R:
        def __init__(self, t): self.text = t  # noqa: E704

    def get(u, **k):
        pages[u] = pages.get(u, 0) + 1
        return R("".join(f"<loc>{x}</loc>" for x in urls) if u.endswith(".xml") else DA)
    monkeypatch.setattr(domingoalonso, "get", get)
    monkeypatch.setattr(domingoalonso, "PER_RUN", 3)
    monkeypatch.setattr(domingoalonso.C, "PAUSE", 0)
    st = State(tmp_path)
    one = domingoalonso.collect(lambda m: None, st)
    collect.merge(st, "da", one, "2026-12-30T10:00Z")
    two = domingoalonso.collect(lambda m: None, st)
    assert len(one) == 3 and len(two) == 5 and all(x["bulk"] for x in two.values()) and not any("yamaha" in u for u in pages)
    collect.merge(st, "da", two, "2026-12-31T10:00Z")
    n = sum(pages.values())
    gone = urls.pop(0)
    three = domingoalonso.collect(lambda m: None, st)
    assert len(three) == 4 and gone not in [x["url"] for x in three.values()] and sum(pages.values()) == n + 1  # nur die Sitemap


def _car(i, src, km, price, seller, **k):
    r = dict(id=i, src=src, make="Skoda", model="Kamiq", year=2023, km=km, price=price, url="u" + i, seller=seller, first="2026-12-20T10:00Z", **k)
    r["mkey"] = build.mkey(r)
    return r


def test_bundle():
    rows = [_car("as-1", "as", 79046, 17990, "DOMINGO ALONSO OCASIÓN", island="Gran Canaria", seats=5),
            _car("as-2", "as", 79046, 17990, "DOMINGO ALONSO OCASIÓN TENERIFE", island="Teneriffa"),
            _car("da-1", "da", 79046, 17990, "Domingo Alonso Ocasión", cash=18490),
            _car("cc-1", "cc", 79291, 18173, "OcasionPlus", island="Gran Canaria", hist=[["2026-12-20", 19000], ["2026-12-28", 18173]]),
            _car("op-1", "op", 79350, 18173, "OcasionPlus Las Palmas", island="Gran Canaria"),
            _car("as-3", "as", 70000, 15990, "Torino Autocasion", island="Teneriffa"),
            _car("cc-2", "cc", 70000, 15990, "FLEXICAR LANZAROTE", island="Lanzarote")]
    build.dedupe(rows, {"op": "2026-12-30"})
    by = {r["id"]: r for r in rows}
    a = by["as-1"]
    assert by["as-2"]["dup"] == "as-1" and by["da-1"]["dup"] == "as-1" and a["cash"] == 18490 and a["cash_src"] == "Domingo Alonso"
    assert a["isls"] == ["Gran Canaria", "Teneriffa"] and len(a["also"]) == 2
    # anderer Händler, ähnlicher km-Stand → eigenes Auto; gleicher Händler, km leicht verändert → eins, eigene Seite führt
    assert by["cc-1"]["dup"] == "op-1" and not by["op-1"].get("dup") and len(by["op-1"]["hist"]) == 2
    assert not by["as-3"].get("dup") and not by["cc-2"].get("dup")  # runde km, verschiedene Händler
    # auf AutoScout24 weg, auf der Händlerseite noch da → nicht verkauft, Erstfund bleibt
    old = dict(_car("as-9", "as", 51234, 15000, "Domingo Alonso Ocasión"), gone="2026-12-28T10:00Z")
    neu = dict(_car("da-9", "da", 51234, 15000, "Domingo Alonso Ocasión"), first="2026-12-30T10:00Z")
    weg = dict(_car("as-8", "as", 61234, 15000, "Domingo Alonso Ocasión"), gone="2026-12-28T10:00Z")
    build.dedupe([old, neu, weg], {"da": "2026-12-30"})
    assert old["dup"] == "da-9" and neu["first"] == "2026-12-20T10:00Z" and neu["prev"] == ["as-9"] and not weg.get("dup")
    # Sammelangebot auf zwei Inseln → eins
    g = [dict(_car(f"ov-g{i}", "ov", None, 8395, "Orvecame", island=x), multi=True, version="Fiat 500") for i, x in ((1, "Gran Canaria"), (2, "Teneriffa"))]
    build.dedupe(g)
    assert g[1]["dup"] == "ov-g1" and g[0]["isls"] == ["Gran Canaria", "Teneriffa"]


def test_fleets():
    """Ab 4 gleichen Autos eines Monats „vermutlich“; Ausreißer, anderer Motor, Privatverkäufer und „nunca de alquiler“ nicht."""
    now = datetime(2026, 12, 30, tzinfo=timezone.utc)
    mk = lambda i, km, **k: dict(_car(f"as-{i}", "as", km, 15000, "Domingo Alonso Ocasión"), **{"reg": "10/2023", "hp": 110, **k})  # noqa: E731
    rows = [mk(i, 55000 + 1000 * i, hp=109 + i % 2) for i in range(4)] + [mk(7, 9000), mk(8, 56000, rent=-1), mk(9, 57000, rent=2)]
    rows += [dict(mk(10, 58000), seller="Privat", private=True), mk(11, 57000, hp=150), mk(12, 56500, reg="2023")]
    seen = {}
    build.fleets(rows, now, seen)
    assert [r.get("rent") for r in rows] == [1] * 4 + [None, -1, 2, None, None, None] and rows[0]["fleet"] == 8
    rest = [mk(20, 55500), mk(21, 58000)]            # Gruppe fast abverkauft → Markierung bleibt
    build.fleets(rest, now, seen)
    assert [r["rent"] for r in rest] == [1, 1]
    few = [mk(i, 55000, reg="11/2023") for i in range(30, 33)]
    build.fleets(few, now, seen)
    assert not any(r.get("rent") for r in few)
    # ohne Monat: ab 5 gleichen (Ausführung, Baujahr) beim selben Händler; fast neue und andere Händler nicht
    v = dict(reg="2023", version="1.0 TSI Connect")
    own = [mk(i, 48000 + 100 * i, **v) for i in range(80, 85)] + [mk(90, 900, **v), dict(mk(91, 52000, **v), seller="Autos Pepe")]
    build.fleets(own, now, {})
    assert [r.get("rent") for r in own] == [1] * 5 + [None, None] and own[0]["fleet"] == 6
    assert "beim selben Händler" in rules.notes(own[0])[0]
    # Händler, der immer Januar einträgt: Monat zählt nicht
    jan = [dict(mk(i, 50000, reg="01/2022"), seller="LG Automoción") for i in range(50, 56)] + [mk(60, 1, reg="01/2024")] + \
        [mk(61 + i, 1, reg="05/2024") for i in range(9)]
    build.fix_months(jan)
    assert jan[0]["reg"] == "2022" and jan[6]["reg"] == "01/2024"
    e = build._eff(dict(mk(40, 60000), flags=[C.RENT_NO, "Defekt erwähnt"], det={"flags": []}))
    assert e["rent"] == -1 and e["flags"] == ["Defekt erwähnt"]
    assert build._eff(dict(mk(41, 60000), flags=["Ex-Mietwagen (Cicar)"]))["rent"] == 2
    assert build._eff(dict(mk(42, 60000), flags=["Ex-Mietwagen (procedente de alquiler)"]))["rent"] is None  # alte Markierung


def test_rules():
    ok, why = rules.check(dict(autoscout.parse_listing(AS), cash=17000), 2026)
    assert ok, why
    bad = dict(autoscout.parse_listing(AS), model="Kangoo")
    assert not rules.check(bad, 2026)[0]
    s = dict(autoscout.parse_listing(AS), make="Hyundai", model="Tucson", version="1.6 GDi 132")
    assert "sauger" in rules.check(s, 2026)[1]
    p = dict(autoscout.parse_listing(AS), make="Peugeot", model="2008", version="1.2 PureTech 100")
    assert any("PureTech" in n for n in rules.notes(p))
    f = dict(autoscout.parse_listing(AS), make="Ford", model="EcoSport", version="1.0T EcoBoost 92kW (125CV) S&S Active")
    assert any("EcoBoost" in n for n in rules.notes(f)) and not any("EcoBoost" in n for n in rules.notes(dict(f, version="1.0 EcoBoost MHEV")))
    m = dict(autoscout.parse_listing(AS), make="Renault", model="Megane", version="TECH ROAD Energy TCe 97kW (130CV)", year=2019)
    assert any("Ölverbrauch" in n for n in rules.notes(m)) and not any("Ölverbrauch" in n for n in rules.notes(dict(m, version="Intens TCe 103kW")))
    k = dict(autoscout.parse_listing(AS), model="Octavia", make="Skoda")
    assert not rules.check(k, 2026)[0]
    assert rules.check(dict(autoscout.parse_listing(AS), make="Volkswagen", model="Multivan", version="2.0 TDI"), 2026)[0]
    assert "brand" in rules.check(dict(autoscout.parse_listing(AS), make="Ford", model="Puma"), 2026)[1]
    assert rules.check(dict(autoscout.parse_listing(AS), make="Seat", model="Arona", version="1.0 TSI 95", hp=95), 2026)[0]
    assert "age" in rules.check(dict(autoscout.parse_listing(AS), year=2016), 2026)[1]
    c = dict(autoscout.parse_listing(AS), version="1.0 TSI Variant", model="Golf", make="Volkswagen")
    assert "kombi" in rules.check(c, 2026)[1]
    assert rules.fails({"model": "Leon", "version": "Leon ST 1.5 TSI"}) == rules.fails({"model": "308", "version": "SW Allure 1.5 BlueHDi"}) == ["kombi"]
    for m, v in (("Ateca", "1.0 TSI 81kW St&Sp Style"), ("Puma", "1.0 EcoBoost MHEV ST-Line"), ("Focus", "1.0 Ecoboost ST Line"),
                 ("Fabia", "Combi 1.0 TSI"), ("Ibiza", "ST 1.0 EcoTSI")):  # Ausstattung bzw. Kombi unter 4,50 m
        assert not rules.fails({"model": m, "version": v}), m
    assert build._group("GANGA CARS LAS PALMAS") == build._group("Gestican Automóviles") and build._group("Gecko Tenerife") == "gecko"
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
    assert len({s["name"] for s in d["meta"]["sites"]}) == len(d["meta"]["sites"])
