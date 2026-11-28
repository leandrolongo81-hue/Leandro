# Cercaserie

Cerca video d'epoca di ogni tipo (serie TV, film, documentari, cartoni, cinegiornali) **interrogando direttamente i database degli archivi pubblici**: cataloghi che i normali motori di ricerca non indicizzano. Usa solo fonti legali.

## Fonti

- **Internet Archive**: ricerca nel catalogo e, con `--file-video`, link diretti ai singoli file video.
- **Europeana**: catalogo che unisce gli archivi europei (Archivio Luce, Cineteca di Bologna, EUscreen e altri).
- **Wikimedia Commons**: video con i diritti verificati dalla comunità di Wikimedia, con link diretto al file.
- **Library of Congress**: video visibili online. Per le vecchie serie TV di solito ci sono solo schede di catalogo, consultabili in sede a Washington, e il programma ne riporta il numero.

- **Wikidata**: il database dietro WikiFlix. Contiene opere con stato "pubblico dominio" verificato dalla comunità e collegate a un video su Commons, Internet Archive o YouTube. Trova le opere con quel titolo e quelle legate a una persona o serie con quel nome, come i film di un attore o gli episodi di una serie, spesso con il titolo italiano.

Per Commons e Library of Congress il programma tiene solo i video che hanno il termine cercato nel titolo, perché la ricerca a testo pieno porta molti risultati che non c'entrano.

## Uso

```
python3 cercaserie.py "mary tyler moore" --file-video
python3 cercaserie.py "sceneggiato" --max 50
python3 cercaserie.py "charlie chaplin"
python3 cercaserie.py "227" --contesto "marla gibbs"
```

Con `--contesto` si aggiunge una parola o un nome che deve comparire anche nella scheda. Serve per i titoli brevi o fatti di numeri, come *227* o *24*, che da soli portano centinaia di risultati che non c'entrano.

Serve solo Python 3, senza librerie aggiuntive. Il report in Markdown finisce in `risultati/<termine>.md`.

## Dove vederlo legalmente in Italia

Per i titoli protetti il programma cerca su **TMDB** su quali piattaforme italiane sono disponibili: gratis, con pubblicità, in abbonamento, a noleggio o in acquisto. I dati sono di JustWatch.

Serve un token di lettura TMDB gratuito, l'"API Read Access Token" della pagina API del tuo account su themoviedb.org, non la "API Key" corta. Nell'ambiente cloud lo aggiunge il proxy di rete; altrove si passa con `TMDB_TOKEN=...`. Senza token questa parte viene saltata e il resto funziona. Con `--no-streaming` la si disattiva.

Alla fine il report riporta anche link già compilati per cercare a mano edizioni DVD e Blu-ray (Amazon.it, eBay.it), la pagina JustWatch e gli archivi senza un'interfaccia per programmi (INA Madelen, BFI Player, RaiPlay).

## Aggiungere un sito a tua scelta

Puoi indicare un sito qualsiasi: il programma lo analizza e scopre se offre interfacce pubbliche standard per cercare in automatico.

```
python3 cercaserie.py --analizza https://esempio.org              # mostra cosa offre il sito
python3 cercaserie.py --analizza https://esempio.org --aggiungi   # e lo aggiunge alle fonti
python3 cercaserie.py --fonti                                     # elenca le fonti aggiunte
python3 cercaserie.py --rimuovi esempio.org                       # ne toglie una
```

Cosa cerca, tra ciò che il sito stesso pubblica:
- la ricerca OpenSearch, la stessa che i browser usano per "aggiungi motore di ricerca";
- la ricerca di WordPress;
- i feed RSS/Atom;
- la mappa del sito;
- l'interfaccia OAI-PMH di biblioteche e archivi;
- i video descritti nella pagina.

Diventano fonti i siti con OpenSearch in formato feed o con la ricerca di WordPress. Per gli altri il programma dice cosa ha trovato.

Rispetta `robots.txt` e non aggira login o protezioni: se un sito vieta la lettura ai programmi, si ferma. Molti grandi siti lo fanno, per esempio Commons e Library of Congress con la loro ricerca OpenSearch.

I risultati delle fonti aggiunte da te escono nella categoria **FONTE TUA**: il programma non ne verifica i diritti, e prima di scaricare tocca a te controllare. Le fonti sono salvate in `fonti.json`, che non viene caricato nel repository.

