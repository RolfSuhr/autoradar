"""Offline-Test mit nachgebauten Portaldaten: Parser, Zusammenführen, Bewertung, Webseite."""
import json, random, subprocess, sys
from pathlib import Path
from autoradar import autoscout, wallapop, rules, collect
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
    assert w["km"] == 45000 and w["hp"] == 110 and w["carplay"] and wallapop._on_gc(w)
    assert not wallapop._on_gc(dict(w, lat=28.46, lon=-16.25))  # Teneriffa


def test_rules():
    ok, why = rules.check(dict(autoscout.parse_listing(AS), cash=17000), 2026)
    assert ok, why
    bad = dict(autoscout.parse_listing(AS), model="Kangoo")
    assert not rules.check(bad, 2026)[0]
    s = dict(autoscout.parse_listing(AS), make="Hyundai", model="Tucson", version="1.6 GDi 132")
    assert "Saugmotor" in rules.check(s, 2026)[1]
    p = dict(autoscout.parse_listing(AS), make="Peugeot", model="2008", version="1.2 PureTech 100")
    assert any("PureTech" in n for n in rules.notes(p))
    k = dict(autoscout.parse_listing(AS), model="Octavia", make="Skoda")
    assert not rules.check(k, 2026)[0]
    assert rules.check(dict(autoscout.parse_listing(AS), make="Volkswagen", model="Multivan", version="2.0 TDI"), 2026)[0]
    assert "andere Marke" in rules.check(dict(autoscout.parse_listing(AS), make="Ford", model="Puma"), 2026)[1]
    assert rules.check(dict(autoscout.parse_listing(AS), make="Seat", model="Arona", version="1.0 TSI 95", hp=95), 2026)[0]
    assert "10 Jahre oder älter" in rules.check(dict(autoscout.parse_listing(AS), year=2016), 2026)[1]
    c = dict(autoscout.parse_listing(AS), version="1.0 TSI Variant", model="Golf", make="Volkswagen")
    assert any("Kombi" in w for w in rules.check(c, 2026)[1])


def test_pipeline(tmp_path):
    st = State(tmp_path)
    random.seed(1)
    fresh = {}
    for i in range(30):  # Markt für die Regression
        y = random.choice([2019, 2020, 2021, 2022, 2023])
        km = random.randint(20, 120) * 1000
        r = autoscout.parse_listing(AS)
        r.update(id=f"as-{i}", price=int(22000 - (2026 - y) * 1200 - km * 0.04), year=y, km=km)
        fresh[r["id"]] = r
    n, c, g = collect.merge(st, "as", fresh, "2026-12-01T10:00Z")
    assert n == 30 and c == 0 and g == 0
    fresh2 = {k: dict(v) for k, v in list(fresh.items())[:29]}
    fresh2["as-0"]["price"] -= 500
    n, c, g = collect.merge(st, "as", fresh2, "2026-12-02T10:00Z")
    assert (n, c, g) == (0, 1, 1) and len(st.items["as-0"]["hist"]) == 2
    w = wallapop.parse_item(WP)
    collect.merge(st, "wp", {w["id"]: w}, "2026-12-02T10:00Z")
    st.items["as-1"]["det"] = autoscout.parse_detail(DET, st.items["as-1"]["price"])
    st.status["run"] = "2026-12-02T10:00Z"
    st.save()
    out = tmp_path / "_site"
    subprocess.run([sys.executable, "-m", "autoradar.build", "--store", str(tmp_path), "--out", str(out)], check=True,
                   cwd=Path(__file__).resolve().parent.parent)
    d = json.loads((out / "data" / "listings.json").read_text())
    assert d["meta"]["active"] == 30 and (out / "index.html").exists()
    x0 = next(x for x in d["items"] if x["id"] == "as-0")
    assert x0["drop"] == 500 and x0["exp"] and x0["score"] is not None
    assert any(x["gone"] for x in d["items"])
    assert any(s["name"] == "coches.net" for s in d["meta"]["sites"]) and "probe" not in d["meta"]["status"]
