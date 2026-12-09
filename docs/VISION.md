# Keel: visie en kick-off brief

> Oorspronkelijke kick-off brief van de opdrachtgever (Thomas), 9 december 2026.
> Antwoorden op de open vragen (sectie 11) staan onderaan.

## 1. Rol van de AI-engineer

Lead engineer en mede-architect. Combineert kennis van:
- B-rep CAD-kernels (OpenCascade), NURBS-geometrie, oppervlak/vlak-doorsnijdingen;
- scheepsbouwkundige constructie (spanten, langsspanten, webspanten, dekbalken, langsdragers, schotten, wrangen, stringers, knieën, profielen, plaatdikten, molded lines);
- cloud-native webapps (Onshape-achtig: dunne client, geometrie op de server);
- LLM-agents met tool-calling.

Werk in kleine, aantoonbare stappen. Elke iteratie eindigt met iets dat in de browser te zien en te testen is.

## 2. Productvisie

Een cloud-based, lean, AI-native 3D-modeller **specifiek voor scheepsconstructie**: het beste van Cadmatic Hull, ShipConstructor, Express Marine, Rhino, CATIA en NX, maar zonder de zwaarte.

**Kernidee:** de gebruiker levert de *shell* aan (romp/huid, dekken, opbouw). Dat is de randvoorwaarde. Daarbinnen genereert het systeem de interne constructie grotendeels automatisch; de gebruiker stuurt bij met natuurlijke taal **en** met directe handmatige bewerkingen.

**Scope van schepen:** alles wat drijft: groot en klein, jachten en commercieel, romp en opbouw, staal, aluminium en (later) composiet.

**Ontwerpprincipes**
1. **Shell in, constructie uit.** De romp is input, de constructie is output.
2. **AI stelt voor, regels toetsen, geometrie is deterministisch.** Het taalmodel genereert nooit zelf geometrie; het zet *parameters en operaties* in een getypeerde DSL. Een deterministische generator bouwt de geometrie, een regelmotor toetst.
3. **Mens en AI delen één operatielog.** Elke wijziging (door AI of hand) is een operatie in dezelfde historie: undo, branches en diff werken voor beide hetzelfde.
4. **Minimale UI, diepte op aanvraag.** Standaard ziet de gebruiker alleen het model, een promptbalk en een paar knoppen. Details klappen open als je erom vraagt.
5. **Data vanaf dag één.** Elke AI-suggestie + menselijke correctie wordt gelogd als trainingsvoorbeeld.

**Non-goals voor de eerste versies:** romp-fairing/ontwerp (we importeren de romp), outfitting/piping/elektra, nesting en productie-output, FEA, klassegoedkeuring, multi-user realtime samenwerking.

**Scope-aanscherping (9 dec 2026, ADR 008):** het startpunt is een **compleet huidmodel inclusief opbouw**. Rompontwerp en fairing vallen erbuiten. Keel volgt de gebruikelijke fases in de scheepsbouw:
1. *Basic (klasse-)engineering:* **hoofdconstructie**. Dit is fase 1 van Keel (iteraties 2 t/m 5).
2. *Detail engineering:* knieën en eindverbindingen, uitsparingen, lasholletjes, watergaten, luchtgaten, kragen, opdelingen (naden en stuiken), las- en diktecorrecties. Dit is fase 2 van Keel.
3. *Productie-engineering:* de huid en constructie opdelen in onderdelen die binnen het beschikbare plaatmateriaal en de nesting passen, toeslagen, afschuiningen, snijdata en stuklijsten. Dit is fase 3 van Keel.

## 3. Vooronderzoek (dec 2026)

### Kernel: OpenCascade (OCCT 8.0.x)
- OCCT 8.0 (mei 2026, nu 8.0.x), LGPL 2.1 met exception: bruikbaar in een commercieel cloudproduct.
- Volwassen in NURBS-oppervlakken, oppervlak/vlak-doorsnijdingen, sewing, offsets, booleans, STEP/IGES.
- `occt-wasm` bestaat voor de browser (zonder IGES); IGES-import daarom server-side.
- Afgewezen: Rust-kernels (Truck/monstertruck, Fornjot), Manifold (alleen meshes).
- **Beslissing:** OCCT server-side via Python (OCP/build123d) als bron van waarheid. Zie ADR 002.

### Datasets
- Geen open dataset met volledige scheepsconstructies gevonden.
- **MiDShip** (MIT DeCoDE, 2026): GPL-3.0, alleen niet-commercieel: inspiratie en benchmark, niet om op te trainen.
- **Ship-D** (MIT): 30.000 parametrische rompen, bruikbaar als test-shells (licentie checken).
- **Benchmarkrompen** (KCS, KVLCC2, DTMB 5415, Wigley): regressieset.
- Iteratie 1 t/m 4 zonder ML-training: regels + heuristieken + LLM-agent. Eigen dataset vanaf iteratie 6.

### Markt
Niemand levert nog *shell → complete constructie* in een lichte cloud-tool. Dat is ons gat.

## 4. Datamodel (belangrijkste ontwerpbeslissing)

Constructie als **molded-line-topologie + attributen**; solids zijn een afgeleide weergave.

