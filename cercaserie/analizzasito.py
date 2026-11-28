"""Analizza un sito qualsiasi e scopre se offre interfacce pubbliche standard
che Cercaserie può usare come fonte.

Cosa cerca, solo tra ciò che il sito stesso pubblica:
  - OpenSearch: il modulo di ricerca dichiarato dal sito (quello che i
    browser usano per "aggiungi motore di ricerca")
  - feed RSS/Atom
  - mappa del sito (sitemap) indicata in robots.txt
  - OAI-PMH: l'interfaccia standard di biblioteche e archivi
  - ricerca di WordPress (wp-json)
  - video descritti nella pagina (schema.org VideoObject, tag <video>,
    link a file video)

Rispetta robots.txt e non aggira login o protezioni. Le fonti salvate
finiscono in fonti.json accanto al programma.
"""
import html.parser
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
import urllib.robotparser
import xml.etree.ElementTree as ET

UA = "cercaserie/1.0 (personal research script; python-urllib)"
MAX_BYTES = 3_000_000  # non scarica pagine più grandi di 3 MB
# le fonti aggiunte stanno nella cartella dell'utente, così valgono sia per il
# programma da riga di comando sia per l'app per PC
CARTELLA = os.environ.get("CERCASERIE_DIR") or os.path.join(os.path.expanduser("~"), ".cercaserie")
FILE_FONTI = os.path.join(CARTELLA, "fonti.json")
VIDEO_EXT = (".mp4", ".ogv", ".webm", ".mkv", ".avi", ".mpeg", ".mpg", ".m4v", ".mov")


# ---------------------------------------------------------------- rete

class Bloccato(Exception):
    pass


_robots = {}


def permesso(url):
    """True se robots.txt del sito consente a questo programma di leggere l'URL."""
    p = urllib.parse.urlsplit(url)
    base = f"{p.scheme}://{p.netloc}"
    if base not in _robots:
        rp = urllib.robotparser.RobotFileParser()
        try:
            testo = scarica(base + "/robots.txt", controlla=False).decode("utf-8", "replace")
            rp.parse(testo.splitlines())
        except Exception:
            rp.parse([])  # nessun robots.txt leggibile: nessuna restrizione dichiarata
        _robots[base] = rp
    return _robots[base].can_fetch(UA, url)


def scarica(url, controlla=True, timeout=30):
    if controlla and not permesso(url):
        raise Bloccato(f"robots.txt del sito non consente di leggere {url}")
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        dati = r.read(MAX_BYTES + 1)
    if len(dati) > MAX_BYTES:
        raise ValueError("risposta troppo grande")
    return dati


def xml_di(dati):
    testo = dati.decode("utf-8", "replace")
    if "<!ENTITY" in testo or "<!DOCTYPE" in testo.upper():
        raise ValueError("XML con DTD/entità: ignorato per sicurezza")
    return ET.fromstring(testo)


def senza_ns(tag):
    return tag.rsplit("}", 1)[-1].lower()


# ---------------------------------------------------------------- lettura pagina

class Pagina(html.parser.HTMLParser):
    def __init__(self, base):
        super().__init__(convert_charrefs=True)
        self.base = base
        self.opensearch, self.feeds, self.video, self.jsonld = [], [], [], []
        self.generatore = ""
        self.titolo = ""
        self._in_title = self._in_jsonld = False
        self._buf = []

    def handle_starttag(self, tag, attrs):
        a = {k.lower(): (v or "") for k, v in attrs}
        assoluto = lambda u: urllib.parse.urljoin(self.base, u)
        if tag == "link":
            rel, tipo = a.get("rel", "").lower(), a.get("type", "").lower()
            if "search" in rel and "opensearch" in tipo:
                self.opensearch.append(assoluto(a.get("href", "")))
            elif "alternate" in rel and tipo in ("application/rss+xml", "application/atom+xml"):
                self.feeds.append((a.get("title", ""), assoluto(a.get("href", ""))))
        elif tag == "meta" and a.get("name", "").lower() == "generator":
            self.generatore = a.get("content", "")
        elif tag in ("video", "source") and a.get("src"):
            self.video.append(assoluto(a["src"]))
        elif tag == "a" and a.get("href", "").lower().split("?")[0].endswith(VIDEO_EXT):
            self.video.append(assoluto(a["href"]))
        elif tag == "title":
            self._in_title = True
        elif tag == "script" and a.get("type", "").lower() == "application/ld+json":
            self._in_jsonld, self._buf = True, []

    def handle_endtag(self, tag):
        if tag == "title":
            self._in_title = False
        elif tag == "script" and self._in_jsonld:
            self._in_jsonld = False
            try:
                self.jsonld.append(json.loads("".join(self._buf)))
            except ValueError:
                pass

    def handle_data(self, data):
        if self._in_title:
            self.titolo += data
        if self._in_jsonld:
            self._buf.append(data)


def oggetti_jsonld(x):
    if isinstance(x, list):
        for y in x:
            yield from oggetti_jsonld(y)
    elif isinstance(x, dict):
        yield x
        for k in ("@graph", "itemListElement", "item", "video"):
            if k in x:
                yield from oggetti_jsonld(x[k])


# ---------------------------------------------------------------- analisi

def leggi_opensearch(url):
    """Restituisce i modelli di ricerca dichiarati in un file OpenSearch."""
    radice = xml_di(scarica(url))
    nome = next((e.text for e in radice if senza_ns(e.tag) == "shortname"), "") or ""
    modelli = []
    for e in radice:
        if senza_ns(e.tag) == "url" and "{searchTerms}" in e.get("template", ""):
            modelli.append({"tipo": e.get("type", ""), "modello": e.get("template")})
    return nome.strip(), modelli


