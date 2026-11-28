#!/usr/bin/env python3
"""Cercaserie: cerca video d'epoca (serie TV, film, documentari, cartoni,
cinegiornali...) negli archivi pubblici, solo fonti legali.

Interroga direttamente i database degli archivi (non i motori di ricerca):
  - Internet Archive (advancedsearch + elenco dei file video di ogni elemento)
  - Europeana (cataloghi delle TV e cineteche pubbliche europee)
  - Wikimedia Commons (video con diritti verificati dalla comunità)
  - Library of Congress (video visibili online e schede di catalogo)
  - Wikidata (opere in pubblico dominio collegate a Commons, Internet Archive, YouTube)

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


def get_json(url, timeout=60, tentativi=4, accept="application/json"):
    """GET JSON; se il server chiede di rallentare (429/503) aspetta e riprova."""
    headers = {"User-Agent": UA}
    if accept:
        headers["Accept"] = accept
    req = urllib.request.Request(url, headers=headers)
    for n in range(tentativi):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code not in (429, 503) or n == tentativi - 1:
                raise
            attesa = e.headers.get("Retry-After")
            secondi = int(attesa) if attesa and attesa.isdigit() else 5 * 2 ** n
            print(f"  (il server chiede di rallentare: attendo {secondi} s)", file=sys.stderr)
            time.sleep(min(secondi, 90))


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


# ---------------------------------------------------------------- Wikidata

def sparql(query):
    return get_json("https://query.wikidata.org/sparql?" +
                    urllib.parse.urlencode({"query": query, "format": "json"}),
                    timeout=90, accept=None, tentativi=2)["results"]["bindings"]


def wd_cerca(termine, massimo, contesto=None):
    """Wikidata (il database dietro WikiFlix): opere con stato di copyright
    "pubblico dominio" verificato dalla comunità e collegate a un video su
    Commons, Internet Archive o YouTube. Cerca opere col titolo uguale al
    termine e opere legate a una persona o serie con quel nome (episodi,
    interpreti, registi). Query divise in passi piccoli: quelle composte
    vanno in timeout."""
    varianti = {termine, termine.title(), termine.lower()}
    labels = " ".join(f'"{v.replace(chr(34), "")}"@{l}' for v in varianti for l in ("en", "it"))
    # passo 1: le entità che si chiamano come il termine
    hits = sparql("SELECT DISTINCT ?hit WHERE { VALUES ?lab { %s } ?hit rdfs:label ?lab. } LIMIT 200" % labels)
    ids = " ".join("wd:" + h["hit"]["value"].rsplit("/", 1)[1] for h in hits)
    if not ids:
        return [], 0
    # passo 2: opere in pubblico dominio con video, che sono quelle entità (a)
    # o vi sono collegate come episodi, interpreti, registi (b). Due query semplici:
    # unite in una sola, o raggruppate lato server, vanno in timeout.
    corpo = """ ?item wdt:P6216 wd:Q19652.
      OPTIONAL { ?item wdt:P10 ?commons. } OPTIONAL { ?item wdt:P724 ?ia. }
      OPTIONAL { ?item wdt:P1651 ?yt. } OPTIONAL { ?item wdt:P577 ?data. } } LIMIT 3000"""
    grezze = sparql("SELECT ?item ?commons ?ia ?yt ?data WHERE { VALUES ?item { %s }" % ids + corpo)
    grezze += sparql("SELECT ?item ?commons ?ia ?yt ?data WHERE { VALUES ?hit { %s } "
                     "VALUES ?p { wdt:P179 wdt:P161 wdt:P57 } ?item ?p ?hit." % ids + corpo)
    opere = {}
    for x in grezze:
        o = opere.setdefault(x["item"]["value"], {"item": {"value": x["item"]["value"]}})
        for k in ("commons", "ia", "yt", "data"):
            if k in x and k not in o:
                o[k] = x[k]
    righe = [o for o in opere.values() if any(k in o for k in ("commons", "ia", "yt"))][:massimo]
    # passo 3: i titoli (separati, perché uniti al passo 2 rallentano troppo la query)
    titoli = {}
    if righe:
        items = " ".join("wd:" + x["item"]["value"].rsplit("/", 1)[1] for x in righe)
        for x in sparql('SELECT ?item ?lab WHERE { VALUES ?item { %s } ?item rdfs:label ?lab. '
                        'FILTER(LANG(?lab) IN ("it", "en")) }' % items):
            if x["lab"].get("xml:lang") == "it" or x["item"]["value"] not in titoli:
                titoli[x["item"]["value"]] = x["lab"]["value"]
    risultati = []
    for x in righe:
        v = {k: x[k]["value"] for k in x}
        titolo = titoli.get(v["item"]) or v["item"].rsplit("/", 1)[1]
        video = []
        if v.get("commons"):
            nome = urllib.parse.unquote(v["commons"].rsplit("/", 1)[1])
            video.append(("Commons: " + nome, "https://commons.wikimedia.org/wiki/File:" + nome.replace(" ", "_")))
        if v.get("ia"):
            video.append(("Internet Archive: " + v["ia"], "https://archive.org/details/" + v["ia"]))
        if v.get("yt"):
            video.append(("YouTube: " + v["yt"], "https://www.youtube.com/watch?v=" + v["yt"]))
        risultati.append({
            "fonte": "Wikidata",
            "categoria": "LIBERO",
            "diritti": "pubblico dominio (verificato su Wikidata)",
            "titolo": titolo,
            "anno": v.get("data", "")[:4],
            "fornitore": "Wikidata / WikiFlix",
            "link": v["item"].replace("http://www.wikidata.org/entity/", "https://www.wikidata.org/wiki/"),
            "popolarita": 0,
            "video": video,
        })
    return risultati, len(risultati)


# ---------------------------------------------------------------- dove vederlo in Italia (TMDB)

TIPI_OFFERTA = (("free", "gratis"), ("ads", "gratis con pubblicità"), ("flatrate", "in abbonamento"),
                ("rent", "a noleggio"), ("buy", "in acquisto"))


def tmdb(percorso, **params):
    # la chiave (token di lettura TMDB) la aggiunge il proxy di rete dell'ambiente;
    # fuori da questo ambiente si può passare con la variabile TMDB_TOKEN
    url = "https://api.themoviedb.org/3/" + percorso + "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json",
                                               "Authorization": "Bearer " + os.environ.get("TMDB_TOKEN", "proxy-injected")})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)


def dove_vederlo(termine, quanti=3):
    """Per i titoli che corrispondono al termine (serie e film), le piattaforme
    italiane dove sono disponibili legalmente. Dati JustWatch tramite TMDB."""
    trovati = []
    for tipo, chiave_titolo, chiave_data in (("tv", "name", "first_air_date"), ("movie", "title", "release_date")):
        for r in tmdb(f"search/{tipo}", query=termine, language="it-IT").get("results", [])[:quanti]:
            prov = tmdb(f"{tipo}/{r['id']}/watch/providers").get("results", {}).get("IT", {})
            offerte = {etichetta: sorted({p["provider_name"] for p in prov.get(k, [])})
                       for k, etichetta in TIPI_OFFERTA if prov.get(k)}
            trovati.append({
                "tipo": "serie TV" if tipo == "tv" else "film",
                "titolo": r.get(chiave_titolo, ""),
                "originale": r.get("original_name") or r.get("original_title") or "",
                "anno": (r.get(chiave_data) or "")[:4],
                "popolarita": r.get("popularity", 0),
                "offerte": offerte,
                "link": prov.get("link") or f"https://www.themoviedb.org/{tipo}/{r['id']}",
            })
    return sorted(trovati, key=lambda x: -x["popolarita"])


def link_di_ricerca(termine):
    """Link già compilati per cercare a mano: edizioni DVD/Blu-ray e archivi
    senza un'interfaccia per programmi."""
    q = urllib.parse.quote_plus(termine)
    return [
        ("DVD e Blu-ray su Amazon.it", f"https://www.amazon.it/s?k={q}+dvd"),
        ("DVD e Blu-ray su eBay.it (anche usati ed edizioni estere)", f"https://www.ebay.it/sch/i.html?_nkw={q}+dvd"),
        ("Dove vederlo in Italia su JustWatch", f"https://www.justwatch.com/it/cerca?q={q}"),
        ("INA Madelen, archivio della TV francese (a pagamento)", "https://madelen.ina.fr/"),
        ("BFI Player, archivio britannico (in parte gratuito, solo dal Regno Unito)", "https://player.bfi.org.uk/"),
        ("RaiPlay, comprese le Teche Rai", "https://www.raiplay.it/"),
    ]


