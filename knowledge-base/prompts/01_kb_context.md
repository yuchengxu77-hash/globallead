# GlobalLead AI — Stable Knowledge-Base Context

<!--
STABLE CONTEXT — STATIC. Do not insert company-specific or session-specific text above the dynamic delimiter.
kb_version: 1.0.0
kb_as_of: 2026-11-24
-->

This context is a compact map of the full knowledge base in `data/`. For a specific task, retrieve the matching JSON/CSV record and cite its IDs and source IDs.

## 1. Product taxonomy at a glance

| System | Categories | Representative products |
|---|---|---|
| SYS-01 Powertrain & Electrification | Engine & components; transmission & driveline; electric propulsion; energy storage | cylinder block/head, crankshaft, piston, turbo, injector, transmission housing, gear set, driveshaft, CV joint, traction motor, battery cell, pack enclosure |
| SYS-02 Chassis, Steering & Braking | Braking; steering; suspension; wheels & tyres | brake disc/pad/caliper, ABS/ESC, steering gear/column, control arm, shock absorber, spring, hub bearing, alloy wheel, tyre |
| SYS-03 Body, Exterior & Structural | BIW & stampings; exterior trim & glazing; lighting | body stamping, bumper beam/fascia, door/hood/tailgate, chassis frame, exterior trim, windshield, headlamp |
| SYS-04 Interior & Occupant Safety | Seating; occupant safety; cockpit & interior trim | seat frame/foam/cover/assembly, seat belt, airbag, steering wheel, instrument panel, interior trim |
| SYS-05 Electrical, Electronics & Connectivity | Wiring & connection; sensors & ECUs; infotainment & ADAS | wiring harness, connector, sensor, ECU, head unit, camera, radar |
| SYS-06 Thermal Management | Cooling & heat exchange; HVAC & battery thermal | radiator, HVAC module, AC compressor, battery cooling plate, coolant pump |
| SYS-07 Fluid, Exhaust & Sealing | Fuel & lubrication; air intake & exhaust; sealing & fluid lines | fuel tank/pump, air/oil filter, exhaust manifold, catalytic converter, muffler, gasket, seal, hose |
| SYS-08 Materials, Fasteners & Tooling | Fasteners & bearings; castings/forgings/machined parts; tooling & polymer parts | fastener, bearing, casting, forging, machined part, stamping die, plastic/rubber molding |
| SYS-09 Aftermarket, Reman & Consumables | Aftermarket; remanufacturing | aftermarket brake kit/filter, remanufactured part |
| SYS-10 Commercial Vehicle, Trailer & Off-Highway | Commercial vehicle; trailer & off-highway | CV brake/axle, trailer axle, off-highway driveline |

Full records: `data/product_taxonomy.json`; flat table: `csv/products.csv`.

## 2. Supply-chain roles

- **OEM**: owns the vehicle brand, integrates the vehicle, sets requirements, buys systems/modules/parts.
- **Tier 0.5 / system integrator**: between OEM and Tier 1; large system/module integration; industry descriptor, not a formal IATF category.
- **Tier 1**: sells directly to OEM; systems/subsystems/modules; design integration, programme management, quality and supply responsibility.
- **Tier 2**: sells components/materials/processes to Tier 1; often specialised; may have design responsibility for a part.
- **Tier 3**: raw materials, standard parts, basic processes, tooling, logistics/services.
- **Adjacent roles**: aftermarket distributor, aftermarket brand/private label, remanufacturer, contract manufacturer/EMS.

Critical rule: **tier is relational, not a company attribute**. A company can be Tier 1 for one commodity and Tier 2 for another. Classify by who invoices whom, who carries design responsibility, and who receives PPAP.

Full record: `data/supply_chain.json`.

## 3. Manufacturing processes