def prova_wordpress(base):
    url = base + "/wp-json/wp/v2/search?search=test&per_page=1"
    try:
        json.loads(scarica(url))
        return base + "/wp-json/wp/v2/search?search={searchTerms}&per_page=50"
    except Exception:
        return None


def prova_oai(base):
    for percorso in ("/oai", "/oai/request", "/oai-pmh", "/OAI-script"):
        try:
            radice = xml_di(scarica(base + percorso + "?verb=Identify"))
            if any(senza_ns(e.tag) == "identify" for e in radice):
                return base + percorso
        except Exception:
            continue
    return None


def analizza(url):
    if not re.match(r"^https?://", url):
        url = "https://" + url
    p = urllib.parse.urlsplit(url)
    base = f"{p.scheme}://{p.netloc}"
    esito = {"url": url, "sito": p.netloc, "metodi": [], "note": []}

    if not permesso(url):
        esito["note"].append("robots.txt non consente ai programmi di leggere questa pagina: analisi interrotta.")
        return esito
    pag = Pagina(url)
    pag.feed(scarica(url).decode("utf-8", "replace"))
    esito["titolo"] = pag.titolo.strip()
    if pag.generatore:
        esito["note"].append(f"Sito costruito con: {pag.generatore}")

    for os_url in pag.opensearch:
        try:
            nome, modelli = leggi_opensearch(os_url)
        except Exception as e:
            esito["note"].append(f"Modulo OpenSearch {os_url} non leggibile: {e}")
            continue
        for m in modelli:
            if "rss" in m["tipo"] or "atom" in m["tipo"]:
                esito["metodi"].append({"tipo": "opensearch-feed", "nome": nome, "modello": m["modello"]})
            elif "html" in m["tipo"]:
                esito["note"].append(f"Ricerca OpenSearch \"{nome}\" disponibile solo come pagina web: {m['modello']}")

    wp = prova_wordpress(base)
    if wp:
        esito["metodi"].append({"tipo": "wordpress", "nome": "ricerca WordPress", "modello": wp})

    for titolo, f in pag.feeds:
        esito["note"].append(f"Feed RSS/Atom: {titolo or '(senza titolo)'} {f}")

    oai = prova_oai(base)
    if oai:
        esito["note"].append(f"Interfaccia OAI-PMH per archivi: {oai} (adatta a scaricare l'intero catalogo)")

    rp = _robots.get(base)
    for s in (rp.site_maps() or []) if rp else []:
        esito["note"].append(f"Mappa del sito: {s}")

    video_jsonld = [o for x in pag.jsonld for o in oggetti_jsonld(x)
                    if "videoobject" in str(o.get("@type", "")).lower()]
    if video_jsonld or pag.video:
        esito["note"].append(f"Nella pagina: {len(video_jsonld)} video descritti (schema.org), "
                             f"{len(set(pag.video))} link o tag video")
    if not esito["metodi"]:
        esito["note"].append("Nessun modo standard per cercare in automatico: il sito non è utilizzabile come fonte.")
    return esito


# ---------------------------------------------------------------- fonti salvate

def carica_fonti():
    try:
        with open(FILE_FONTI, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return []


def _scrivi_fonti(fonti):
    os.makedirs(CARTELLA, exist_ok=True)
    with open(FILE_FONTI, "w", encoding="utf-8") as f:
        json.dump(fonti, f, ensure_ascii=False, indent=2)


def salva_fonte(sito, metodo):
    fonti = [f for f in carica_fonti() if f["sito"] != sito]
    fonti.append({"sito": sito, **metodo})
    _scrivi_fonti(fonti)


def rimuovi_fonte(sito):
    fonti = carica_fonti()
    rimaste = [f for f in fonti if f["sito"] != sito]
    _scrivi_fonti(rimaste)
    return len(rimaste) < len(fonti)


def cerca_in_fonte(fonte, termine, massimo=50):
    url = (fonte["modello"].replace("{searchTerms}", urllib.parse.quote(termine))
           .replace("{count?}", str(massimo)).replace("{startIndex?}", "1")
           .replace("{startPage?}", "1").replace("{language?}", "*"))
    url = re.sub(r"\{[^}]*\?\}", "", url)  # parametri facoltativi non usati
    risultati = []
    if fonte["tipo"] == "wordpress":
        for r in json.loads(scarica(url))[:massimo]:
            risultati.append((r.get("title", ""), r.get("url", "")))
    else:
        radice = xml_di(scarica(url))
        for e in radice.iter():
            if senza_ns(e.tag) not in ("item", "entry"):
                continue
            titolo = link = ""
            for c in e:
                t = senza_ns(c.tag)
                if t == "title":
                    titolo = (c.text or "").strip()
                elif t == "link":
                    link = c.get("href") or (c.text or "").strip() or link
            risultati.append((titolo, link))
            if len(risultati) >= massimo:
                break
    return risultati


def stampa_esito(esito):
    print(f"Sito: {esito['sito']}  {esito.get('titolo', '')}")
    if esito["metodi"]:
        print("\nModi per cercare in automatico:")
        for i, m in enumerate(esito["metodi"], 1):
            print(f"  {i}. {m['nome'] or m['tipo']}  ->  {m['modello']}")
    for n in esito["note"]:
        print(f"  - {n}")


if __name__ == "__main__":
    stampa_esito(analizza(sys.argv[1]))
