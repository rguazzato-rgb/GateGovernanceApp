"""Generatore di report Markdown per il Project Manager.

Compone un report di gate-readiness sintetico e azionabile a partire da:
- l'analisi di readiness (overall, criteri, deliverable, coerenza);
- i verdetti della board multi-agente;
- l'impatto economico (NPV/payback/ritardo) calcolato dal simulatore.

Il report e' pensato per essere allegato al pacchetto di gate o esportato dal PM.
"""

from __future__ import annotations

from . import agents as ag
from . import simulator as sim

_STATUS_BADGE = {"ready": "🟢 GO — PRONTO", "needs_work": "🟠 GO WITH ACTION", "not_ready": "🔴 NO GO"}
_VERDICT_DOT = {"ready": "🟢", "needs_work": "🟠", "not_ready": "🔴"}
_CHECK_ICON = {"ok": "✅", "warn": "🟠", "fail": "❌"}


def _eur(x: float) -> str:
    return f"{x:,.0f} €".replace(",", ".")


def _fmt_k(x: float) -> str:
    return f"{x/1000:+,.0f}k €".replace(",", ".")


def build_report(analysis: dict, template: dict | None = None) -> str:
    template = template or ag.load_template()
    board = ag.attach_board(analysis, template)
    coh = ag.coherence_summary(analysis)
    baseline, gaps = sim.get_simulation_inputs(analysis)
    impact = sim.summarize_impact(baseline, gaps)

    project = analysis.get("project", baseline.get("project", "Progetto"))
    version = analysis.get("version_label", analysis.get("version", ""))
    gate_name = analysis.get("gate_name", analysis.get("gate_id", ""))
    status = analysis.get("status", ag.status_from_score(analysis.get("overall_score", 0), ag.scoring_cfg(template)))

    L: list[str] = []
    L.append(f"# Gate Readiness Report — {project}")
    L.append(f"**Gate:** {analysis.get('gate_id','')} · {gate_name}  |  **Versione:** {version or 'n/d'}  |  "
             f"**Esito complessivo:** {_STATUS_BADGE.get(status, status)}  ·  **Score {analysis.get('overall_score','?')}/100**")
    L.append("")
    L.append("## 1. Sintesi per il comitato")
    L.append(analysis.get("executive_summary", "—"))
    L.append("")

    # Board multi-agente
    L.append("## 2. Verdetto della Governance Board (6+1 agenti)")
    L.append("| Agente | Ruolo | Score | Esito | Sintesi |")
    L.append("|---|---|---:|:--:|---|")
    for a in board:
        L.append(f"| {a.get('emoji','')} | {a.get('role_it', a.get('role'))} | {a.get('score','')} | "
                 f"{_VERDICT_DOT.get(a.get('verdict'),'')} | {a.get('summary','')} |")
    L.append("")

    # Coerenza cross-documento
    L.append("## 3. Coerenza cross-documentale (Ingestion & Alignment)")
    if coh["total"] == 0:
        L.append("_Nessun check di coerenza disponibile._")
    else:
        L.append(f"Check eseguiti: **{coh['total']}** — allineati: {coh['ok']} · "
                 f"warning: {coh['warn']} · **incoerenze: {coh['failed']}**")
        L.append("")
        L.append("| Check | Esito | Valori a confronto |")
        L.append("|---|:--:|---|")
        for c in coh["checks"]:
            vals = " vs ".join(f"{k}: **{v}**" for k, v in (c.get("values") or {}).items())
            L.append(f"| {c.get('label')} | {_CHECK_ICON.get(c.get('status'),'')} | {vals} |")
    L.append("")

    # Impatto economico
    L.append("## 4. Impatto economico per il PM")
    base, scen = impact["baseline"], impact["scenario"]
    L.append(f"- **NPV baseline:** {_eur(base['npv'])}  →  **NPV scenario gap:** {_eur(scen['npv'])}  "
             f"(**{_fmt_k(impact['npv_delta'])}**, {impact['npv_delta_pct']:+.0f}%)")
    L.append(f"- **Slittamento time-to-market:** {impact['delay_months']:.0f} mesi")
    if base["payback_years"] and scen["payback_years"]:
        L.append(f"- **Payback:** da ~{base['payback_years']:.1f} a ~{scen['payback_years']:.1f} anni")
    if impact["extra_opex"]:
        L.append(f"- **Extra OPEX di sviluppo:** {_eur(impact['extra_opex'])}")
    if impact["below_breakeven"]:
        L.append("- ⚠️ **Lo scenario porta l'NPV sotto lo zero: il gate non e' economicamente sostenibile cosi.**")
    L.append("")
    if gaps:
        L.append("**Decomposizione della perdita di NPV per gap:**")
        wf = sim.waterfall_from_gaps(baseline, gaps)
        for s in wf["steps"]:
            L.append(f"- {s['label']}: {_fmt_k(s['delta_npv'])}")
        L.append("")

    # Azioni
    L.append("## 5. Azioni prioritarie")
    actions = analysis.get("top_actions") or _collect_actions(board)
    for i, act in enumerate(actions[:7], 1):
        L.append(f"{i}. {act}")
    L.append("")
    L.append("---")
    L.append("_Report generato da **GateGovernanceApp** — Stage-Gate AI Governance Board (GEWISS). "
             "Modello finanziario deterministico, orizzonte 5 anni al WACC di GEWISS._")
    return "\n".join(L)


def _collect_actions(board: list[dict]) -> list[str]:
    seen, out = set(), []
    for a in board:
        for act in a.get("actions", []):
            if act not in seen:
                seen.add(act)
                out.append(act)
    return out
