# Cercaserie

Cerca serie TV d'epoca **interrogando direttamente i database degli archivi pubblici**: cataloghi che i normali motori di ricerca non indicizzano. Usa solo fonti legali.

## Fonti

- **Internet Archive**: ricerca nel catalogo e, con `--file-video`, link diretti ai singoli file video.
- **Europeana**: catalogo che unisce gli archivi europei (Archivio Luce, Cineteca di Bologna, EUscreen e altri).

## Uso

```
python3 cercaserie.py "mary tyler moore" --file-video
python3 cercaserie.py "sceneggiato" --max 50
```

Serve solo Python 3, senza librerie aggiuntive. Il report in Markdown finisce in `risultati/<termine>.md`.

## Come classifica i risultati

| Categoria | Significato |
|---|---|
| LIBERO | Marcato pubblico dominio e anteriore al 1964 |
| DA VERIFICARE | Marcato pubblico dominio, ma l'anno manca o è successivo |
| IN ARCHIVIO | Protetto, ma visibile gratis sul sito ufficiale dell'archivio |

Su Internet Archive la licenza la dichiara chi carica il file. Per questo il programma **esclude** gli elementi senza licenza e quelli con una licenza Creative Commons autodichiarata fuori dalle collezioni curate, e ne riporta solo il numero: spesso sono copie non autorizzate di serie protette.

La soglia del 1964 vale per il diritto statunitense: le opere 1964–1977 hanno avuto il rinnovo automatico del copyright e quelle dal 1978 sono protette senza bisogno di rinnovo. È un criterio prudente, non una consulenza legale.

## Chiave Europeana

Di default usa la chiave dimostrativa pubblica `api2demo`. Per un uso intenso conviene registrarne una gratuita su europeana.eu e impostarla con `EUROPEANA_KEY=...`.