# ---------------------------------------------------------------- report

CATEGORIE = (("LIBERO", "Liberi (pubblico dominio, anteriori al 1964)"),
             ("DA VERIFICARE", "Da verificare (marcati pubblico dominio, anno incerto o successivo)"),
             ("IN ARCHIVIO", "Visibili gratis sul sito dell'archivio (protetti)"),
             ("FONTE TUA", "Dalle fonti aggiunte da te (diritti non verificati dal programma)"))

def scrivi_report(termine, risultati, stats, percorso, streaming=None, ricerche=()):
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
    if streaming is not None:
        righe += ["", "## Dove vederlo legalmente in Italia", "",
                  "Dati di disponibilità forniti da JustWatch tramite TMDB.", ""]
        for t in streaming:
            orig = f", titolo originale *{t['originale']}*" if t["originale"] and t["originale"] != t["titolo"] else ""
            righe.append(f"- **{t['titolo']}** ({t['tipo']}{', ' + t['anno'] if t['anno'] else ''}{orig}): {t['link']}")
            if t["offerte"]:
                for modo, nomi in t["offerte"].items():
                    righe.append(f"  - {modo}: {', '.join(nomi)}")
            else:
                righe.append("  - al momento non risulta su nessuna piattaforma italiana")
    if ricerche:
        righe += ["", "## Da cercare a mano", ""] + [f"- [{n}]({u})" for n, u in ricerche]
    with open(percorso, "w", encoding="utf-8") as f:
        f.write("\n".join(righe) + "\n")


