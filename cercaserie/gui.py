#!/usr/bin/env python3
"""Cercaserie: applicazione per Windows e Mac.

Una finestra propria (Qt), senza browser: cerca negli archivi pubblici,
ordina i risultati per diritti, riproduce i video liberi nel lettore
integrato e li scarica nella cartella Download.

Avvio:  python3 gui.py      (serve PySide6: pip install PySide6)
"""
import os
import re
import sys
import urllib.parse
import urllib.request

# in un pacchetto senza console stdout/stderr possono mancare
for _nome in ("stdout", "stderr"):
    if getattr(sys, _nome) is None:
        setattr(sys, _nome, open(os.devnull, "w"))

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import analizzasito as az  # noqa: E402
import cercaserie as cs  # noqa: E402

from PySide6.QtCore import (QObject, QRunnable, QSettings, QSize, QStandardPaths, Qt,  # noqa: E402
                            QThreadPool, QTimer, QUrl, Signal)
from PySide6.QtGui import (QAction, QColor, QDesktopServices, QFont, QGuiApplication, QIcon,  # noqa: E402
                           QKeySequence, QPainter, QPalette, QPixmap)
from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer  # noqa: E402
from PySide6.QtMultimediaWidgets import QVideoWidget  # noqa: E402
from PySide6.QtWidgets import (QAbstractItemView, QApplication, QDialog, QDialogButtonBox,  # noqa: E402
                               QFormLayout, QFrame, QGridLayout, QHBoxLayout, QHeaderView, QLabel,
                               QLineEdit, QListWidget, QListWidgetItem, QMainWindow, QMessageBox,
                               QPlainTextEdit, QProgressBar, QPushButton, QSlider, QSpinBox,
                               QSplitter, QStyle, QTabWidget, QTreeWidget, QTreeWidgetItem,
                               QVBoxLayout, QWidget)

NOME = "Cercaserie"
VERSIONE = "1.0"

# ---------------------------------------------------------------- colori

CHIARO = {"bg": "#F2F3F6", "surface": "#FFFFFF", "sunk": "#E7E9EE", "ink": "#131720", "muted": "#586172",
          "line": "#D7DBE3", "accent": "#2443D6", "accent_ink": "#FFFFFF",
          "LIBERO": "#187547", "DA VERIFICARE": "#9A5A06", "IN ARCHIVIO": "#0B6F7C", "FONTE TUA": "#6E3AAE",
          "bad": "#B4232F"}
SCURO = {"bg": "#0E1117", "surface": "#161A22", "sunk": "#1D222C", "ink": "#E7EAF0", "muted": "#98A1B2",
         "line": "#2A303C", "accent": "#7D95FF", "accent_ink": "#0E1117",
         "LIBERO": "#4FC48D", "DA VERIFICARE": "#E3A345", "IN ARCHIVIO": "#4BB8C6", "FONTE TUA": "#B98FF2",
         "bad": "#FF7A84"}
BARRE = ["#C0C0C0", "#C0C000", "#00C0C0", "#00C000", "#C000C0", "#C00000", "#0000C0"]

CATEGORIE = [
    ("LIBERO", "Liberi", "Pubblico dominio verificato: si possono guardare e scaricare."),
    ("DA VERIFICARE", "Da verificare", "Marcati pubblico dominio, ma con anno mancante o successivo al 1963: "
                                       "controlla prima di scaricare."),
    ("IN ARCHIVIO", "Archivi ufficiali", "Protetti, ma visibili gratis sul sito dell'archivio che li conserva."),
    ("FONTE TUA", "Fonti tue", "Risultati dei siti che hai aggiunto: il programma non ne verifica i diritti."),
]
ESTENSIONI_VIDEO = (".mp4", ".ogv", ".webm", ".mkv", ".avi", ".mpeg", ".mpg", ".m4v", ".mov")


def tema():
    scuro = QGuiApplication.styleHints().colorScheme() == Qt.ColorScheme.Dark
    return SCURO if scuro else CHIARO


def applica_tema(app):
    c = tema()
    app.setStyle("Fusion")
    p = QPalette()
    p.setColor(QPalette.Window, QColor(c["bg"]))
    p.setColor(QPalette.WindowText, QColor(c["ink"]))
    p.setColor(QPalette.Base, QColor(c["surface"]))
    p.setColor(QPalette.AlternateBase, QColor(c["sunk"]))
    p.setColor(QPalette.Text, QColor(c["ink"]))
    p.setColor(QPalette.Button, QColor(c["surface"]))
    p.setColor(QPalette.ButtonText, QColor(c["ink"]))
    p.setColor(QPalette.Highlight, QColor(c["accent"]))
    p.setColor(QPalette.HighlightedText, QColor(c["accent_ink"]))
    p.setColor(QPalette.PlaceholderText, QColor(c["muted"]))
    p.setColor(QPalette.ToolTipBase, QColor(c["surface"]))
    p.setColor(QPalette.ToolTipText, QColor(c["ink"]))
    p.setColor(QPalette.Link, QColor(c["accent"]))
    app.setPalette(p)
    app.setStyleSheet(f"""
        QLabel#titolo {{ font-size: 30px; font-weight: 800; letter-spacing: -0.5px; }}
        QLabel#sottotitolo, QLabel.muto {{ color: {c['muted']}; }}
        QLineEdit {{ padding: 8px 10px; border: 1px solid {c['line']}; border-radius: 8px;
                     background: {c['surface']}; font-size: 15px; }}
        QLineEdit:focus {{ border-color: {c['accent']}; }}
        QPushButton {{ padding: 7px 14px; border: 1px solid {c['line']}; border-radius: 8px; background: {c['surface']}; }}
        QPushButton:hover {{ border-color: {c['accent']}; }}
        QPushButton:disabled {{ color: {c['muted']}; }}
        QPushButton#primario {{ background: {c['accent']}; color: {c['accent_ink']}; border: 0; font-weight: 700;
                                padding: 8px 22px; font-size: 15px; }}
        QTabWidget::pane {{ border: 1px solid {c['line']}; border-radius: 8px; top: -1px; background: {c['surface']}; }}
        QTabBar::tab {{ padding: 7px 12px; margin-right: 4px; border: 1px solid {c['line']}; border-bottom: 0;
                        border-top-left-radius: 8px; border-top-right-radius: 8px; background: {c['sunk']}; }}
        QTabBar::tab:selected {{ background: {c['surface']}; font-weight: 600; }}
        QTreeWidget, QListWidget {{ border: 0; background: {c['surface']}; }}
        QTreeWidget::item, QListWidget::item {{ padding: 5px 2px; }}
        QFrame#fonte {{ background: {c['sunk']}; border-radius: 8px; }}
        QFrame#dettagli {{ background: {c['surface']}; border: 1px solid {c['line']}; border-radius: 8px; }}
        QLabel#pill {{ border-radius: 9px; padding: 2px 9px; font-weight: 600; }}
        QProgressBar {{ border: 1px solid {c['line']}; border-radius: 5px; text-align: center; height: 16px; }}
        QProgressBar::chunk {{ background: {c['accent']}; border-radius: 4px; }}
    """)


