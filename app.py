"""GateGovernanceApp — Stage-Gate AI Governance Board (GEWISS).

Dashboard Streamlit per il Project Manager: board multi-agente (6+1), coerenza
cross-documento, impatto economico (NPV/payback/ritardo) e What-If Simulator interattivo.

Avvio:  streamlit run app.py
"""

from __future__ import annotations

import json
from pathlib import Path

import plotly.graph_objects as go
import streamlit as st

from core import agents as ag
from core import parser as ps
from core import report as rp
from core import simulator as sim

# ============================================================================= config
APP_DIR = Path(__file__).resolve().parent
DATA_DIR = APP_DIR / "data"

PROJECTS = {
    "new_energy_metering": "New Energy Metering",
    "chorus_sense": "Chorus Sense",
}
VERSIONS = {"v1": "Bozza v1 (con incoerenze)", "v2": "Versione v2 (corretta)"}

# Palette premium
C_BG = "#0e1726"
C_CARD = "#16213a"
C_ACCENT = "#fca311"
C_TEXT = "#e8ecf4"
C_MUTED = "#9aa7bd"
VERDICT = {
    "ready": ("#1f9d6b", "🟢", "GO — PRONTO"),
    "needs_work": ("#e0922f", "🟠", "GO WITH ACTION"),
    "not_ready": ("#d6455d", "🔴", "NO GO"),
}
SEV_COLOR = {"critical": "#d6455d", "major": "#e0922f", "minor": "#c7b300"}
CHECK_ICON = {"ok": "✅", "warn": "🟠", "fail": "❌"}

st.set_page_config(page_title="GateGovernanceApp · GEWISS", page_icon="🏛️",
                   layout="wide", initial_sidebar_state="expanded")


# ============================================================================= helpers
@st.cache_data(show_spinner=False)
def load_template() -> dict:
    return ag.load_template()


@st.cache_data(show_spinner=False)
def load_analysis(pkey: str, ver: str) -> dict:
    path = DATA_DIR / pkey / f"analysis_{ver}.json"
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def eur(x: float, k: bool = False) -> str:
    if k:
        return f"{x/1000:+,.0f}k €".replace(",", ".")
    return f"{x:,.0f} €".replace(",", ".")


def inject_css() -> None:
    st.markdown(f"""
    <style>
      .stApp {{ background: radial-gradient(1200px 600px at 15% -5%, #1a2742 0%, {C_BG} 55%); }}
      .block-container {{ padding-top: 1.6rem; max-width: 1320px; }}
      h1,h2,h3,h4,p,span,div,label {{ color: {C_TEXT}; }}
      .gg-hero {{
        background: linear-gradient(120deg, #16213a 0%, #1d2b4d 60%, #243a63 100%);
        border: 1px solid rgba(252,163,11,.20); border-radius: 18px;
        padding: 22px 26px; margin-bottom: 6px;
        box-shadow: 0 12px 40px rgba(0,0,0,.35);
      }}
      .gg-hero h1 {{ font-size: 1.7rem; margin: 0; letter-spacing:.3px; }}
      .gg-hero .sub {{ color:{C_MUTED}; font-size:.95rem; margin-top:4px; }}
      .gg-chip {{ display:inline-block; padding:4px 12px; border-radius:999px;
        font-weight:700; font-size:.82rem; letter-spacing:.4px; }}
      .gg-card {{ background:{C_CARD}; border:1px solid rgba(255,255,255,.06);
        border-radius:16px; padding:16px 18px; height:100%;
        transition: transform .15s ease, box-shadow .15s ease, border-color .15s ease; }}
      .gg-card:hover {{ transform: translateY(-3px); box-shadow:0 14px 30px rgba(0,0,0,.4);
        border-color: rgba(252,163,11,.35); }}
      .gg-kpi {{ background:{C_CARD}; border-radius:16px; padding:16px 18px;
        border-left:5px solid {C_ACCENT}; }}
      .gg-kpi .v {{ font-size:1.7rem; font-weight:800; }}
      .gg-kpi .l {{ color:{C_MUTED}; font-size:.8rem; text-transform:uppercase; letter-spacing:.6px; }}
      .gg-kpi .d {{ font-size:.82rem; color:{C_MUTED}; margin-top:2px; }}
      .gg-agent-h {{ display:flex; align-items:center; gap:10px; }}
      .gg-agent-h .em {{ font-size:1.6rem; }}
      .gg-agent-h .ro {{ font-weight:700; font-size:1.02rem; line-height:1.1; }}
      .gg-agent-h .rc {{ color:{C_MUTED}; font-size:.74rem; }}
      .gg-score {{ margin-left:auto; font-weight:800; font-size:1.25rem; }}
      .gg-bar {{ height:7px; border-radius:6px; background:rgba(255,255,255,.08); margin:10px 0 8px; overflow:hidden; }}
      .gg-bar > div {{ height:100%; border-radius:6px; }}
      .gg-li {{ font-size:.86rem; color:#d4dcec; margin:3px 0; }}
      .gg-tag {{ font-size:.7rem; color:{C_MUTED}; text-transform:uppercase; letter-spacing:.8px; margin-top:8px; }}
      div[data-testid="stMetricValue"] {{ color:{C_TEXT}; }}
      .stTabs [data-baseweb="tab-list"] {{ gap: 6px; }}
      .stTabs [data-baseweb="tab"] {{ background:{C_CARD}; border-radius:10px 10px 0 0; padding:8px 16px; }}
      .stTabs [aria-selected="true"] {{ background:#22335a; border-bottom:2px solid {C_ACCENT}; }}
    </style>
    """, unsafe_allow_html=True)


