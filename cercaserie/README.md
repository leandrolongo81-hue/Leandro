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