def pallino(colore, lato=12):
    pm = QPixmap(lato, lato)
    pm.fill(Qt.transparent)
    pt = QPainter(pm)
    pt.setRenderHint(QPainter.Antialiasing)
    pt.setBrush(QColor(colore))
    pt.setPen(Qt.NoPen)
    pt.drawEllipse(1, 1, lato - 2, lato - 2)
    pt.end()
    return QIcon(pm)


def icona_app():
    pm = QPixmap(256, 256)
    pm.fill(QColor("#141821"))
    pt = QPainter(pm)
    for i, col in enumerate(BARRE):
        pt.fillRect(int(i * 256 / 7), 40, int(256 / 7) + 1, 128, QColor(col))
    for i, col in enumerate(reversed(BARRE)):
        if i % 2 == 0:
            pt.fillRect(int(i * 256 / 7), 180, int(256 / 7) + 1, 20, QColor(col))
    pt.end()
    return QIcon(pm)


def apri_esterno(url):
    if url and url.startswith(("http://", "https://")):
        QDesktopServices.openUrl(QUrl(url))


def url_diretto_commons(nome_file):
    return "https://commons.wikimedia.org/wiki/Special:FilePath/" + urllib.parse.quote(nome_file.replace(" ", "_"))


def cartella_download():
    base = QStandardPaths.writableLocation(QStandardPaths.DownloadLocation) or os.path.expanduser("~")
    d = os.path.join(base, NOME)
    os.makedirs(d, exist_ok=True)
    return d


# ---------------------------------------------------------------- lavori in background

class Segnali(QObject):
    fatto = Signal(object)
    errore = Signal(object)
    avanzamento = Signal(int, int)


class Lavoro(QRunnable):
    """Esegue una funzione in un thread e restituisce l'esito con un segnale."""
    vivi = set()  # tiene in vita i segnali finché il lavoro non finisce

    def __init__(self, fn, *args):
        super().__init__()
        self.fn, self.args = fn, args
        self.segnali = Segnali()
        Lavoro.vivi.add(self.segnali)

    def run(self):
        try:
            esito = self.fn(*self.args)
            self.segnali.fatto.emit(esito)
        except Exception as e:  # noqa: BLE001 - l'errore va mostrato, non deve fermare l'app
            self.segnali.errore.emit(e)
        finally:
            QTimer.singleShot(0, lambda: Lavoro.vivi.discard(self.segnali))


def esegui(fn, *args, fatto=None, errore=None):
    lav = Lavoro(fn, *args)
    if fatto:
        lav.segnali.fatto.connect(fatto)
    if errore:
        lav.segnali.errore.connect(errore)
    QThreadPool.globalInstance().start(lav)
    return lav


# ---------------------------------------------------------------- fonti

def _ia(t, c, m):
    r, tot, esaminati, esclusi = cs.ia_cerca(t, m, c)
    return r, f"{tot} trovati · {esclusi} esclusi"


def _eu(t, c, m):
    r, tot = cs.eu_cerca(t, m, c)
    return r, f"{tot} trovati"


def _cm(t, c, m):
    r, tot = cs.commons_cerca(t, m, c)
    return r, f"{tot} trovati · {len(r)} pertinenti"


def _wd(t, c, m):
    r, tot = cs.wd_cerca(t, m, c)
    return r, f"{tot} opere"


def _loc(t, c, m):
    r, catalogo = cs.loc_cerca(t, m, c)
    return r, f"{len(r)} online · {catalogo} solo in sede"


def _tue(t, c, m):
    fonti = az.carica_fonti()
    out, errori = [], 0
    for f in fonti:
        try:
            trovati = az.cerca_in_fonte(f, t + (f" {c}" if c else ""), m)
        except Exception:  # noqa: BLE001
            errori += 1
            continue
        for titolo, link in trovati:
            out.append({"fonte": f["sito"], "categoria": "FONTE TUA",
                        "diritti": "non verificati: controlla prima di scaricare",
                        "titolo": titolo or link, "anno": "", "fornitore": f.get("nome") or f["tipo"],
                        "link": link, "video": []})
    if not fonti:
        return out, "nessuna fonte aggiunta"
    return out, f"{len(fonti)} siti · {len(out)} risultati" + (f" · {errori} non rispondono" if errori else "")


FONTI = [("ia", "Internet Archive", _ia), ("eu", "Europeana", _eu), ("cm", "Wikimedia Commons", _cm),
         ("wd", "Wikidata", _wd), ("loc", "Library of Congress", _loc), ("tue", "Fonti tue", _tue)]


def messaggio_errore(e):
    codice = getattr(e, "code", None)
    if codice == 429:
        return "troppe richieste, riprova tra poco"
    if codice == 401:
        return "chiave non valida"
    return "non risponde"


# ---------------------------------------------------------------- piccoli componenti

class Barre(QWidget):
    def __init__(self):
        super().__init__()
        self.setFixedHeight(6)

    def paintEvent(self, _):
        pt = QPainter(self)
        w = self.width()
        for i, col in enumerate(BARRE):
            pt.fillRect(int(i * w / 7), 0, int(w / 7) + 1, 6, QColor(col))