Nell'ambiente cloud di Claude ogni nuovo sito va prima abilitato nella rete dell'ambiente. Sul tuo computer, con Python 3, funziona con qualsiasi sito.

## Come classifica i risultati

| Categoria | Significato |
|---|---|
| LIBERO | Su Internet Archive: marcato pubblico dominio e anteriore al 1964. Su Commons: pubblico dominio o Creative Commons. Su Wikidata: pubblico dominio verificato |
| DA VERIFICARE | Marcato pubblico dominio, ma l'anno manca o è successivo |
| IN ARCHIVIO | Protetto, ma visibile gratis sul sito ufficiale dell'archivio |

Su Internet Archive la licenza la dichiara chi carica il file. Per questo il programma **esclude** gli elementi senza licenza e quelli con una licenza Creative Commons autodichiarata fuori dalle collezioni curate, e ne riporta solo il numero: spesso sono copie non autorizzate di serie protette.

La soglia del 1964 vale per il diritto statunitense: le opere 1964–1977 hanno avuto il rinnovo automatico del copyright e quelle dal 1978 sono protette senza bisogno di rinnovo. È un criterio prudente, non una consulenza legale.

## Chiave Europeana

Di default usa la chiave dimostrativa pubblica `api2demo`. Per un uso intenso conviene registrarne una gratuita su europeana.eu e impostarla con `EUROPEANA_KEY=...`.

## Versione per iPhone e browser

In `docs/index.html` c'è la stessa ricerca come pagina web, pensata per il telefono. Interroga direttamente dal browser Internet Archive, Europeana, Commons, Wikidata, Library of Congress e TMDB.

Si pubblica con GitHub Pages: nel repository vai in Settings → Pages, scegli "Deploy from a branch", poi il branch e la cartella `/docs`. L'indirizzo sarà `https://leandrolongo81-hue.github.io/Leandro/`.

Su iPhone si apre con Safari. Con Condividi → "Aggiungi alla schermata Home" diventa un'icona come un'app. Il token TMDB si inserisce nelle impostazioni della pagina e resta salvato solo su quel dispositivo.

L'analisi di siti a scelta resta solo nel programma per computer, perché dal browser i siti non lo consentono (regole CORS).

## Applicazione per Windows e Mac

`gui.py` è un'applicazione vera, con una sua finestra, che non usa il browser:
- cerca in tutti gli archivi insieme e mostra lo stato di ogni fonte (se una non risponde, un clic la riprova);
- ordina i risultati in schede: Liberi, Da verificare, Archivi ufficiali, Fonti tue, Dove vederlo, Cerca a mano, Download;
- per un video libero mostra i file disponibili e li **riproduce nel lettore integrato** (doppio clic o «Guarda»);
- **scarica** i file nella cartella Download/Cercaserie con barra di avanzamento, e per Internet Archive anche il file .torrent dell'intera raccolta;
- dal menu Cercaserie: **Impostazioni** (token TMDB facoltativo, chiave Europeana, risultati per fonte) e **Fonti tue** (analisi di siti a scelta).

Il browser si apre solo se lo chiedi tu, con «Apri la pagina nel browser», o per i video su YouTube.

**Scaricarla.** Dal computer apri **https://github.com/leandrolongo81-hue/Leandro/releases/latest** e alla voce **Assets** scarica `Cercaserie-Windows.zip` o `Cercaserie-Mac.zip`, senza bisogno di accedere a GitHub.
- **Windows**: estrai lo zip, apri la cartella `Cercaserie` e avvia `Cercaserie.exe`. Al primo avvio, su "Windows ha protetto il PC" scegli "Ulteriori informazioni" e poi "Esegui comunque".
- **Mac** (processore Apple, M1 o successivi): estrai lo zip, sposta `Cercaserie` in Applicazioni, fai clic destro e scegli "Apri". Se il Mac la blocca, vai in Impostazioni di Sistema → Privacy e sicurezza e scegli "Apri comunque".

**Con Python installato**: `pip install PySide6` e poi `python3 cercaserie/gui.py`.

Le fonti aggiunte sono salvate nella cartella `.cercaserie` della tua cartella utente, e valgono anche per il programma da riga di comando. `app.py` è la versione precedente, che usa il browser; resta solo per chi la preferisce.
