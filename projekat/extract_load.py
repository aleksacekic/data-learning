"""
Projekat "football", korak 2: extract_load.py

Preuzme CSV fajlove više sezona Premier lige, očisti ih i upiše u staging.matches.

    sajt (CSV)  ->  data/raw (sirovo)  ->  Pandas, deo po deo  ->  staging.matches

Pokretanje:   python extract_load.py
Provere:      python provere.py        (posle svakog koraka)
Mesta za popunjavanje su označena sa ___
Skripta sme da se pokrene koliko god puta hoćeš: uvek ostavi isto, tačno stanje.
"""
import logging
import os
from pathlib import Path

import numpy as np
import pandas as pd
import psycopg
import requests
from dotenv import load_dotenv

FOLDER = Path(__file__).parent
RAW = FOLDER / "data" / "raw"                # sirovi fajlovi, tačno kako su stigli
ODBACENI = FOLDER / "data" / "odbaceni"      # redovi koje nismo mogli da upišemo

URL = "https://football-data.co.uk/mmz4281/{sezona}/E0.csv"      # E0 = Premier liga
SEZONE = ["1617", "2324", "2425", "2526", "2627"]                # "2526" = sezona 2025/26
TEKUCA = "2627"                                                  # još traje, fajl se menja posle svakog kola

# ime u CSV-u -> ime kolone u našoj tabeli
KOLONE = {
    "Date": "match_date", "Time": "match_time",
    "HomeTeam": "home_team", "AwayTeam": "away_team",
    "FTHG": "ft_home_goals", "FTAG": "ft_away_goals", "FTR": "result",
    "HTHG": "ht_home_goals", "HTAG": "ht_away_goals",
    "Referee": "referee",
    "HS": "home_shots", "AS": "away_shots",
    "HST": "home_shots_on_target", "AST": "away_shots_on_target",
    "HY": "home_yellow", "AY": "away_yellow", "HR": "home_red", "AR": "away_red",
}
TEKST = ["home_team", "away_team", "result", "referee"]
BROJEVI = [k for k in KOLONE.values() if k not in TEKST + ["match_date", "match_time"]]
OBAVEZNE = ["match_date", "home_team", "away_team", "ft_home_goals", "ft_away_goals", "result"]

load_dotenv(FOLDER / ".env")
log = logging.getLogger("extract_load")


def konekcija():
    """Ista .env podešavanja kao u lekciji 2.6 (baza football)."""
    return psycopg.connect(
        host=os.environ["DB_HOST"], port=os.environ["DB_PORT"], dbname=os.environ["DB_NAME"],
        user=os.environ["DB_USER"], password=os.environ["DB_PASSWORD"],
    )


# ---------------------------------------------------------------- KORAK 1: EXTRACT
def preuzmi(sezona):
    """Skine CSV jedne sezone u data/raw i vrati putanju do fajla.

    Završena sezona se više ne menja, pa se skida samo prvi put.
    Tekuća sezona se skida svaki put.
    """
    putanja = RAW / f"E0_{sezona}.csv"
    if putanja.exists() and ___:           # kad smemo da preskočimo preuzimanje?
        return putanja

    r = requests.get(URL.format(sezona=sezona), timeout=30)
    ___                                           # 404 ili 500 mora da zaustavi posao (lekcija 2.7)

    RAW.mkdir(parents=True, exist_ok=True)
    putanja.write_bytes(r.content)                # bajtovi, bez ikakve izmene
    return putanja


# ---------------------------------------------------------------- KORAK 2: GENERATOR
def citaj_u_delovima(putanja, velicina=100):
    """Generator: daje fajl kao niz malih DataFrame-ova, nikad ceo odjednom."""
    with pd.read_csv(putanja, dtype=str, encoding="utf-8-sig", ___=velicina) as delovi:
        for deo in delovi:
            ___                                   # predaj deo i stani (nije return)


# ---------------------------------------------------------------- KORAK 3: TRANSFORM
def ocisti(deo, sezona):
    """Vrati (dobri, losi). Kolone uzima po IMENU, jer im se mesto menja od sezone do sezone."""
    df = deo.dropna(how="all")

    # reindex: uzmi samo ove kolone; koje nema u fajlu, napravi je praznu (1617 nema Time)
    df = df.reindex(columns=list(KOLONE)).rename(columns=KOLONE)
    df.insert(0, "season", f"20{sezona[:2]}/{sezona[2:]}")           # "2526" -> "2025/26"

    for kolona in TEKST:
        df[kolona] = df[kolona].___                         # skini razmake sa krajeva

    # sezona 1617 piše 13/08/16, a novije 13/08/2016
    cetiri = pd.to_datetime(df["match_date"], format="___", errors="coerce")
    dve = pd.to_datetime(df["match_date"], format="___", errors="coerce")
    df["match_date"] = ___                                     # spoji ta dva pokušaja

    for kolona in BROJEVI:
        df[kolona] = pd.to_numeric(df[kolona], errors="coerce").astype("Int64")

    lose = ___                         # True ako je bar jedna obavezna kolona prazna
    return df[~lose].copy(), df[lose].copy()