class StatoFonte(QFrame):
    """Riquadro con lo stato di una fonte; se non ha risposto, un clic la riprova."""
    riprova = Signal(str)

    def __init__(self, chiave, nome):
        super().__init__()
        self.setObjectName("fonte")
        self.chiave = chiave
        lay = QHBoxLayout(self)
        lay.setContentsMargins(10, 6, 10, 6)
        self.punto = QLabel()
        self.nome = QLabel(nome)
        f = self.nome.font()
        f.setBold(True)
        self.nome.setFont(f)
        self.nota = QLabel("")
        self.nota.setProperty("class", "muto")
        self.nota.setWordWrap(True)
        testo = QVBoxLayout()
        testo.setSpacing(0)
        testo.addWidget(self.nome)
        testo.addWidget(self.nota)
        lay.addWidget(self.punto, 0, Qt.AlignTop)
        lay.addLayout(testo, 1)
        self.imposta("attesa", "")

    def imposta(self, stato, nota):
        c = tema()
        colore = {"ok": c["LIBERO"], "errore": c["bad"], "carico": c["accent"]}.get(stato, c["muted"])
        self.punto.setPixmap(pallino(colore, 10).pixmap(10, 10))
        self.stato = stato
        self.nota.setText(nota + (" · clic per riprovare" if stato == "errore" else ""))
        self.setCursor(Qt.PointingHandCursor if stato == "errore" else Qt.ArrowCursor)

    def mouseReleaseEvent(self, ev):
        if self.stato == "errore":
            self.riprova.emit(self.chiave)
        super().mouseReleaseEvent(ev)


class Pill(QLabel):
    def imposta(self, categoria):
        c = tema()
        nomi = {k: n for k, n, _ in CATEGORIE}
        self.setObjectName("pill")
        self.setText(nomi.get(categoria, categoria))
        colore = QColor(c.get(categoria, c["muted"]))
        sfondo = QColor(colore)
        sfondo.setAlpha(40)
        self.setStyleSheet(f"color: {colore.name()}; background: rgba({sfondo.red()},{sfondo.green()},"
                           f"{sfondo.blue()},{sfondo.alpha()}); border-radius: 9px; padding: 2px 9px; font-weight: 600;")


# ---------------------------------------------------------------- lettore video

class Lettore(QWidget):
    scarica = Signal(str, str)

    def __init__(self):
        super().__init__(None, Qt.Window)
        self.setWindowTitle(f"{NOME} · lettore")
        self.setWindowIcon(icona_app())
        self.resize(960, 600)
        self.video = QVideoWidget()
        self.audio = QAudioOutput()
        self.player = QMediaPlayer()
        self.player.setAudioOutput(self.audio)
        self.player.setVideoOutput(self.video)
        self.url = self.nome = ""

        st = self.style()
        self.play = QPushButton()
        self.play.setIcon(st.standardIcon(QStyle.SP_MediaPlay))
        self.play.clicked.connect(self.alterna)
        self.barra = QSlider(Qt.Horizontal)
        self.barra.sliderMoved.connect(self.player.setPosition)
        self.tempo = QLabel("0:00 / 0:00")
        self.volume = QSlider(Qt.Horizontal)
        self.volume.setRange(0, 100)
        self.volume.setValue(80)
        self.volume.setFixedWidth(100)
        self.volume.valueChanged.connect(lambda v: self.audio.setVolume(v / 100))
        self.audio.setVolume(0.8)
        schermo = QPushButton("Schermo intero")
        schermo.clicked.connect(self.schermo_intero)
        self.giu = QPushButton("Scarica")
        self.giu.clicked.connect(lambda: self.scarica.emit(self.url, self.nome))
        self.messaggio = QLabel("")
        self.messaggio.setWordWrap(True)

        comandi = QHBoxLayout()
        comandi.addWidget(self.play)
        comandi.addWidget(self.barra, 1)
        comandi.addWidget(self.tempo)
        comandi.addWidget(QLabel("Volume"))
        comandi.addWidget(self.volume)
        comandi.addWidget(schermo)
        comandi.addWidget(self.giu)
        lay = QVBoxLayout(self)
        lay.addWidget(self.video, 1)
        lay.addWidget(self.messaggio)
        lay.addLayout(comandi)

        self.player.positionChanged.connect(self.posizione)
        self.player.durationChanged.connect(lambda d: self.barra.setRange(0, d))
        self.player.playbackStateChanged.connect(self.stato)
        self.player.errorOccurred.connect(self.errore)
        for tasto, fn in ((Qt.Key_Space, self.alterna), (Qt.Key_Escape, self.esci_schermo)):
            azione = QAction(self)
            azione.setShortcut(QKeySequence(tasto))
            azione.triggered.connect(fn)
            self.addAction(azione)

    def apri(self, url, nome):
        self.url, self.nome = url, nome
        self.setWindowTitle(f"{nome} · {NOME}")
        self.messaggio.setText("Carico il video… (i file grandi possono richiedere qualche secondo)")
        self.player.setSource(QUrl(url))
        self.player.play()
        self.show()
        self.raise_()
        self.activateWindow()

    def alterna(self):
        if self.player.playbackState() == QMediaPlayer.PlayingState:
            self.player.pause()
        else:
            self.player.play()

    def posizione(self, ms):
        if not self.barra.isSliderDown():
            self.barra.setValue(ms)
        if ms > 0:
            self.messaggio.setText("")
        fmt = lambda x: f"{x // 3600000}:{x // 60000 % 60:02d}:{x // 1000 % 60:02d}" if x >= 3600000 \
            else f"{x // 60000}:{x // 1000 % 60:02d}"
        self.tempo.setText(f"{fmt(ms)} / {fmt(self.player.duration())}")

    def stato(self, s):
        icona = QStyle.SP_MediaPause if s == QMediaPlayer.PlayingState else QStyle.SP_MediaPlay
        self.play.setIcon(self.style().standardIcon(icona))

    def errore(self, _err, testo):
        self.messaggio.setText("Questo video non si riesce a riprodurre qui (formato non supportato o file non "
                               "raggiungibile). Puoi scaricarlo e aprirlo con un altro lettore.")

    def schermo_intero(self):
        self.video.setFullScreen(not self.video.isFullScreen())

    def esci_schermo(self):
        if self.video.isFullScreen():
            self.video.setFullScreen(False)

    def closeEvent(self, ev):
        self.player.stop()
        super().closeEvent(ev)