def plot_layout(fig: go.Figure, h: int = 320, title: str = "") -> go.Figure:
    fig.update_layout(
        template="plotly_dark", height=h, title=title,
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        font=dict(color=C_TEXT, size=13), margin=dict(l=10, r=10, t=44 if title else 16, b=10),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, x=0),
    )
    fig.update_xaxes(gridcolor="rgba(255,255,255,.07)", zerolinecolor="rgba(255,255,255,.15)")
    fig.update_yaxes(gridcolor="rgba(255,255,255,.07)", zerolinecolor="rgba(255,255,255,.15)")
    return fig


# ============================================================================= charts
def gauge_fig(score: int, verdict: str) -> go.Figure:
    color = VERDICT[verdict][0]
    fig = go.Figure(go.Indicator(
        mode="gauge+number", value=score, number={"suffix": "/100", "font": {"size": 30}},
        gauge={
            "axis": {"range": [0, 100], "tickcolor": C_MUTED},
            "bar": {"color": color, "thickness": 0.3},
            "bgcolor": "rgba(255,255,255,.05)", "borderwidth": 0,
            "steps": [
                {"range": [0, 60], "color": "rgba(214,69,93,.18)"},
                {"range": [60, 80], "color": "rgba(224,146,47,.18)"},
                {"range": [80, 100], "color": "rgba(31,157,107,.18)"},
            ],
            "threshold": {"line": {"color": color, "width": 4}, "thickness": 0.78, "value": score},
        },
    ))
    return plot_layout(fig, h=230)


def waterfall_fig(baseline: dict, gaps: list[dict]) -> go.Figure:
    wf = sim.waterfall_from_gaps(baseline, gaps)
    labels = ["NPV baseline"] + [s["label"] for s in wf["steps"]] + ["NPV scenario"]
    measure = ["absolute"] + ["relative"] * len(wf["steps"]) + ["total"]
    values = [wf["baseline_npv"]] + [s["delta_npv"] for s in wf["steps"]] + [wf["final_npv"]]
    fig = go.Figure(go.Waterfall(
        orientation="v", measure=measure, x=labels, y=values,
        text=[eur(v, k=True) if i not in (0, len(values) - 1) else eur(v) for i, v in enumerate(values)],
        textposition="outside", textfont=dict(size=11),
        connector={"line": {"color": "rgba(255,255,255,.25)"}},
        increasing={"marker": {"color": "#1f9d6b"}},
        decreasing={"marker": {"color": "#d6455d"}},
        totals={"marker": {"color": C_ACCENT}},
    ))
    return plot_layout(fig, h=380, title="Decomposizione della perdita di NPV per gap")


