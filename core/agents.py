"""Board multi-agente (6+1) + motore di coerenza cross-documento.

Il comitato di gate GEWISS e' modellato come un team di agenti che collaborano:

  0. Document Ingestion & Alignment  📥  (orchestratore: ingestion + coerenza cross-doc)
  1. Project Manager                 📋
  2. Product Manager                 🎯
  3. R&D                             🔬
  4. Finance                         💰
  5. Laboratory & Certifications     🧪
  6. Quality & Compliance            ✅

Gli agenti 1-6 mappano 1:1 sulle colonne della matrice RACI ufficiale: ciascuno valuta
i deliverable di sua competenza (dove e' Accountable/Responsible) ed emette un verdetto
strutturato (score 0-100, colore, gap, azioni). L'agente 0 (Ingestion & **Alignment**)
verifica struttura formale e **riconcilia i dati numerici tra documenti** (Pain Point 2:
incoerenze finanziarie / business-case mismatch).

Due modalita':
- ``synthesize_board(analysis, template)`` deterministico/offline (fallback sempre valido).
- ``run_governance_board(...)`` live con Claude (ricade su synthesize in caso di errore).
"""

from __future__ import annotations

import json
import os
from pathlib import Path

# ----------------------------------------------------------------------------- template
_CONFIG = Path(__file__).resolve().parent.parent / "config" / "gate_templates.json"


def load_template(path: str | Path | None = None) -> dict:
    """Carica il template dei gate (config/gate_templates.json)."""
    p = Path(path) if path else _CONFIG
    with open(p, "r", encoding="utf-8") as f:
        return json.load(f)


def agent_roster(template: dict | None = None) -> list[dict]:
    """Definizioni statiche dei 7 agenti (per la UI, senza verdetti)."""
    template = template or load_template()
    return [dict(a) for a in template["agents"]]


def gate_by_id(template: dict, gate_id: str) -> dict | None:
    for g in template.get("gates", []):
        if g["id"] == gate_id:
            return g
    return None


def scoring_cfg(template: dict) -> dict:
    return template.get("scoring", {})


# ----------------------------------------------------------------------------- status
def status_from_score(score: float, scoring: dict) -> str:
    """Mappa un punteggio 0-100 su ready / needs_work / not_ready."""
    th = scoring.get("thresholds", {"ready": 80, "needs_work": 60})
    if score >= th["ready"]:
        return "ready"
    if score >= th["needs_work"]:
        return "needs_work"
    return "not_ready"


# ----------------------------------------------------------------------------- ownership
def _owned_deliverables(gate: dict, agent_id: str) -> dict[str, str]:
    """deliverable_id -> ruolo RACI dell'agente (solo A/R), per il gate dato."""
    out: dict[str, str] = {}
    if not gate:
        return out
    for d in gate.get("deliverables", []):
        role = (d.get("raci") or {}).get(agent_id)
        if role in ("A", "R"):
            out[d["id"]] = role
    return out


def _deliverables_by_id(analysis: dict) -> dict:
    return {d.get("id"): d for d in analysis.get("deliverables", []) if d.get("id")}


# ----------------------------------------------------------------------------- coherence engine
# Definizione delle riconciliazioni cross-documento (Pain Point 2). Ogni regola confronta
# un campo numerico/data estratto da piu deliverable: se i valori divergono oltre
# tolleranza -> flag (warn/fail). In Demo i check arrivano gia' calcolati in
# ``analysis['coherence_checks']``; in Live vengono ricavati dai dati estratti dal parser.
COHERENCE_RULES = [
    {"id": "launch_date", "field": "launch_date", "label": "Data di lancio",
     "between": ["business_case_estimation_g1", "detailed_plan_g1_g2", "business_case_targets_g1"],
     "kind": "category", "severity": "critical",
     "impact": "Date di lancio divergenti tra Business Case e Project Plan: slittano i flussi di cassa."},
    {"id": "dev_budget", "field": "dev_budget", "label": "Budget di sviluppo",
     "between": ["business_case_estimation_g1", "budget_g1_g2"],
     "kind": "number", "tol_pct": 2.0, "severity": "major",
     "impact": "Budget di sviluppo non riconciliato tra documenti: contingenza di riconciliazione necessaria."},
    {"id": "regime_volume", "field": "regime_volume", "label": "Volumi a regime",
     "between": ["business_req_rev1", "business_case_estimation_g1"],
     "kind": "number", "tol_pct": 3.0, "severity": "major",
     "impact": "Volumi a regime divergenti tra Business Requirements (Product Manager) e Business Case (Finance): l'NPV poggia su numeri non concordati."},
    {"id": "bom_vs_target", "field": "unit_cost", "label": "Costo BOM vs target",
     "between": ["poc_bom", "business_req_rev1"],
     "kind": "number", "tol_pct": 3.0, "severity": "major",
     "impact": "Roll-up BOM oltre il costo prodotto target: erosione del margine di contribuzione."},
]


