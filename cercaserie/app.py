#!/usr/bin/env python3
"""Cercaserie per PC.

Avvia un piccolo server sul tuo computer (raggiungibile solo da te, su
127.0.0.1) e apre l'interfaccia nel browser. Rispetto alla versione web
aggiunge le funzioni che dal browser non si possono fare: l'analisi di
siti a scelta e la ricerca nelle fonti aggiunte da te.

Uso:  python3 app.py        (oppure il pacchetto per Windows/Mac)
Chiudi la finestra del programma per uscire.
"""
import json
import os
import secrets
import sys
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import analizzasito as az  # noqa: E402

PORTE = range(47821, 47831)
TOKEN = secrets.token_urlsafe(24)  # nuovo a ogni avvio: solo la pagina servita da qui lo conosce
TIPI_AMMESSI = {"opensearch-feed", "wordpress"}


def cartella_risorse():
    """Dove stanno index.html e l'icona: dentro il pacchetto, oppure in ../docs."""
    if getattr(sys, "frozen", False):
        return os.path.join(sys._MEIPASS, "web")
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "docs")


def pagina():
    with open(os.path.join(cartella_risorse(), "index.html"), encoding="utf-8") as f:
        html = f.read()
    iniezione = f'<script>window.CS_DESKTOP = {json.dumps({"token": TOKEN})};</script>\n</head>'
    return html.replace("</head>", iniezione, 1).encode("utf-8")


def metodo_valido(m):
    return (isinstance(m, dict) and m.get("tipo") in TIPI_AMMESSI
            and isinstance(m.get("modello"), str) and "{searchTerms}" in m["modello"]
            and m["modello"].startswith(("http://", "https://")) and len(m["modello"]) < 2000)


class Gestore(BaseHTTPRequestHandler):
    server_version = "Cercaserie"

    def log_message(self, *args):
        pass  # niente rumore nella finestra

    # --- controlli di sicurezza: solo questo computer, solo la nostra pagina
    def host_ok(self):
        host = (self.headers.get("Host") or "").split(":")[0]
        return host in ("127.0.0.1", "localhost")

    def rispondi(self, codice, corpo, tipo="application/json; charset=utf-8"):
        if not isinstance(corpo, bytes):
            corpo = json.dumps(corpo, ensure_ascii=False).encode("utf-8")
        self.send_response(codice)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(len(corpo)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(corpo)

    def do_GET(self):
        if not self.host_ok():
            return self.rispondi(403, {"errore": "host non ammesso"})
        percorso = self.path.split("?")[0]
        if percorso in ("/", "/index.html"):
            return self.rispondi(200, pagina(), "text/html; charset=utf-8")
        if percorso == "/icona.png":
            with open(os.path.join(cartella_risorse(), "icona.png"), "rb") as f:
                return self.rispondi(200, f.read(), "image/png")
        self.rispondi(404, {"errore": "non trovato"})

    def do_POST(self):
        if not self.host_ok() or self.headers.get("X-CS-Token") != TOKEN:
            return self.rispondi(403, {"errore": "richiesta non autorizzata"})
        try:
            n = int(self.headers.get("Content-Length") or 0)
            dati = json.loads(self.rfile.read(min(n, 100_000)) or b"{}")
        except ValueError:
            return self.rispondi(400, {"errore": "richiesta non valida"})
        try:
            return self.rispondi(200, self.api(self.path, dati))
        except az.Bloccato as e:
            return self.rispondi(200, {"errore": str(e)})
        except Exception as e:  # errori di rete dei siti analizzati
            return self.rispondi(200, {"errore": f"il sito non ha risposto ({e})"})

    def api(self, percorso, d):
        if percorso == "/api/fonti":
            return {"fonti": az.carica_fonti()}
        if percorso == "/api/analizza":
            url = str(d.get("url", "")).strip()
            if not url:
                return {"errore": "indica l'indirizzo di un sito"}
            return az.analizza(url)
        if percorso == "/api/aggiungi":
            sito, metodo = str(d.get("sito", ""))[:200], d.get("metodo")
            if not sito or not metodo_valido(metodo):
                return {"errore": "metodo di ricerca non valido"}
            az.salva_fonte(sito, {"tipo": metodo["tipo"], "nome": str(metodo.get("nome", ""))[:120],
                                  "modello": metodo["modello"]})
            return {"fonti": az.carica_fonti()}
        if percorso == "/api/rimuovi":
            az.rimuovi_fonte(str(d.get("sito", "")))
            return {"fonti": az.carica_fonti()}
        if percorso == "/api/cerca":
            termine = str(d.get("termine", "")).strip()[:300]
            massimo = max(5, min(200, int(d.get("max", 50))))
            esiti = []
            for f in az.carica_fonti():
                try:
                    esiti.append({"sito": f["sito"], "nome": f.get("nome") or f["tipo"],
                                  "risultati": az.cerca_in_fonte(f, termine, massimo)})
                except Exception as e:
                    esiti.append({"sito": f["sito"], "nome": f.get("nome") or f["tipo"], "errore": str(e)})
            return {"esiti": esiti}
        return {"errore": "funzione sconosciuta"}


def avvia(apri=True):
    for porta in PORTE:
        try:
            server = ThreadingHTTPServer(("127.0.0.1", porta), Gestore)
            break
        except OSError:
            continue
    else:
        sys.exit("Nessuna porta libera tra 47821 e 47830: chiudi l'altra copia di Cercaserie.")
    url = f"http://127.0.0.1:{porta}/"
    print("Cercaserie è aperto nel browser:", url, flush=True)
    print("Le fonti aggiunte da te sono salvate in:", az.FILE_FONTI)
    print("Per uscire chiudi questa finestra (o premi Ctrl+C).", flush=True)
    if apri:
        threading.Timer(0.6, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nCercaserie chiuso.")


if __name__ == "__main__":
    avvia(apri="--no-browser" not in sys.argv)