# ---------------------------------------------------------------- download

class Scaricamento(QRunnable):
    def __init__(self, url, percorso):
        super().__init__()
        self.url, self.percorso = url, percorso
        self.segnali = Segnali()
        self.annullato = False
        Lavoro.vivi.add(self.segnali)

    def run(self):
        parziale = self.percorso + ".parziale"
        try:
            req = urllib.request.Request(self.url, headers={"User-Agent": cs.UA})
            with urllib.request.urlopen(req, timeout=60) as r, open(parziale, "wb") as f:
                totale = int(r.headers.get("Content-Length") or 0)
                fatti = 0
                while not self.annullato:
                    blocco = r.read(256 * 1024)
                    if not blocco:
                        break
                    f.write(blocco)
                    fatti += len(blocco)
                    self.segnali.avanzamento.emit(fatti, totale)
            if self.annullato:
                os.remove(parziale)
                self.segnali.errore.emit("annullato")
            else:
                os.replace(parziale, self.percorso)
                self.segnali.fatto.emit(self.percorso)
        except Exception as e:  # noqa: BLE001
            try:
                os.remove(parziale)
            except OSError:
                pass
            self.segnali.errore.emit(str(e))
        finally:
            QTimer.singleShot(0, lambda: Lavoro.vivi.discard(self.segnali))


def nome_file_sicuro(nome):
    nome = urllib.parse.unquote(nome.rsplit("/", 1)[-1].split("?")[0]) or "video"
    nome = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", nome).strip(" .") or "video"
    return nome[:150]


class PannelloDownload(QWidget):
    def __init__(self):
        super().__init__()
        self.lista = QVBoxLayout()
        self.lista.addStretch(1)
        self.vuoto = QLabel("Nessun download. Scegli un video libero e premi «Scarica».")
        self.vuoto.setProperty("class", "muto")
        apri = QPushButton("Apri la cartella Download")
        apri.clicked.connect(lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(cartella_download())))
        alto = QHBoxLayout()
        alto.addWidget(QLabel(f"I file vengono salvati in: {cartella_download()}"), 1)
        alto.addWidget(apri)
        lay = QVBoxLayout(self)
        lay.addLayout(alto)
        lay.addWidget(self.vuoto)
        lay.addLayout(self.lista, 1)

    def aggiungi(self, url, nome):
        self.vuoto.hide()
        cartella = cartella_download()
        base = nome_file_sicuro(nome or url)
        percorso, n = os.path.join(cartella, base), 1
        radice, ext = os.path.splitext(base)
        while os.path.exists(percorso) or os.path.exists(percorso + ".parziale"):
            percorso = os.path.join(cartella, f"{radice} ({n}){ext}")
            n += 1
        riga = QFrame()
        riga.setObjectName("fonte")
        rl = QHBoxLayout(riga)
        etichetta = QLabel(os.path.basename(percorso))
        barra = QProgressBar()
        barra.setRange(0, 0)
        stato = QLabel("in corso")
        stato.setProperty("class", "muto")
        bottone = QPushButton("Annulla")
        rl.addWidget(etichetta, 2)
        rl.addWidget(barra, 2)
        rl.addWidget(stato)
        rl.addWidget(bottone)
        self.lista.insertWidget(0, riga)

        lav = Scaricamento(url, percorso)

        def avanza(fatti, totale):
            if totale:
                barra.setRange(0, 100)
                barra.setValue(int(fatti * 100 / totale))
            stato.setText(f"{fatti / 1e6:.1f} MB" + (f" di {totale / 1e6:.1f}" if totale else ""))

        def fatto(p):
            barra.setRange(0, 100)
            barra.setValue(100)
            stato.setText("completato")
            bottone.setText("Mostra")
            bottone.clicked.disconnect()
            bottone.clicked.connect(lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(os.path.dirname(p))))

        def errore(msg):
            barra.setRange(0, 100)
            barra.setValue(0)
            stato.setText("annullato" if msg == "annullato" else "non riuscito")
            bottone.setEnabled(False)

        lav.segnali.avanzamento.connect(avanza)
        lav.segnali.fatto.connect(fatto)
        lav.segnali.errore.connect(errore)
        bottone.clicked.connect(lambda: setattr(lav, "annullato", True))
        QThreadPool.globalInstance().start(lav)


# ---------------------------------------------------------------- pannello dettagli