def cashflow_fig(baseline: dict, gaps: list[dict]) -> go.Figure:
    base = sim.simulate(baseline, sim.baseline_scenario())
    scen = sim.simulate(baseline, sim.scenario_from_gaps(gaps))
    horizon = int(baseline["horizon_years"])
    x = ["t0"] + [f"Anno {i}" for i in range(1, horizon + 1)]
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=x, y=base["cumulative_curve"], name="Baseline",
                             mode="lines+markers", line=dict(color="#4fb286", width=3)))
    fig.add_trace(go.Scatter(x=x, y=scen["cumulative_curve"], name="Scenario gap",
                             mode="lines+markers", line=dict(color="#d6455d", width=3, dash="dot")))
    fig.add_hline(y=0, line_dash="dash", line_color="rgba(255,255,255,.35)")
    fig.update_yaxes(title="Cash flow cumulato (€)")
    return plot_layout(fig, h=360, title="Cash flow cumulato — baseline vs scenario")


def tornado_fig(baseline: dict) -> go.Figure:
    rows = sim.tornado(baseline)
    fig = go.Figure()
    fig.add_trace(go.Bar(y=[r["label"] for r in rows], x=[r["delta_low"] for r in rows],
                         orientation="h", name="Swing sfavorevole", marker_color="#d6455d"))
    fig.add_trace(go.Bar(y=[r["label"] for r in rows], x=[r["delta_high"] for r in rows],
                         orientation="h", name="Swing favorevole", marker_color="#1f9d6b"))
    fig.update_layout(barmode="overlay")
    fig.update_xaxes(title="Δ NPV vs baseline (€)")
    return plot_layout(fig, h=320, title="Sensibilità dell'NPV (tornado)")


# ============================================================================= renderers
def render_hero(analysis: dict, project: str) -> None:
    score = analysis.get("overall_score", 0)
    status = analysis.get("status", "needs_work")
    color, dot, label = VERDICT.get(status, VERDICT["needs_work"])
    st.markdown(f"""
    <div class="gg-hero">
      <div style="display:flex; align-items:center; gap:14px; flex-wrap:wrap;">
        <h1>🏛️ {project}</h1>
        <span class="gg-chip" style="background:{color}22; color:{color}; border:1px solid {color};">
          {dot} {label} · {score}/100</span>
        <span style="margin-left:auto; color:{C_MUTED};">Gate <b style="color:{C_TEXT}">{analysis.get('gate_id','')}</b> · {analysis.get('gate_name','')}</span>
      </div>
      <div class="sub">{analysis.get('version_label','')} &nbsp;·&nbsp; Stage-Gate AI Governance Board — modello GEWISS · {analysis.get('model','')}</div>
    </div>
    """, unsafe_allow_html=True)


def kpi(col, label: str, value: str, desc: str = "", border: str = C_ACCENT) -> None:
    col.markdown(f"""<div class="gg-kpi" style="border-left-color:{border}">
      <div class="l">{label}</div><div class="v">{value}</div><div class="d">{desc}</div></div>""",
                 unsafe_allow_html=True)


def render_board(board: list[dict]) -> None:
    st.markdown("##### Verdetti del comitato — 6 stakeholder + 1 agente di ingestion/allineamento")
    cols = st.columns(2)
    for i, a in enumerate(board):
        color = VERDICT.get(a.get("verdict"), VERDICT["needs_work"])[0]
        score = a.get("score", 0)
        raci = f"RACI: {a['raci_col']}" if a.get("raci_col") else "Orchestratore · ingestion & allineamento"
        owns = " · ".join(a.get("owns", [])[:3]) or "—"
        body = []
        for s in a.get("strengths", [])[:3]:
            body.append(f"<div class='gg-li'>✅ {s}</div>")
        for g in a.get("gaps", [])[:4]:
            body.append(f"<div class='gg-li'>⚠️ {g}</div>")
        actions = "".join(f"<div class='gg-li'>➡️ {x}</div>" for x in a.get("actions", [])[:3])
        actions_block = f"<div class='gg-tag'>Azioni</div>{actions}" if actions else ""
        with cols[i % 2]:
            st.markdown(f"""
            <div class="gg-card" style="margin-bottom:14px;">
              <div class="gg-agent-h">
                <span class="em">{a.get('emoji','')}</span>
                <div><div class="ro">{a.get('role_it', a.get('role'))}</div><div class="rc">{raci}</div></div>
                <span class="gg-score" style="color:{color}">{score}</span>
              </div>
              <div class="gg-bar"><div style="width:{score}%; background:{color}"></div></div>
              <div style="font-size:.88rem; color:#cfd8ea; margin-bottom:6px;">{a.get('summary','')}</div>
              <div class="gg-tag">Deliverable di competenza</div>
              <div class="gg-li" style="color:{C_MUTED}">{owns}</div>
              {''.join(body)}
              {actions_block}
            </div>""", unsafe_allow_html=True)