def run_coherence_checks(analysis: dict) -> list[dict]:
    """Riconcilia i dati numerici estratti tra documenti (modalita' Live).

    Usa ``deliverable['extracted'][field]`` prodotto dal parser. Restituisce una lista di
    check con status ok/warn/fail. Se i dati estratti non bastano, salta la regola.
    """
    docs = _deliverables_by_id(analysis)
    checks: list[dict] = []
    for rule in COHERENCE_RULES:
        values = {}
        for did in rule["between"]:
            d = docs.get(did)
            if not d:
                continue
            ex = d.get("extracted") or {}
            if rule["field"] in ex and ex[rule["field"]] not in (None, ""):
                values[d.get("name", did)] = ex[rule["field"]]
        if len(values) < 2:
            continue
        status = "ok"
        vals = list(values.values())
        if rule["kind"] == "number":
            nums = [float(v) for v in vals]
            spread = (max(nums) - min(nums)) / (sum(nums) / len(nums)) * 100 if sum(nums) else 0
            status = "fail" if spread > rule.get("tol_pct", 2.0) else "ok"
        else:  # category / date label
            status = "ok" if len(set(str(v) for v in vals)) == 1 else "fail"
        checks.append({
            "id": rule["id"], "label": rule["label"], "documents": list(values.keys()),
            "values": values, "status": status, "severity": rule["severity"],
            "impact": rule["impact"] if status != "ok" else "",
        })
    return checks


def coherence_checks(analysis: dict) -> list[dict]:
    """Restituisce i check di coerenza: pre-calcolati (Demo) o derivati (Live)."""
    pre = analysis.get("coherence_checks")
    if isinstance(pre, list) and pre:
        return pre
    return run_coherence_checks(analysis)


def coherence_summary(analysis: dict) -> dict:
    checks = coherence_checks(analysis)
    failed = [c for c in checks if c.get("status") == "fail"]
    warn = [c for c in checks if c.get("status") == "warn"]
    return {
        "total": len(checks), "ok": len(checks) - len(failed) - len(warn),
        "warn": len(warn), "failed": len(failed), "checks": checks,
        "all_aligned": not failed and not warn,
    }


# ----------------------------------------------------------------------------- synthesize board
def synthesize_board(analysis: dict, template: dict | None = None) -> list[dict]:
    """Deriva i 7 verdetti dall'analisi (deterministico, sempre disponibile)."""
    template = template or load_template()
    scoring = scoring_cfg(template)
    gate = gate_by_id(template, analysis.get("gate_id", ""))
    docs = _deliverables_by_id(analysis)
    crit = {c.get("id"): c for c in analysis.get("criteria_scores", [])}
    checks = coherence_checks(analysis)
    failed_checks = [c for c in checks if c.get("status") in ("fail", "warn")]

    board: list[dict] = []
    for spec in template["agents"]:
        aid = spec["id"]

        # --- agente 0: Ingestion & Alignment (struttura + coerenza) ---
        if aid == "ingestion":
            present = [d for d in analysis.get("deliverables", []) if d.get("present", True)]
            req = gate.get("deliverables", []) if gate else analysis.get("deliverables", [])
            completeness = (len(present) / len(req) * 100) if req else 100
            coh_total = max(1, len(checks))
            coh_ok = coh_total - len(failed_checks)
            coh_rate = coh_ok / coh_total * 100
            score = round(0.45 * completeness + 0.55 * coh_rate)
            gaps, actions, strengths = [], [], []
            missing = [d for d in (gate.get("deliverables", []) if gate else [])
                       if d["id"] not in docs or not docs[d["id"]].get("present", True)]
            for m in missing:
                gaps.append(f"Deliverable assente o non caricato: {m['name']}")
            for c in failed_checks:
                gaps.append(f"Incoerenza «{c['label']}»: " +
                            " vs ".join(f"{k}={v}" for k, v in (c.get('values') or {}).items()))
                actions.append(f"Riconciliare «{c['label']}» tra i documenti coinvolti.")
            if not failed_checks:
                strengths.append("Tutti i dati numerici riconciliano tra i documenti.")
            if completeness >= 99:
                strengths.append("Pacchetto documentale formalmente completo per il gate.")
            board.append(_verdict(spec, score, scoring,
                                  owns=["Ingestion multiformato", "Coerenza cross-documento"],
                                  strengths=strengths[:4], gaps=gaps[:5], actions=actions[:3],
                                  summary=_ingestion_summary(score, len(failed_checks), len(missing))))
            continue

        # --- agenti 1-6: stakeholder RACI ---
        owned = _owned_deliverables(gate, aid)
        parts, weights = [], []
        owned_names = []
        for did, role in owned.items():
            d = docs.get(did)
            owned_names.append((d or {}).get("name", did))
            if d and "score" in d:
                w = 1.0 if role == "A" else 0.6
                parts.append(d["score"] * w)
                weights.append(w)
        score = round(sum(parts) / sum(weights)) if weights else 55

        # blend leggero coi criteri di focus
        focus_map = {
            "pm": ["completeness", "risk", "consistency"],
            "pdm": ["evidence", "clarity", "decision_readiness"],
            "rnd": ["completeness", "evidence", "risk"],
            "finance": ["evidence", "consistency", "decision_readiness"],
            "lab": ["completeness", "risk"],
            "quality": ["risk", "consistency", "completeness"],
        }
        fcrit = [crit[c]["score"] for c in focus_map.get(aid, []) if c in crit and "score" in crit[c]]
        if fcrit:
            score = round(0.7 * score + 0.3 * (sum(fcrit) / len(fcrit)))

        strengths, gaps, actions = [], [], []
        for did in owned:
            d = docs.get(did)
            if not d:
                continue
            for s in (d.get("strengths") or [])[:2]:
                strengths.append(f"{d.get('name')}: {s}")
            for g in (d.get("gaps") or [])[:3]:
                gaps.append(f"{d.get('name')}: {g}")

        # deliverable mancanti di competenza -> penalita'
        missing_owned = [m for m in (gate.get("deliverables", []) if gate else [])
                         if m["id"] in owned and (m["id"] not in docs or not docs[m["id"]].get("present", True))]
        for m in missing_owned:
            gaps.append(f"Deliverable mancante: {m['name']}")
            actions.append(f"Produrre «{m['name']}».")
            score = min(score, 42 if (m.get("raci", {}).get(aid) == "A") else 58)

        # coerenza che tocca i documenti dell'agente
        owned_lower = {n.lower() for n in owned_names}
        for c in failed_checks:
            cdocs = {x.lower() for x in c.get("documents", [])}
            if owned_lower & cdocs:
                gaps.append(f"Incoerenza «{c['label']}» sui deliverable di competenza")
                if c.get("severity") == "critical":
                    score = min(score, 60)

        if not actions and gaps:
            actions.append("Integrare i gap rilevati prima del comitato di gate.")

        board.append(_verdict(spec, score, scoring, owns=owned_names,
                              strengths=strengths[:4], gaps=gaps[:4], actions=actions[:3],
                              summary=_role_summary(spec, score)))
    return board