class Dettagli(QFrame):
    guarda = Signal(str, str)
    scarica = Signal(str, str)

    def __init__(self):
        super().__init__()
        self.setObjectName("dettagli")
        self.r = None
        self.titolo = QLabel("Scegli un risultato per vedere i dettagli.")
        self.titolo.setWordWrap(True)
        f = self.titolo.font()
        f.setPointSize(f.pointSize() + 3)
        f.setBold(True)
        self.titolo.setFont(f)
        self.pill = Pill()
        self.pill.hide()
        self.meta = QLabel("")
        self.meta.setWordWrap(True)
        self.meta.setProperty("class", "muto")
        self.meta.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.pagina = QPushButton("Apri la pagina nel browser")
        self.pagina.clicked.connect(lambda: apri_esterno(self.r and self.r.get("link")))
        self.pagina.hide()

        self.etichetta_file = QLabel("Video")
        self.etichetta_file.setFont(f)
        self.files = QListWidget()
        self.files.itemDoubleClicked.connect(lambda it: self._azione(it, "guarda"))
        self.b_guarda = QPushButton("Guarda")
        self.b_guarda.setObjectName("primario")
        self.b_guarda.clicked.connect(lambda: self._azione(self.files.currentItem(), "guarda"))
        self.b_scarica = QPushButton("Scarica")
        self.b_scarica.clicked.connect(lambda: self._azione(self.files.currentItem(), "scarica"))
        self.b_torrent = QPushButton("Scarica tutto (torrent)")
        self.b_torrent.setToolTip("Scarica il file .torrent di Internet Archive, da aprire con il tuo programma torrent")
        self.b_torrent.clicked.connect(self._torrent)
        self.files.currentItemChanged.connect(self._aggiorna_bottoni)
        bott = QHBoxLayout()
        bott.addWidget(self.b_guarda)
        bott.addWidget(self.b_scarica)
        bott.addStretch(1)
        bott.addWidget(self.b_torrent)
        self.blocco_file = QWidget()
        bl = QVBoxLayout(self.blocco_file)
        bl.setContentsMargins(0, 8, 0, 0)
        bl.addWidget(self.etichetta_file)
        bl.addWidget(self.files, 1)
        bl.addLayout(bott)
        self.blocco_file.hide()

        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 16, 16, 16)
        lay.addWidget(self.titolo)
        riga = QHBoxLayout()
        riga.addWidget(self.pill)
        riga.addStretch(1)
        lay.addLayout(riga)
        lay.addWidget(self.meta)
        lay.addWidget(self.pagina, 0, Qt.AlignLeft)
        lay.addWidget(self.blocco_file, 1)
        lay.addStretch(0)
        self._gen = 0

    def mostra(self, r):
        self.r = r
        self._gen += 1
        self.titolo.setText(r["titolo"])
        self.pill.imposta(r["categoria"])
        self.pill.show()
        parti = [p for p in (r.get("anno"), r.get("fonte"), r.get("fornitore")) if p]
        self.meta.setText(" · ".join(parti) + f"\nDiritti: {r.get('diritti', '')}")
        self.pagina.setVisible(bool(r.get("link")))
        self.files.clear()
        self.b_torrent.setVisible(False)
        if r["categoria"] != "LIBERO":
            self.blocco_file.hide()
            return
        self.blocco_file.show()
        for nome, url in r.get("video", []):
            self._aggiungi_file(nome, url)
        ia_id = r.get("id") if r.get("fonte") == "Internet Archive" else None
        if not ia_id:
            ia_id = next((u.rsplit("/", 1)[1] for n, u in r.get("video", []) if n.startswith("Internet Archive")), None)
        if ia_id:
            self.ia_id = urllib.parse.unquote(ia_id)
            self.b_torrent.setVisible(True)
            self.etichetta_file.setText("Video · carico i file…")
            gen = self._gen
            esegui(cs.ia_file_video, self.ia_id, fatto=lambda lista: self._file_ia(gen, lista),
                   errore=lambda _e: self._file_ia(gen, None))
        else:
            self.etichetta_file.setText("Video")
        self._aggiorna_bottoni()

    def _aggiungi_file(self, nome, url):
        """Classifica ogni collegamento: file riproducibile, pagina Commons o link esterno."""
        if nome.startswith("Internet Archive") and "/details/" in url:
            return  # i file veri arrivano dall'elenco dell'elemento
        if "commons.wikimedia.org/wiki/File:" in url:
            file = urllib.parse.unquote(url.split("File:", 1)[1])
            it = QListWidgetItem(f"▶  {file}")
            it.setData(Qt.UserRole, ("diretto", url_diretto_commons(file), file))
        elif urllib.parse.urlsplit(url).path.lower().endswith(ESTENSIONI_VIDEO):
            it = QListWidgetItem(f"▶  {nome}")
            it.setData(Qt.UserRole, ("diretto", url, nome))
        else:
            it = QListWidgetItem(f"↗  {nome} (si apre nel browser)")
            it.setData(Qt.UserRole, ("esterno", url, nome))
        self.files.addItem(it)

    def _file_ia(self, gen, lista):
        if gen != self._gen:
            return
        if lista is None:
            self.etichetta_file.setText("Video · elenco non disponibile, riprova")
            return
        for nome, url in lista:
            it = QListWidgetItem(f"▶  {nome}")
            it.setData(Qt.UserRole, ("diretto", url, nome))
            self.files.addItem(it)
        self.etichetta_file.setText(f"Video · {self.files.count()} file")
        if self.files.count() and not self.files.currentItem():
            self.files.setCurrentRow(0)

    def _aggiorna_bottoni(self, *_):
        it = self.files.currentItem()
        tipo = it.data(Qt.UserRole)[0] if it else None
        self.b_guarda.setEnabled(it is not None)
        self.b_guarda.setText("Apri nel browser" if tipo == "esterno" else "Guarda")
        self.b_scarica.setEnabled(tipo == "diretto")

    def _azione(self, it, azione):
        if not it:
            return
        tipo, url, nome = it.data(Qt.UserRole)
        if tipo == "esterno":
            apri_esterno(url)
        elif azione == "guarda":
            self.guarda.emit(url, nome)
        else:
            self.scarica.emit(url, nome)

    def _torrent(self):
        q = urllib.parse.quote(self.ia_id)
        self.scarica.emit(f"https://archive.org/download/{q}/{q}_archive.torrent", f"{self.ia_id}.torrent")


# ---------------------------------------------------------------- impostazioni e fonti tue

class Impostazioni(QDialog):
    def __init__(self, parent, s):
        super().__init__(parent)
        self.setWindowTitle("Impostazioni")
        self.s = s
        self.tmdb = QLineEdit(s.value("tmdb", ""))
        self.tmdb.setEchoMode(QLineEdit.Password)
        self.tmdb.setPlaceholderText("eyJ… (facoltativo)")
        self.europeana = QLineEdit(s.value("europeana", ""))
        self.europeana.setPlaceholderText("api2demo")
        self.massimo = QSpinBox()
        self.massimo.setRange(10, 200)
        self.massimo.setSingleStep(10)
        self.massimo.setValue(int(s.value("massimo", 100)))
        form = QFormLayout()
        form.addRow("Token TMDB", self.tmdb)
        nota = QLabel("Facoltativo. Serve solo per «Dove vederlo in Italia»: è l'«API Read Access Token» lungo "
                      "della pagina API del tuo account su themoviedb.org.")
        nota.setWordWrap(True)
        nota.setProperty("class", "muto")
        form.addRow("", nota)
        form.addRow("Chiave Europeana", self.europeana)
        form.addRow("Risultati per fonte", self.massimo)
        bb = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        bb.button(QDialogButtonBox.Save).setText("Salva")
        bb.button(QDialogButtonBox.Cancel).setText("Annulla")
        bb.accepted.connect(self.salva)
        bb.rejected.connect(self.reject)
        lay = QVBoxLayout(self)
        lay.addLayout(form)
        lay.addWidget(bb)
        self.resize(560, 0)

    def salva(self):
        self.s.setValue("tmdb", self.tmdb.text().strip())
        self.s.setValue("europeana", self.europeana.text().strip())
        self.s.setValue("massimo", self.massimo.value())
        self.accept()