def main():
    ap = argparse.ArgumentParser(description="Cerca video d'epoca di ogni tipo negli archivi pubblici (solo fonti legali).")
    ap.add_argument("termine", nargs="?", help='titolo, attore o argomento, es. "mary tyler moore", "charlie chaplin", "cinegiornale"')
    ap.add_argument("--contesto", default=None,
                    help='parola o nome che deve comparire anche nella scheda, es. "sitcom" o "marla gibbs"; '
                         "utile per titoli brevi o numerici come 227 o 24")
    ap.add_argument("--max", type=int, default=100, help="risultati massimi per fonte (default 100)")
    ap.add_argument("--file-video", action="store_true",
                    help="elenca anche i link diretti ai file video degli elementi liberi")
    ap.add_argument("--no-streaming", action="store_true",
                    help="non cercare dove il titolo si vede legalmente in Italia (TMDB)")
    ap.add_argument("--uscita", default=None, help="file Markdown di uscita")
    ap.add_argument("--analizza", metavar="URL",
                    help="analizza un sito e mostra se offre interfacce pubbliche per cercare in automatico")
    ap.add_argument("--aggiungi", type=int, metavar="N", nargs="?", const=1,
                    help="con --analizza: salva come fonte il metodo N trovato (default il primo)")
    ap.add_argument("--fonti", action="store_true", help="elenca le fonti aggiunte da te")
    ap.add_argument("--rimuovi", metavar="SITO", help="toglie una fonte aggiunta da te")
    a = ap.parse_args()

    import analizzasito as az
    if a.fonti or a.rimuovi:
        fonti = az.carica_fonti()
        if a.rimuovi:
            fonti = [f for f in fonti if f["sito"] != a.rimuovi]
            with open(az.FILE_FONTI, "w", encoding="utf-8") as f:
                json.dump(fonti, f, ensure_ascii=False, indent=2)
            print(f"Rimossa: {a.rimuovi}")
        for f in fonti:
            print(f"  {f['sito']}: {f['nome'] or f['tipo']}  ->  {f['modello']}")
        if not fonti:
            print("Nessuna fonte aggiunta.")
        return
    if a.analizza:
        try:
            esito = az.analizza(a.analizza)
        except Exception as e:
            sys.exit(f"Analisi non riuscita: {e}")
        az.stampa_esito(esito)
        if a.aggiungi:
            if not 1 <= a.aggiungi <= len(esito["metodi"]):
                sys.exit("\nNessun metodo con quel numero: fonte non aggiunta.")
            az.salva_fonte(esito["sito"], esito["metodi"][a.aggiungi - 1])
            print(f"\nFonte aggiunta: {esito['sito']}. Verrà usata nelle prossime ricerche.")
        elif esito["metodi"]:
            print("\nPer aggiungerlo alle fonti ripeti il comando con --aggiungi")
        return
    if not a.termine:
        ap.error("indica cosa cercare, oppure usa --analizza URL")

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

    try:
        r, tot = wd_cerca(a.termine, a.max, a.contesto)
        risultati += r
        stats.append(f"Wikidata: {tot} opere in pubblico dominio con video collegato")
    except Exception as e:
        stats.append(f"Wikidata: errore ({e})")

    for fonte in az.carica_fonti():
        try:
            trovati = az.cerca_in_fonte(fonte, a.termine + (f" {a.contesto}" if a.contesto else ""), a.max)
        except Exception as e:
            stats.append(f"{fonte['sito']} (fonte tua): errore ({e})")
            continue
        for titolo, link in trovati:
            risultati.append({"fonte": fonte["sito"], "categoria": "FONTE TUA",
                              "diritti": "non verificati: controlla tu prima di scaricare",
                              "titolo": titolo or link, "anno": "", "fornitore": fonte["nome"] or fonte["tipo"],
                              "link": link, "popolarita": 0, "video": []})
        stats.append(f"{fonte['sito']} (fonte tua): {len(trovati)} risultati")

    streaming = None
    if not a.no_streaming:
        try:
            streaming = dove_vederlo(a.termine)
            stats.append(f"Disponibilità in Italia (TMDB/JustWatch): {len(streaming)} titoli corrispondenti")
        except urllib.error.HTTPError as e:
            motivo = "chiave TMDB mancante o non valida" if e.code == 401 else str(e)
            stats.append(f"Disponibilità in Italia (TMDB/JustWatch): non disponibile ({motivo})")
        except Exception as e:
            stats.append(f"Disponibilità in Italia (TMDB/JustWatch): errore ({e})")
    ricerche = link_di_ricerca(a.termine + (f" {a.contesto}" if a.contesto else ""))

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
    scrivi_report(etichetta, risultati, stats, uscita, streaming, ricerche)

    for s in stats:
        print(s)
    for cat, _ in CATEGORIE:
        sel = [r for r in risultati if r["categoria"] == cat]
        print(f"\n[{cat}] {len(sel)}")
        for r in sel:
            print(f"  {r['anno'] or '----':>4}  {r['titolo'][:70]}  ->  {r['link']}")
            for nome, _ in r["video"]:
                print(f"          video: {nome}")
    if streaming:
        print("\n[DOVE VEDERLO IN ITALIA] (dati JustWatch tramite TMDB)")
        for t in streaming:
            modi = "; ".join(f"{m}: {', '.join(n)}" for m, n in t["offerte"].items()) or "non disponibile in Italia"
            print(f"  {t['anno'] or '----':>4}  {t['titolo'][:45]} ({t['tipo']})  ->  {modi}")
    print("\n[DA CERCARE A MANO]")
    for n, u in ricerche:
        print(f"  {n}: {u}")
    print(f"\nReport salvato in: {uscita}")


if __name__ == "__main__":
    main()
