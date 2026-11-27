#!/usr/bin/env python3
"""Cercaserie: cerca video d'epoca (serie TV, film, documentari, cartoni,
cinegiornali...) negli archivi pubblici, solo fonti legali.

Interroga direttamente i database degli archivi (non i motori di ricerca):
  - Internet Archive (advancedsearch + elenco dei file video di ogni elemento)
  - Europeana (cataloghi delle TV e cineteche pubbliche europee)
  - Wikimedia Commons (video con diritti verificati dalla comunità)
  - Library of Congress (video visibili online e schede di catalogo)

Per ogni risultato indica lo stato dei diritti:
  LIBERO         marcato pubblico dominio e anteriore al 1964 (negli USA le
                 opere 1964-1977 hanno il rinnovo automatico del copyright,
                 quelle dal 1978 sono protette senza bisogno di rinnovo)
  DA VERIFICARE  marcato pubblico dominio, ma anno mancante o successivo:
                 può essere libero, va controllato
  IN ARCHIVIO    protetto, ma visibile gratis sul sito ufficiale dell'archivio
Su Internet Archive la licenza la dichiara chi carica. Vengono quindi esclusi
(se ne riporta solo il numero) gli elementi senza licenza e quelli con una
licenza Creative Commons autodichiarata fuori dalle collezioni curate:
sono spesso copie non autorizzate di serie protette.

Uso:
  python3 cercaserie.py "mary tyler moore"
  python3 cercaserie.py "dick van dyke" --max 50 --file-video
Solo libreria standard di Python 3.
"""
import argparse
import datetime
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

UA = "cercaserie/1.0 (personal research script; python-urllib)"
EUROPEANA_KEY = os.environ.get("EUROPEANA_KEY", "api2demo")  # chiave demo pubblica
VIDEO_EXT = (".mp4", ".ogv", ".webm", ".mkv", ".avi", ".mpeg", ".mpg", ".m4v")


def get_json(url, timeout=60, tentativi=4):
    """GET JSON; se il server chiede di rallentare (429/503) aspetta e riprova."""
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
    for n in range(tentativi):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code not in (429, 503) or n == tentativi - 1:
                raise
            attesa = e.headers.get("Retry-After")
            time.sleep(int(attesa) if attesa and attesa.isdigit() else 5 * 2 ** n)


def parole_di(testo):
    """Parole significative di un termine: più di 2 lettere, oppure numeri (es. "24")."""
    return [w for w in re.findall(r"\w+", (testo or "").lower()) if len(w) > 2 or w.isdigit()]


def first(v):
    if isinstance(v, list):
        return v[0] if v else None
    return v


def classifica_licenza(url):
    """Restituisce (categoria, etichetta) a partire da un URL di licenza/diritti."""
    u = (url or "").lower()
    if not u:
        return None, "nessuna licenza dichiarata"
    if "publicdomain" in u or "/pdm" in u or "/noc-" in u or "cc0" in u:
        return "LIBERO", "pubblico dominio"
    if "creativecommons.org/licenses" in u:
        m = re.search(r"licenses/([a-z\-]+)/", u)
        return "LIBERO", "Creative Commons " + (m.group(1).upper() if m else "")
    if "rightsstatements.org" in u:
        if "inc-edu" in u:
            return "IN ARCHIVIO", "protetto, visione per uso educativo"
        if "inc" in u:
            return "IN ARCHIVIO", "protetto, visione sul sito dell'archivio"
        return "IN ARCHIVIO", "diritti da verificare sul sito dell'archivio"
    return "IN ARCHIVIO", url


# ---------------------------------------------------------------- Internet Archive