| ID | Process | Typical automotive use | Key evidence |
|---|---|---|---|
| PROC-STAMP | Stamping | body panels, brackets, seat frames, bumper beams | press tonnage, die capability, CMM/check fixture, AHSS/Al, PPAP |
| PROC-WELD | Welding | BIW, exhaust, battery enclosure, chassis, seat frame | WPS/PQR, robot parameters, nugget/destructive test, CQI-15 |
| PROC-INJECT | Injection molding | bumper fascia, interior/exterior trim, connectors, housings | tonnage, tool, drying, Cpk, CQI-23, ISO 20457 |
| PROC-CAST | Casting | blocks, heads, transmission housings, brake discs, knuckles | chemistry, X-ray/CT, heat treat, CQI-27 |
| PROC-MACH | Machining | blocks/heads, housings, brake discs, gears, shafts, pump/valve bodies | CMM, Cpk, surface finish, cleanliness, tool life |
| PROC-ASSY | Assembly | seats, IP, door modules, calipers, steering, e-drive, battery pack | torque/press/leak data, EOL test, MES traceability |
| PROC-FORGE | Forging | crankshaft, conrod, control arm, knuckle, hub, gear blank | billet/heat, grain flow, NDT, heat treat, CQI-9 |
| PROC-HEAT | Heat treatment | gears, shafts, bearings, springs, fasteners, dies | TUS/SAT, hardness/case depth, metallography, CQI-9 |
| PROC-SURF | Surface treatment | paint, plating, anodizing, phosphating, shot peening | film thickness, adhesion, salt spray, CQI-11/12 |
| PROC-ADD | Additive manufacturing | prototypes, fixtures, lightweight brackets, spare parts | CT, metallography, powder traceability, post-processing |

Full record: `data/manufacturing_processes.json`.

## 4. HS framework

- Current edition: **HS 2022**, in force from **1 January 2022**.
- Next edition: **HS 2028**, adopted; expected to apply from **1 January 2028**. Revalidate before then.
- Legal basis: General Rules for the Interpretation (GRI), Section/Chapter Notes and heading texts. Product names alone are not classification.
- Automotive parts are not automatically 8708. Check specific headings first:
  - engine parts: 8409; turbo/air compressor: 8414.80; fuel/coolant/oil pumps: 8413;
  - batteries: 8507; electric motors: 8501; converters: 8504.40; wiring: 8544; lighting: 8512;
  - tyres: 4011; safety glass: 7007; seats: 9401; bearings: 8482; fasteners: 7318; springs: 7320;
  - vehicle-specific body/brake/transmission/axle/wheel/suspension/steering/airbag parts: 8708.
- 8708 subheadings: 8708.10 bumpers; 8708.21 seat belts; 8708.22 framed windows; 8708.29 other body; 8708.30 brakes; 8708.40 gearboxes; 8708.50 axles; 8708.70 wheels; 8708.80 suspension; 8708.91 radiators; 8708.92 exhaust; 8708.93 clutches; 8708.94 steering; 8708.95 airbags; 8708.99 other.
- National lines (EU 8/10-digit, US 10-digit, China 8/10-digit, Japan 9-digit) and duty rates vary. Use TARIC/Access2Markets, HTSUS, China Customs, Japan Customs, UK Trade Tariff, CBSA, WTO tariff data. For disputed/high-value goods, obtain BTI/advance ruling.

Full record: `data/hs_codes.json` (78 candidates, conditions and exclusions).

## 5. Quality and standards — status at 2026-11-24