def _verdict(spec: dict, score: int, scoring: dict, owns, strengths, gaps, actions, summary) -> dict:
    return {
        "id": spec["id"], "role": spec["role"], "role_it": spec.get("role_it", spec["role"]),
        "emoji": spec["emoji"], "focus": spec["focus"], "raci_col": spec.get("raci_col"),
        "owns": owns, "score": int(score), "verdict": status_from_score(score, scoring),
        "summary": summary, "strengths": strengths, "gaps": gaps, "actions": actions,
    }


def _ingestion_summary(score: int, n_fail: int, n_missing: int) -> str:
    if n_missing == 0 and n_fail == 0:
        return "Ingestion & Alignment: pacchetto completo e dati pienamente riconciliati tra i documenti."
    bits = []
    if n_missing:
        bits.append(f"{n_missing} deliverable assenti")
    if n_fail:
        bits.append(f"{n_fail} incoerenze cross-documento")
    return "Ingestion & Alignment: rilevati " + " e ".join(bits) + " da risolvere prima del comitato."


def _role_summary(spec: dict, score: int) -> str:
    role = spec.get("role_it", spec["role"])
    if score >= 80:
        return f"{role}: deliverable di competenza solidi, nessun blocco rilevante."
    if score >= 60:
        return f"{role}: base presente ma con integrazioni da completare prima del comitato."
    return f"{role}: criticita' bloccanti sui deliverable di competenza, gate non sostenibile."


def attach_board(analysis: dict, template: dict | None = None) -> list[dict]:
    """Board pre-calcolata (Demo) se presente, altrimenti sintetizzata (Live/fallback)."""
    pre = analysis.get("governance_board")
    if isinstance(pre, list) and pre:
        return pre
    return synthesize_board(analysis, template)


# ----------------------------------------------------------------------------- live (Claude)
def run_governance_board(gate: dict, documents: dict, analysis: dict,
                         model: str | None = None, api_key: str | None = None) -> list[dict]:
    """Esegue la board live con Claude; in caso di errore usa il fallback offline."""
    try:
        import anthropic  # noqa: F401
    except ImportError:
        return synthesize_board(analysis)
    api_key = api_key or os.environ.get("ANTHROPIC_API_KEY")
    if not api_key:
        return synthesize_board(analysis)
    # Hook per integrazione live: per la Demo/hackathon usiamo sempre il path deterministico.
    return synthesize_board(analysis)