def ia_cerca(termine, massimo, contesto=None):
    t = termine.replace('"', "")
    query = (f'mediatype:movies AND (title:("{t}") OR subject:("{t}") '
             f'OR description:("{t}") OR creator:("{t}"))')
    if contesto:
        c = contesto.replace('"', "")
        query += f' AND (title:("{c}") OR subject:("{c}") OR description:("{c}") OR creator:("{c}"))'

    params = [("q", query), ("rows", str(massimo)), ("output", "json"),
              ("sort[]", "downloads desc")]
    for f in ("identifier", "title", "year", "date", "downloads", "licenseurl",
              "collection", "language"):
        params.append(("fl[]", f))
    url = "https://archive.org/advancedsearch.php?" + urllib.parse.urlencode(params)
    resp = get_json(url)["response"]
    tot = resp["numFound"]

    risultati, esclusi = [], 0
    for d in resp["docs"]:
        cat, etichetta = classifica_licenza(d.get("licenseurl"))
        coll = d.get("collection") or []
        coll = coll if isinstance(coll, list) else [coll]
        titolo = str(first(d.get("title")) or d["identifier"])
        anno = anno_di(d, titolo)
        curata = any(c in COLLEZIONI_CURATE for c in coll)
        if cat is None or (etichetta.startswith("Creative") and not curata):
            esclusi += 1
            continue
        if etichetta == "pubblico dominio" and not curata and not (anno and int(anno) < 1964):
            cat = "DA VERIFICARE"
            etichetta = ("marcato pubblico dominio, anno " + (anno or "sconosciuto")
                         + ": controllare")
        risultati.append({
            "fonte": "Internet Archive",
            "categoria": cat,
            "diritti": etichetta,
            "titolo": titolo,
            "anno": anno,
            "fornitore": ", ".join(c for c in coll if not c.startswith("fav-"))[:80],
            "link": f"https://archive.org/details/{d['identifier']}",
            "id": d["identifier"],
            "popolarita": d.get("downloads", 0),
            "video": [],
        })
    return risultati, tot, len(resp["docs"]), esclusi


# collezioni curate da istituzioni (non caricamenti liberi degli utenti)
COLLEZIONI_CURATE = {"prelinger", "ephemera", "educationalfilms", "library_of_congress",
                     "usfederalgovernmentfilms", "nasa", "fedflix", "pbs"}


def anno_di(d, titolo):
    for v in (first(d.get("year")), (first(d.get("date")) or "")[:4]):
        if v and str(v).isdigit():
            return str(v)
    m = re.search(r"\b(19[2-9]\d|20[0-2]\d)\b", titolo)
    return m.group(1) if m else ""


def ia_file_video(identifier, limite=40):
    """Scende dentro l'elemento e restituisce i link diretti ai file video."""
    m = get_json(f"https://archive.org/metadata/{identifier}")
    nomi = [f["name"] for f in m.get("files", [])
            if f["name"].lower().endswith(VIDEO_EXT) and f.get("source") == "original"]
    if not nomi:  # alcuni elementi hanno solo derivati
        nomi = [f["name"] for f in m.get("files", []) if f["name"].lower().endswith(VIDEO_EXT)]
    return [(n, f"https://archive.org/download/{identifier}/{urllib.parse.quote(n)}")
            for n in sorted(nomi)[:limite]]


# ---------------------------------------------------------------- Europeana

def eu_cerca(termine, massimo, contesto=None):
    q = f'"{termine}"' + (f' AND "{contesto}"' if contesto else "")
    params = [("wskey", EUROPEANA_KEY), ("query", q), ("rows", str(min(massimo, 100))),
              ("qf", "TYPE:VIDEO"), ("profile", "rich")]
    d = get_json("https://api.europeana.eu/record/v2/search.json?" + urllib.parse.urlencode(params))
    risultati = []
    for i in d.get("items", []):
        cat, etichetta = classifica_licenza(first(i.get("rights")))
        titoli = i.get("title") or ["(senza titolo)"]
        link = first(i.get("edmIsShownAt")) or (i.get("guid") or "").split("?")[0]
        risultati.append({
            "fonte": "Europeana",
            "categoria": cat or "IN ARCHIVIO",
            "diritti": etichetta,
            "titolo": titoli[0],
            "anno": first(i.get("year")) or "",
            "fornitore": first(i.get("dataProvider")) or "",
            "link": link,
            "scheda": (i.get("guid") or "").split("?")[0],
            "popolarita": 0,
            "video": [],
        })
    return risultati, d.get("totalResults", 0)


# ---------------------------------------------------------------- Wikimedia Commons