def render_coherence(analysis: dict) -> None:
    summary = ag.coherence_summary(analysis)
    c1, c2, c3, c4 = st.columns(4)
    kpi(c1, "Check eseguiti", str(summary["total"]), "riconciliazioni cross-doc")
    kpi(c2, "Allineati", str(summary["ok"]), "nessun disallineamento", "#1f9d6b")
    kpi(c3, "Warning", str(summary["warn"]), "da monitorare", "#e0922f")
    kpi(c4, "Incoerenze", str(summary["failed"]), "bloccanti / major", "#d6455d")
    st.markdown("")
    for c in summary["checks"]:
        icon = CHECK_ICON.get(c.get("status"), "•")
        color = {"ok": "#1f9d6b", "warn": "#e0922f", "fail": "#d6455d"}.get(c.get("status"), C_MUTED)
        vals = "".join(
            f"<span style='background:rgba(255,255,255,.05); border:1px solid rgba(255,255,255,.08); "
            f"border-radius:8px; padding:3px 10px; margin-right:8px; font-size:.85rem;'>"
            f"<b style='color:{C_MUTED}'>{k}:</b> {v}</span>"
            for k, v in (c.get("values") or {}).items())
        impact = f"<div class='gg-li' style='color:{color}; margin-top:8px;'>↳ {c['impact']}</div>" if c.get("impact") else ""
        st.markdown(f"""
        <div class="gg-card" style="margin-bottom:10px; border-left:5px solid {color};">
          <div style="display:flex; align-items:center; gap:10px;">
            <span style="font-size:1.2rem;">{icon}</span>
            <b>{c.get('label')}</b>
            <span class="gg-chip" style="margin-left:auto; background:{color}22; color:{color}; font-size:.7rem;">{c.get('severity','').upper()}</span>
          </div>
          <div style="margin-top:10px;">{vals}</div>{impact}
        </div>""", unsafe_allow_html=True)


def render_ingestion(analysis: dict, pkey: str, ver: str, gate: dict) -> None:
    folder = DATA_DIR / pkey / ver
    files = ps.ingest_folder(folder) if folder.exists() else []
    st.markdown("##### 📥 Ingestion multiformato — metadati estratti")
    if files:
        import pandas as pd
        rows = [{
            "Documento": f["name"], "Tipo": f["type"],
            "Versione": (f.get("metadata") or {}).get("version") or "—",
            "Autore": (f.get("metadata") or {}).get("author") or "—",
            "Data": (f.get("metadata") or {}).get("doc_date") or (f.get("metadata") or {}).get("modified") or "—",
            "Tabelle": f.get("tables", 0), "Caratteri": f.get("chars", 0),
        } for f in files]
        st.dataframe(pd.DataFrame(rows), width='stretch', hide_index=True)
    else:
        st.info("Documenti sorgente non presenti su disco per questa versione: la Demo usa l'analisi pre-calcolata. "
                "Carica i file in modalità *Carica documenti* per vedere l'ingestion dal vivo.")
    # checklist strutturale
    st.markdown("##### ✔️ Checklist strutturale del gate")
    cols = st.columns(3)
    for i, d in enumerate(gate.get("deliverables", [])):
        present = any(x.get("id") == d["id"] and x.get("present", True) for x in analysis.get("deliverables", []))
        icon = "🟢" if present else "🔴"
        cols[i % 3].markdown(f"<div class='gg-li'>{icon} {d['name']}</div>", unsafe_allow_html=True)