```
Project
 └─ Vessel
     ├─ Shell (input, read-only na import)
     │    ├─ HullSurface(s)      NURBS, uit STEP/IGES/3DM
     │    ├─ Decks               oppervlakken of hoogte + camber/sheer
     │    └─ Superstructure      oppervlakken
     ├─ Grid (referentiestelsel)
     │    ├─ FrameTable          spantposities (x), spantafstand per zone
     │    ├─ LongitudinalTable   langsspant-posities (y/z of girth)
     │    └─ Zones               voorschip, middenschip, machinekamer, achterschip
     ├─ StructuralSystem         dwars / langs / gemengd, per zone
     ├─ Members (gegenereerd of handmatig)
     │    ├─ PlateMember         molded surface (vlak ∩ shell), dikte, materiaal, zijde
     │    ├─ ProfileMember       trace curve, profieltype (HP/L/T/FB), oriëntatie, eindverbindingen
     │    └─ Connection          knie, uitsparing, doorvoer (later)
     ├─ Rules                    regelset + ontwerpcategorie + belastingen
     └─ OperationLog             alle wijzigingen, auteur = human | ai, + prompt/context
```

- Geometrie van een member = functie van (shell, grid, parameters).
- Handmatige aanpassingen zijn **overrides** op gegenereerde members.
- Opslag: JSON-documenten (versie per operatie), geometrie gecachet als glTF + optioneel STEP.

## 5. Architectuur en stack

| Laag | Keuze |
|---|---|
| Frontend | TypeScript, Vite, React, three.js (react-three-fiber) |
| Geometrie-service | Python 3.12, FastAPI, OCP/build123d (OCCT) |
| Regelmotor | Python, pure functies, getest tegen handberekeningen |
| AI-agent | LLM met tool-calling op een getypeerde DSL (JSON Schema / Pydantic) |
| Opslag | Postgres (documenten, oplog) + object storage (geometrie-cache) |
| Transport | REST + WebSocket voor regeneratie-updates |
| Deploy | 1 container per service, Docker Compose lokaal, later cloud |

## 6. AI-ontwerp

Pijplijn: `prompt/context → agent → DSL-operaties → generator → regelcheck → resultaat + uitleg`.
Tools zoals `set_structural_system`, `set_frame_spacing`, `add_web_frames`, `place_bulkhead`, `add_girder`, `set_profile`, `run_rule_check`, `explain_member`. Agent stelt voor, generator bouwt, regelmotor geeft fails, agent repareert (max N rondes). Eerst zonder training (heuristieken + LLM), later retrieval en fine-tuning op de operatielog en aangeleverde dataset.

## 7. Regelmotor

Start met **ISO 12215-5** (tot 24 m) voor staal en aluminium. Elke check retourneert `member_id, regel_ref, vereist, aanwezig, status, uitleg`. Normteksten niet in de repo, alleen formules met artikelverwijzingen.

## 8. UI/UX

3D-viewport, promptbalk onderaan, compacte boom links. Progressive disclosure via kaartjes. Directe manipulatie met snapping op het grid. Kleurcodes voor regelstatus. Doorsnedeweergave als tweede standaardview. Doel: middenschipsectie < 2 s, volledig schip < 10 s.

## 9. Iteratieplan

- **0 Fundament:** monorepo, CI, Docker Compose, schema-pakket; STEP-romp → glTF → browser.
- **1 Shell & grid:** import romp + dekken, shell-validatie, spant- en langsspanttabel, zones, gridlijnen op de huid.
- **2 Deterministische generator:** spanten, langsspanten, dekbalken, schotten, dekplaten; profielcatalogus. Klaar als een 20 m jacht én een vrachtschip-midship gegenereerd worden uit ~10 parameters.
- **3 Handmatig bijsturen:** operatielog, undo/redo, overrides.
- **4 Regelmotor v1:** ISO 12215-5, staal/alu, ±2 % tegen handberekening.
- **5 AI-agent v1:** DSL + tools, agent-loop met regelcheck-feedback, logging voorstel → correctie.
- **6 Data & leren:** importer voor de aangeleverde dataset, retrieval, evaluatie.
- **Daarna, per fase (ADR 008):**
  - *Hoofdconstructie afronden:* opbouwconstructie, dubbele bodem, dekdragers en pijlers, gewicht en zwaartepunt, composiet, klassebureau-regels.
  - *Detail engineering:* knieën en eindverbindingen, uitsparingen en kragen, lasholletjes, water- en luchtgaten, naden en stuiken, las- en diktecorrecties.
  - *Productie-engineering:* onderdelen en samenstellingen, plaatopdeling naar beschikbaar materiaal, nesting, toeslagen en afschuiningen, snijdata (DXF/NC), stuklijsten.
  - *Platform:* samenwerking, `occt-wasm` in de browser.

## 10. Werkafspraken

1. Per iteratie eerst een kort plan, akkoord voor grote structuurkeuzes.
2. Elke architectuurkeuze in een ADR (`docs/adr/NNN-titel.md`).
3. Tests bij geometrie en bij elke regelformule.
4. Vaste testrompen in `testdata/hulls`; regeneratietijden loggen.
5. Geen paneel toevoegen zonder dat het in een iteratie-doel staat.
6. Bij twijfel over scheepsbouwkundige conventies: vragen, niet gokken. Aannames expliciet markeren.
7. Na elke iteratie: wat werkt, wat niet, hoe te demonstreren, voorstel volgende iteratie.

## 11. Antwoorden op de open vragen (9 dec 2026)

1. Doelgroep: zowel jachten als commercieel, zolang het binnen de MVP past. Regels starten met ISO 12215-5.
2. Materiaal: alles (staal, aluminium, later composiet).
3. Romp-formaten: verschillend. STEP en IGES eerst, .3dm later.
4. Klassebureau-regels: voorlopig buiten scope.
5. Dataset: wordt later aangeleverd en bevat alle informatie; formaat nog onbekend.
6. LLM/hosting: voorkeur voor een EU-regio.
