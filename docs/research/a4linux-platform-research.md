# A4Linux: dossier tecnico di riferimento per Apple TV 2G / Apple A4

## Stato delle evidenze e baseline del progetto

A4Linux parte oggi da una base molto più solida di un semplice “vecchio bootloader che compila”. La Draft PR `FreeiBoot/FreeiBoot#1` conserva la modernizzazione M1 al commit `5545239`; documenta build per AppleTV2,1/A1378 con Ubuntu, Python 3, SCons 4 e GNU Arm Embedded moderno, due build pulite con ELF e immagine flat identici, e dichiara esplicitamente che la validazione è **compile-only**, senza test su hardware né operazioni di flash. Il percorso Linux storico per Apple TV 2G è deliberatamente bloccato.&#x20;

Il branch più avanzato, `a4linux/m1.3-runtime-safety` a `8acbb07b66360205494a7e37aa5d65f7cd71171e`, aggiunge hardening e test per YAFTL, VSVFL, HFS, NAND e LwVM. I test usano dati sintetici e callback di storage in memoria, con controlli UndefinedBehaviorSanitizer; la CI esegue inoltre due build ARM indipendenti e confronta nuovamente gli hash degli artefatti. La GitHub Actions run indicata risulta effettivamente completata con successo.&#x20;

La review M1 originale identifica cinque problemi ad alta priorità: sostituzione incompleta dei control block YAFTL con rischio di eliminare blocchi ancora referenziati; indicizzazione errata della bitmap VSVFL; validazione insufficiente delle strutture catalogo HFS; fiducia eccessiva nei metadati/geometry NAND; e uso di metadati LwVM non sufficientemente validati. Il report segnala inoltre workaround di compilazione, in particolare il precedente ricorso a `-fcommon`, e suggerisce di sostituirli con correzioni strutturali.&#x20;

M1.3 ha corretto proprio parte di questa situazione: YAFTL prepara una sostituzione completa prima di pubblicarla e non ritira il vecchio contesto prima della pubblicazione riuscita; VSVFL valida geometria e mapping e propaga gli errori; HFS, NAND e LwVM ricevono controlli addizionali; alcuni simboli globali sono stati sistemati in modo che il target possa linkare con `-fno-common`. Restano invece esplicitamente **non verificati** power-loss recovery, pubblicazione VFL multi-CE, compatibilità dei dati on-disk esistenti e comportamento sul dispositivo reale.&#x20;

La distinzione da mantenere per tutto il progetto è quindi:

| **Classe**     | **Significato per A4Linux**                                                                                                  |
| :------------- | :--------------------------------------------------------------------------------------------------------------------------- |
| **Verificato** | dimostrato da sorgente, documentazione primaria, build/test riproducibile o fonte hardware attendibile                       |
| **Inferenza**  | conseguenza ragionevole di più evidenze, ma non ancora validata sul modello AppleTV2,1                                       |
| **Ignoto**     | manca evidenza sufficiente; non va trasformato in costante, binding DT o assunzione di boot                                  |
| **Legacy**     | comportamento presente nel vecchio OpeniBoot/FreeiBoot, ma non automaticamente valido per un Linux moderno o per Apple TV 2G |

Questa distinzione è fondamentale perché la base storica stessa definiva i target A4 — iPhone 4, iPod touch 4G, iPad 1G e Apple TV 2G — come sperimentali e conteneva un avvertimento molto forte contro le scritture NAND sui dispositivi A4.&#x20;

## Hardware Apple TV 2G e genealogia Apple A4

L'identificazione del dispositivo è ben supportata. Apple classifica la seconda generazione come **model A1378**, introdotta nel 2010, con uscita HDMI fino a 720p, Ethernet 10/100, Wi‑Fi 802.11a/b/g/n, audio ottico, ricevitore IR e porta micro‑USB di servizio. Apple indica ufficialmente un **Apple A4** come processore.&#x20;

Apple non pubblicava nelle specifiche commerciali la quantità di RAM e NAND, ma il teardown iFixit del 29 settembre 2010 identifica **256 MB di RAM integrata nel package A4** e un **Samsung K9LCG08U1M da 8 GB**. Il package RAM è indicato come analogo a quello dell'iPad di prima generazione e dell'iPod touch 4G.&#x20;

