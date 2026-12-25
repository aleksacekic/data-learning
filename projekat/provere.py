"""Provere za projekat, korak 2. Pokreni posle svakog koraka:  python provere.py

Koraci 1-4 rade bez interneta i bez baze. Korak 5 piše u bazu football, ali na kraju
uradi ROLLBACK, pa iza njega ne ostaje ništa. Korak 6 gleda šta je upisao extract_load.py.
Ovaj fajl ne menjaš.
"""
import re
import sys
import tempfile
import types
from pathlib import Path

import pandas as pd

sys.stdout.reconfigure(encoding="utf-8")
import extract_load as el

IZVOR = Path(el.__file__).read_text(encoding="utf-8")
ZAGLAVLJE = "Div,Date,Time,HomeTeam,AwayTeam,FTHG,FTAG,FTR,HTHG,HTAG,HTR,Referee,HS,AS,HST,AST,HF,AF,HC,AC,HY,AY,HR,AR"
STARO = ZAGLAVLJE.replace("Time,", "")                              # 1617: nema Time
NOVO = ZAGLAVLJE.replace("Referee,", "Referee,HxG,AxG,")            # 2627: dve nove kolone u sredini
STAT = "10,8,5,3,9,9,4,4,1,2,0,0"
ima_gresaka = False


class Stop(Exception):
    pass


def proveri(opis, uslov):
    global ima_gresaka
    try:
        ok, detalj = bool(uslov()), ""
    except Exception as e:
        ok, detalj = False, f" -> {type(e).__name__}: {str(e).splitlines()[0] if str(e) else ''}"
        if "___" in str(e):
            detalj = " -> još ima ___ u ovom koraku"
    print("  ✅" if ok else "  ❌", opis + detalj)
    ima_gresaka |= not ok
    return ok


def korak(naslov, funkcija):
    global ima_gresaka
    print(f"\n{naslov}")
    ima_gresaka = False
    funkcija()
    if ima_gresaka:
        print("\nStani ovde, popravi ovaj korak, pa pokreni provere ponovo.")
        raise Stop


def csv_deo(zaglavlje, *redovi):
    """Mali fajl u memoriji, učitan isto kao pravi: sve je tekst."""
    from io import StringIO
    return pd.read_csv(StringIO("\n".join([zaglavlje, *redovi])), dtype=str)


def k1():
    pozivi = []

    def lazni_get(url, **kw):
        pozivi.append((url, kw))
        status = 404 if "9999" in url else 200

        def raise_for_status():
            if status != 200:
                raise el.requests.HTTPError("404 Not Found")
        return types.SimpleNamespace(content=f"{ZAGLAVLJE}\n{len(pozivi)}".encode(), status_code=status,
                                     raise_for_status=raise_for_status)

    pravi_get, pravi_raw = el.requests.get, el.RAW
    with tempfile.TemporaryDirectory() as tmp:
        el.requests.get, el.RAW = lazni_get, Path(tmp) / "raw"
        try:
            proveri("fajl je snimljen u data/raw", lambda: el.preuzmi("2425").read_bytes().startswith(b"Div,"))

            def drugi_put(sezona):
                el.preuzmi(sezona)
                pre = len(pozivi)
                el.preuzmi(sezona)
                return len(pozivi) - pre
            proveri("završena sezona se drugi put NE skida", lambda: drugi_put("2425") == 0)
            proveri("tekuća sezona se skida svaki put", lambda: drugi_put(el.TEKUCA) == 1)

            def greska_404():
                try:
                    el.preuzmi("9999")
                except el.requests.HTTPError:
                    return not (el.RAW / "E0_9999.csv").exists()
                return False
            proveri("404 zaustavi posao i ne ostavi pokvaren fajl", greska_404)
        finally:
            el.requests.get, el.RAW = pravi_get, pravi_raw


def k2():
    with tempfile.TemporaryDirectory() as tmp:
        f = Path(tmp) / "f.csv"
        redovi = [f"E0,15/08/2025,20:00,Tim{i},Gost{i},1,0,H,0,0,D,A Taylor,{STAT}" for i in range(250)]
        f.write_text("\ufeff" + "\n".join([ZAGLAVLJE, *redovi]), encoding="utf-8")
        proveri("ovo je generator", lambda: isinstance(el.citaj_u_delovima(f), types.GeneratorType))
        proveri("250 redova stigne kao 100 + 100 + 50", lambda: [len(d) for d in el.citaj_u_delovima(f)] == [100, 100, 50])
        proveri("veličina dela može da se promeni", lambda: len(list(el.citaj_u_delovima(f, 50))) == 5)
        proveri("prva kolona je Div, bez skrivenih znakova", lambda: next(iter(list(el.citaj_u_delovima(f)))).columns[0] == "Div")