# ---------------------------------------------------------------- KORAK 4: PROVERE
def proveri(df):
    """Zaustavi posao ako podaci nemaju smisla. Zove se pre upisa."""
    if df.empty:
        return
    domaci, gosti = df["ft_home_goals"].astype(int), df["ft_away_goals"].astype(int)
    ocekivano = np.select([domaci > gosti, domaci < gosti], ["H", "A"], default="D")
    pocetak = pd.Timestamp(int(df["season"].iloc[0][:4]), 7, 1)      # sezona traje od 1. jula...
    kraj = pocetak + pd.DateOffset(years=1)                          # ...do sledećeg 1. jula

    provere = {
        "utakmica se ne ponavlja": ___,
        "domaćin i gost su različiti": ___,
        "rezultat se slaže sa golovima": (df["result"] == ocekivano).all(),
        "datum je u svojoj sezoni": ___,
    }
    pale = [naziv for naziv, ok in provere.items() if not ok]
    if pale:
        raise ValueError(f"Provere pale: {pale}")


# ---------------------------------------------------------------- KORAK 5: LOAD
KLJUC = ["___", "___", "___"]        # po čemu znaš da je to ista utakmica? (use-case 3 iz beleški 2.7)

TABELA = f"""
    CREATE SCHEMA IF NOT EXISTS staging;
    CREATE TABLE IF NOT EXISTS staging.matches (
        season                TEXT      NOT NULL,
        match_date            DATE      NOT NULL,
        match_time            TIME,
        home_team             TEXT      NOT NULL,
        away_team             TEXT      NOT NULL,
        ft_home_goals         SMALLINT  NOT NULL CHECK (ft_home_goals >= 0),
        ft_away_goals         SMALLINT  NOT NULL CHECK (ft_away_goals >= 0),
        result                TEXT      NOT NULL CHECK (result IN ('H', 'D', 'A')),
        ht_home_goals         SMALLINT,
        ht_away_goals         SMALLINT,
        referee               TEXT,
        home_shots            SMALLINT,
        away_shots            SMALLINT,
        home_shots_on_target  SMALLINT,
        away_shots_on_target  SMALLINT,
        home_yellow           SMALLINT,
        away_yellow           SMALLINT,
        home_red              SMALLINT,
        away_red              SMALLINT,
        loaded_at             TIMESTAMPTZ NOT NULL DEFAULT now(),
        PRIMARY KEY ({", ".join(KLJUC)})
    );
"""

# Isti upsert kao u 2.7, samo što imena kolona ne kucamo tri puta.
# Imena su iz našeg koda, pa smeju u f-string. VREDNOSTI i dalje idu kao parametri: %(ime)s
SVE = ["season", *KOLONE.values()]
OSVEZI = [f"{k} = EXCLUDED.{k}" for k in SVE if k not in KLJUC]
UPSERT = f"""
    INSERT INTO staging.matches ({", ".join(SVE)})
    VALUES ({", ".join(f"%({k})s" for k in SVE)})
    ON CONFLICT ({", ".join(KLJUC)}) DO ___ SET
        {", ".join(OSVEZI)},
        loaded_at = now()
"""


def upisi(conn, df):
    """Upiše jedan deo. COMMIT ovde ne radimo: o transakciji odlučuje onaj ko otvori konekciju."""
    df = df.astype(object).where(df.notna(), None)       # NaN -> None, jer baza samo None čita kao NULL
    with conn.cursor() as cur:
        ___                                              # isti upit za svaki red (lekcija 2.7)


# ---------------------------------------------------------------- KORAK 6: SVE ZAJEDNO
def ucitaj_sezonu(sezona):
    """Jedna sezona = jedna transakcija: upiše se cela ili nimalo. Vrati (broj dobrih, broj loših)."""
    putanja = preuzmi(sezona)
    dobrih, odbaceni = 0, []

    with konekcija() as conn:
        for deo in citaj_u_delovima(putanja):
            # Napiši 5 koraka, redom:
            #   1. očisti deo (vraća dobri i losi)
            #   2. proveri dobre
            #   3. upiši dobre
            #   4. uvećaj brojač dobrih
            #   5. ako losi nije prazan, dodaj ga u listu odbaceni
            ___

    if odbaceni:                                          # loši redovi ne nestaju bez traga
        ODBACENI.mkdir(parents=True, exist_ok=True)
        pd.concat(odbaceni).to_csv(ODBACENI / f"E0_{sezona}.csv", index=False)
    return dobrih, sum(len(d) for d in odbaceni)


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    with konekcija() as conn:
        conn.execute(TABELA)

    for sezona in SEZONE:
        dobrih, losih = ucitaj_sezonu(sezona)
        log.info("sezona %s: upisano %d, odbačeno %d", sezona, dobrih, losih)


if __name__ == "__main__":
    main()
