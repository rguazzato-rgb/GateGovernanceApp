"""Genera i dataset Demo pre-calcolati (analysis_v1.json / analysis_v2.json).

Per ogni progetto demo costruisce due versioni dell'analisi di readiness al Gate G1
(Feasibility):
- **v1 — Bozza**: deliverable con incoerenze e gap (forte impatto negativo sull'NPV);
- **v2 — Corretta**: gap risolti, dati riconciliati, NPV intatto.

I numeri economici (NPV, payback, headline, waterfall) sono calcolati col simulatore
ufficiale (``core.simulator``), cosi' i JSON restano sempre coerenti col motore.

Uso:  python data/build_demo_data.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from core import simulator as sim          # noqa: E402
from core import agents as ag              # noqa: E402

TEMPLATE = ag.load_template()
AGENT_META = {a["id"]: a for a in TEMPLATE["agents"]}
SCORING = TEMPLATE["scoring"]


def verdict(agent_id: str, score: int, summary: str, owns, strengths, gaps, actions) -> dict:
    m = AGENT_META[agent_id]
    return {
        "id": agent_id, "role": m["role"], "role_it": m.get("role_it", m["role"]),
        "emoji": m["emoji"], "focus": m["focus"], "raci_col": m.get("raci_col"),
        "owns": owns, "score": score, "verdict": ag.status_from_score(score, SCORING),
        "summary": summary, "strengths": strengths, "gaps": gaps, "actions": actions,
    }


def criteria(values: dict[str, tuple[int, str]]) -> list[dict]:
    out = []
    for c in SCORING["criteria"]:
        if c["id"] in values:
            sc, rat = values[c["id"]]
            out.append({"id": c["id"], "label": c["label"], "score": sc, "rationale": rat})
    return out


def overall(crit: list[dict]) -> int:
    wmap = {c["id"]: c["weight"] for c in SCORING["criteria"]}
    num = sum(c["score"] * wmap.get(c["id"], 0) for c in crit)
    den = sum(wmap.get(c["id"], 0) for c in crit)
    return round(num / den) if den else 0


def finalize(analysis: dict) -> dict:
    """Calcola overall_score, status, simulation headline coerenti."""
    crit = analysis["criteria_scores"]
    analysis["overall_score"] = overall(crit)
    analysis["status"] = ag.status_from_score(analysis["overall_score"], SCORING)
    base, gaps = sim.get_simulation_inputs(analysis)
    impact = sim.summarize_impact(base, gaps)
    analysis["simulation"]["headline"] = sim.headline_from_impact(impact, base.get("currency", "EUR"))
    analysis["simulation"]["computed"] = {
        "baseline_npv": round(impact["baseline"]["npv"]),
        "scenario_npv": round(impact["scenario"]["npv"]),
        "npv_delta": round(impact["npv_delta"]),
        "npv_delta_pct": round(impact["npv_delta_pct"], 1),
        "delay_months": impact["delay_months"],
        "payback_baseline": round(impact["baseline"]["payback_years"], 2) if impact["baseline"]["payback_years"] else None,
        "payback_scenario": round(impact["scenario"]["payback_years"], 2) if impact["scenario"]["payback_years"] else None,
        "below_breakeven": impact["below_breakeven"],
    }
    return analysis


# ============================================================================= NEW ENERGY METERING
NEM_BASELINE = {
    "currency": "EUR", "project": "New Energy Metering", "wacc": 0.10, "horizon_years": 5,
    "investment": 760_000, "asp_net": 36.0, "unit_cost": 23.0, "unit_margin": 13.0,
    "annual_volumes": [20_000, 40_000, 62_000, 72_000, 72_000],
    "fixed_opex_annual": 300_000, "team_fte": 6.0, "fte_monthly_cost": 5_200,
    "launch_label": "Q3 2027",
}

NEM_GAPS_V1 = [
    {"id": "certification_unplanned", "label": "Iter MID/certificazione non pianificato",
     "delay_months": 5, "extra_opex": 40_000, "severity": "critical",
     "why": "Il contatore e' un dispositivo soggetto a certificazione metrologica MID (Direttiva 2014/32/UE) + EMC: il Product Requirements Rev1 lascia vuota la categoria Normativa e l'Overall Plan G2->G6 non flagga la certificazione come long-lead. Senza prenotare gli slot del laboratorio accreditato, l'iter (modulo B+D, ~5 mesi) finisce sul percorso critico e prolunga il team."},
    {"id": "bom_over_target", "label": "BOM oltre il costo target (25,5 vs 23,0 €)",
     "bom_delta_pct": 11, "severity": "major",
     "why": "Il roll-up della BOM del POC e' 25,5 € contro il costo prodotto target di 23,0 € dei Business Requirements: su un prodotto a basso margine (13 €/u) un +11% di costo erode ~2,5 €/u di margine su tutto il volume — l'impatto NPV piu' grande dell'intero gate."},
    {"id": "volume_mismatch", "label": "Volumi incoerenti (PdM 72k vs Finance 66k)",
     "volume_delta_pct": -8, "severity": "major",
     "why": "I Business Requirements (Product Manager) assumono 72.000 u/anno a regime, ma il Business Case su stima (Finance) ne usa 66.000: la governance allinea al caso conservativo (-8% sui ricavi)."},
    {"id": "launch_date_inconsistency", "label": "Incoerenza data di lancio (Q1 vs Q3 2027)",
     "delay_months": 1, "severity": "major",
     "why": "Il Business Case indica un lancio Q1 2027, il Detailed Plan G1->G2 indica Q3 2027: allineamento al caso conservativo con ulteriore slittamento dei flussi."},
    {"id": "budget_inconsistency", "label": "Budget di sviluppo non riconciliato (700k vs 740k)",
     "extra_opex": 15_000, "severity": "major",
     "why": "Budget di sviluppo divergente tra Business Case (700k) e Project Budget G1->G2 (740k): contingenza di riconciliazione finche' i numeri non sono allineati."},
]

NEM_COHERENCE_V1 = [
    {"id": "launch_date", "label": "Data di lancio commerciale", "severity": "critical", "status": "fail",
     "documents": ["Business Case (Estimation)", "Detailed Plan G1->G2"],
     "values": {"Business Case (Estimation)": "Q1 2027", "Detailed Plan G1->G2": "Q3 2027"},
     "impact": "Due trimestri di scostamento: impattano ricavi anno 1 e break-even. La governance allinea al caso conservativo (Q3)."},
    {"id": "dev_budget", "label": "Budget di sviluppo", "severity": "major", "status": "fail",
     "documents": ["Business Case (Estimation)", "Project Budget G1->G2"],
     "values": {"Business Case (Estimation)": "700.000 €", "Project Budget G1->G2": "740.000 €"},
     "impact": "40k € di differenza non riconciliata: altera il calcolo del ritorno e richiede contingenza."},
    {"id": "regime_volume", "label": "Volumi a regime (u/anno)", "severity": "major", "status": "fail",
     "documents": ["Business Requirements Rev1", "Business Case (Estimation)"],
     "values": {"Business Requirements Rev1": "72.000", "Business Case (Estimation)": "66.000"},
     "impact": "Il Product Manager e Finance usano volumi diversi: l'NPV poggia su numeri non concordati (-8% ricavi)."},
    {"id": "bom_vs_target", "label": "Costo BOM vs target", "severity": "major", "status": "fail",
     "documents": ["POC architecture & BOM", "Business Requirements Rev1"],
     "values": {"POC architecture & BOM": "25,5 € (roll-up)", "Business Requirements Rev1": "23,0 € (target)"},
     "impact": "BOM oltre il costo target: erosione del margine di contribuzione e dell'NPV."},
]

NEM_DELIVERABLES_V1 = [
    {"id": "business_req_rev1", "name": "Business Requirements Rev 1", "owner": "pdm", "present": True, "score": 56,
     "strengths": ["Volumi, prezzo (36 €), costo target (23 €) e margine (13 €) tutti presenti"],
     "gaps": ["Volume a regime (72k) non coerente col Business Case Finance (66k)", "Margine target costruito sul costo 23 € mentre la BOM del POC e' a 25,5 €"]},
    {"id": "product_req_rev1", "name": "Product Requirements (HL) Rev 1", "owner": "pdm", "present": True, "score": 50,
     "strengths": ["Categoria tecnica e funzionale ben sviluppate"],
     "gaps": ["Categoria NORMATIVA vuota: nessun riferimento a MID (2014/32/UE), EN 50470, EMC", "Packaging e ambientale appena accennati"]},
    {"id": "poc_bom", "name": "POC architecture & BOM", "owner": "rnd", "present": True, "score": 64,
     "strengths": ["Architettura a blocchi chiara", "BOM con parte, quantita e costo unitario"],
     "gaps": ["Roll-up 25,5 € sopra il costo target di 23 € (non confrontato esplicitamente)", "Metering IC single-source non flaggato come rischio fornitura"]},
    {"id": "competitor_list_g1", "name": "Competitor Product List", "owner": "pdm", "present": True, "score": 74,
     "strengths": ["Modelli reali e datati (as of 2026)"], "gaps": ["Manca un entrante 2026 sul DIN MID"]},
    {"id": "benchmark_g1", "name": "Benchmark Report Rev 0", "owner": "pdm", "present": True, "score": 72,
     "strengths": ["Matrice con prodotto GEWISS come colonna", "Conclusione di posizionamento esplicita"],
     "gaps": ["Specifiche GEWISS non ancora validate dal POC su accuratezza metrologica"]},
    {"id": "market_share_g1", "name": "Market Share", "owner": "pdm", "present": True, "score": 70,
     "strengths": ["Dimensione e quota target con fonte"], "gaps": ["Quota target leggermente ottimistica vs volumi"]},
    {"id": "risk_mitigation_g1", "name": "Risk and Mitigation Plan", "owner": "pm", "present": True, "score": 54,
     "strengths": ["Rischi tecnici e di mercato mappati con mitigazione"],
     "gaps": ["Assenti i rischi normativi/compliance (MID, EMC): bloccante per un contatore", "Alcune mitigazioni senza owner/data"]},
    {"id": "detailed_plan_g1_g2", "name": "Detailed Plan G1->G2 + Overall G2->G6", "owner": "pm", "present": True, "score": 58,
     "strengths": ["Fasi G1->G2 granulari con milestone"],
     "gaps": ["L'Overall Plan G2->G6 non flagga la certificazione MID come long-lead", "Data di lancio (Q3) in conflitto col Business Case (Q1)"]},
    {"id": "budget_g1_g2", "name": "Project Budget G1->G2 + Overall", "owner": "pm", "present": True, "score": 62,
     "strengths": ["Capex/Opex separati e fasati"],
     "gaps": ["Budget sviluppo (740k) non allineato col Business Case (700k)", "Costo certificazione MID non dimensionato"]},
    {"id": "business_case_targets_g1", "name": "Business Case based on Targets", "owner": "pdm", "present": True, "score": 64,
     "strengths": ["Costruito sui target Rev1", "Ricavi e margine espliciti"],
     "gaps": ["Usa il margine target (13 €) ignorando lo scostamento BOM"]},
    {"id": "business_case_estimation_g1", "name": "Business Case based on Estimation", "owner": "pdm", "present": True, "score": 50,
     "strengths": ["Tenta lo scenario su evidenze (costo POC)"],
     "gaps": ["Manca NPV/IRR e analisi di sensitivita (dichiarata 'in corso')", "Volumi (66k) e data lancio (Q1) divergono dagli altri documenti", "Gap target vs stima non quantificato"]},
]

NEM_BOARD_V1 = [
    verdict("ingestion", 50,
            "Ingestion & Alignment: pacchetto formalmente completo (11/11) ma 4 incoerenze cross-documento bloccanti su date, budget, volumi e costo BOM.",
            ["Ingestion multiformato (Word, Excel, PDF)", "Coerenza cross-documento"],
            ["Tutti gli 11 deliverable del gate sono stati caricati e parsati"],
            ["Data di lancio: Q1 2027 (Business Case) vs Q3 2027 (Plan)", "Budget sviluppo: 700k (BC) vs 740k (Budget)", "Volumi: 72k (Requirements) vs 66k (Business Case)", "Costo: BOM 25,5 € vs target 23 €"],
            ["Riconciliare i 4 disallineamenti prima del comitato", "Congelare un unico set di numeri condiviso PdM/Finance/R&D"]),
    verdict("pm", 58,
            "Project Manager: pianificazione presente ma la certificazione MID non e' sul piano come long-lead e restano incoerenze su date e budget.",
            ["Risk and Mitigation Plan", "Detailed Plan G1->G2", "Project Budget G1->G2"],
            ["Fasi G1->G2 con milestone verificabili", "Capex/Opex separati"],
            ["Overall Plan G2->G6 non flagga la certificazione MID (long-lead ~5 mesi)", "Data di lancio in conflitto col Business Case", "Budget non riconciliato (740k vs 700k)"],
            ["Inserire l'iter MID come long-lead sul critical path", "Allineare data di lancio e budget tra i documenti"]),
    verdict("pdm", 60,
            "Product Manager: visione di mercato chiara ma i requisiti business poggiano su volumi non concordati con Finance e ignorano lo scostamento BOM.",
            ["Business Requirements Rev1", "Product Requirements Rev1", "Benchmark", "Business Case"],
            ["Posizionamento competitivo e quota target con fonte", "Requisiti tecnici/funzionali solidi"],
            ["Volumi 72k vs 66k del Business Case (Finance)", "Categoria normativa dei Product Requirements vuota (MID/EMC)", "Business Case di stima privo di NPV/IRR"],
            ["Concordare un unico volume a regime con Finance", "Compilare la categoria normativa con MID/EN 50470/EMC"]),
    verdict("rnd", 62,
            "R&D: fattibilita' tecnica solida ma la BOM e' sopra il costo target e il metering IC e' single-source non flaggato.",
            ["POC architecture & BOM", "Product Requirements Rev1 (R)"],
            ["Architettura a blocchi chiara e POC funzionante", "BOM dettagliata con costi unitari"],
            ["Roll-up BOM 25,5 € vs target 23 € (-2,5 €/u di margine)", "Metering IC single-source: rischio fornitura non valutato"],
            ["Riprogettare/rinegoziare per rientrare a 23 €/u", "Qualificare una seconda fonte per il metering IC"]),
    verdict("finance", 52,
            "Finance: l'impianto economico esiste ma il Business Case e' incompleto (no NPV/IRR/sensitivita) e poggia su input incoerenti: non approvabile.",
            ["Business Case (Targets & Estimation)", "Project Budget (R)", "Business Requirements (R)"],
            ["Ricavi, ASP e margine di contribuzione espliciti"],
            ["Manca il calcolo NPV/IRR e l'analisi di sensitivita", "Budget incoerente (700k vs 740k)", "Volumi incoerenti con i Business Requirements (66k vs 72k)"],
            ["Completare NPV, IRR, payback e sensitivita al WACC GEWISS", "Riconciliare investimento e volumi su un unico set"]),
    verdict("lab", 36,
            "Laboratory & Certifications: senza pianificazione dell'iter MID non e' possibile prenotare il laboratorio accreditato: lead time (~5 mesi) sul percorso critico.",
            ["Standard & certificazioni (Consulted)"],
            [],
            ["Nessun riferimento a MID (2014/32/UE), EN 50470, EMC nei Product Requirements", "Iter di certificazione non pianificato ne flaggato come long-lead", "Slot di laboratorio non prenotati: rischio +5 mesi sul lancio"],
            ["Definire il piano di test e l'iter MID (modulo B+D)", "Prenotare gli slot del laboratorio accreditato"]),
    verdict("quality", 44,
            "Quality & Compliance: copertura compliance assente (CE/RoHS/REACH) e rischi normativi non mappati: gate non sostenibile sul piano della conformita'.",
            ["Risk & Compliance (Consulted)"],
            ["Rischi tecnici e di mercato presenti nel Risk Plan"],
            ["Nessuna copertura CE / RoHS / REACH", "Rischi normativi assenti dal Risk and Mitigation Plan", "Nessuna metrica AQL definita"],
            ["Integrare i rischi normativi (MID, EMC, RoHS/REACH) nel Risk Plan", "Definire le metriche AQL per la produzione"]),
]

NEM_TOPACTIONS_V1 = [
    "Pianificare l'iter di certificazione MID (modulo B+D, ~5 mesi) come long-lead sul critical path e prenotare il laboratorio accreditato: e' il blocco critico del gate.",
    "Riportare la BOM al costo target di 23 €/u (riprogettazione o rinegoziazione fornitura): e' il singolo gap con il maggiore impatto sull'NPV.",
    "Concordare un unico volume a regime tra Product Manager (72k) e Finance (66k) e aggiornare il Business Case.",
    "Allineare la data di lancio (Q1 vs Q3 2027) e il budget di sviluppo (700k vs 740k) tra Business Case e Project Plan.",
    "Completare il Business Case con NPV, IRR, payback e analisi di sensitivita; compilare la categoria normativa dei Product Requirements.",
]

NEM_EXEC_V1 = ("Il gate G1 (Feasibility) di New Energy Metering NON e' portabile al comitato. "
               "L'iter di certificazione MID — obbligatorio per un contatore — non e' pianificato ne sul percorso critico, e quattro dati chiave non riconciliano tra i documenti (data di lancio, budget, volumi, costo BOM). "
               "Il caso economico ne risente in modo severo: i gap valgono uno slittamento di ~6 mesi e portano l'NPV in territorio negativo. Fattibilita' tecnica e posizionamento di mercato sono solidi, ma vanno chiusi i blocchi normativi e di coerenza.")

# ---- v2 corretta ----
NEM_DELIVERABLES_V2 = []
for d in NEM_DELIVERABLES_V1:
    nd = dict(d)
    nd["score"] = min(95, d["score"] + 30)
    nd["gaps"] = []
    NEM_DELIVERABLES_V2.append(nd)

NEM_COHERENCE_V2 = [
    {"id": "launch_date", "label": "Data di lancio commerciale", "severity": "critical", "status": "ok",
     "documents": ["Business Case (Estimation)", "Detailed Plan G1->G2"],
     "values": {"Business Case (Estimation)": "Q3 2027", "Detailed Plan G1->G2": "Q3 2027"}, "impact": ""},
    {"id": "dev_budget", "label": "Budget di sviluppo", "severity": "major", "status": "ok",
     "documents": ["Business Case (Estimation)", "Project Budget G1->G2"],
     "values": {"Business Case (Estimation)": "760.000 €", "Project Budget G1->G2": "760.000 €"}, "impact": ""},
    {"id": "regime_volume", "label": "Volumi a regime (u/anno)", "severity": "major", "status": "ok",
     "documents": ["Business Requirements Rev1", "Business Case (Estimation)"],
     "values": {"Business Requirements Rev1": "72.000", "Business Case (Estimation)": "72.000"}, "impact": ""},
    {"id": "bom_vs_target", "label": "Costo BOM vs target", "severity": "major", "status": "ok",
     "documents": ["POC architecture & BOM", "Business Requirements Rev1"],
     "values": {"POC architecture & BOM": "22,8 € (roll-up)", "Business Requirements Rev1": "23,0 € (target)"}, "impact": ""},
]

NEM_BOARD_V2 = [
    verdict("ingestion", 96, "Ingestion & Alignment: pacchetto completo e tutti i dati numerici riconciliati tra i documenti.",
            ["Ingestion multiformato", "Coerenza cross-documento"],
            ["11/11 deliverable presenti", "0 incoerenze: date, budget, volumi e costo BOM allineati"], [], []),
    verdict("pm", 88, "Project Manager: piano coerente con la certificazione MID a critical path e date/budget allineati.",
            ["Risk and Mitigation Plan", "Detailed Plan G1->G2", "Project Budget G1->G2"],
            ["Iter MID inserito come long-lead", "Budget e date riconciliati"], [], []),
    verdict("pdm", 89, "Product Manager: requisiti business completi e concordati con Finance; categoria normativa compilata.",
            ["Business Requirements Rev1", "Product Requirements Rev1", "Business Case"],
            ["Volumi concordati (72k)", "Categoria normativa con MID/EN 50470/EMC"], [], []),
    verdict("rnd", 90, "R&D: BOM riportata sotto il costo target e seconda fonte qualificata per il metering IC.",
            ["POC architecture & BOM"],
            ["Roll-up BOM 22,8 € < target 23 €", "Doppia fonte sul metering IC"], [], []),
    verdict("finance", 90, "Finance: Business Case completo (NPV/IRR/payback/sensitivita) su input riconciliati.",
            ["Business Case", "Project Budget"],
            ["NPV +595k €, IRR 28%, payback ~3,1 anni", "Sensitivita su prezzo/volumi/BOM"], [], []),
    verdict("lab", 86, "Laboratory & Certifications: iter MID pianificato (modulo B+D) e slot di laboratorio prenotati.",
            ["Standard & certificazioni"],
            ["Piano test definito", "Slot laboratorio accreditato prenotati: nessun impatto sul critical path"], [], []),
    verdict("quality", 87, "Quality & Compliance: rischi normativi mappati e copertura CE/RoHS/REACH completa.",
            ["Risk & Compliance"],
            ["Rischi MID/EMC/RoHS/REACH nel Risk Plan", "Metriche AQL definite"], [], []),
]

NEM_EXEC_V2 = ("Il gate G1 (Feasibility) di New Energy Metering e' PRONTO per il comitato. "
               "L'iter di certificazione MID e' pianificato come long-lead, la BOM e' rientrata nel costo target e i dati chiave (data di lancio, budget, volumi) riconciliano tra tutti i documenti. "
               "Il Business Case e' completo di NPV, IRR e sensitivita: l'NPV resta intatto a ~+595k € con payback ~3,1 anni.")


# ============================================================================= CHORUS SENSE
CS_BASELINE = {
    "currency": "EUR", "project": "Chorus Sense", "wacc": 0.10, "horizon_years": 5,
    "investment": 510_000, "asp_net": 62.0, "unit_cost": 31.0, "unit_margin": 31.0,
    "annual_volumes": [6_000, 12_000, 18_000, 18_000, 18_000],
    "fixed_opex_annual": 205_000, "team_fte": 5.5, "fte_monthly_cost": 5_000,
    "launch_label": "Q4 2027",
}

CS_GAPS_V1 = [
    {"id": "regulatory_dossier", "label": "Dossier Normativo mancante -> slittamento certificazioni",
     "delay_months": 4, "extra_opex": 25_000, "severity": "critical",
     "why": "Senza dossier normativo i test di certificazione esterna (EMC/RED) vanno prenotati sotto pressione: il lead time del laboratorio accreditato finisce sul percorso critico (+4 mesi) e prolunga il team (+25k €)."},
    {"id": "budget_inconsistency", "label": "Budget di sviluppo non riconciliato (480k vs 510k)",
     "extra_opex": 15_000, "severity": "major",
     "why": "Budget divergente tra Business Case (480k) e Project Plan (510k): contingenza di riconciliazione (15k €) finche' i numeri non sono allineati."},
    {"id": "market_unsized", "label": "Mercato non dimensionato (no TAM/SAM/SOM)",
     "volume_delta_pct": -8, "severity": "major",
     "why": "Volumi a regime non supportati da un dimensionamento TAM/SAM/SOM: haircut prudenziale dell'8% sulle stime di vendita."},
]

CS_COHERENCE_V1 = [
    {"id": "launch_date", "label": "Data di lancio commerciale", "severity": "critical", "status": "fail",
     "documents": ["Business Case (Estimation)", "Detailed Plan G1->G2"],
     "values": {"Business Case (Estimation)": "Q1 2027", "Detailed Plan G1->G2": "Q3 2027"},
     "impact": "Due trimestri di scostamento: impattano ricavi anno 1 e break-even."},
    {"id": "dev_budget", "label": "Budget di sviluppo", "severity": "major", "status": "fail",
     "documents": ["Business Case (Estimation)", "Project Budget G1->G2"],
     "values": {"Business Case (Estimation)": "480.000 €", "Project Budget G1->G2": "510.000 €"},
     "impact": "30k € di differenza non riconciliata: altera il calcolo del ritorno."},
    {"id": "regime_volume", "label": "Volumi a regime (u/anno)", "severity": "major", "status": "warn",
     "documents": ["Business Requirements Rev1", "Business Case (Estimation)"],
     "values": {"Business Requirements Rev1": "18.000 (non dimensionato)", "Business Case (Estimation)": "18.000"},
     "impact": "Volumi coerenti tra i documenti ma non ancorati a un TAM/SAM/SOM: rischio di sovrastima."},
    {"id": "bom_vs_target", "label": "Costo BOM vs target", "severity": "major", "status": "ok",
     "documents": ["POC architecture & BOM", "Business Requirements Rev1"],
     "values": {"POC architecture & BOM": "31,0 € (roll-up)", "Business Requirements Rev1": "31,0 € (target)"}, "impact": ""},
]

CS_DELIVERABLES_V1 = [
    {"id": "business_req_rev1", "name": "Business Requirements Rev 1", "owner": "pdm", "present": True, "score": 70,
     "strengths": ["Prezzo (62 €), costo (31 €) e margine (31 €) coerenti"], "gaps": ["Volumi a regime (18k) non ancorati a una quota di mercato"]},
    {"id": "product_req_rev1", "name": "Product Requirements (HL) Rev 1", "owner": "pdm", "present": True, "score": 78,
     "strengths": ["Categorie tecniche/funzionali sviluppate"], "gaps": ["Categoria ambientale sintetica"]},
    {"id": "poc_bom", "name": "POC architecture & BOM", "owner": "rnd", "present": True, "score": 80,
     "strengths": ["Architettura dettagliata", "BOM a target (31 €)", "Make-or-buy esplicito"], "gaps": ["Stima consumi energetici (alimentazione da bus) da consolidare"]},
    {"id": "benchmark_g1", "name": "Benchmark & Market", "owner": "pdm", "present": True, "score": 40,
     "strengths": ["Trend corretto (qualita' aria indoor)"], "gaps": ["Nessun TAM/SAM/SOM", "Nessun competitor nominato", "Nessun pricing di riferimento"]},
    {"id": "risk_mitigation_g1", "name": "Risk and Mitigation Plan", "owner": "pm", "present": True, "score": 55,
     "strengths": ["Rischi tecnici e di mercato con mitigazione"], "gaps": ["Rischi normativi/compliance assenti (CE, EMC, RoHS/REACH)", "Nessun risk owner"]},
    {"id": "detailed_plan_g1_g2", "name": "Detailed Plan G1->G2", "owner": "pm", "present": True, "score": 66,
     "strengths": ["Milestone e team definiti"], "gaps": ["Data di lancio (Q3) in conflitto col Business Case (Q1)", "Certificazione non flaggata long-lead"]},
    {"id": "budget_g1_g2", "name": "Project Budget G1->G2", "owner": "pm", "present": True, "score": 68,
     "strengths": ["Capex/Opex indicati"], "gaps": ["Budget (510k) non allineato col Business Case (480k)"]},
    {"id": "business_case_targets_g1", "name": "Business Case based on Targets", "owner": "pdm", "present": True, "score": 66,
     "strengths": ["Ricavi, ASP e margine espliciti", "Break-even quantificato"], "gaps": ["Manca NPV/IRR"]},
    {"id": "business_case_estimation_g1", "name": "Business Case based on Estimation", "owner": "pdm", "present": True, "score": 60,
     "strengths": ["Margine di contribuzione presente"], "gaps": ["Manca l'analisi di sensitivita ('in corso')", "Data di lancio (Q1) divergente dal Plan"]},
]

CS_BOARD_V1 = [
    verdict("ingestion", 58, "Ingestion & Alignment: pacchetto quasi completo ma data di lancio e budget non riconciliano e i volumi non sono ancorati al mercato.",
            ["Ingestion multiformato", "Coerenza cross-documento"],
            ["Tutti i deliverable principali caricati"],
            ["Data di lancio: Q1 (BC) vs Q3 (Plan)", "Budget: 480k (BC) vs 510k (Plan)", "Volumi 18k non dimensionati (TAM/SAM/SOM assente)"],
            ["Riconciliare data e budget", "Ancorare i volumi a una quota di mercato"]),
    verdict("pm", 62, "Project Manager: pianificazione presente ma con incoerenze su date e budget e rischi non quantificati.",
            ["Risk and Mitigation Plan", "Detailed Plan G1->G2", "Project Budget G1->G2"],
            ["Milestone e team definiti"],
            ["Data di lancio Q1 (BC) vs Q3 (Plan)", "Budget 480k vs 510k", "Risk Plan senza owner ne scoring quantitativo"],
            ["Allineare data e budget", "Assegnare owner e scoring ai rischi"]),
    verdict("pdm", 56, "Product Manager: visione chiara ma l'analisi di mercato non e' dimensionata: il business case poggia su volumi non supportati.",
            ["Business Requirements", "Benchmark & Market", "Business Case"],
            ["Allineamento strategico chiaro", "Proposta di valore solida"],
            ["Nessun TAM/SAM/SOM", "Nessun competitor nominato ne pricing", "Volumi 18k non ancorati a una quota"],
            ["Dimensionare il mercato (TAM/SAM/SOM) con fonti", "Costruire la mappa competitiva"]),
    verdict("rnd", 80, "R&D: fattibilita' tecnica solida e BOM a target; resta da consolidare il budget energetico.",
            ["POC architecture & BOM"],
            ["Architettura dettagliata", "BOM a target (31 €)", "Make-or-buy esplicito"],
            ["Stima consumi energetici da validare sul prototipo"],
            ["Consolidare il budget energetico (medio/picco)"]),
    verdict("finance", 58, "Finance: impianto economico presente ma Business Case incompleto (no NPV/IRR) e budget incoerente.",
            ["Business Case", "Project Budget"],
            ["Ricavi, ASP e margine espliciti", "Break-even quantificato"],
            ["Manca NPV/IRR e sensitivita", "Budget incoerente (480k vs 510k)"],
            ["Completare NPV/IRR/sensitivita", "Riconciliare l'investimento"]),
    verdict("lab", 46, "Laboratory & Certifications: senza dossier normativo i test di certificazione (EMC/RED) non sono pianificabili: lead time sul critical path.",
            ["Standard & certificazioni (Consulted)"],
            [],
            ["Dossier normativo assente", "Nessun piano test ne standard citati", "Slot laboratorio non prenotati: +4 mesi"],
            ["Redigere il dossier normativo (CE, EMC/RED)", "Prenotare il laboratorio accreditato"]),
    verdict("quality", 48, "Quality & Compliance: rischi normativi assenti per un prodotto elettrico: gate non sostenibile sul piano compliance.",
            ["Risk & Compliance (Consulted)"],
            ["Rischi tecnici e di mercato presenti"],
            ["Nessuna copertura CE/RoHS/REACH", "Rischi normativi assenti dal Risk Plan", "Nessuna metrica AQL"],
            ["Integrare i rischi normativi nel Risk Plan", "Definire le metriche AQL"]),
]

CS_TOPACTIONS_V1 = [
    "Produrre il Dossier Normativo & Compliance (CE, EMC/RED, RoHS/REACH) e prenotare il laboratorio accreditato: e' il blocco critico del gate.",
    "Allineare la data di lancio (Q1 vs Q3 2027) tra Business Case e Project Plan e aggiornare ricavi anno 1 e break-even.",
    "Dimensionare il mercato con TAM/SAM/SOM, mappa competitiva e pricing di riferimento.",
    "Completare il Business Case con NPV/IRR e analisi di sensitivita; riconciliare il budget (480k vs 510k).",
    "Integrare i rischi normativi nel Risk Assessment e assegnare owner e scoring quantitativo.",
]

CS_EXEC_V1 = ("Il gate G1 di Chorus Sense non e' ancora portabile al comitato: manca il Dossier Normativo & Compliance e ci sono incoerenze su data di lancio e budget tra Business Case e Project Plan, mentre l'analisi di mercato non e' dimensionata. "
              "Fattibilita' tecnica e impianto del business case sono solidi. I gap valgono ~4 mesi di slittamento e una perdita di NPV significativa.")

CS_DELIVERABLES_V2 = []
for d in CS_DELIVERABLES_V1:
    nd = dict(d); nd["score"] = min(94, d["score"] + 24); nd["gaps"] = []
    CS_DELIVERABLES_V2.append(nd)

CS_COHERENCE_V2 = [
    {**c, "status": "ok", "impact": "",
     "values": {k: (v.replace("Q1 2027", "Q3 2027").replace("480.000 €", "510.000 €").replace(" (non dimensionato)", "")) for k, v in c["values"].items()}}
    for c in CS_COHERENCE_V1
]

CS_BOARD_V2 = [
    verdict("ingestion", 95, "Ingestion & Alignment: pacchetto completo e dati riconciliati tra i documenti.",
            ["Ingestion multiformato", "Coerenza cross-documento"], ["0 incoerenze cross-documento"], [], []),
    verdict("pm", 88, "Project Manager: piano coerente, date e budget allineati, rischi con owner e scoring.",
            ["Risk and Mitigation Plan", "Detailed Plan", "Project Budget"], ["Date e budget riconciliati", "Rischi con owner e scoring"], [], []),
    verdict("pdm", 87, "Product Manager: mercato dimensionato (TAM/SAM/SOM) e volumi ancorati a una quota difendibile.",
            ["Business Requirements", "Benchmark & Market", "Business Case"], ["TAM/SAM/SOM con fonti", "Mappa competitiva e pricing"], [], []),
    verdict("rnd", 88, "R&D: fattibilita' confermata e budget energetico consolidato.",
            ["POC architecture & BOM"], ["BOM a target", "Budget energetico validato"], [], []),
    verdict("finance", 90, "Finance: Business Case completo (NPV/IRR/payback/sensitivita) su input riconciliati.",
            ["Business Case", "Project Budget"], ["NPV +336k €, payback ~3,0 anni", "Sensitivita su prezzo/volumi"], [], []),
    verdict("lab", 86, "Laboratory & Certifications: dossier normativo redatto e laboratorio prenotato.",
            ["Standard & certificazioni"], ["Piano test definito", "Slot laboratorio prenotati"], [], []),
    verdict("quality", 87, "Quality & Compliance: rischi normativi mappati e copertura CE/RoHS/REACH completa.",
            ["Risk & Compliance"], ["Rischi normativi nel Risk Plan", "Metriche AQL definite"], [], []),
]

CS_EXEC_V2 = ("Il gate G1 di Chorus Sense e' PRONTO: dossier normativo redatto e laboratorio prenotato, data di lancio e budget riconciliati, mercato dimensionato. "
              "Il Business Case e' completo di NPV/IRR/sensitivita e l'NPV resta intatto a ~+336k €.")


# ============================================================================= assemble + dump
def build(project_key, gate_id, gate_name, baseline, *, deliverables, coherence, board,
          exec_summary, top_actions, gaps, version, version_label, crit_vals,
          coherence_flags=None) -> dict:
    a = {
        "schema": "gategov.analysis/1.0",
        "project": baseline["project"], "project_key": project_key,
        "gate_id": gate_id, "gate_name": gate_name,
        "version": version, "version_label": version_label,
        "model": "demo (pre-calcolato, deterministico)",
        "executive_summary": exec_summary,
        "criteria_scores": criteria(crit_vals),
        "deliverables": deliverables,
        "coherence_checks": coherence,
        "governance_board": board,
        "top_actions": top_actions,
        "simulation": {"baseline": baseline, "gaps": gaps,
                       "coherence_flags": coherence_flags or []},
    }
    return finalize(a)


DATASETS = {
    "new_energy_metering": {
        "v1": dict(gate_id="G1", gate_name="Feasibility — Requisiti & Fattibilita", baseline=NEM_BASELINE,
                   deliverables=NEM_DELIVERABLES_V1, coherence=NEM_COHERENCE_V1, board=NEM_BOARD_V1,
                   exec_summary=NEM_EXEC_V1, top_actions=NEM_TOPACTIONS_V1, gaps=NEM_GAPS_V1,
                   version="v1", version_label="Bozza v1 (con incoerenze)",
                   crit_vals={"completeness": (66, "11/11 deliverable presenti ma categoria normativa dei Product Requirements vuota e Business Case privo di NPV/IRR/sensitivita."),
                              "consistency": (40, "4 incoerenze cross-documento: data di lancio, budget di sviluppo, volumi a regime e costo BOM vs target."),
                              "evidence": (58, "POC e BOM portano numeri, ma il Business Case non calcola NPV/IRR e i volumi non sono concordati con Finance."),
                              "risk": (46, "Rischi tecnici e di mercato presenti, ma assenti i rischi normativi/compliance (MID, EMC, RoHS/REACH), critici per un contatore."),
                              "clarity": (80, "Documenti ben strutturati e leggibili."),
                              "decision_readiness": (60, "Raccomandazione presente ma senza NPV/sensitivita e con iter di certificazione non pianificato.")}),
        "v2": dict(gate_id="G1", gate_name="Feasibility — Requisiti & Fattibilita", baseline=NEM_BASELINE,
                   deliverables=NEM_DELIVERABLES_V2, coherence=NEM_COHERENCE_V2, board=NEM_BOARD_V2,
                   exec_summary=NEM_EXEC_V2, top_actions=["Mantenere l'iter MID monitorato sul critical path verso il G2.", "Confermare la seconda fonte del metering IC in fase di WBS."],
                   gaps=[], version="v2", version_label="Versione v2 (corretta)",
                   crit_vals={"completeness": (92, "Tutti i deliverable completi; categoria normativa compilata e Business Case con NPV/IRR/sensitivita."),
                              "consistency": (95, "Tutti i dati riconciliano: data di lancio, budget, volumi e costo BOM allineati."),
                              "evidence": (88, "Business Case su input riconciliati con NPV/IRR/payback e sensitivita."),
                              "risk": (86, "Rischi normativi (MID, EMC, RoHS/REACH) integrati con owner e mitigazione."),
                              "clarity": (88, "Documenti chiari e ben strutturati."),
                              "decision_readiness": (90, "Raccomandazione GO con risorse, KPI e iter di certificazione pianificato.")}),
    },
    "chorus_sense": {
        "v1": dict(gate_id="G1", gate_name="Feasibility — Requisiti & Fattibilita", baseline=CS_BASELINE,
                   deliverables=CS_DELIVERABLES_V1, coherence=CS_COHERENCE_V1, board=CS_BOARD_V1,
                   exec_summary=CS_EXEC_V1, top_actions=CS_TOPACTIONS_V1, gaps=CS_GAPS_V1,
                   version="v1", version_label="Bozza v1 (con incoerenze)",
                   crit_vals={"completeness": (66, "Deliverable principali presenti ma manca il dossier normativo e il Business Case e' privo di NPV/IRR."),
                              "consistency": (52, "Incoerenze su data di lancio e budget; volumi non dimensionati."),
                              "evidence": (50, "Business Case con numeri ma analisi di mercato priva di TAM/SAM/SOM, competitor e pricing."),
                              "risk": (54, "Rischi tecnici e di mercato presenti ma rischi normativi/compliance assenti."),
                              "clarity": (82, "Documenti ben strutturati e leggibili."),
                              "decision_readiness": (72, "Raccomandazione GO presente; mancano KPI quantificati e NPV.")}),
        "v2": dict(gate_id="G1", gate_name="Feasibility — Requisiti & Fattibilita", baseline=CS_BASELINE,
                   deliverables=CS_DELIVERABLES_V2, coherence=CS_COHERENCE_V2, board=CS_BOARD_V2,
                   exec_summary=CS_EXEC_V2, top_actions=["Mantenere il dossier normativo aggiornato verso il G2.", "Consolidare i KPI post-lancio."],
                   gaps=[], version="v2", version_label="Versione v2 (corretta)",
                   crit_vals={"completeness": (90, "Tutti i deliverable completi, incluso il dossier normativo."),
                              "consistency": (92, "Data di lancio e budget riconciliati; volumi dimensionati."),
                              "evidence": (86, "Mercato dimensionato e Business Case con NPV/IRR/sensitivita."),
                              "risk": (85, "Rischi normativi integrati con owner e mitigazione."),
                              "clarity": (86, "Documenti chiari e ben strutturati."),
                              "decision_readiness": (90, "Raccomandazione GO con risorse e KPI definiti.")}),
    },
}


def main():
    for pkey, versions in DATASETS.items():
        outdir = Path(__file__).resolve().parent / pkey
        outdir.mkdir(parents=True, exist_ok=True)
        for ver, kw in versions.items():
            analysis = build(pkey, **kw)
            path = outdir / f"analysis_{ver}.json"
            path.write_text(json.dumps(analysis, ensure_ascii=False, indent=2), encoding="utf-8")
            c = analysis["simulation"]["computed"]
            print(f"[{pkey}/{ver}] overall={analysis['overall_score']} status={analysis['status']} "
                  f"NPV {c['baseline_npv']:,}->{c['scenario_npv']:,} ({c['npv_delta_pct']:+}%)")


if __name__ == "__main__":
    main()