[Apple TV 2nd Generation Teardown - iFixit](https://images.openai.com/static-rsc-4/gC2Yl2K-V6GVO2_cdxjnL2Acyn0YTp3twN7NQSOaiu3UQgC-FjZzEEsfsEx395VLwLNddn-yWb1yzydCRmtmb8SZtHkf80u3SdH43RDemO6miu2hRieBhF5kop-3U4LXj-RbDS2fVZul7V30ekirNnuXVHW80xtkEUvGQyC0SDo?purpose=inline)

Per il nome silicon, `S5L8930`/`S5L8930X` è ampiamente documentato da fonti tecniche della comunità e database hardware, ma **non è una denominazione che Apple espone nella pagina commerciale ufficiale**; va quindi classificata come identificazione tecnica consolidata, non come specifica Apple primaria. Fonti secondarie che associano direttamente A4 e S5L8930 includono The Apple Wiki, The iPhone Wiki ed EveryMac.&#x20;

Il core CPU dell'A4 è un ARMv7-A single-core della famiglia Cortex-A8. L'analisi Chipworks/iFixit dell'A4 ha ricostruito il die come single-core e lo ha associato al Cortex-A8; il target FreeiBoot moderno usa esplicitamente `-mcpu=cortex-a8`, coerentemente con tale identificazione.&#x20;

La frequenza di **1 GHz**, spesso ripetuta nelle schede tecniche non ufficiali, è meno solida per l'Apple TV 2 nello specifico: Apple non la dichiara, ed EveryMac sottolinea proprio che Apple specificava l'A4 ma non il clock. Per M2, quindi, “1 GHz” non deve diventare un presupposto del clock tree; frequenze PLL/divisori vanno ricavate dal codice A4 e, in futuro, da osservazioni hardware.&#x20;

Il confronto tra dispositivi A4 è importante perché permette di distinguere **riuso SoC** da **riuso board-specifico**:

| **Dispositivo** | **A4** | **RAM** | **Conseguenza per A4Linux**                                                                                        |
| :-------------- | -----: | ------: | :----------------------------------------------------------------------------------------------------------------- |
| Apple TV 2G     |     sì |  256 MB | target reale; layout board, HDMI, Ethernet e storage devono essere trattati come specifici                         |
| iPad 1G         |     sì |  256 MB | candidato migliore per riuso di codice SoC, MIU, timer, interrupt, USB e NAND, ma non per board map senza verifica |
| iPod touch 4G   |     sì |  256 MB | utile per logica A4 comune, meno per display/storage/periferiche esterne                                           |
| iPhone 4        |     sì |  512 MB | utile per SoC ma **pericoloso come riferimento per layout RAM**, perché la capacità è diversa                      |

I teardown confermano 256 MB per Apple TV, iPad e iPod touch 4G, mentre l'iPhone 4 dispone di 512 MB.&#x20;

Questo punto produce una conseguenza pratica molto importante: una mappa RAM copiata da codice iPhone 4 o da emulatori configurati per 512 MB non può essere assunta valida sull'Apple TV 2.

### Periferiche e priorità di bring-up

Il `plat-a4/SConscript` di FreeiBoot dimostra che lo stack A4 contiene già implementazioni per `clock`, `interrupt`, `timer`, `uart`, `gpio`, `i2c`, `spi`, `cdma`, `usbphy`, `h2fmi`, `sdio`, `mmu`, `miu`, `pmu`, `power`, `mipi_dsim` e `clcd`, oltre ai moduli `usb-synopsys`, VFL/VSVFL e YAFTL. La presenza del codice dimostra **conoscenza storica del SoC**, non che ogni periferica sia corretta o realmente cablata sull'Apple TV 2.&#x20;

| **Sottosistema**      | **Evidenza Apple TV 2 / A4**                                                                        | **Riutilizzabilità** | **Lacuna principale**                                         | **Priorità** |
| :-------------------- | :-------------------------------------------------------------------------------------------------- | :------------------- | :------------------------------------------------------------ | :----------- |
| CPU ARMv7 / Cortex-A8 | A4 + target `-mcpu=cortex-a8`&#x20;                                                                 | alta                 | stato esatto CP15/caches al handoff                           | **P0**       |
| DRAM / MIU            | 256 MB fisici verificati dal teardown; `miu_setup()` inizializzato prima di molte periferiche&#x20; | media-alta           | base fisica, carveout, training/reserve                       | **P0**       |
| MMU/cache/TLB         | implementazione `plat-a4/mmu.c`; `platform_shutdown()` disabilita cache/MMU&#x20;                   | alta                 | correttezza ARMv7 barriers/cache maintenance                  | **P0**       |
| Interrupt controller  | quattro VIC gestiti dal codice A4&#x20;                                                             | alta                 | compatibilità reale con Linux `irq-vic`, numbering            | **P0**       |
| Timer                 | implementazione A4 presente; inizializzato dopo IRQ&#x20;                                           | alta                 | clock rate e semantica registri                               | **P0**       |
| UART                  | codice A4 e `uart_setup()` presenti&#x20;                                                           | alta a livello SoC   | quale UART è esposta/utilizzabile su ATV2                     | **P0/P1**    |
| USB OTG               | `usb-synopsys` e `usbphy` nel platform A4; Apple conferma micro‑USB di servizio&#x20;               | media-alta           | PHY clocks, DMA e stato lasciato dal bootloader               | **P1**       |
| NAND/H2FMI            | driver A4 H2FMI + 8 GB NAND verificata&#x20;                                                        | media                | elevato rischio dati; **da escludere dal primo Linux boot**   | **P3**       |
| Ethernet 10/100       | porta ufficialmente presente&#x20;                                                                  | ignota               | controller/MAC/PHY e bus non identificati in modo sufficiente | **P2**       |
| HDMI/display          | HDMI 720p ufficiale; `clcd` e display pipeline esistono nel codice A4&#x20;                         | media                | pipeline ATV2-specifica, clocks, framebuffer ownership        | **P2**       |
| GPU                   | A4 storicamente associato a PowerVR; identificazione precisa per ATV2 non sufficientemente primaria | bassa inizialmente   | firmware/driver e integrazione DRM                            | **P4**       |
| Audio                 | optical audio ufficiale; il target ATV2 include `audiohw-null.c`, implementazione audio dummy con metodi no-op | bassa                | controller audio, codec e routing                             | **P3**       |
| IR remote             | ricevitore IR ufficiale&#x20;                                                                       | bassa                | controller/protocollo GPIO/IRQ                                | **P3**       |
| Wi‑Fi                 | Apple dichiara 802.11a/b/g/n; teardown identifica BCM4329 sul modulo Panasonic&#x20;                | media                | SDIO/power sequencing/firmware                                | **P3**       |
| Bluetooth             | BCM4329 fisicamente capace di BT, ma ciò non prova il percorso software ATV2&#x20;                  | bassa                | trasporto, firmware, enable line                              | **P4**       |

Per il primo kernel, quindi, il criterio corretto non è “portare tutti i driver”. Il sottoinsieme P0 è **CPU + RAM + interrupt + timer + un canale console affidabile**. Tutto il resto può essere disabilitato nel DT iniziale.

## Mappa memoria, startup ARM e nuovo handoff Linux

La parte più pericolosa del progetto sarebbe prendere indirizzi trovati in vecchi sorgenti e considerarli automaticamente “mappa Apple TV 2”. Non va fatto.

FreeiBoot oggi viene linkato con `-Ttext=0x0`. Questo è un **link-time virtual/load convention del firmware**, non una prova che la DRAM fisica dell'Apple TV inizi a zero.&#x20;

Un progetto reverse-engineered chiamato iVM contiene una mappa S5L8930 con, tra gli altri, RAM a `0x40000000`, UART0 a `0x82500000`, controller interrupt a `0xBF200000`, PMGR a `0xBF100000`, timer a `0xBF102000`, USB PHY/OTG a `0x86000000`/`0x86100000` e H2FMI a `0x81200000`/`0x81300000`. Ma quel file contiene esplicitamente valori descritti come relativi all'iPad e persino commenti che chiedono di rimuovere valori iPad durante il cleanup. Non è quindi una fonte sufficiente per dichiarare la mappa AppleTV2,1.&#x20;

Anzi, la sua regione RAM `0x40000000–0x60000000` corrisponde a 512 MiB, mentre l'Apple TV 2 possiede 256 MiB: è una prova positiva che quella configurazione non può essere copiata alla cieca per il nostro target.&#x20;

### Mappa di lavoro: solo valori documentati

| **Regione/valore**             |              **Indirizzo** | **Provenienza**                  | **Stato per ATV2**                                                                   |
| :----------------------------- | -------------------------: | :------------------------------- | :----------------------------------------------------------------------------------- |
| Link address FreeiBoot `.text` |               `0x00000000` | `SConstruct`, `-Ttext=0x0`&#x20; | **verificato come VMA di build**, non come RAM fisica                                |
| RAM A4 in iVM                  |    `0x40000000–0x60000000` | `hw/s5l8930.h` iVM&#x20;         | **non valido come mappa ATV2** senza correzione; dimensione incompatibile con 256 MB |
| UART0 reverse-engineered       |               `0x82500000` | iVM S5L8930&#x20;                | candidato A4, **ATV2 non verificato**                                                |
| VIC                            |               `0xBF200000` | iVM S5L8930&#x20;                | candidato A4, **ATV2 non verificato**                                                |
| PMGR                           |               `0xBF100000` | iVM S5L8930&#x20;                | candidato A4, **ATV2 non verificato**                                                |
| Timer                          |               `0xBF102000` | iVM S5L8930&#x20;                | candidato A4, **ATV2 non verificato**                                                |
| USB PHY                        |               `0x86000000` | iVM S5L8930&#x20;                | candidato A4                                                                         |
| USB OTG                        |               `0x86100000` | iVM S5L8930&#x20;                | candidato A4                                                                         |
| GPIO                           |               `0xBFA00000` | iVM S5L8930&#x20;                | candidato A4                                                                         |
| ChipID                         |               `0xBF500000` | iVM S5L8930&#x20;                | candidato A4                                                                         |
| H2FMI                          | `0x81200000`, `0x81300000` | iVM S5L8930&#x20;                | candidato A4, irrilevante per primo RAM-only boot                                    |

**Conclusione M2:** nessun indirizzo MMIO proveniente da iVM deve entrare nel Device Tree come “verified” finché non viene incrociato con le costanti di FreeiBoot A4, la storia OpeniBoot e almeno una seconda fonte indipendente. La mappa deve essere ricostruita **simbolo per simbolo**, idealmente partendo dagli header `hardware/a4.h`, `hardware/interrupt.h`, dalle implementazioni `clock.c`, `timer.c`, `uart.c`, `gpio.c`, `miu.c`, `mmu.c`, `usbphy.c` e dai target-specific SConscripts. La lista dei file è confermata dal `plat-a4/SConscript`.&#x20;

### Stato CPU e inizializzazione

La sequenza attuale di `platform_init()` è estremamente informativa. FreeiBoot esegue, nell'ordine, `arm_setup()`, `mmu_setup()`, task setup, `miu_setup()`, power e clock, interrupt, GPIO, timer/event, UART, I²C, DMA, SPI, poi AES e display. Ciò stabilisce una **dependency graph storica** che M2 deve auditare; non dimostra però che Linux debba ripetere la stessa sequenza.&#x20;

Il codice MMU imposta una page table, configura Domain 0 come accessibile, programma TTBR0, invalida il TLB e abilita la MMU. `platform_shutdown()` disabilita cache e MMU, ma questo shutdown generico non equivale automaticamente al contratto di boot Linux richiesto da un kernel ARM moderno.&#x20;

Linux per ARM32 documenta invece un contratto preciso: il bootloader deve avere inizializzato la RAM, deve fermare DMA capace di corrompere memoria, disabilitare IRQ e FIQ, entrare nello stato CPU richiesto, lasciare MMU e data cache disabilitate e fornire i registri di ingresso secondo il protocollo ARM; per un sistema Device Tree, `r2` punta al DTB. Il DTB deve risiedere in RAM senza essere sovrascritto dal decompressor o da altre strutture.&#x20;

Il vecchio `actions.c` di OpeniBoot **non è una specifica da riabilitare**. Utilizza il vecchio schema ATAG, un machine ID generico Apple/iPhone e indirizzi fissi; il sorgente contiene persino un commento di warning che il caricamento può sovrascrivere OpeniBoot.&#x20;

Per A4Linux la strada consigliata è quindi un **handoff nuovo, DT-only, separato dal legacy path**. Il vecchio handoff deve restare disabilitato durante M2/M3.

Il nuovo handoff, ancora solo come progetto software, dovrebbe avere queste proprietà: prende una `memory layout description` generata e verificata; rifiuta configurazioni in cui bootloader, kernel, initramfs e DTB si sovrappongono; non tocca NAND; non inizializza driver non necessari; quiesce DMA e interrupt; esegue cache maintenance secondo ARMv7; spegne la MMU solo nel punto finale previsto dal protocollo; e trasferisce al kernel un DTB minimo. Questa è un'inferenza progettuale basata sul protocollo ufficiale Linux e sulle dipendenze osservate in FreeiBoot, non una procedura già validata sull'Apple TV.&#x20;

### Eccezioni, stack, heap e linker

Prima di implementarlo servono quattro mappe statiche precise: sezioni ELF del firmware, stack per modalità ARM/eccezioni, heap del bootloader e page table/strutture temporanee MMU. Il fatto che FreeiBoot linki con `-Ttext=0x0` e produca oggi un ELF riproducibile rende finalmente possibile ottenere queste informazioni deterministicamente con `readelf`, `nm`, `objdump` e link map, senza alcun accesso hardware.&#x20;

`OpenIBootStart()` entra tramite `platform_init()`, inizializza il framework di boot e i moduli e poi passa al task scheduler; ciò significa che un eventuale handoff Linux dovrà anche definire chiaramente quali servizi/task vengono terminati e quali periferiche possono avere DMA o IRQ ancora attivi.&#x20;

Il controller interrupt A4 viene inizializzato azzerando/disabilitando quattro VIC e configurando gli interrupt come IRQ; ciò suggerisce una forte somiglianza concettuale con gli ARM PrimeCell VIC, per i quali Linux conserva un driver `irq-vic`. Ma **somiglianza non è compatibilità**: prima di usare `arm,vic` nel DT, layout registri, numero di linee, cascading e semantics di acknowledge devono essere confrontati puntualmente.&#x20;

## Stato storico dei port Linux, OpeniBoot/iDroid e kernel utilizzabili

La genealogia software è reale e ricostruibile. `iDroid-Project/openiBoot` è il progetto storico da cui FreeiBoot deriva; FreeiBoot si presenta esplicitamente come fork/revival di openiBoot per i dispositivi ARM più recenti. Entrambi sono distribuiti sotto **GNU GPL v3 or later**.&#x20;

La storia Git di OpeniBoot prova che il lavoro sui dispositivi A4 non era solo un annuncio. Nel maggio 2011 compaiono commit per LwVM, AES e supporto iPad; la storia contiene inoltre lavoro specifico Apple TV 2, incluso il commit storico descritto come `clcd: Getting aTV2G up faster`.&#x20;

Questo però non equivale a una dimostrazione di “Linux funzionante su Apple TV 2”. Nella ricerca non emerge una sorgente primaria che documenti un boot Linux completo e riproducibile su **AppleTV2,1** con kernel, console e rootfs funzionanti. L'evidenza disponibile dimostra che OpeniBoot aveva target A4 e codice ATV2-specifico; non dimostra un port Linux maturo.

Esiste un repository storico `iDroid-Project/iDroid-kernel`, basato su Linux e con branch storici 3.x, ma il repository stesso si definisce sperimentale e “most likely broken”. La sola esistenza di quel kernel non prova supporto S5L8930/Apple TV 2; nelle fonti esaminate non è emersa una piattaforma upstream chiaramente identificata per `s5l8930`/Apple A4.&#x20;

Lo stesso vale per fork successivi: il kernel `fergy/iphone_kernel` dichiara come dispositivi testati iPhone 3G/3GS, quindi non può essere usato come prova per A4; un repository recente `LinuxXApple/iDroid`, pur descrivendosi come ricostruzione per iPhone 4/iPad, contiene sostanzialmente solo materiale iniziale/licenza e non costituisce una base A4 funzionante.&#x20;

La conclusione più importante della ricerca storica è pertanto:

**non esiste evidenza sufficiente per trattare un vecchio kernel iDroid come “kernel Apple A4 già portato”.** Va considerato una fonte archeologica per idee, vecchi driver, nomi di registri e strutture, da verificare una per una.

### Strategia kernel consigliata

Per M3 conviene partire da un kernel Linux ARM32 attuale/LTS abbastanza moderno da avere Device Tree, infrastruttura `irqchip`, `clocksource`, `pinctrl`, `clk`, `reset`, `genpd`, `dwc2` e tooling DT maturi, invece di tentare di riportare in vita un kernel 2.6.32 o 3.0 come base di distribuzione. Il vecchio codice può essere consultato come reference implementation, ma il nuovo port deve aderire ai sottosistemi kernel moderni. Il Device Tree è precisamente il meccanismo Linux destinato a descrivere l'hardware separandolo dal codice macchina.&#x20;

Per il primo stadio non serve un root filesystem su NAND. Un **initramfs BusyBox minimale** è molto più adatto ai 256 MB disponibili: elimina filesystem, block layer, VFL/FTL e compatibilità on-disk dal percorso critico. Questo non dimostra che 256 MB siano abbondanti, ma riduce drasticamente la superficie di bring-up rispetto a un userspace completo e a un rootfs persistente.

Il primo DT dovrebbe essere intenzionalmente piccolo: `memory`, `chosen`, CPU, interrupt controller, timer e una sola console, con tutte le periferiche non indispensabili lasciate `disabled`. Ethernet, USB host/device, display, audio, SDIO/Wi‑Fi e soprattutto NAND vanno aggiunti successivamente.

Non ho trovato nelle ricerche correnti una piattaforma `S5L8930`/`Apple A4` mantenuta nel Linux mainline moderno. Questo è un **risultato negativo della ricerca**, non la prova matematica che non sia mai esistita una patch fuori-tree o in una mailing list/branch non indicizzato. Per M2, quindi, va creato un inventario separato “mainline / historical tree / emulator-only / unverified patch”.

### Device Tree e driver candidati

Un mapping ragionevole dei componenti FreeiBoot verso Linux è:

| **FreeiBoot**               | **Linux moderno da investigare**        | **Stato**                            |
| :-------------------------- | :-------------------------------------- | :----------------------------------- |
| `interrupt.c`               | `irqchip`, eventualmente ARM VIC        | compatibilità da dimostrare          |
| `timer.c`                   | `clocksource` / `clockevents`           | driver probabilmente custom          |
| `uart.c`                    | serial core / earlycon                  | registri da confrontare con IP noto  |
| `clock.c`                   | Common Clock Framework                  | quasi certamente driver SoC-specific |
| `power.c`, `pmu.c`          | `regulator`, `reset`, `genpd`           | board/PMIC-specific                  |
| `gpio.c`                    | `gpiochip` + `pinctrl`                  | driver SoC-specific                  |
| `i2c.c`                     | Linux I²C controller                    | possibile riuso se IP identificato   |
| `spi.c`                     | Linux SPI controller                    | idem                                 |
| `usb-synopsys`, `usbphy.c`  | probabilmente famiglia Synopsys OTG/DWC | identificazione registri necessaria  |
| `sdio.c`                    | MMC/SDHCI o controller custom           | da classificare                      |
| `clcd.c` / display pipeline | DRM/KMS                                 | differire                            |
| `h2fmi.c`, VFL, YAFTL       | MTD/NAND + eventuale layer proprietario | **fuori dal first boot**             |

La nomenclatura “usb-synopsys” rende plausibile il riuso di un driver Linux Synopsys, ma non basta per scegliere automaticamente `dwc2`: register layout, core ID e PHY setup devono essere confrontati.&#x20;

## Validazione offline, QEMU e rischi residui M1.3

QEMU non deve essere presentato come emulatore affidabile dell'Apple TV 2. Esistono fork/emulatori storici o moderni che modellano parti di S5L8930 e alcuni dispositivi Apple A4, incluso lavoro su iPhone 4/iPad 1, ma ciò non fornisce una replica certificata della board AppleTV2,1.&#x20;

La sua utilità per A4Linux è invece ben precisa: verificare il **kernel generico ARM32 + initramfs**, testare il parser DT, il userspace BusyBox, il protocollo di boot a livello software e harness di periferiche fittizie. Un boot positivo sotto QEMU significa “kernel/config/initramfs sono coerenti”, non “il kernel funziona su A4”.

### Pipeline offline raccomandata

La pipeline M2/M3 può essere interamente automatizzata senza dispositivo:

| **Gate**        | **Test**                           | **Criterio**                                                                      |
| :-------------- | :--------------------------------- | :-------------------------------------------------------------------------------- |
| Source          | build host GCC + Clang             | zero nuovi warning nel codice nuovo                                               |
| Sanitizer       | UBSan + ASan sui mock host         | nessun fault                                                                      |
| Storage         | YAFTL/VSVFL/HFS/NAND/LwVM mock     | tutti i test M1.3 invariati                                                       |
| ARM build       | due runner puliti                  | ELF e flat image bit-identici                                                     |
| ELF             | `readelf`, `nm`, `objdump`, `size` | arch ARM corretta, nessun undefined inatteso                                      |
| Layout          | link-map parser                    | nessuna sovrapposizione tra sezioni, stack/heap/page tables e payload pianificati |
| Disassembly     | audit automatico handoff           | sequenza finale confinata e revisionabile                                         |
| DT              | `dtc` + schema validation          | nessun errore/schema violation per binding definiti                               |
| Kernel          | build ARMv7                        | `zImage`/DTB/initramfs prodotti deterministicamente dove possibile                |
| QEMU generic    | boot kernel+initramfs              | raggiunge shell/test userspace su macchina ARM generica; **non A4 validation**    |
| Fault injection | persistent storage model           | recovery invariants mantenuti a ogni punto di interruzione simulata               |

La CI M1.3 è già un buon punto di partenza perché ha quattro job riusciti, inclusi storage test e due compilazioni indipendenti con confronto degli hash.&#x20;

### YAFTL e power-loss model

La nuova rotazione periodica YAFTL dopo 1.001 flush cambia un comportamento che prima era sostanzialmente dormiente. Anche se l'ordine “prepare → write complete context → publish → retire old” è molto più sicuro della vecchia implementazione, i mock attuali verificano soprattutto ordinamento degli errori e stato logico; non modellano completamente effetti di programmazione NAND, torn pages, erase interruption, bad-block evolution o recovery dopo riavvio. Il documento M1.3 stesso considera non verificate la recovery multi-CE e la compatibilità on-disk.&#x20;

Il prossimo test non deve essere su NAND reale. Deve essere un **persistent-image fault injector**: ogni write/erase/publish diventa un transition point; dopo ogni transition si salva l'immagine simulata, si “taglia alimentazione” virtualmente e si riavvia il parser/FTL da zero. L'invariante da verificare è che dopo qualsiasi interruzione esista almeno un contesto completo e coerente selezionabile senza usare dati parzialmente pubblicati.

Per multi-CE serve inoltre una macchina a stati che distingua “nuovo contesto scritto su alcuni CE”, “pubblicazione parziale” e “vecchi blocchi ancora presenti”. Il comportamento desiderato deve essere **fail-safe**, non semplicemente “ritorna errore”.

La compatibilità on-disk merita una categoria separata: una correzione logicamente più sicura potrebbe comunque produrre metadata layout o sequenze di generation numbers diverse da quelle attese da vecchie versioni iOS/OpeniBoot. Per questo bisogna creare corpus sintetici di immagini metadata “pre-fix” e “post-fix” e verificarne lettura/migrazione esclusivamente in RAM/file.

### Rischio legacy handoff

Il legacy Linux path presenta almeno quattro classi di rischio: indirizzi fissi che possono sovrapporre il bootloader; modello ATAG/machine-ID antico; stato DMA/periferiche non chiaramente quiesced; e assunzioni sul layout memoria precedenti alla mappa ATV2 validata. Il vecchio codice contiene già un avviso esplicito di overwrite del bootloader durante la preparazione Linux.&#x20;

Il comportamento attuale di A4Linux — restituire `ENOTSUP` prima di caricare il kernel o cambiare stato CPU — è quindi la scelta corretta fino alla conclusione dell'audit. Il build guide conferma che questa guardia è intenzionale.&#x20;

## Roadmap M2–M6, acceptance criteria e backlog da consegnare a Work

### M2 — Platform audit

**Output:** `docs/a4linux-m2-platform.md`, database sorgenti e una mappa hardware classificata per confidence.

L'audit deve partire da `plat-a4/SConscript` e seguire ogni file A4: `a4.c`, `clock.c`, `interrupt.c`, `timer.c`, `uart.c`, `gpio.c`, `miu.c`, `mmu.c`, `power.c`, `pmu.c`, `i2c.c`, `spi.c`, `cdma.c`, `usbphy.c`, `h2fmi.c`, `sdio.c`, `clcd.c`, `mipi_dsim.c`, più `aTV2G.SConscript` e gli header hardware inclusi. Questi file sono effettivamente parte della piattaforma A4 nel branch corrente.&#x20;

**Acceptance:** ogni costante MMIO usata dal futuro DT deve avere almeno origine file/simbolo/commit; ogni regione RAM deve avere provenienza e confidence; viene generato un dependency graph di `platform_init`; interrupt numbers, clocks e timer non documentati restano marcati UNKNOWN anziché essere indovinati.

### M3 — Kernel e Device Tree

**Output:** kernel ARM32 compilabile, DTS iniziale, initramfs BusyBox, senza codice storage necessario al boot.

**Acceptance:** kernel, DTB e initramfs compilano in CI; `dtc`/schema passano; un layout solver prova staticamente l'assenza di overlap; il kernel+initramfs raggiunge il userspace sotto una macchina ARM generica QEMU come controllo software, con etichetta esplicita “not A4 hardware validation”. Il nuovo handoff FreeiBoot rimane dietro una build option o stub e **non viene attivato sul dispositivo**.

### M4 — Preparazione first boot RAM-only

Questa fase, finché vale il vincolo attuale, resta **design-only**.

Il criterio go/no-go prima di qualsiasi futura validazione fisica dovrebbe essere: mappa RAM dimostrata; entry protocol conforme alla documentazione Linux; DTB e payload non sovrapposti; IRQ/FIQ/DMA cleanup verificato staticamente; cache/TLB/barrier sequence revisionata; NAND completamente esclusa; recovery path del bootloader preservato; nessun driver storage abilitato.

Il risultato atteso del primo boot futuro non dovrebbe essere GUI, HDMI o networking, ma soltanto una prova minima: kernel entra, decomprime, inizializza MMU Linux, riceve interrupt timer e produce output tramite un canale console verificato. Finché ciò non viene osservato sul dispositivo, va chiamato **first-boot candidate**, non “Linux support”.

### M5 — Driver

Ordine consigliato:

| **Ordine** | **Driver**             | **Motivo**                                 |
| ---------: | :--------------------- | :----------------------------------------- |
|         P0 | irqchip                | prerequisito generale                      |
|         P0 | clocksource/clockevent | scheduling e timekeeping                   |
|         P0 | UART/early console     | diagnosi                                   |
|         P1 | clocks/reset           | abilita sottosistemi successivi            |
|         P1 | GPIO/pinctrl           | power/enables                              |
|         P1 | USB PHY/controller     | utile per I/O non persistente              |
|         P2 | Ethernet               | rete senza dipendere dalla NAND            |
|         P2 | HDMI/framebuffer/DRM   | output locale                              |
|         P3 | I²C/SPI/PMU/audio/IR   | funzionalità board                         |
|         P3 | SDIO + BCM4329 Wi‑Fi   | firmware/power sequencing                  |
|         P4 | Bluetooth              | non necessario al bring-up                 |
|         P4 | NAND/H2FMI/VFL/YAFTL   | ultimo, dopo recovery/storage model        |
|         P5 | GPU acceleration       | massimo costo/minimo valore per first boot |

Apple conferma Ethernet 10/100, HDMI, Wi‑Fi e IR sull'hardware; ciò dimostra che tali periferiche esistono, non identifica i loro controller interni né garantisce driver Linux riutilizzabili.&#x20;

### M6 — Distribuzione

Solo dopo una validazione hardware esplicita dovrebbero entrare in scope packaging, root filesystem persistente, aggiornamenti e installer. Con 256 MB, una distribuzione iniziale dovrebbe essere estremamente piccola e privilegiare initramfs/BusyBox e servizi minimi. Qualsiasi supporto NAND deve essere separato dalla milestone “Linux boots” e sottoposto a un proprio gate di integrità.

### Matrice rischio/evidenza

| **Rischio**                                | **Probabilità attuale** | **Impatto** | **Evidenza**                                                       | **Gate**                |
| :----------------------------------------- | :---------------------- | :---------- | :----------------------------------------------------------------- | :---------------------- |
| RAM base/layout errati                     | alta                    | critico     | valori storici/emulatori confliggono con capacità ATV2&#x20;       | M2                      |
| MMU/cache state errato                     | media-alta              | critico     | FreeiBoot gestisce MMU ma Linux richiede contratto specifico&#x20; | M2/M3                   |
| IRQ controller incompatibile con `irq-vic` | media                   | alto        | quattro VIC A4, compatibilità Linux non provata&#x20;              | M3                      |
| Clock/timer rate errato                    | alta                    | alto        | clock Apple non ufficialmente documentato                          | M2/M3                   |
| DMA attivo al handoff                      | media                   | critico     | Linux richiede quiescing; FreeiBoot inizializza DMA&#x20;          | M3                      |
| Legacy handoff overlap                     | alta                    | critico     | warning esplicito nel codice storico&#x20;                         | mantenerlo disabilitato |
| YAFTL power loss                           | media                   | critico     | non validato su power-loss reale&#x20;                             | fault injection         |
| VFL multi-CE recovery                      | media                   | critico     | dichiarato non verificato&#x20;                                    | fault injection         |
| NAND hardware write                        | sconosciuta             | critico     | progetto storico avverte esplicitamente di evitarla su A4&#x20;    | esclusa fino a M5/M6    |
| QEMU false confidence                      | alta se usato male      | medio       | emulatori S5L8930 non equivalgono a ATV2                           | labeling rigoroso       |

### Pacchetto di task pronto per Work

Il prossimo uso di Work non dovrebbe ripetere questa ricerca generale. Dovrebbe ricevere task atomici: estrarre tutte le costanti da `hardware/a4.h` e header correlati con `git blame`; produrre `mmio-map.csv` con source/commit/confidence; ricostruire tutte le chiamate CP15/barrier/cache in `arch-arm/**` e `plat-a4/mmu.c`; generare la mappa ELF/stack/heap/page-table; classificare ogni IRQ usato; classificare ogni clock/reset; confrontare il controller VIC con il binding Linux; confrontare UART e timer con IP noti; costruire un DTS **solo descrittivo** con nodi `disabled`; creare il layout checker kernel/initramfs/DTB; aggiungere fault injection persistente YAFTL/VSVFL; e produrre un report delta “known / inferred / unknown”.

I simboli da auditare per primi sono `OpenIBootStart`, `platform_init`, `platform_shutdown`, `mmu_setup`, `mmu_enable`, `mmu_disable`, `interrupt_setup`, la vecchia famiglia `boot_linux`/setup ATAG, quindi le routine setup di MIU, clock, timer, UART e DMA. `OpenIBootStart` e la sequenza platform sono direttamente visibili nel codice corrente.&#x20;

## Licenze, riuso del codice e conclusione tecnica

OpeniBoot/iDroid e FreeiBoot dichiarano **GPLv3-or-later**; le modifiche A4Linux integrate nello stesso programma devono essere gestite coerentemente con tale licenza e con i copyright originari.&#x20;

Il kernel Linux è un progetto distinto con licenza GPL del kernel; quindi il modo più pulito di riusare conoscenza storica è spesso **reimplementare driver Linux sulla base di fatti hardware documentati**, invece di copiare direttamente codice FreeiBoot GPLv3 dentro il kernel. La compatibilità giuridica precisa di singoli frammenti va valutata caso per caso; in particolare conviene conservare provenienza, autore, commit e licenza per ogni sorgente consultata.

I repository che incorporano firmware proprietario o provenienza incerta non devono diventare fonti da copiare. Il fork `fergy/iphone_kernel`, per esempio, contiene materiale firmware e dichiara una storia focalizzata su dispositivi precedenti all'A4; è utile come riferimento storico, non come base indiscriminata per A4Linux.&#x20;

Il quadro risultante è piuttosto netto. **Apple TV 2G è realmente AppleTV2,1/A1378, Apple A4/S5L8930-class, ARMv7/Cortex-A8, con 256 MB di RAM e 8 GB di NAND**; A4Linux dispone già di un FreeiBoot moderno, riproducibile e testato offline, ma nessuna evidenza attuale consente di affermare che il firmware o Linux funzionino sul dispositivo fisico.&#x20;

La storia OpeniBoot/iDroid offre una quantità preziosa di reverse engineering A4 — interrupt, clock, timer, UART, USB, storage, display e board targets — e dimostra che l'Apple TV 2 era davvero oggetto di sviluppo. Non emerge però un port Linux AppleTV2,1 completo che possa semplicemente essere recuperato.&#x20;

Per questo M2 non deve “provare Linux”: deve trasformare quindici anni di codice reverse-engineered in una **specifica verificabile della piattaforma**. Il milestone decisivo sarà avere una mappa RAM/MMIO con provenance, uno stato CPU/handoff formalizzato, VIC/timer/UART identificati, un DT minimale e un layout kernel/initramfs verificato staticamente. Solo allora M3 potrà scrivere il supporto kernel senza basarsi su indirizzi o comportamenti ereditati per inerzia.

Fino a quel momento, la decisione tecnica corretta resta la stessa adottata da M1/M1.3: **legacy Linux handoff disabilitato, NAND fuori dal percorso di bring-up, nessuna dichiarazione di hardware support e tutta la validazione confinata a build, static analysis, mock, fault injection ed emulazione non-A4 esplicitamente etichettata come tale.** 