class FontiTue(QDialog):
    def __init__(self, parent):
        super().__init__(parent)
        self.setWindowTitle("Fonti tue")
        self.resize(720, 560)
        spiega = QLabel("Scrivi l'indirizzo di un sito: il programma guarda se offre una ricerca pubblica standard "
                        "(OpenSearch o WordPress) e, se sì, puoi aggiungerlo alle ricerche. Rispetta le regole del "
                        "sito (robots.txt) e non aggira login o protezioni. Dei risultati non verifica i diritti.")
        spiega.setWordWrap(True)
        self.url = QLineEdit()
        self.url.setPlaceholderText("https://esempio.org")
        self.url.returnPressed.connect(self.analizza)
        self.b_analizza = QPushButton("Analizza")
        self.b_analizza.setObjectName("primario")
        self.b_analizza.clicked.connect(self.analizza)
        riga = QHBoxLayout()
        riga.addWidget(self.url, 1)
        riga.addWidget(self.b_analizza)
        self.metodi = QListWidget()
        self.b_aggiungi = QPushButton("Aggiungi il metodo scelto")
        self.b_aggiungi.setEnabled(False)
        self.b_aggiungi.clicked.connect(self.aggiungi)
        self.metodi.currentItemChanged.connect(lambda it, _p: self.b_aggiungi.setEnabled(it is not None))
        self.note = QPlainTextEdit()
        self.note.setReadOnly(True)
        self.note.setPlaceholderText("Qui compare cosa offre il sito.")
        self.salvate = QListWidget()
        self.b_rimuovi = QPushButton("Rimuovi")
        self.b_rimuovi.clicked.connect(self.rimuovi)
        lay = QVBoxLayout(self)
        lay.addWidget(spiega)
        lay.addLayout(riga)
        lay.addWidget(QLabel("Modi per cercare in automatico"))
        lay.addWidget(self.metodi, 1)
        lay.addWidget(self.b_aggiungi, 0, Qt.AlignRight)
        lay.addWidget(self.note, 1)
        lay.addWidget(QLabel("Fonti aggiunte"))
        lay.addWidget(self.salvate, 1)
        lay.addWidget(self.b_rimuovi, 0, Qt.AlignRight)
        self.esito = None
        self.ricarica()

    def ricarica(self):
        self.salvate.clear()
        for f in az.carica_fonti():
            it = QListWidgetItem(f"{f['sito']}   ·   {f['modello']}")
            it.setData(Qt.UserRole, f["sito"])
            self.salvate.addItem(it)
        if not self.salvate.count():
            self.salvate.addItem("Nessuna fonte aggiunta finora.")

    def analizza(self):
        url = self.url.text().strip()
        if not url:
            return
        self.b_analizza.setEnabled(False)
        self.metodi.clear()
        self.note.setPlainText("Analizzo il sito…")
        esegui(az.analizza, url, fatto=self._esito, errore=self._errore)

    def _esito(self, e):
        self.b_analizza.setEnabled(True)
        self.esito = e
        for m in e["metodi"]:
            it = QListWidgetItem(f"{m['nome'] or m['tipo']}   ·   {m['modello']}")
            it.setData(Qt.UserRole, m)
            self.metodi.addItem(it)
        testo = [f"{e['sito']}  {e.get('titolo', '')}".strip(), ""] + [f"• {n}" for n in e["note"]]
        self.note.setPlainText("\n".join(testo))

    def _errore(self, err):
        self.b_analizza.setEnabled(True)
        self.note.setPlainText(f"Analisi non riuscita: {err}")

    def aggiungi(self):
        it = self.metodi.currentItem()
        if not it or not self.esito:
            return
        m = it.data(Qt.UserRole)
        az.salva_fonte(self.esito["sito"], {"tipo": m["tipo"], "nome": m.get("nome", ""), "modello": m["modello"]})
        self.ricarica()
        self.b_aggiungi.setText("Aggiunta")
        QTimer.singleShot(1500, lambda: self.b_aggiungi.setText("Aggiungi il metodo scelto"))

    def rimuovi(self):
        it = self.salvate.currentItem()
        sito = it.data(Qt.UserRole) if it else None
        if sito:
            az.rimuovi_fonte(sito)
            self.ricarica()


# ---------------------------------------------------------------- finestra principale

