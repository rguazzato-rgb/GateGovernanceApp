# 🏛️ GateGovernanceApp — Stage-Gate AI Governance Board (GEWISS)

Un sistema di **governance dei decision gate** del ciclo di vita prodotto GEWISS
(G0 Concept → G1 Feasibility → G2 Planning) che mette al centro la **logica dei flussi
di lavoro**, l'**interazione tra processi** e la **risoluzione dei pain point reali del
Project Manager**, con una board **multi-agente (6+1)** e un **motore di simulazione
economica** che quantifica l'impatto di ogni gap su NPV e time-to-market.

> Costruito sul materiale ufficiale del Reference Pack *AI for Lifecycle Gate Governance*
> (InnoDays × GEWISS): matrice RACI G0/G1/G2, Gantt delle fasi, criteri di qualità dei
> deliverable ed errori tipici.

🔗 **Landing page del progetto:** https://rguazzato-rgb.github.io/GateGovernanceApp/

---

## 🎯 I pain point del PM affrontati

| # | Pain Point | Come lo risolviamo |
|---|---|---|
| 1 | **Ritardi certificazioni / laboratorio** (es. MID sul percorso critico) | L'agente *Laboratory & Certifications* rileva l'iter normativo non pianificato; il simulatore lo traduce in **+5 mesi** di slittamento e perdita di NPV. |
| 2 | **Incoerenze finanziarie & business-case mismatch** tra dipartimenti | L'agente *Ingestion & **Alignment*** riconcilia i dati numerici tra documenti (data di lancio, budget, volumi, costo BOM) e segnala ogni disallineamento. |
| 3 | **Rework e loop decisionali** (recycle time) | Verdetti severi e azionabili per deliverable insufficiente, prima del comitato, per evitare il rimbalzo al gate precedente. |
| 4 | **Eterogeneità documentale** (Excel, PDF, Word, MD) | Parser multiformato con estrazione metadati e checklist strutturale per gate. |

## 🤖 La board multi-agente (6 + 1)

| Agente | Ruolo | Cosa valuta |
|---|---|---|
| 📥 | **Document Ingestion & Alignment** | Ingestion multiformato, metadati, **coerenza cross-documento** (Pain 2). |
| 📋 | **Project Manager** | Scheduling/Gantt, WBS, milestone, budget di progetto, rischi. |
| 🎯 | **Product Manager** | Allineamento strategico, benchmark, market share, requisiti business. |
| 🔬 | **R&D** | Fattibilità tecnica, architettura, maturità POC, **BOM vs costo target**. |
| 💰 | **Finance** | Business Case: NPV, IRR, Payback; margini, transfer price. |
| 🧪 | **Laboratory & Certifications** | Standard IEC/EN, **MID/EMC/RED**, pianificazione test e certificazioni long-lead. |
| ✅ | **Quality & Compliance** | CE, RoHS/REACH, risk management, AQL. |

Gli agenti 1-6 mappano 1:1 sulle colonne della **matrice RACI ufficiale**: ciascuno valuta
solo i deliverable di sua competenza ed emette un verdetto colore (🟢 GO / 🟠 GO with Action
/ 🔴 NO GO).

## 📉 Motore di simulazione economica

- **Time Shift**: ogni gap → ritardo sul time-to-market in base all'impatto sul critical path.
- **Modello finanziario dinamico**: NPV, IRR, Payback su orizzonte 5 anni al WACC GEWISS, con
  extra OPEX di sviluppo, slittamento ricavi (opportunity cost), erosione margine (BOM/prezzo).
- **Coerenza cross-documentale**: una variazione su un documento (es. volumi -8%) si propaga
  automaticamente al Business Case.
- **What-If Simulator** interattivo + **Waterfall** di decomposizione della perdita di NPV +
  **Tornado** di sensibilità.

## 🚀 Avvio

```bash
pip install -r requirements.txt
streamlit run app.py
```

### Modalità Demo (robusta, offline)
Due progetti pre-calcolati, ciascuno in **Bozza v1** (con incoerenze) → **v2 corretta**:

| Progetto | v1 (Bozza) | v2 (Corretta) |
|---|---|---|
| **New Energy Metering** (contatore DIN MID) | 🔴 NO GO · NPV **+595k → −380k €** | 🟢 GO · NPV **+595k €** intatto |
| **Chorus Sense** (sensore connesso) | 🟠 GO with Action · NPV **+336k → +28k €** | 🟢 GO · NPV **+336k €** intatto |

### Modalità Carica documenti
Ingestion dal vivo di file Excel/PDF/Word/Markdown con estrazione metadati, checklist
strutturale e coerenza cross-documento.

## 🗂️ Struttura

```
GateGovernanceApp/
├── app.py                      # Dashboard Streamlit (premium)
├── requirements.txt
├── config/
│   └── gate_templates.json     # G0/G1/G2: deliverable, RACI, criteri qualità, pesi, gap rules
├── core/
│   ├── parser.py               # Ingestion multiformato + metadati + checklist
│   ├── agents.py               # 7 agenti + sintesi verdetti + coerenza cross-documento
│   ├── simulator.py            # NPV/IRR/payback, waterfall, what-if, sensitività
│   └── report.py               # Report Markdown per il PM
└── data/
    ├── build_demo_data.py      # Genera i dataset pre-calcolati (coerenti col simulatore)
    ├── build_source_docs.py    # Genera i documenti sorgente reali (Word/Excel/MD)
    ├── new_energy_metering/    # analysis_v1.json, analysis_v2.json + v1/ v2/ (documenti)
    └── chorus_sense/           # analysis_v1.json, analysis_v2.json
```

## 🔁 Rigenerare i dati

```bash
python data/build_demo_data.py     # ricalcola gli analysis_*.json dal simulatore
python data/build_source_docs.py   # rigenera i documenti sorgente multiformato
```

---

_I numeri del caso "New Energy Metering" e "Chorus Sense" sono illustrativi e internamente
coerenti a scopo dimostrativo — non sono dati GEWISS._
