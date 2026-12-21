<p align="center"><img src="custom_components/snapshot_inbox/brand/logo@2x.png" alt="Snapshot Inbox" width="420"></p>

# Snapshot Inbox

[![Validate](https://github.com/Deddo84/snapshot-inbox/actions/workflows/validate.yml/badge.svg)](https://github.com/Deddo84/snapshot-inbox/actions/workflows/validate.yml)

🇬🇧 [English version](README.md)

Le foto di telecamere e campanelli nelle notifiche di Home Assistant, fatte come si deve.

Ogni notifica conserva **la sua** foto. Toccandola si apre **proprio quella foto** a schermo intero nell'app di Home Assistant, con lo zoom a pizzico; si può scorrere alle più recenti o alle più vecchie, salvare quelle importanti ed eliminare le altre. Se vuoi, con ogni foto viene registrata anche una **breve clip video**, che si guarda dallo stesso visore. Foto e clip vecchie vengono eliminate in automatico.

<p align="center"><img src="docs/images/overview.png" alt="Una notifica con la sua foto, la stessa foto ingrandita nel visore e la galleria nella barra laterale" width="860"></p>

- **Privacy prima di tutto.** Le foto restano nella cartella multimediale locale e si vedono solo attraverso i link firmati di Home Assistant. Niente passa da `/local` (`www`) e niente esce dalla tua rete, a meno che tu non attivi le etichette automatiche con un servizio di IA cloud.
- **Nessun YAML per configurarla.** La telecamera si aggiunge da *Impostazioni → Dispositivi e servizi*; le regole di pulizia si cambiano dalle opzioni dell'integrazione.
- **Clip video facoltative.** Qualche secondo di video registrato con ogni foto, con la registrazione di Home Assistant. La notifica arriva comunque subito, con la foto.
- **Una galleria nella barra laterale.** *Snapshot Inbox* mostra tutte le foto divise per giorno, con le schede *Recenti* e *Salvate*: ritrovi una foto anche dopo aver chiuso la notifica.
- **Etichette.** Dai un'etichetta alla foto quando la scatti ("pacco", "persona", un nome…) o anche dopo, e filtra la galleria per etichetta.
- **Etichette automatiche con l'IA (facoltative).** Un servizio di IA che usi già in Home Assistant, locale o cloud, sceglie l'etichetta di ogni foto tra quelle che decidi tu. Spente finché non le attivi.
- **Entità native.** Per ogni telecamera un'entità immagine con l'ultima foto e un'entità evento che scatta a ogni foto, pronte per plance e automazioni.
- **Una card per la plancia.** Le ultime foto di una o più telecamere in qualsiasi plancia, aggiornate in tempo reale. Niente da installare a parte.
- **Funziona con qualsiasi entità camera.** Campanelli, telecamere IP, Frigate, Reolink, telecamere generiche.
- **Android e iOS.** L'azione restituisce tutto quello che serve alla notifica per entrambe le app.
- **Non lascia niente in giro.** Tutto sta in un'unica cartella multimediale. Togliendo una telecamera vengono eliminate le sue foto non salvate e le cartelle rimaste vuote. Le foto salvate restano finché non le elimini tu.

L'interfaccia dell'integrazione (configurazione, opzioni, visore e galleria) è già in italiano se Home Assistant è in italiano.

## Guida passo passo

Esempio completo: **il citofono**. Quando c'è qualcuno davanti alla porta arriva sul telefono una notifica con la foto; chi passa e basta non fa partire niente.

### 1. Installa l'integrazione

Serve Home Assistant **2026.11** o successivo (per le versioni precedenti vedi [Installazione](#installazione)).

1. *Impostazioni → Marketplace* → cerca **Snapshot Inbox** e aprila.
2. Installa, controlla la versione e conferma. Se Home Assistant chiede un riavvio in *Impostazioni → Sistema → Riparazioni*, riavvia.

### 2. Aggiungi la telecamera

*Impostazioni → Dispositivi e servizi → Aggiungi integrazione → Snapshot Inbox* e scegli la telecamera, per esempio quella del campanello. Per più telecamere ripeti il passaggio.

Le opzioni dell'integrazione (⚙️ sulla voce della telecamera) decidono **quanto tenere le foto** (predefinito 7 giorni), **quante al massimo** (predefinito 50) e se **registrare una clip** con ogni foto.

### 3. Importa il blueprint

[![Importa il blueprint](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2FDeddo84%2Fsnapshot-inbox%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Fsnapshot_inbox%2Fnotify_with_snapshot.yaml)

Tocca il pulsante e conferma l'importazione in Home Assistant. Il blueprint è un modello di automazione già pronto: si compila un modulo invece di scrivere YAML.

### 4. Crea l'automazione

*Impostazioni → Automazioni e scene* → scheda dei blueprint → ⋮ sulla riga *Snapshot Inbox – Notification with photo* → crea automazione (icona **+**). Il modulo è in inglese (Home Assistant non permette di tradurre i blueprint): qui sotto trovi cosa vuol dire ogni campo. Per il citofono:

| Campo | Valore di esempio |
|-------|-------------------|
| **Trigger** | il sensore di persona del campanello, ed eventualmente il sensore di movimento di una telecamera |
| **Camera** | la telecamera aggiunta al passo 2 |
| **Phones** | il tuo telefono (oppure lascialo vuoto e usa il campo sotto) |
| **Other notify actions** | un gruppo di notifica, per esempio `famiglia` |
| **Title / Message** | `Citofono` / `Qualcuno è fermo alla porta.` |
| **Photo delay** | 2 s, perché la persona sia già nell'inquadratura |
| **Confirm after** | 10 s |
| **Confirm with** | il sensore di persona del campanello |

**Salva**. Fatto: alla prossima persona davanti alla porta arriva la notifica con la foto, e il tocco apre proprio quella foto.

### 5. Provala

Fermati davanti alla porta: dopo una decina di secondi arriva la notifica. Se invece passi e basta, la foto viene eliminata e non arriva niente. Per vedere passo per passo cosa ha fatto l'automazione: apri l'automazione → ⋮ → tracce.

## Il blueprint, campo per campo

**When**

- **Trigger**: cosa fa partire la notifica. I *binary sensor* (persona, visitatore, movimento…) quando si accendono; le entità *evento* (pressione del campanello…) a ogni nuovo evento.
- **Camera**: la telecamera di Snapshot Inbox che scatta la foto.

**Notification**

- **Phones**: i telefoni con l'app di Home Assistant che ricevono la notifica.
- **Other notify actions** *(facoltativo)*: altre azioni di notifica, per esempio un gruppo. Una per riga; `notify.` si può omettere. Comodo per cambiare telefono senza toccare l'automazione: basta aggiornare il gruppo.
- **Title**: il titolo. Se lo lasci vuoto si usa il nome della telecamera. Accetta i template.
- **Message**: il testo della notifica. Accetta i template.
- **Live button**: aggiunge il pulsante *Live*, che apre la diretta della telecamera (app Android).
- **Deliver immediately**: priorità alta su Android e "sensibile al tempo" su iOS, così la notifica non viene ritardata quando il telefono è a riposo.

**Presence confirmation** *(sezione chiusa: toccala per aprirla)*

- **Photo delay**: secondi di attesa prima della foto, perché la persona sia nell'inquadratura. 0 la scatta subito.
- **Confirm after**: secondi dopo la foto in cui controllare che ci sia ancora qualcuno. Se non c'è nessuno, la foto viene eliminata e non parte niente. 0 disattiva il controllo.
- **Confirm with**: il binary sensor che deve essere acceso (persona, presenza…). Se lo lasci vuoto si usa quello che ha fatto partire l'automazione. Con i trigger di tipo evento e questo campo vuoto, il controllo viene saltato.
- **Extra wait**: se al controllo il sensore è spento, quanti secondi aspettare che si riaccenda prima di rinunciare (predefinito 5).

**More options** *(sezione chiusa)*

- **Video clip**: come nelle opzioni dell'integrazione, sempre, oppure mai.
- **Label**: etichetta facoltativa salvata con la foto e mostrata nella galleria e nella card della plancia, per esempio "campanello", "movimento" o "pacco". Comoda quando la stessa telecamera ha più automazioni. Vuoto: nessuna etichetta.
- **Notify even without a photo**: se la telecamera non riesce a scattare, la notifica parte comunque, senza immagine.
- **Pause after a notification**: secondi in cui i nuovi trigger vengono ignorati, per non ricevere una raffica di notifiche per la stessa visita (predefinito 60).

## Requisiti

- Home Assistant **2026.3** o successivo (il Marketplace richiede la **2026.11**; con le versioni precedenti usa HACS).
- La cartella multimediale predefinita `local` (presente su Home Assistant OS e Supervised; su Container è la cartella montata su `/media`).
- L'app di Home Assistant (Companion) sul telefono.

## Installazione

### Marketplace (Home Assistant 2026.11 o successivo)

1. *Impostazioni → Marketplace* → cerca **Snapshot Inbox** e aprila.
2. Installa, controlla la versione e conferma. Se Home Assistant chiede un riavvio in *Impostazioni → Sistema → Riparazioni*, riavvia.
3. *Impostazioni → Dispositivi e servizi → Aggiungi integrazione → Snapshot Inbox* e scegli la telecamera. Ripeti per le altre telecamere.

### HACS (Home Assistant prima della 2026.11)

1. Apri HACS → cerca **Snapshot Inbox** → scarica (*Download*), poi riavvia Home Assistant.
2. Aggiungi l'integrazione come al punto 3 qui sopra.

### Manuale

Copia `custom_components/snapshot_inbox` nella cartella `config/custom_components` e riavvia.

## Uso senza blueprint

Se preferisci scrivere l'automazione da te: chiama `snapshot_inbox.capture` con una variabile di risposta e usa il risultato nella notifica.

```yaml
actions:
  - action: snapshot_inbox.capture
    data:
      config_entry_id: ID_DELLA_VOCE   # scegli la telecamera nell'editor visuale
      label: persona                   # facoltativa, vedi Etichette
    response_variable: snap
  - action: notify.mobile_app_il_tuo_telefono
    data:
      title: Porta di casa
      message: C'è qualcuno alla porta.
      data:
        image: "{{ snap.image }}"          # anteprima Android + iOS
        clickAction: "{{ snap.url }}"      # Android: il tocco apre il visore
        url: "{{ snap.url }}"              # iOS: il tocco apre il visore
        attachment:                        # allegato iOS
          url: "{{ snap.image }}"
          content-type: jpeg
        actions:                           # pulsante "Live" facoltativo
          - action: URI
            title: Live
            uri: "{{ snap.live }}"         # Android: apre la diretta della telecamera
```

L'azione restituisce:

| Chiave     | Descrizione                                                   |
|------------|---------------------------------------------------------------|
| `image`    | Percorso autenticato della foto, per l'immagine della notifica. |
| `url`      | Link del visore su proprio questa foto, per il tocco.         |
| `file`     | Nome del file della foto.                                     |
| `clip`     | `true` se per questa foto si sta registrando una clip.        |
| `camera`   | L'entità camera usata.                                        |
| `live`     | `entityId:<camera>`: come `uri` di un'azione della notifica apre la diretta della telecamera (app Android). |
| `taken_at` | Ora dello scatto (ISO 8601).                                  |
| `label`    | L'etichetta della foto, oppure `null`.                        |
| `ai_label` | `true` se tra qualche secondo arriverà un'[etichetta automatica](#etichette-automatiche-ia). |

### Eliminare una foto da un'automazione

`snapshot_inbox.delete` elimina una foto. Utile quando scatti prima e decidi dopo se mandare la notifica:

```yaml
  - action: snapshot_inbox.capture
    data:
      config_entry_id: ID_DELLA_VOCE
    response_variable: snap
  - delay: 10
  - if:
      - condition: state
        entity_id: binary_sensor.porta_persona
        state: "off"
    then:
      - action: snapshot_inbox.delete
        data:
          config_entry_id: ID_DELLA_VOCE
          file: "{{ snap.file }}"
      - stop: Nessuno alla porta
```

### Clip video

Si attivano dalle opzioni dell'integrazione (sezione *Clip video*):

- **Registra una clip con ogni foto**: sì/no.
- **Durata della clip**: secondi registrati dopo la foto (3–60). Indicativi: la durata reale dipende dallo stream della telecamera.
- **Secondi prima**: fino a 10 secondi *prima* della foto. Funziona solo se lo stream della telecamera è già attivo (per esempio con *Precarica stream* attivo nelle impostazioni della telecamera); altrimenti viene ignorato.

Per una singola foto si può scegliere con `clip: true` o `clip: false` in `snapshot_inbox.capture`.

La clip viene registrata in sottofondo con `camera.record` di Home Assistant, quindi la telecamera deve supportare lo streaming. La notifica non viene ritardata: nel visore compare la scritta rossa *Clip in registrazione…* e il pulsante ▶ appare appena la clip è pronta. Eliminando o salvando una foto si elimina o si salva anche la sua clip, anche mentre è ancora in registrazione.

### Il visore

<img src="docs/images/viewer.png" alt="Il visore su un telefono" width="260" align="right">

- Zoom con le dita, doppio tocco o rotellina del mouse; trascina per spostarti.
- Il visore si apre sempre sulla **foto** (la riga sotto il titolo dice *Foto* o *Clip*). Quando c'è una clip, il pulsante **Guarda la clip** nell'angolo (o ▶ nella barra in basso) la avvia; *Foto* torna all'immagine.
- Scorri o usa le frecce per passare alle foto più recenti o più vecchie.
- **Salva** conserva una foto per sempre (finisce in una cartella `saved` che la pulizia non tocca mai). Toccalo di nuovo per toglierla dalle salvate.
- **Elimina** chiede un secondo tocco, poi elimina la foto.

### Condividere

**Condividi** nel visore invia il file vero (la foto, o la clip mentre è in riproduzione) a WhatsApp, email, galleria e così via, tramite il menu di condivisione del telefono. Dove l'app o il browser non hanno un menu di condivisione, il file viene scaricato, così lo condividi dai download. Il file viene letto da Home Assistant con un link firmato di breve durata; non viene caricato da nessuna parte finché non scegli dove mandarlo.

### La galleria

<img src="docs/images/gallery.png" alt="La galleria su un telefono" width="260" align="right">

*Snapshot Inbox* nella barra laterale mostra le foto di ogni telecamera divise per giorno, dalla più recente, in due schede: **Recenti** (gestite dalla pulizia) e **Salvate** (conservate per sempre). Un ▶ segna le foto con una clip. Tocca una foto per aprirla nel visore (zoom, clip, salva, **condividi**, elimina); lì scorrendo ti muovi nella stessa scheda. **Elimina tutte** (solo nella scheda Recenti, con un secondo tocco di conferma) cancella in un colpo le foto recenti; quelle salvate non vengono mai toccate. Accanto, **Spazio** mostra quanto disco occupano foto e clip della telecamera (tra parentesi le salvate), letto in tempo reale dai file. Con più telecamere, in alto ci sono i pulsanti per passare dall'una all'altra.

Non ti serve nella barra laterale? Nascondila come qualsiasi altra voce: tieni premuto il titolo della barra laterale (oppure dalle impostazioni del tuo profilo). Le notifiche continuano ad aprire il visore comunque.

### Etichette

L'etichetta è una breve parola salvata con la foto: `pacco`, `persona`, `Anna`, `movimento`… Compare sulla foto nella galleria, nel visore e nella card della plancia; nella galleria, appena le foto di una scheda hanno un'etichetta, compaiono i pulsanti per filtrarle.

- **Mentre scatti:** aggiungi `label` a `snapshot_inbox.capture` (oppure compila *Label* nel blueprint).
- **Dopo:** chiama `snapshot_inbox.set_label` con il `file` restituito dallo scatto, per esempio quando il tuo sistema di riconoscimento ha capito se era un pacco o una persona. Un'etichetta vuota la toglie.

```yaml
- action: snapshot_inbox.set_label
  data:
    config_entry_id: ID_DELLA_VOCE
    file: "{{ snap.file }}"
    label: pacco
```

Le etichette arrivano a 40 caratteri; quelle più lunghe vengono accorciate, così una notifica non fallisce mai per colpa dell'etichetta.

### Etichette automatiche (IA)

Si attivano per ogni telecamera nelle opzioni dell'integrazione (sezione *Etichette automatiche (IA)*):

- **Servizio di IA**: un'entità [AI Task](https://www.home-assistant.io/integrations/ai_task/) che accetta immagini, di un'integrazione di IA che hai già configurato.
- **Etichette**: le uniche risposte che l'IA può dare, per esempio `persona`, `pacco`, `corriere`. Se nessuna va bene, la foto resta senza etichetta.

La notifica non viene mai ritardata: la foto parte subito e l'etichetta compare qualche secondo dopo nella galleria, nel visore (anche se è già aperto) e nella card. Se l'IA non risponde, la foto resta semplicemente senza etichetta e nel registro compare un avviso.

- L'etichetta data dalla tua automazione ha sempre la precedenza: in quel caso l'IA non viene nemmeno interpellata.
- Con `ai_label: true` o `ai_label: false` in `snapshot_inbox.capture` cambi l'opzione per una singola foto.
- **Privacy:** la foto viene inviata al servizio che scegli. Con un servizio cloud esce dalla tua rete e valgono le condizioni di quel servizio; con un modello locale che accetta immagini no.
- **Consumo:** una richiesta per ogni foto scattata, comprese quelle che il blueprint elimina perché non c'era più nessuno.

L'IA può sbagliare: usa le etichette per ritrovare e filtrare le foto, non per aprire porte o disinserire allarmi.

### Entità

Ogni telecamera ha un dispositivo con due entità:

- **Ultima foto** (`image`): la foto più recente, che resta anche dopo un riavvio. Si usa in qualsiasi card con immagine. Attributi: `file`, `label`, `saved`, `url`.
- **Scatto** (`event`): scatta con il tipo `captured` (foto scattata), `labeled` (etichetta assegnata, da te o dall'IA) o `clip_ready` (clip pronta). Attributi: `file`, `image`, `url`, `label`.

Per esempio, per sapere quando arriva un pacco:

```yaml
triggers:
  - trigger: state
    entity_id: event.porta_di_casa_scatto
    not_from: unavailable
    not_to: [unavailable, unknown]
conditions:
  - condition: template
    value_template: >-
      {{ trigger.to_state.attributes.event_type == 'labeled'
         and trigger.to_state.attributes.label == 'pacco' }}
actions:
  - action: notify.mobile_app_il_tuo_telefono
    data:
      title: Porta di casa
      message: È arrivato un pacco.
      data:
        image: "{{ trigger.to_state.attributes.image }}"
        clickAction: "{{ trigger.to_state.attributes.url }}"
        url: "{{ trigger.to_state.attributes.url }}"
```

### Card per la plancia

<p align="center"><img src="docs/images/card.png" alt="Due card di Snapshot Inbox in una plancia: le ultime foto della porta di casa e solo quelle con l'etichetta pacco" width="860"></p>

L'integrazione aggiunge la card **Snapshot Inbox** a tutte le plance: non c'è nessuna risorsa da aggiungere. La trovi in *Aggiungi scheda* (ha l'editor visuale), oppure in YAML:

```yaml
type: custom:snapshot-inbox-card
title: Ingresso            # facoltativo
cameras:                   # facoltativo, predefinito: tutte le telecamere di Snapshot Inbox
  - camera.porta_di_casa
label: pacco               # facoltativo, solo le foto con questa etichetta
show: all                  # all (predefinito), recent oppure saved
count: 6                   # da 1 a 30, predefinito 6
columns: 3                 # facoltativo, predefinito: quante ne stanno, a righe complete
```

Ogni foto mostra quando è stata scattata, l'etichetta, la telecamera (se sono più di una), ▶ se c'è la clip e un segnalibro se è salvata. Toccandola si apre nel visore, e con Indietro torni alla plancia. La card si aggiorna da sola quando una foto viene scattata, salvata, eliminata o pulita. Le foto si caricano con link firmati, come ovunque nell'integrazione.

### Pulizia

Per ogni telecamera, nelle opzioni dell'integrazione:

- **Conserva per**: giorni, ore e minuti (predefinito 7 giorni, minimo 10 minuti).
- **Numero massimo di foto** (predefinito 50).

La pulizia parte dopo ogni foto e ogni ora. Le clip se ne vanno con la loro foto. Le foto salvate non vengono mai eliminate.

## Dove sono i file

`<media>/snapshot_inbox/<telecamera>/` per le foto recenti (`.jpg`), le clip (`.mp4`) e le etichette (un piccolo file `.json` nascosto accanto alla foto, che il browser multimediale non mostra), e `<media>/snapshot_inbox/<telecamera>/saved/` per quelle salvate, dove `<telecamera>` è il nome della voce in forma leggibile (per esempio `porta_di_casa`). Rinominando la voce (*Impostazioni → Dispositivi e servizi → Snapshot Inbox → ⋮ → Rinomina*) la cartella si rinomina con lei. Le cartelle create dalle versioni precedenti alla 0.4 (con il codice della voce come nome) vengono rinominate in automatico con l'aggiornamento.

Non viene scritto nient'altro da nessuna parte: niente file in `config`, `www` o altrove.

## Privacy e sicurezza

- Le foto sono raggiungibili solo dagli utenti che hanno fatto l'accesso a Home Assistant (la cartella multimediale richiede l'autenticazione; il visore usa link firmati di breve durata).
- Qualsiasi utente con accesso può vedere, salvare ed eliminare le foto nel visore.
- Nessun servizio cloud e nessuna richiesta esterna, con una sola eccezione, spenta finché non la attivi: le [etichette automatiche](#etichette-automatiche-ia) inviano ogni foto al servizio di IA che scegli.
- La diagnostica scaricabile contiene solo opzioni e conteggi: niente foto, nomi o etichette.

## Licenza

MIT