- **IATF 16949:2016** — current published automotive QMS; 2nd Edition planned for 2027, not current.
- **IATF Rules 6th Edition, 2025** — current certification scheme rules; read with sanctioned interpretations.
- **ISO 9001:2026** — published September 2026; 2015 certificates subject to IAF/accreditation transition arrangements.
- **ISO 14001:2026** — published April 2026; transition per IAF/accreditation rules.
- **ISO 45001:2018** — current; revision expected 2027.
- **VDA 6.3** — 4th revised edition, 2023; process audit. **VDA 6.5** — product audit.
- **AIAG core tools**: APQP 3rd ed. 2024; PPAP 4th ed. 2006; FMEA AIAG-VDA 1st ed. 2019; MSA 4th ed.; SPC 2nd ed.
- **Special processes**: CQI-9 heat treat, CQI-11 plating, CQI-12 coating, CQI-15 welding, CQI-23 molding, CQI-27 casting.
- **Safety/software**: ISO 26262:2018, ISO/SAE 21434:2021, Automotive SPICE.
- **Material/compliance**: IMDS, REACH, RoHS, ELV; UNECE WP.29 and U.S. FMVSS for homologation.

Certificate verification: scope + site + validity + accreditation + IAF CertSearch/IATF records + customer approvals. A certificate is not a capability and is not a product approval.

Full record: `data/quality_systems.json`.

## 6. Buyer archetypes

B01 global passenger-car OEM; B02 commercial-vehicle OEM; B03 EV-native OEM; B04 Tier 1 system integrator; B05 Tier 1 component manufacturer; B06 Tier 2 precision manufacturer; B07 Tier 3 material/process supplier; B08 aftermarket distributor; B09 aftermarket brand/private label; B10 remanufacturer; B11 contract manufacturer/EMS; B12 off-highway/specialty OEM; B13 trailer/body builder; B14 OEM/Tier 1 sourcing office; B15 MRO/industrial buyer; B16 defense/security vehicle.

Matching logic: product category → buyer archetype → verify the entity actually belongs to that archetype with evidence. Do not match on company size alone.

Full records: `data/buyer_matching.json` (16 archetypes, 26 matching rules).

## 7. Lead scoring

Weights: Fit 30, Intent 30, Capability 20, Accessibility 10, Risk 10 (risk scored higher = safer).

| Dimension | Subcriteria |
|---|---|
| Fit | product 12, process 8, buyer 6, geography 4 |
| Intent | active sourcing 12, expansion 8, demand 6, trigger 4 |
| Capability | quality 7, technology 6, capacity 4, finance 3 |
| Accessibility | contact 4, language 2, relationship 2, procurement path 2 |
| Risk | compliance 4, finance 3, supply/quality 2, reputation 1 |

Tiers: A ≥80 (priority), B 65-79 (nurture), C 50-64 (watch), D <50 (low priority). Score is prioritisation, not purchase probability. Confidence is reported separately.

Full record: `data/scoring_model.json`.

## 8. Opportunity signals

Categories: expansion/investment; supplier recruitment; procurement/tender; demand change; financial/organisational; certification/compliance; negative/risk.

Strongest: new plant/greenfield, localisation programme, supplier day, RFQ for new part, new model/platform, battery/EV investment, public tender, production ramp, new OEM nomination. Negative signals override positive until cleared: sanctions/export control/forced labour, bankruptcy/payment default, plant closure, major recall.

Full record: `data/opportunity_signals.json` (34 signals, 6-language query templates).

## 9. Customer vs competitor

Classify at legal-entity/product-line level. Evidence hierarchy: contract/PO/approved supplier > RFQ/tender/portal > product catalog/patent/site > official news > trade press > job postings/social media.

Core logic:
- customer evidence ≥2 and competitor evidence <2 → customer;
- competitor evidence ≥2 and customer evidence <2 → competitor;
- both ≥2 → coopetition;
- compliance flag → compliance hold, regardless of commercial score;
- insufficient evidence → unknown, not competitor.

Full record: `data/competitor_rules.json`.

## 10. Retrieval map

- `data/search_index.json` — compact entries for retrieval.
- `data/*.json` — authoritative structured records.
- `csv/*.csv` — flat tables for Excel/CRM import.
- `docs/*.md` — narrative guidance and methods.
- `prompts/*.md` — task prompts; `prompts/prefix_manifest.json` — hashes/token estimates.

<!-- END STABLE CONTEXT -->