def k3():
    stari = csv_deo(STARO, f"E0,13/08/16,Burnley,Swansea,0,1,A,0,0,D,J Moss,{STAT}", f"E0,05/02/17,Hull,Everton,2,0,H,1,0,H,J Moss,{STAT}")
    novi = csv_deo(NOVO, f"E0,05/09/2026,20:00, Arsenal,Coventry ,3,0,H,2,0,H,T Bramall ,1.88,0.2,{STAT}",
                   "," * NOVO.count(","),
                   f"E0,12/09/2026,15:00,Hull,Everton,,,,,,,,,,{STAT}")
    proveri("vraća dve tabele: dobre i loše", lambda: len(el.ocisti(novi, "2627")) == 2)
    proveri("1 dobar red, 1 loš (bez rezultata), prazan red preskočen", lambda: [len(x) for x in el.ocisti(novi, "2627")] == [1, 1])
    proveri("nazivi timova su bez razmaka", lambda: el.ocisti(novi, "2627")[0].iloc[0][["home_team", "away_team"]].tolist() == ["Arsenal", "Coventry"])
    proveri("05/09/2026 je 5. septembar", lambda: el.ocisti(novi, "2627")[0]["match_date"].iloc[0] == pd.Timestamp("2026-09-05"))
    proveri("13/08/16 je 13. avgust 2016.", lambda: el.ocisti(stari, "1617")[0]["match_date"].iloc[0] == pd.Timestamp("2016-08-13"))
    proveri("šutevi su tačni i kad se kolone pomere", lambda: int(el.ocisti(novi, "2627")[0]["home_shots"].iloc[0]) == 10)
    proveri("sezona 1617 nema Time, pa je vreme prazno", lambda: el.ocisti(stari, "1617")[0]["match_time"].isna().all() and len(el.ocisti(stari, "1617")[0]) == 2)
    proveri("sezona piše 2016/17", lambda: set(el.ocisti(stari, "1617")[0]["season"]) == {"2016/17"})


def dobar_deo():
    red = "E0,{},20:00,{},{},{},{},{},0,0,D,A Taylor," + STAT
    return el.ocisti(csv_deo(ZAGLAVLJE, red.format("15/08/2025", "Liverpool", "Bournemouth", 4, 2, "H"),
                             red.format("16/08/2025", "Aston Villa", "Newcastle", 0, 0, "D")), "2526")[0]


def k4():
    if '"___", "___", "___"' in IZVOR:
        proveri("KLJUC je popunjen (nalazi se na početku koraka 5, a treba ti već ovde)", lambda: False)
        return
    d = dobar_deo()
    proveri("dobri podaci prolaze", lambda: el.proveri(d) is None)

    def pada(los, naziv):
        try:
            el.proveri(los)
        except ValueError as e:
            return naziv in str(e)
        return False
    proveri("hvata: ista utakmica dvaput", lambda: pada(pd.concat([d, d.head(1)]), "ponavlja"))
    proveri("hvata: tim igra sam protiv sebe", lambda: pada(d.assign(away_team=d["home_team"]), "različiti"))
    proveri("hvata: rezultat se ne slaže sa golovima", lambda: pada(d.assign(result="A"), "slaže"))
    proveri("hvata: datum iz druge sezone", lambda: pada(d.assign(match_date=pd.Timestamp("2025-03-08")), "datum"))


def povezi():
    if not (el.FOLDER / ".env").exists():
        print("  ❌ nema .env fajla u folderu projekat (kopiraj ga iz lekcija_2.4)")
        raise Stop
    try:
        return el.konekcija()
    except Exception as e:
        print("  ❌ ne mogu da se povežem na bazu:", str(e).splitlines()[0])
        raise Stop