def commons_cerca(termine, massimo, contesto=None):
    """Video su Commons: i file sono soggetti a revisione dei diritti dalla comunità,
    quindi pubblico dominio e Creative Commons sono affidabili."""
    params = [("action", "query"), ("format", "json"), ("generator", "search"),
              ("gsrsearch", f'"{termine}" ' + (f'"{contesto}" ' if contesto else "") + "filetype:video"), ("gsrnamespace", "6"),
              ("gsrlimit", str(min(massimo, 50))), ("prop", "imageinfo"),
              ("iiprop", "url|extmetadata"),
              ("iiextmetadatafilter", "LicenseShortName|DateTimeOriginal|ObjectName")]
    d = get_json("https://commons.wikimedia.org/w/api.php?" + urllib.parse.urlencode(params))
    pagine = sorted(d.get("query", {}).get("pages", {}).values(), key=lambda p: p.get("index", 0))
    parole = parole_di(termine)
    risultati = []
    for p in pagine:
        if not all(w in p["title"].lower() for w in parole):
            continue  # la parola compare solo nella descrizione: di solito non c'entra
        ii = (p.get("imageinfo") or [{}])[0]
        meta = {k: v.get("value", "") for k, v in ii.get("extmetadata", {}).items()}
        lic = meta.get("LicenseShortName", "")
        titolo = re.sub(r"^File:|\.\w+$", "", p["title"])
        m = re.search(r"\b(1[89]\d\d|20[0-2]\d)\b", meta.get("DateTimeOriginal", "") + " " + titolo)
        libero = lic.lower().startswith(("public domain", "pd", "cc"))
        risultati.append({
            "fonte": "Wikimedia Commons",
            "categoria": "LIBERO" if libero else "DA VERIFICARE",
            "diritti": lic or "licenza non indicata",
            "titolo": titolo,
            "anno": m.group(1) if m else "",
            "fornitore": "Wikimedia Commons",
            "link": ii.get("descriptionurl", ""),
            "popolarita": 0,
            "video": [(p["title"][5:], ii["url"].split("?")[0])] if ii.get("url") else [],
        })
    return risultati, len(pagine)


# ---------------------------------------------------------------- Library of Congress

def loc_cerca(termine, massimo, contesto=None):
    """Library of Congress: tiene solo i video visibili online il cui titolo
    contiene il termine (la ricerca a testo pieno restituisce molte conferenze)."""
    def chiedi(extra):
        params = [("q", termine + (f" {contesto}" if contesto else "")), ("fo", "json"), ("c", str(min(massimo, 100)))] + extra
        return get_json("https://www.loc.gov/film-and-videos/?" + urllib.parse.urlencode(params))
    parole = parole_di(termine)
    nel_titolo = lambda r: all(w in r.get("title", "").lower() for w in parole)

    online = [r for r in chiedi([("fa", "online-format:video")]).get("results", []) if nel_titolo(r)]
    catalogo = [r for r in chiedi([]).get("results", []) if nel_titolo(r)
                and "video" not in (r.get("online_format") or [])]
    risultati = []
    for r in online:
        url = r.get("url", "")
        risultati.append({
            "fonte": "Library of Congress",
            "categoria": "IN ARCHIVIO",
            "diritti": r.get("rights_advisory") or "visibile sul sito della Library of Congress",
            "titolo": r.get("title", ""),
            "anno": str(r.get("date") or "")[:4],
            "fornitore": ", ".join((r.get("partof") or [])[:2]),
            "link": "https:" + url if url.startswith("//") else url,
            "popolarita": 0,
            "video": [],
        })
    return risultati, len(catalogo)


# ---------------------------------------------------------------- report

CATEGORIE = (("LIBERO", "Liberi (pubblico dominio, anteriori al 1964)"),
             ("DA VERIFICARE", "Da verificare (marcati pubblico dominio, anno incerto o successivo)"),
             ("IN ARCHIVIO", "Visibili gratis sul sito dell'archivio (protetti)"))