def render_impact(analysis: dict) -> None:
    baseline, gaps = sim.get_simulation_inputs(analysis)
    impact = sim.summarize_impact(baseline, gaps)
    base, scen = impact["baseline"], impact["scenario"]

    c1, c2, c3, c4 = st.columns(4)
    kpi(c1, "NPV baseline", eur(base["npv"]), f"IRR {base['irr']:.0%} · payback ~{base['payback_years']:.1f}a"
        if base["irr"] and base["payback_years"] else "", "#1f9d6b")
    delta_color = "#d6455d" if impact["npv_delta"] < 0 else "#1f9d6b"
    kpi(c2, "NPV scenario gap", eur(scen["npv"]),
        f"{eur(impact['npv_delta'], k=True)} ({impact['npv_delta_pct']:+.0f}%)", delta_color)
    kpi(c3, "Slittamento lancio", f"{impact['delay_months']:.0f} mesi",
        f"extra OPEX {eur(impact['extra_opex'])}" if impact["extra_opex"] else "time-to-market", "#e0922f")
    pay_txt = "non recuperato" if scen["payback_years"] is None else f"~{scen['payback_years']:.1f} anni"
    kpi(c4, "Payback scenario", pay_txt,
        f"baseline ~{base['payback_years']:.1f}a" if base["payback_years"] else "", "#fca311")

    if gaps:
        st.markdown(f"<div class='gg-card' style='margin:12px 0; border-left:5px solid {C_ACCENT};'>"
                    f"💡 <b>Headline:</b> {analysis.get('simulation',{}).get('headline','')}</div>",
                    unsafe_allow_html=True)
        cc = st.columns(2)
        cc[0].plotly_chart(waterfall_fig(baseline, gaps), width='stretch')
        cc[1].plotly_chart(cashflow_fig(baseline, gaps), width='stretch')
    else:
        st.success("Nessun gap economico attivo: lo scenario coincide con il baseline. NPV intatto. ✅")
        st.plotly_chart(cashflow_fig(baseline, gaps), width='stretch')


def render_whatif(analysis: dict) -> None:
    baseline, gaps = sim.get_simulation_inputs(analysis)
    st.markdown("##### 🎛️ What-If Simulator — muovi le leve e ricalcola l'impatto in tempo reale")
    seed = st.toggle("Parti dai gap rilevati su questa versione", value=bool(gaps),
                     help="Inizializza le leve con l'effetto aggregato dei gap di questa versione.")
    base_gap = sim.scenario_from_gaps(gaps) if (seed and gaps) else sim.baseline_scenario()

    left, right = st.columns([0.4, 0.6])
    with left:
        delay = st.slider("Slittamento lancio (mesi)", 0.0, 18.0, float(base_gap.delay_months), 0.5)
        bom = st.slider("Variazione costo BOM (%)", -10.0, 40.0, float(base_gap.bom_delta_pct), 1.0)
        vol = st.slider("Variazione volumi (%)", -40.0, 30.0, float(base_gap.volume_delta_pct), 1.0)
        price = st.slider("Variazione prezzo netto (%)", -20.0, 15.0, float(base_gap.price_delta_pct), 1.0)
        opex = st.slider("Extra OPEX sviluppo (k€)", 0.0, 200.0, float(base_gap.extra_opex) / 1000, 5.0)
        inv = st.slider("Maggiore investimento (k€)", 0.0, 300.0, float(base_gap.extra_investment) / 1000, 10.0)
        wacc = st.slider("WACC (%)", 5.0, 18.0, float(baseline["wacc"]) * 100, 0.5)

    scenario = sim.Scenario(delay_months=delay, bom_delta_pct=bom, volume_delta_pct=vol,
                            price_delta_pct=price, extra_opex=opex * 1000,
                            extra_investment=inv * 1000, wacc_override=wacc / 100, label="What-If")
    base_res = sim.simulate(baseline, sim.baseline_scenario())
    res = sim.simulate(baseline, scenario)
    d_npv = res["npv"] - base_res["npv"]

    with right:
        k1, k2, k3 = st.columns(3)
        kpi(k1, "NPV simulato", eur(res["npv"]),
            f"{eur(d_npv, k=True)} vs baseline", "#1f9d6b" if res["npv"] >= 0 else "#d6455d")
        kpi(k2, "IRR", f"{res['irr']:.0%}" if res["irr"] is not None else "n/d",
            f"baseline {base_res['irr']:.0%}" if base_res["irr"] else "")
        pay = "non recuperato" if res["payback_years"] is None else f"~{res['payback_years']:.1f} a"
        kpi(k3, "Payback", pay, f"margine unit. {res['unit_margin']:.1f} €", "#fca311")

        x = ["t0"] + [f"Anno {i}" for i in range(1, int(baseline["horizon_years"]) + 1)]
        fig = go.Figure()
        fig.add_trace(go.Scatter(x=x, y=base_res["cumulative_curve"], name="Baseline",
                                 mode="lines+markers", line=dict(color="#4fb286", width=3)))
        fig.add_trace(go.Scatter(x=x, y=res["cumulative_curve"], name="What-If",
                                 mode="lines+markers", line=dict(color=C_ACCENT, width=3)))
        fig.add_hline(y=0, line_dash="dash", line_color="rgba(255,255,255,.35)")
        fig.update_yaxes(title="Cash flow cumulato (€)")
        right.plotly_chart(plot_layout(fig, h=330, title="Cash flow cumulato — What-If"),
                           width='stretch')

    st.plotly_chart(tornado_fig(baseline), width='stretch')


