# Ricerca lavoro in Ticino

Controlla i siti di lavoro e manda su Telegram i nuovi annunci in Canton Ticino per: hotel e pulizie, cucina,
sala e bar, lavanderia, aiuto domestico, operaia e aiuto vendita. Gira su GitHub Actions: il PC può restare spento.

## Cosa arriva

- **Subito:** annunci con la mansione nel titolo.
- **Riepilogo "Da controllare"** (al massimo uno all'ora): mansione solo nel testo, luogo non chiaro,
  lingua straniera citata ma non per forza richiesta, annuncio in tedesco, tempo parziale senza percentuale.
- **Scartati:** fuori Ticino, percentuale massima sotto l'80%, tedesco/francese/inglese richiesti,
  apprendistati, stage e ruoli di responsabile. Sono elencati in `scartati.csv` con il motivo.

Il tipo di contratto (indeterminato, determinato, stagionale, agenzia) è scritto nel messaggio quando si capisce:
**non** viene usato per scartare. Gli annunci senza percentuale passano.

La lettura delle lingue è automatica e può sbagliare. Ogni tanto conviene guardare `scartati.csv`.

## Fonti

| Fonte | Note |
|---|---|
| Job-Room (SECO / URC) | tutti gli annunci pubblici del Ticino |
| jobs.ch, TuttoJob (Tio) | ricerche per parola, prima pagina |
| Carriera.ch, CdT Lavoro | prime pagine |
| JobCourier | solo le righe del Ticino |
| Concorsi Cantone Ticino, EOC (ospedali) | EOC: solo la prima pagina dell'elenco |
| Randstad, Manpower | Manpower: solo le pagine di Lugano e Bellinzona |

### Portali della lista non inclusi

| Portale | Motivo |
|---|---|
| tutti.ch, anibis.ch, Jooble | verifica anti-bot: il sistema non aggira i blocchi |
| LinkedIn, Indeed, Glassdoor | non letti in automatico (condizioni d'uso): crea l'avviso sul sito |
| Gastrojob, Work&Work, Talent.com | annunci visibili solo (o quasi) con JavaScript |
| jobup.ch, JobScout24 | stesso gruppo di jobs.ch; la ricerca per zona di JobScout24 non ha funzionato nelle prove |
| Tioffrolavoro | il feed è fermo al 2019 |
| Gi Group / Eupro, Flexsis, Kelly, DasTeam, SimplyHired, Adecco | nessun lettore: non approfonditi (una sola prova ciascuno) |
| LuganoNetWork | è un servizio a cui iscriversi, non una bacheca |
| e-lavoro (AITI), SUPSI, USI, Orientamento, ICTcareer, Swissdevjobs, Medjobs, Baujobs, Alpha, Michael Page | profili tecnici, accademici, tirocini o quadri |

**Da fare a parte:** iscrivere la mamma all'URC (gli annunci soggetti all'obbligo di notifica sono visibili
prima agli iscritti) e alle agenzie (Adecco, Gi Group, Flexsis, Work&Work), e creare gli avvisi email su
tutti.ch, anibis e Indeed.

## Attivazione

### 1. Bot Telegram (sul telefono della mamma)
1. In Telegram apri **@BotFather**, invia `/newbot`, scegli nome e username (deve finire in `bot`).
2. Copia il **token**. È una password: non scriverlo nei file del progetto.
3. **Dal telefono della mamma** apri la chat col nuovo bot e premi **Avvia**.
4. Nel browser apri `https://api.telegram.org/bot<IL_TUO_TOKEN>/getUpdates` e copia il numero in `"chat":{"id": ...}`.
   È il suo chat id. Se la risposta è vuota, fai inviare un messaggio al bot e ricarica.

### 2. GitHub
Crea un repository vuoto chiamato `automazione_ricerca_lavoro_mamma`, poi dalla cartella del progetto:

```powershell
git init -b main
```
```powershell
git add .
```
```powershell
git commit -m "Ricerca lavoro Ticino"
```
```powershell
git remote add origin https://github.com/TUO_UTENTE/automazione_ricerca_lavoro_mamma.git
```
```powershell
git push -u origin main
```

Con un repository **pubblico** i minuti di Actions non hanno il limite dei privati; i Secrets restano segreti ma
`config.json` e gli elenchi degli annunci sono visibili a tutti. Non scrivere nomi o dati personali nei file.

### 3. Secrets
Repository → **Settings → Secrets and variables → Actions → New repository secret**:

| Nome | Valore |
|---|---|
| `TELEGRAM_BOT_TOKEN` | il token di BotFather |
| `TELEGRAM_CHAT_ID` | il chat id della mamma |
| `ANTHROPIC_API_KEY` | solo se in futuro attivi il filtro AI |

### 4. Attiva
1. Scheda **Actions** → abilita i workflow.
2. **Job Watcher → Run workflow** spuntando "Invia solo un messaggio di prova".
3. **Run workflow** senza spunta. Al primo giro arrivano anche gli annunci **già online**, 15 per volta:
   per qualche ora ne arriveranno molti. Se preferisci solo quelli nuovi, prima di questo passo metti
   `"notify_existing_on_first_run": false` in `config.json`.

Se il salvataggio fallisce con errore 403: **Settings → Actions → General → Workflow permissions →
Read and write permissions**.

I controlli ogni 15 minuti partono da cron-job.org (richiede un token GitHub: alla scadenza va rinnovato).
Il cron di GitHub, non puntuale, resta come riserva ogni ora. Job-Room, jobs.ch e TuttoJob, che richiedono
più richieste, vengono letti ogni 30 minuti circa; le altre fonti a ogni controllo.

## Personalizzazione (`config.json`)

- `positive_keywords` / `negative_keywords`: mansioni da ricevere o scartare. `*` vale per qualsiasi finale
  (`camerier*` = cameriera, cameriere).
- `min_workload`: percentuale minima.
- `ticino_places` / `outside_places`: località.
- `sites`: `"enabled": false` spegne una fonte.

## Prova sul PC

```powershell
pip install -r requirements.txt
```
```powershell
python main.py --dry-run --no-seed --only "TuttoJob"
```
```powershell
python -m unittest discover -s tests
```

## Limiti da conoscere

- Le fonti sono state provate dal PC; dai server di GitHub qualche sito potrebbe rifiutare le richieste.
  Dopo 8 errori di fila arriva un avviso su Telegram (alla mamma).
- Uso personale a bassa frequenza. Le condizioni d'uso dei singoli siti non sono state verificate;
  il file robots.txt di Job-Room chiede ai motori di ricerca di non indicizzare le pagine degli annunci.
- Percentuale, contratto, stipendio e lingue sono ricavati in automatico: controlla sempre l'annuncio.
- Nei repository pubblici GitHub può sospendere i workflow programmati dopo 60 giorni senza attività.