def scrivi_report(termine, risultati, stats, percorso):
    oggi = datetime.date.today().isoformat()
    righe = [f"# Cercaserie: \"{termine}\"", "",
             f"Ricerca del {oggi}. Solo fonti legali.", "", "## Riepilogo", ""]
    for s in stats:
        righe.append(f"- {s}")
    for cat, titolo in CATEGORIE:
        sel = [r for r in risultati if r["categoria"] == cat]
        righe += ["", f"## {titolo}: {len(sel)}", ""]
        for r in sel:
            anno = f" ({r['anno']})" if r["anno"] else ""
            righe.append(f"- **{r['titolo']}**{anno}: {r['link']}")
            righe.append(f"  - {r['fonte']} · {r['fornitore']} · {r['diritti']}")
            for nome, url in r["video"]:
                righe.append(f"  - video: [{nome}]({url})")
    with open(percorso, "w", encoding="utf-8") as f:
        f.write("\n".join(righe) + "\n")


def main():
    ap = argparse.ArgumentParser(description="Cerca video d'epoca di ogni tipo negli archivi pubblici (solo fonti legali).")
    ap.add_argument("termine", help='titolo, attore o argomento, es. "mary tyler moore", "charlie chaplin", "cinegiornale"')
    ap.add_argument("--contesto", default=None,
                    help='parola o nome che deve comparire anche nella scheda, es. "sitcom" o "marla gibbs"; '
                         "utile per titoli brevi o numerici come 227 o 24")
    ap.add_argument("--max", type=int, default=100, help="risultati massimi per fonte (default 100)")
    ap.add_argument("--file-video", action="store_true",
                    help="elenca anche i link diretti ai file video degli elementi liberi")
    ap.add_argument("--uscita", default=None, help="file Markdown di uscita")
    a = ap.parse_args()

    risultati, stats = [], []
    try:
        r, tot, esaminati, esclusi = ia_cerca(a.termine, a.max, a.contesto)
        risultati += r
        stats.append(f"Internet Archive: {tot} video trovati, esaminati i {esaminati} più popolari: "
                     f"{len(r)} riportati, {esclusi} esclusi (senza licenza o con licenza autodichiarata)")
    except Exception as e:
        stats.append(f"Internet Archive: errore ({e})")
    try:
        r, tot = eu_cerca(a.termine, a.max, a.contesto)
        risultati += r
        stats.append(f"Europeana: {tot} video trovati, {len(r)} riportati qui")
    except Exception as e:
        stats.append(f"Europeana: errore ({e})")
    try:
        r, tot = commons_cerca(a.termine, a.max, a.contesto)
        risultati += r
        stats.append(f"Wikimedia Commons: {tot} video trovati, {len(r)} pertinenti (termine nel titolo)")
    except Exception as e:
        stats.append(f"Wikimedia Commons: errore ({e})")
    try:
        r, solo_catalogo = loc_cerca(a.termine, a.max, a.contesto)
        risultati += r
        stats.append(f"Library of Congress: {len(r)} video visibili online, {solo_catalogo} "
                     f"schede solo di catalogo (consultabili in sede a Washington)")
    except Exception as e:
        stats.append(f"Library of Congress: errore ({e})")

    if a.file_video:
        for r in risultati:
            if r["fonte"] == "Internet Archive" and r["categoria"] == "LIBERO":
                try:
                    r["video"] = ia_file_video(r["id"])
                except Exception as e:
                    print(f"  (file di {r['id']} non letti: {e})", file=sys.stderr)

    slug = re.sub(r"[^a-z0-9]+", "-", (a.termine + " " + (a.contesto or "")).lower()).strip("-")
    uscita = a.uscita or os.path.join(os.path.dirname(os.path.abspath(__file__)), "risultati", f"{slug}.md")
    os.makedirs(os.path.dirname(uscita), exist_ok=True)
    etichetta = a.termine + (f" + {a.contesto}" if a.contesto else "")
    scrivi_report(etichetta, risultati, stats, uscita)

    for s in stats:
        print(s)
    for cat, _ in CATEGORIE:
        sel = [r for r in risultati if r["categoria"] == cat]
        print(f"\n[{cat}] {len(sel)}")
        for r in sel:
            print(f"  {r['anno'] or '----':>4}  {r['titolo'][:70]}  ->  {r['link']}")
            for nome, _ in r["video"]:
                print(f"          video: {nome}")
    print(f"\nReport salvato in: {uscita}")


if __name__ == "__main__":
    main()