# ============================================================================= sidebar / upload
def sidebar() -> tuple[str, str, str]:
    with st.sidebar:
        st.markdown(f"<h2 style='margin-bottom:0'>🏛️ GateGovernance</h2>"
                    f"<div style='color:{C_MUTED}; font-size:.85rem;'>Stage-Gate AI Governance Board · GEWISS</div><hr>",
                    unsafe_allow_html=True)
        mode = st.radio("Modalità", ["🎬 Demo", "📤 Carica documenti"], index=0)
        if mode.startswith("🎬"):
            pkey = st.selectbox("Progetto", list(PROJECTS), format_func=lambda k: PROJECTS[k])
            ver = st.radio("Versione del dossier", list(VERSIONS), format_func=lambda v: VERSIONS[v],
                           index=0, horizontal=False)
            st.caption("Confronta la **Bozza v1** (con incoerenze) e la **v2 corretta** per vedere "
                       "l'effetto della governance sul NPV e sul time-to-market.")
            return "demo", pkey, ver
        return "upload", "", ""


def upload_flow(template: dict) -> None:
    st.markdown("### 📤 Ingestion dal vivo")
    st.caption("Carica i deliverable del gate (Excel, PDF, Word, Markdown). L'agente di Ingestion & "
               "Alignment estrae metadati e cifre chiave e riconcilia i dati tra documenti.")
    gate_id = st.selectbox("Gate", [g["id"] for g in template["gates"]],
                           format_func=lambda gid: f"{gid} · {ag.gate_by_id(template, gid)['name_it']}", index=1)
    gate = ag.gate_by_id(template, gate_id)
    files = st.file_uploader("Documenti", accept_multiple_files=True,
                             type=["xlsx", "pdf", "docx", "md", "txt", "csv", "json"])
    if not files:
        st.info("In attesa di documenti. In alternativa usa la **modalità Demo** dalla sidebar.")
        return
    tmp = APP_DIR / ".uploads"
    tmp.mkdir(exist_ok=True)
    records = []
    for uf in files:
        p = tmp / uf.name
        p.write_bytes(uf.getbuffer())
        records.append(ps.ingest_file(p))

    import pandas as pd
    st.markdown("##### Metadati estratti")
    st.dataframe(pd.DataFrame([{
        "Documento": r["name"], "Tipo": r["type"],
        "Versione": (r.get("metadata") or {}).get("version") or "—",
        "Autore": (r.get("metadata") or {}).get("author") or "—",
        "Cifre chiave": ", ".join(f"{k}={v}" for k, v in (r.get("figures") or {}).items()) or "—",
    } for r in records]), width='stretch', hide_index=True)

    checklist = ps.structural_checklist(records, gate)
    present_ids = {c["id"] for c in checklist if c["present"]}
    deliverables = [{"id": c["id"], "name": c["name"], "present": c["present"],
                     "owner": c.get("owner"), "score": 72 if c["present"] else 0,
                     "strengths": [], "gaps": []} for c in checklist]
    analysis = {"gate_id": gate_id, "gate_name": gate["name_it"], "project": "Upload",
                "deliverables": deliverables, "criteria_scores": [],
                "simulation": {}, "version_label": "Documenti caricati"}
    n_present = len(present_ids)
    st.markdown("##### Checklist strutturale")
    cols = st.columns(3)
    for i, c in enumerate(checklist):
        cols[i % 3].markdown(f"<div class='gg-li'>{'🟢' if c['present'] else '🔴'} {c['name']}</div>",
                             unsafe_allow_html=True)
    st.markdown(f"**{n_present}/{len(checklist)}** deliverable rilevati. "
                "Per i verdetti completi e l'analisi economica, fornisci una `ANTHROPIC_API_KEY` "
                "(modalità Live) oppure usa la Demo pre-calcolata.")
    board = ag.synthesize_board(analysis, template)
    render_board(board)


