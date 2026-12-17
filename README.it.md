<img src="assets/bios-inspector-128.png" align="right" width="96" alt="">

# BIOS Inspector

[English](README.md) · **Italiano**

App desktop per Linux (GTK 4 + libadwaita) che legge **tutte le opzioni del setup BIOS UEFI**, comprese quelle che il produttore nasconde. Le puoi sfogliare come nel menu del BIOS reale, con il valore attuale accanto a ognuna. Puoi anche salvare istantanee della configurazione, così dopo un reset del BIOS vedi subito cosa è cambiato.

**Solo lettura:** non scrive mai nel firmware né nelle variabili EFI.

![Vista BIOS](docs/bios-it.png)

| | |
|---|---|
| ![Elenco](docs/list-it.png) | ![Istantanee](docs/snaps-it.png) |

---

## Funzionalità

- **Vista BIOS**: riproduce la navigazione del setup reale, con le stesse schede, sottomenu, titoli di sezione e ordine delle voci. Ha il percorso di navigazione e il pannello di aiuto. Le voci nascoste (`SuppressIf`) si possono mostrare su richiesta.
- **Elenco**: tutte le opzioni in una tabella ordinabile e con ricerca. Puoi filtrare per *modificate*, *condizionali/nascoste*, *con valore* e *solo questa CPU*. Con **Mostra nel BIOS** apri direttamente la pagina del menu che contiene l'opzione.
- **Istantanee**: salvano tutta la configurazione (valori leggibili più una copia grezza delle variabili EFI). Puoi confrontare un'istantanea con lo stato attuale o con un'altra istantanea.
  - Ogni differenza indica dove si trova nel menu.
  - I valori tornati al default sono segnalati.
  - Quando la configurazione cambia viene salvata un'istantanea automatica, e dopo un reset l'app ti avvisa.
- **Qualunque produttore**: il file del BIOS può essere uno zip/exe del produttore, una capsula ASUS `.CAP`, un'immagine `.ROM`/`.BIN`, una cartella estratta oppure una lettura diretta della flash con `flashrom`. Per le schede MSI c'è anche il download automatico della versione installata. Per gli altri marchi l'app apre una ricerca della pagina di supporto del produttore.
- **Riconosce la CPU**: i BIOS AMD contengono i menu per più famiglie di CPU (Raphael, Phoenix, Strix…). L'app riconosce il tuo processore e nasconde i menu che non lo riguardano.
- **Multilingua**: italiano e inglese. L'app segue la lingua di sistema e la puoi cambiare dal menu. Per aggiungere una lingua basta un file JSON.
- **Guida integrata**: una cinquantina di impostazioni chiave (virtualizzazione, Above 4G/Re-Size BAR, CSM/Secure Boot/TPM, EXPO/XMP, Memory Context Restore, FCLK/UCLK, tensioni SoC/VDDIO, PBO, Curve Optimizer, C-state, ASPM, ErP…) hanno una spiegazione in parole semplici. Per ognuna la guida indica anche il livello di rischio, i valori consigliati per uso generale, gaming, virtualizzazione/Linux e risparmio energetico, una ✓ se il tuo valore attuale corrisponde, e le opzioni collegate. Le opzioni sono riconosciute per nome, quindi la guida funziona anche con BIOS di altri produttori (434 opzioni coperte sulla scheda di prova).
- Riga di comando ed export di un **report HTML** statico.

Provato su una MSI MAG X670E TOMAHAWK WIFI (BIOS AMI Aptio 1.L1) con un Ryzen 9 9900X. L'app ha trovato **5.502 opzioni**, di cui 4.542 con un valore leggibile.

## Come funziona

I menu del setup UEFI sono descritti da strutture standard chiamate **IFR** (*Internal Forms Representation*), salvate dentro i moduli del firmware. Ogni voce dichiara testo, aiuto, valori possibili, default, condizioni di visibilità e soprattutto la **variabile EFI e l'offset in byte** dove è salvato il valore. Dichiara anche come le pagine sono collegate tra loro.

```
 File BIOS (zip/exe/.CAP/.ROM) o dump della flash
        │  UEFIExtract       → estrae tutti i moduli del firmware
        ▼
 moduli PE32 (Setup, AMD CBS, AOD, PBS, …)
        │  IFRExtractor-RS   → decodifica i menu
        ▼
 data/ifr/*.ifr.txt ─────────┐
                             │  bios_inspector
 /sys/firmware/efi/efivars ──┘  (variabile + offset → valore attuale,
                             │   FormSet/Form/Ref → albero dei menu)
                             ▼
          Vista BIOS · Elenco · Istantanee · report HTML
```

Quando IFRExtractor produce più combinazioni form package × string package, l'app sceglie da sola quella giusta, valutando quanto sono coerenti i testi.

## Requisiti

- Linux avviato in modalità **UEFI** (deve esistere `/sys/firmware/efi`)
All'AppImage basta una distribuzione Linux x86-64 abbastanza recente. Per l'avvio dai sorgenti servono:

- Python ≥ 3.10
- Interfaccia grafica: GTK ≥ 4.10, libadwaita ≥ 1.5 e PyGObject. Sui desktop GNOME recenti sono già installati. Su Debian/Ubuntu puoi installarli con:
  ```bash
  sudo apt install python3-gi gir1.2-gtk-4.0 gir1.2-adw-1
  ```
- Facoltativi: `7z` (per scompattare gli `.exe` dei produttori), `flashrom` (per leggere direttamente la flash)

Per l'uso normale non serve `sudo`: le variabili del setup sono leggibili da un utente normale.

### Permessi di amministratore

Alcune operazioni richiedono root: la lettura della flash con `flashrom` e, su alcune distribuzioni, la lettura di variabili del setup non accessibili a tutti. In questi casi l'app chiede la password con il dialogo del desktop, tramite **polkit** (`pkexec`). Non ti chiede mai di scrivere la password dentro l'app.

| Desktop | Chi mostra il dialogo |
|---|---|
| GNOME | GNOME Shell (integrato) |
| KDE Plasma | `polkit-kde-agent-1` |
| Cinnamon, MATE, Budgie | integrato / `mate-polkit` / `budgie-polkit` |
| XFCE | `xfce-polkit` o `polkit-gnome` |
| LXQt | `lxqt-policykit` |
| Sway, Hyprland, altri window manager | un agente da avviare a mano (`polkit-gnome`, `hyprpolkitagent`, `lxqt-policykit`…) |

Se `pkexec` non trova un agente, l'app prova le alternative del desktop (`kdesu`, `lxqt-sudo`) e `run0` di systemd. Se nessuna funziona, spiega quale agente installare. Da riga di comando usa `sudo`. Come root girano solo comandi di sistema (`flashrom`, `base64`), mai il codice dell'app.

Se alcune variabili del setup non sono leggibili, un avviso indica quante sono e offre il pulsante **Autorizza…**. I valori letti così restano in memoria solo per la sessione. Finché mancano delle variabili l'app non salva istantanee automatiche, così non ne registra mai una incompleta.