def k5():
    conn = povezi()
    try:
        kolone = [r[0] for r in conn.execute("""
            SELECT column_name FROM information_schema.columns
            WHERE table_schema = 'staging' AND table_name = 'matches'""")]
        if kolone and not {"season", "home_team", "ft_home_goals"} <= set(kolone):
            print("  ❌ u bazi već postoji staging.matches sa drugim kolonama. Javi mi pre nego što je obrišeš.")
            raise Stop

        def koliko(uslov="true"):
            return conn.execute(f"SELECT COUNT(*) FROM staging.matches WHERE {uslov}").fetchone()[0]

        # sve ispod je u jednoj transakciji koju na kraju poništavamo
        conn.execute("DROP TABLE IF EXISTS staging.matches")
        if not proveri("tabela se pravi", lambda: conn.execute(el.TABELA) is not None):
            return
        d = dobar_deo()
        d["referee"] = [None, "A Taylor"]
        if not proveri("dva reda su upisana", lambda: el.upisi(conn, d) is None and koliko() == 2):
            return
        proveri("prazan sudija je NULL u bazi", lambda: koliko("referee IS NULL") == 1)
        proveri("drugo pokretanje ne pravi duplikate", lambda: el.upisi(conn, d) is None and koliko() == 2)
        odlozena = d.head(1).assign(match_date=pd.Timestamp("2026-02-03"), ft_home_goals=5)
        proveri("odložena utakmica: isti red, novi datum i rezultat",
                lambda: el.upisi(conn, odlozena) is None and koliko() == 2 and koliko("match_date = '2026-02-03' AND ft_home_goals = 5") == 1)
    finally:
        conn.rollback()
        conn.close()


def k6():
    if re.search(r"#   5\. ako losi.*\n\s+___", IZVOR):
        proveri("petlja u ucitaj_sezonu je popunjena", lambda: False)
        return
    with povezi() as conn:
        if conn.execute("SELECT to_regclass('staging.matches')").fetchone()[0] is None:
            print("  ⏳ sve je spremno: pokreni  python extract_load.py  pa ponovo  python provere.py")
            raise Stop

        def upit(sql):
            return conn.execute(sql).fetchall()
        zavrsene = [f"20{s[:2]}/{s[2:]}" for s in el.SEZONE if s != el.TEKUCA]
        po_sezoni = dict(upit("SELECT season, COUNT(*) FROM staging.matches GROUP BY season ORDER BY season"))
        print("  Utakmica po sezoni:", po_sezoni)
        proveri("svaka završena sezona ima 380 utakmica", lambda: all(po_sezoni.get(s) == 380 for s in zavrsene))
        proveri("tekuća sezona ima bar jednu utakmicu", lambda: 0 < po_sezoni.get(f"20{el.TEKUCA[:2]}/{el.TEKUCA[2:]}", 0) <= 380)
        proveri("20 timova po sezoni", lambda: all(n == 20 for _, n in upit(
            "SELECT season, COUNT(DISTINCT home_team) FROM staging.matches GROUP BY season")))
        proveri("svaki tim ima 19 domaćih utakmica u završenoj sezoni", lambda: not upit(
            f"SELECT 1 FROM staging.matches WHERE season <> '20{el.TEKUCA[:2]}/{el.TEKUCA[2:]}' GROUP BY season, home_team HAVING COUNT(*) <> 19"))
        proveri("nema utakmica u junu i julu (dan i mesec nisu zamenjeni)", lambda: not upit(
            "SELECT 1 FROM staging.matches WHERE date_part('month', match_date) IN (6, 7)"))

        if conn.execute("SELECT to_regclass('staging.raw_matches')").fetchone()[0]:
            try:
                staro = upit("""SELECT COUNT(*), SUM(fthg::int + ftag::int)
                                FROM (SELECT DISTINCT date, hometeam, awayteam, fthg, ftag FROM staging.raw_matches) t""")[0]
                novo = upit("SELECT COUNT(*), SUM(ft_home_goals + ft_away_goals) FROM staging.matches WHERE season = '2025/26'")[0]
                proveri(f"2025/26 se slaže sa korakom 1 (utakmica, golova): {tuple(map(int, staro))} = {tuple(map(int, novo))}", lambda: staro == novo)
            except Exception as e:
                print("  (preskačem poređenje sa korakom 1:", str(e).splitlines()[0] + ")")


try:
    korak("Korak 1: preuzmi", k1)
    korak("Korak 2: citaj_u_delovima", k2)
    korak("Korak 3: ocisti", k3)
    korak("Korak 4: proveri", k4)
    korak("Korak 5: tabela i upisi", k5)
    korak("Korak 6: ceo posao", k6)
    print("\n🎉 Sve prolazi. Pokreni extract_load.py još jednom, pa ponovo ove provere: brojevi moraju da ostanu isti.")
except Stop:
    sys.exit(1)