class Finestra(QMainWindow):
    def __init__(self):
        super().__init__()
        self.s = QSettings("Cercaserie", "Cercaserie")
        self.applica_impostazioni()
        self.setWindowTitle(NOME)
        self.setWindowIcon(icona_app())
        self.resize(1200, 780)
        self.risultati = []
        self.gen = 0
        self.lettore = None

        # intestazione e ricerca
        titolo = QLabel(NOME)
        titolo.setObjectName("titolo")
        sotto = QLabel("Serie TV, film e video d'epoca negli archivi pubblici. Solo fonti legali.")
        sotto.setObjectName("sottotitolo")
        self.termine = QLineEdit()
        self.termine.setPlaceholderText("Titolo, attore o argomento (es. Charlie Chaplin, Bonanza, sceneggiato)")
        self.termine.returnPressed.connect(self.cerca)
        self.contesto = QLineEdit()
        self.contesto.setPlaceholderText("Affina (facoltativo)")
        self.contesto.setToolTip("Una parola o un nome che deve comparire anche nella scheda: utile per titoli "
                                 "brevi o numerici come «227» o «24».")
        self.contesto.setMaximumWidth(260)
        self.contesto.returnPressed.connect(self.cerca)
        cerca = QPushButton("Cerca")
        cerca.setObjectName("primario")
        cerca.clicked.connect(self.cerca)
        riga = QHBoxLayout()
        riga.addWidget(self.termine, 1)
        riga.addWidget(self.contesto)
        riga.addWidget(cerca)

        # stato delle fonti
        self.stati = {}
        griglia = QGridLayout()
        griglia.setSpacing(6)
        for i, (k, nome, _fn) in enumerate(FONTI + [("tmdb", "Dove vederlo (TMDB)", None)]):
            w = StatoFonte(k, nome)
            w.riprova.connect(self.riprova)
            self.stati[k] = w
            griglia.addWidget(w, i // 4, i % 4)

        # schede risultati
        self.schede = QTabWidget()
        self.alberi = {}
        for cat, nome, desc in CATEGORIE:
            albero = QTreeWidget()
            albero.setHeaderLabels(["Anno", "Titolo", "Fonte", "Diritti"])
            albero.setRootIsDecorated(False)
            albero.setUniformRowHeights(True)
            albero.setSortingEnabled(True)
            albero.setSelectionMode(QAbstractItemView.SingleSelection)
            h = albero.header()
            h.setSectionResizeMode(0, QHeaderView.ResizeToContents)
            h.setSectionResizeMode(1, QHeaderView.Stretch)
            h.setSectionResizeMode(2, QHeaderView.ResizeToContents)
            h.setSectionResizeMode(3, QHeaderView.Interactive)
            h.resizeSection(3, 220)
            albero.setToolTip(desc)
            albero.currentItemChanged.connect(self.seleziona)
            albero.itemDoubleClicked.connect(self.doppio_clic)
            self.alberi[cat] = albero
            self.schede.addTab(albero, nome)
        self.dove = QTreeWidget()
        self.dove.setHeaderLabels(["Titolo", "Tipo", "Anno", "Dove si vede in Italia"])
        self.dove.setRootIsDecorated(False)
        self.dove.setWordWrap(True)
        self.dove.header().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        self.dove.header().setSectionResizeMode(3, QHeaderView.Stretch)
        self.dove.itemDoubleClicked.connect(lambda it, _c: apri_esterno(it.data(0, Qt.UserRole)))
        self.schede.addTab(self.dove, "Dove vederlo")
        self.mano = QListWidget()
        self.mano.itemDoubleClicked.connect(lambda it: apri_esterno(it.data(Qt.UserRole)))
        self.schede.addTab(self.mano, "Cerca a mano")
        self.download = PannelloDownload()
        self.schede.addTab(self.download, "Download")

        self.dettagli = Dettagli()
        self.dettagli.guarda.connect(self.guarda)
        self.dettagli.scarica.connect(self.scarica)
        divisore = QSplitter(Qt.Horizontal)
        divisore.addWidget(self.schede)
        divisore.addWidget(self.dettagli)
        divisore.setStretchFactor(0, 3)
        divisore.setStretchFactor(1, 2)
        divisore.setSizes([720, 460])

        corpo = QWidget()
        cl = QVBoxLayout(corpo)
        cl.setContentsMargins(20, 14, 20, 16)
        cl.setSpacing(10)
        cl.addWidget(titolo)
        cl.addWidget(sotto)
        cl.addLayout(riga)
        cl.addLayout(griglia)
        cl.addWidget(divisore, 1)
        centro = QWidget()
        lay = QVBoxLayout(centro)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        lay.addWidget(Barre())
        lay.addWidget(corpo, 1)
        self.setCentralWidget(centro)
        self.menu()
        self.statusBar().showMessage("Scrivi cosa cerchi e premi Invio.")

        ultima = self.s.value("ultima", "")
        if ultima:
            self.termine.setText(ultima)
            self.contesto.setText(self.s.value("ultimo_contesto", ""))

    def menu(self):
        m = self.menuBar().addMenu("Cercaserie")
        for testo, scorciatoia, fn in (
                ("Impostazioni…", QKeySequence.Preferences, self.impostazioni),
                ("Fonti tue…", "Ctrl+Shift+F", self.fonti_tue),
                ("Apri la cartella Download", "Ctrl+Shift+D",
                 lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(cartella_download()))),
                (None, None, None),
                ("Esci", QKeySequence.Quit, self.close)):
            if testo is None:
                m.addSeparator()
                continue
            a = QAction(testo, self)
            a.setShortcut(QKeySequence(scorciatoia))
            a.triggered.connect(fn)
            if testo == "Impostazioni…":
                a.setMenuRole(QAction.PreferencesRole)
            elif testo == "Esci":
                a.setMenuRole(QAction.QuitRole)
            m.addAction(a)
        aiuto = self.menuBar().addMenu("Aiuto")
        a = QAction("Come vengono classificati i video", self)
        a.triggered.connect(self.spiegazione)
        aiuto.addAction(a)
        b = QAction(f"Informazioni su {NOME}", self)
        b.setMenuRole(QAction.AboutRole)
        b.triggered.connect(lambda: QMessageBox.about(
            self, NOME, f"{NOME} {VERSIONE}\n\nCerca serie TV, film e video d'epoca negli archivi pubblici: "
                        "Internet Archive, Europeana, Wikimedia Commons, Wikidata e Library of Congress.\n\n"
                        "Dati di disponibilità in Italia forniti da JustWatch tramite TMDB."))
        aiuto.addAction(b)

    def spiegazione(self):
        QMessageBox.information(self, "Come vengono classificati i video", "\n\n".join(
            [f"{nome}: {desc}" for _c, nome, desc in CATEGORIE] +
            ["I caricamenti senza licenza o con una licenza dichiarata da chi carica vengono esclusi, perché "
             "spesso sono copie non autorizzate. Il criterio è prudente e non è una consulenza legale."]))

    def applica_impostazioni(self):
        cs.TMDB_TOKEN = self.s.value("tmdb", "") or ""
        cs.EUROPEANA_KEY = self.s.value("europeana", "") or "api2demo"

    def impostazioni(self):
        if Impostazioni(self, self.s).exec():
            self.applica_impostazioni()
            self.statusBar().showMessage("Impostazioni salvate.", 4000)

    def fonti_tue(self):
        FontiTue(self).exec()

    # --- ricerca
    def cerca(self):
        t, c = self.termine.text().strip(), self.contesto.text().strip()
        if not t:
            self.termine.setFocus()
            return
        self.s.setValue("ultima", t)
        self.s.setValue("ultimo_contesto", c)
        self.gen += 1
        self.risultati = []
        self.t, self.c = t, c
        self.massimo = int(self.s.value("massimo", 100))
        for albero in self.alberi.values():
            albero.clear()
        self.aggiorna_titoli()
        self.statusBar().showMessage(f"Cerco «{t}» negli archivi…")
        for k, _nome, _fn in FONTI:
            self.lancia(k)
        self.lancia_tmdb()
        self.riempi_mano(t + (f" {c}" if c else ""))

    def lancia(self, chiave):
        fn = dict((k, f) for k, _n, f in FONTI)[chiave]
        gen = self.gen
        self.stati[chiave].imposta("carico", "cerco…")
        esegui(fn, self.t, self.c, self.massimo,
               fatto=lambda esito: self.arrivati(gen, chiave, esito),
               errore=lambda e: self.fallita(gen, chiave, e))

    def riprova(self, chiave):
        if chiave == "tmdb":
            self.lancia_tmdb()
        elif self.gen:
            self.lancia(chiave)

    def arrivati(self, gen, chiave, esito):
        if gen != self.gen:
            return
        risultati, nota = esito
        self.stati[chiave].imposta("ok", nota)
        self.risultati = [r for r in self.risultati if r.get("_f") != chiave]
        c = tema()
        for r in risultati:
            r["_f"] = chiave
            self.risultati.append(r)
            albero = self.alberi.get(r["categoria"])
            if albero is None:
                continue
            it = QTreeWidgetItem([r.get("anno") or "", r["titolo"], r["fonte"], r.get("diritti", "")])
            it.setIcon(1, pallino(c.get(r["categoria"], c["muted"])))
            it.setToolTip(1, r["titolo"])
            it.setData(0, Qt.UserRole, len(self.risultati) - 1)
            albero.addTopLevelItem(it)
        self.aggiorna_titoli()

    def fallita(self, gen, chiave, e):
        if gen == self.gen:
            self.stati[chiave].imposta("errore", messaggio_errore(e))

    def aggiorna_titoli(self):
        for i, (cat, nome, _d) in enumerate(CATEGORIE):
            n = self.alberi[cat].topLevelItemCount()
            self.schede.setTabText(i, f"{nome} ({n})" if n else nome)
        tot = len(self.risultati)
        if self.gen:
            self.statusBar().showMessage(f"«{self.t}»: {tot} risultati finora. Doppio clic su un video libero per "
                                         "guardarlo.")

    def lancia_tmdb(self):
        self.dove.clear()
        if not cs.TMDB_TOKEN:
            self.stati["tmdb"].imposta("attesa", "facoltativo: serve il token")
            it = QTreeWidgetItem(["Per sapere dove vedere un titolo in Italia inserisci il token TMDB nelle "
                                  "impostazioni (facoltativo). Senza, usa JustWatch in «Da cercare a mano»."])
            it.setFirstColumnSpanned(True)
            self.dove.addTopLevelItem(it)
            return
        gen = self.gen
        self.stati["tmdb"].imposta("carico", "cerco…")
        esegui(cs.dove_vederlo, self.t, fatto=lambda lst: self._tmdb(gen, lst),
               errore=lambda e: self._tmdb_err(gen, e))

    def _tmdb(self, gen, lista):
        if gen != self.gen:
            return
        self.stati["tmdb"].imposta("ok", f"{len(lista)} titoli")
        for t in lista:
            offerte = "; ".join(f"{modo}: {', '.join(nomi)}" for modo, nomi in t["offerte"].items()) \
                or "non risulta su piattaforme italiane"
            it = QTreeWidgetItem([t["titolo"], t["tipo"], t["anno"], offerte])
            it.setToolTip(3, offerte)
            it.setData(0, Qt.UserRole, t["link"])
            self.dove.addTopLevelItem(it)
        self.schede.setTabText(len(CATEGORIE), f"Dove vederlo ({len(lista)})")

    def _tmdb_err(self, gen, e):
        if gen == self.gen:
            self.stati["tmdb"].imposta("errore", "token non valido" if getattr(e, "code", 0) == 401
                                       else "non risponde")

    def riempi_mano(self, q):
        self.mano.clear()
        for nome, url in cs.link_di_ricerca(q):
            it = QListWidgetItem(f"↗  {nome}")
            it.setData(Qt.UserRole, url)
            it.setToolTip(url)
            self.mano.addItem(it)
        nota = QListWidgetItem("Doppio clic per aprire il sito nel browser.")
        nota.setFlags(Qt.NoItemFlags)
        self.mano.addItem(nota)

    # --- selezione, lettore, download
    def seleziona(self, it, _prec=None):
        if it is None:
            return
        i = it.data(0, Qt.UserRole)
        if i is not None and i < len(self.risultati):
            self.dettagli.mostra(self.risultati[i])

    def doppio_clic(self, it, _col):
        self.seleziona(it)
        r = self.dettagli.r
        if r and r["categoria"] != "LIBERO":
            apri_esterno(r.get("link"))

    def guarda(self, url, nome):
        if self.lettore is None:
            self.lettore = Lettore()
            self.lettore.scarica.connect(self.scarica)
        self.lettore.apri(url, nome)

    def scarica(self, url, nome):
        self.download.aggiungi(url, nome)
        self.schede.setTabText(self.schede.indexOf(self.download), "Download ●")
        self.statusBar().showMessage(f"Scarico «{nome}» nella cartella Download/{NOME}.", 5000)


def main():
    if "--self-test" in sys.argv:
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    app = QApplication(sys.argv)
    app.setApplicationName(NOME)
    app.setOrganizationName(NOME)
    app.setWindowIcon(icona_app())
    applica_tema(app)
    w = Finestra()
    w.show()
    if "--self-test" in sys.argv:
        # prova d'avvio per i pacchetti: costruisce tutto, compreso il lettore, ed esce
        w.guarda("https://archive.org/", "prova")
        w.lettore.close()
        QTimer.singleShot(800, lambda: (print("avvio ok", flush=True), app.quit()))
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