Con l'avvio dai sorgenti, al primo utilizzo l'app scarica [UEFIExtract](https://github.com/LongSoft/UEFITool) e [IFRExtractor-RS](https://github.com/LongSoft/IFRExtractor-RS) in `data/tools/`.

## Download (senza installazione)

Scarica **`BIOS-Inspector-<versione>-x86_64.AppImage`** dalla pagina [Releases](https://github.com/vincalkr/bios-inspector/releases). È un unico file eseguibile che contiene tutto il necessario: Python, GTK 4, libadwaita, UEFIExtract, IFRExtractor e l'icona.

```bash
chmod +x BIOS-Inspector-*-x86_64.AppImage
./BIOS-Inspector-*-x86_64.AppImage              # app
./BIOS-Inspector-*-x86_64.AppImage --cli --info # riga di comando
```

Puoi anche avviarlo con un doppio clic dal file manager. Per aggiungerlo al menu applicazioni con la sua icona, lancia `./install.sh BIOS-Inspector-*-x86_64.AppImage` da una copia del repository. L'AppImage salva i dati in `~/.local/share/bios-inspector`.

## Avvio dai sorgenti

```bash
git clone https://github.com/vincalkr/bios-inspector.git
cd bios-inspector
./bios-inspector          # apre l'app
./install.sh              # facoltativo: aggiunge l'app al menu applicazioni con l'icona
```

Al primo avvio devi dare all'app il BIOS installato sulla tua macchina. Usa uno dei pulsanti **Importa BIOS…**, **Scarica dal produttore…** o **Leggi dalla flash…**.

> **Importante:** estrai *esattamente* la versione di BIOS installata. Con una versione diversa gli offset possono non corrispondere e i valori risultano sbagliati. Dopo un aggiornamento del BIOS, importa di nuovo la nuova versione.

### Scorciatoie da tastiera

| Tasto | Azione |
|---|---|
| `Alt+1` / `Alt+2` / `Alt+3` | Vista BIOS / Elenco / Istantanee |
| `Ctrl+F` | Cerca |
| `Ctrl+R` | Rileggi i valori attuali |
| `Ctrl+O` | Importa BIOS |
| `Ctrl+S` | Salva istantanea |
| `Esc` / `Backspace` | Indietro (Vista BIOS) |

## Riga di comando

```bash
./bios-inspector --cli --info                     # hardware, produttore, variante dei menu CPU
./bios-inspector --cli --explain EXPO             # guida integrata per un'opzione
./bios-inspector --cli --bios ~/Scaricati/7E12v1L2.zip
./bios-inspector --cli --download                 # MSI: scarica la versione installata
./bios-inspector --cli --flash                    # legge la flash con flashrom (sudo)
./bios-inspector --cli                            # report HTML → report.html

./bios-inspector --cli --snapshot "OC stabile"    # salva un'istantanea
./bios-inspector --cli --snapshots                # elenca le istantanee
./bios-inspector --cli --compare                  # ultima istantanea vs configurazione attuale
./bios-inspector --cli --compare A.json [B.json]  # A vs attuale, oppure A vs B
```

Esempio di output dopo un reset del BIOS:

```
~ Overclocking › EXPO: Profile 1 -> Disabled  (default)
~ Advanced › AMD CBS › CPU Common Options › Global C-state Control: Disabled -> Auto  (default)
```

## Supporto per produttore

| BIOS / produttore | Stato |
|---|---|
| AMI Aptio (MSI, ASUS, Gigabyte, ASRock…) | ✅ supporto completo |
| MSI | ✅ più download automatico della versione installata |
| Capsule ASUS `.CAP` | ✅ |
| Insyde / Phoenix (molti portatili) | ⚠️ i menu si estraggono, ma alcune variabili possono avere nomi diversi |
| Pacchetti Dell / HP / Lenovo | ⚠️ alcuni sono cifrati. Scompattali con lo strumento del produttore o usa *Leggi dalla flash* |
| BIOS legacy, Mac, macchine virtuali | ❌ |

## Struttura del progetto

```
bios-inspector/
├── bios-inspector          avvio dai sorgenti (interfaccia grafica, o riga di comando con --cli)
├── install.sh              aggiunge l'app (sorgenti o AppImage) al menu applicazioni
├── pyproject.toml
├── assets/                 icona dell'app (SVG + PNG)
├── docs/                   screenshot
├── packaging/              build dell'AppImage: build.sh, spec PyInstaller, .desktop, metainfo
├── src/
│   ├── main.py             punto di avvio (interfaccia grafica, o riga di comando con --cli)
│   ├── firmware.py         scompattazione, individuazione dell'immagine firmware, UEFIExtract/IFRExtractor, flashrom
│   ├── ifr.py              parser IFR: opzioni e struttura dei menu
│   ├── menu.py             albero dei menu: schede, pagine, collegamenti, percorsi, "mostra nel BIOS"
│   ├── efivars.py          lettura delle variabili EFI
│   ├── privileged.py       accesso come root tramite polkit/pkexec (o sudo)
│   ├── model.py            unisce IFR e valori attuali
│   ├── snapshot.py         istantanee e confronto
│   ├── knowledge.py, guides/  guida integrata alle opzioni (it/en)
│   ├── system.py           DMI, CPU, variante dei menu AMD
│   ├── vendors.py          riconoscimento del produttore, download, pagine di supporto
│   ├── report.py           export HTML
│   ├── cli.py              riga di comando
│   ├── version.py          versione e autore
│   ├── i18n.py, locales/   traduzioni
│   ├── templates/, icons/  modello del report HTML, icona dell'app
│   └── gui/                app GTK 4 / libadwaita (finestra, Vista BIOS, elenco, istantanee)
└── data/                   locale, non versionata: ifr/, tools/, work/, snapshots/, settings.json
```

Con l'AppImage o con `pip install .`, i dati vanno in `~/.local/share/bios-inspector`. Puoi cambiare la posizione con `BIOS_INSPECTOR_DATA`.

## Creare l'AppImage

```bash
packaging/build.sh        # → dist/BIOS-Inspector-<versione>-x86_64.AppImage
```

Lo script usa GTK 4, libadwaita e PyGObject installati sulla macchina di build e li copia nel pacchetto. Scarica PyInstaller, appimagetool, UEFIExtract e IFRExtractor in `build/` e non installa niente nel sistema. L'AppImage funziona sulle distribuzioni con glibc uguale o più recente di quella della macchina di build.

## Traduzioni

I testi dell'interfaccia sono scritti in italiano nel codice e passano da `_()`. Per aggiungere una lingua, copia `src/locales/en.json` in `<codice>.json` (per esempio `de.json`) e traduci i valori. La lingua compare da sola nel menu *Lingua*. Puoi forzare una lingua con `BIOS_INSPECTOR_LANG=en`.

## Limiti e sicurezza

- È in sola lettura per scelta. Modificare le opzioni nascoste (per esempio con `setup_var` da una GRUB modificata) si può, ma un valore sbagliato può impedire l'avvio della macchina. Questo strumento di proposito non lo fa.
- Le condizioni di visibilità (`SuppressIf`/`GrayOutIf`) vengono mostrate ma non valutate.
- I menu di alcuni produttori contengono copie della stessa opzione per diverse famiglie di CPU. L'app le mostra tutte.
- La cartella `data/` contiene il firmware del produttore e non viene mai inclusa nel repository.

## Autore

**Vincenzo Calendini** · [github.com/vincalkr](https://github.com/vincalkr)

## Licenza

[MIT](LICENSE). UEFIExtract e IFRExtractor-RS (© Nikolaj Schlej, LongSoft) sono strumenti di terze parti con licenze BSD proprie. La versione dai sorgenti li scarica al momento dell'uso, mentre l'AppImage li include insieme ai file di licenza. BIOS Inspector non è affiliato a MSI, AMI, AMD né ad altri produttori.