# ============================================================================= main
def main() -> None:
    inject_css()
    template = load_template()
    mode, pkey, ver = sidebar()

    if mode == "upload":
        st.markdown(f"<div class='gg-hero'><h1>🏛️ GateGovernanceApp</h1>"
                    f"<div class='sub'>Ingestion multiformato & allineamento cross-documento</div></div>",
                    unsafe_allow_html=True)
        upload_flow(template)
        return

    analysis = load_analysis(pkey, ver)
    gate = ag.gate_by_id(template, analysis.get("gate_id", "G1"))
    board = ag.attach_board(analysis, template)

    render_hero(analysis, PROJECTS[pkey])

    # KPI strip
    baseline, gaps = sim.get_simulation_inputs(analysis)
    impact = sim.summarize_impact(baseline, gaps)
    coh = ag.coherence_summary(analysis)
    g1, g2, g3, g4 = st.columns([0.9, 1, 1, 1])
    with g1:
        st.plotly_chart(gauge_fig(analysis.get("overall_score", 0), analysis.get("status", "needs_work")),
                        width='stretch')
    kpi(g2, "NPV (baseline→scenario)", f"{eur(impact['baseline']['npv'])}",
        f"→ {eur(impact['scenario']['npv'])} ({impact['npv_delta_pct']:+.0f}%)",
        "#1f9d6b" if impact["npv_delta"] >= 0 else "#d6455d")
    kpi(g3, "Slittamento", f"{impact['delay_months']:.0f} mesi",
        f"incoerenze cross-doc: {coh['failed']}", "#e0922f")
    ready = sum(1 for b in board if b["verdict"] == "ready")
    kpi(g4, "Board allineata", f"{ready}/{len(board)} agenti",
        "verdetti GO", "#1f9d6b" if ready >= 5 else "#d6455d")

    st.markdown(f"<div class='gg-card' style='margin:10px 0 4px; border-left:5px solid {C_ACCENT};'>"
                f"📝 {analysis.get('executive_summary','')}</div>", unsafe_allow_html=True)

    tabs = st.tabs(["🏛️ Governance Board", "🔗 Coerenza cross-doc", "📥 Ingestion & Checklist",
                    "💸 PM Impact", "🎛️ What-If", "📋 Report PM"])
    with tabs[0]:
        render_board(board)
    with tabs[1]:
        render_coherence(analysis)
    with tabs[2]:
        render_ingestion(analysis, pkey, ver, gate)
    with tabs[3]:
        render_impact(analysis)
    with tabs[4]:
        render_whatif(analysis)
    with tabs[5]:
        md = rp.build_report(analysis, template)
        st.download_button("⬇️ Scarica il report (Markdown)", md,
                           file_name=f"gate_report_{pkey}_{ver}.md", mime="text/markdown")
        st.markdown(md)


if __name__ == "__main__":
    main()
