import csv
from pathlib import Path


def ucitaj_stavke(putanja):
    """Čita CSV i vraća listu ispravnih stavki i broj preskočenih redova."""
    stavke = []
    preskoceno = 0
    with open(putanja, encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        for broj_reda, red in enumerate(reader, start=2):
            try:
                kolicina = int(red["quantity"])
                cena = float(red["unit_price"])
            except ValueError:
                print(f"Upozorenje: red {broj_reda} preskočen "
                      f"(quantity={red['quantity']!r}, unit_price={red['unit_price']!r})")
                preskoceno = preskoceno + 1
                continue
            red["quantity"] = kolicina
            red["unit_price"] = cena
            stavke.append(red)
    return stavke, preskoceno


def ukupan_prihod(stavke):
    ukupno = 0
    for s in stavke:
        if s["status"] == "cancelled":
            continue
        ukupno = ukupno + s["quantity"] * s["unit_price"]
    return ukupno


def prihod_po_kategoriji(stavke):
    po_kategoriji = {}
    for s in stavke:
        if s["status"] == "cancelled":
            continue
        iznos = s["quantity"] * s["unit_price"]
        kategorija = s["category"]
        po_kategoriji[kategorija] = po_kategoriji.get(kategorija, 0) + iznos
    return po_kategoriji


def porudzbine_po_statusu(stavke):
    po_statusu = {}
    for s in stavke:
        status = s["status"]
        if status not in po_statusu:
            po_statusu[status] = set()
        po_statusu[status].add(s["order_id"])

    broj_po_statusu = {}
    for status, ids in po_statusu.items():
        broj_po_statusu[status] = len(ids)
    return broj_po_statusu


if __name__ == "__main__":
    stavke, preskoceno = ucitaj_stavke(Path("porudzbine.csv"))
    print(f"Učitano stavki: {len(stavke)}, preskočeno: {preskoceno}")
    print(f"Ukupan prihod (bez otkazanih): {ukupan_prihod(stavke):,.2f}")

    print("Prihod po kategoriji:")
    po_kategoriji = prihod_po_kategoriji(stavke)
    for kategorija, iznos in sorted(po_kategoriji.items(), key=lambda par: par[1], reverse=True):
        print(f"  {kategorija:<12} {iznos:>14,.2f}")

    print("Porudžbine po statusu:", porudzbine_po_statusu(stavke))