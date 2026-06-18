"""Motore di simulazione economica & impatto (NPV).

Traduce i gap/incoerenze rilevati dalla board sui deliverable in impatti economici
quantitativi per il Project Manager, e alimenta il What-If Simulator interattivo.

Leve modellate (vedi :class:`Scenario`)
---------------------------------------
- ``delay_months``      slittamento del lancio (opportunity cost: i flussi di margine
                        slittano a destra e la coda esce dalla finestra di valutazione).
- ``extra_opex``        extra OPEX una-tantum (prolungamento del team durante il ritardo).
- ``volume_delta_pct``  variazione % sui volumi attesi (es. haircut per volumi non coerenti).
- ``bom_delta_pct``     variazione % sul costo industriale (erode 1:1 il margine unitario).
- ``margin_delta_pct``  variazione % diretta sul margine unitario.
- ``extra_investment``  maggiore investimento iniziale (Capex/Opex).
- ``price_delta_pct``   variazione % sul prezzo netto (ASP), erode il margine in valore assoluto.

Convenzioni
-----------
- Orizzonte ``horizon_years`` anni (default 5) su griglia mensile (per gestire ritardi
  frazionari in modo fluido).
- Il "lancio" e' al mese 0 della finestra; ``delay_months`` sposta a destra l'intera curva
  del margine di contribuzione: i mesi spostati oltre la fine della finestra rappresentano
  il margine perso (opportunity cost del time-to-market).
- Modello completamente offline e deterministico: la Demo mostra il "prima/dopo" senza API.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Optional

# ----------------------------------------------------------------------------- baseline

# Baseline di default (usato come fallback / scaffolding). In Demo viene sovrascritto
# dal blocco ``simulation.baseline`` del progetto caricato.
DEFAULT_BASELINE: dict = {
    "currency": "EUR",
    "project": "New Energy Metering",
    "wacc": 0.10,                       # WACC GEWISS (tasso di sconto)
    "horizon_years": 5,
    "investment": 720_000,             # Capex/Opex iniziale (sviluppo + stampi + certificazione)
    "asp_net": 38.0,                   # prezzo medio netto canale (EUR/unita)
    "unit_cost": 22.0,                 # costo industriale unitario (BOM + assemblaggio)
    "unit_margin": 16.0,               # margine di contribuzione unitario (ASP netto - costo)
    "annual_volumes": [25_000, 50_000, 80_000, 90_000, 90_000],  # ramp-up volumi/anno
    "fixed_opex_annual": 260_000,      # costi fissi annui (commerciale + struttura)
    "team_fte": 6.0,                   # FTE del team di sviluppo
    "fte_monthly_cost": 5_200,         # costo medio mensile per FTE (EUR)
    "launch_label": "Q3 2027",
}


@dataclass
class Scenario:
    """Leve di scenario applicate al baseline (gap rilevati o What-If manuali)."""

    delay_months: float = 0.0
    extra_opex: float = 0.0
    volume_delta_pct: float = 0.0
    bom_delta_pct: float = 0.0
    margin_delta_pct: float = 0.0
    price_delta_pct: float = 0.0
    extra_investment: float = 0.0
    wacc_override: Optional[float] = None
    label: str = ""


# Leve che compongono uno scenario (per aggregazione gap e decomposizione waterfall).
LEVERS = ("delay_months", "extra_opex", "volume_delta_pct", "bom_delta_pct",
          "margin_delta_pct", "price_delta_pct", "extra_investment")

LEVER_LABEL = {
    "delay_months": "Slittamento time-to-market",
    "extra_opex": "Extra OPEX di sviluppo",
    "volume_delta_pct": "Revisione volumi",
    "bom_delta_pct": "Costo BOM oltre target",
    "margin_delta_pct": "Erosione margine",
    "price_delta_pct": "Pressione sul prezzo",
    "extra_investment": "Maggiore investimento",
}


# ----------------------------------------------------------------------------- core math
def _monthly_volume_runrate(baseline: dict) -> list[float]:
    """Run-rate mensile di volume per ciascun mese di vita commerciale (mese 0..N-1)."""
    months = int(baseline["horizon_years"]) * 12
    vols = baseline["annual_volumes"]
    runrate = []
    for m in range(months):
        year_idx = min(m // 12, len(vols) - 1)
        runrate.append(vols[year_idx] / 12.0)
    return runrate


def _effective_unit_margin(baseline: dict, scenario: Scenario) -> float:
    """Margine di contribuzione unitario dopo erosione BOM / prezzo / variazione margine."""
    margin = float(baseline["unit_margin"])
    # Aumento del costo BOM: erode 1:1 il margine (in valore assoluto sul costo).
    margin -= float(baseline["unit_cost"]) * (scenario.bom_delta_pct / 100.0)
    # Pressione sul prezzo: erode il margine in valore assoluto sull'ASP.
    margin += float(baseline["asp_net"]) * (scenario.price_delta_pct / 100.0)
    # Variazione percentuale diretta sul margine.
    margin *= (1.0 + scenario.margin_delta_pct / 100.0)
    return margin


def project_cashflows(baseline: dict, scenario: Scenario) -> dict:
    """Proietta i flussi di cassa annuali netti dello scenario."""
    horizon = int(baseline["horizon_years"])
    months = horizon * 12
    runrate = _monthly_volume_runrate(baseline)
    unit_margin = _effective_unit_margin(baseline, scenario)
    vol_factor = 1.0 + scenario.volume_delta_pct / 100.0
    delay = max(0.0, scenario.delay_months)

    # Contribuzione mensile con lancio spostato di `delay` mesi (interpolazione lineare
    # sul mese sorgente per gestire ritardi frazionari).
    monthly_contrib = [0.0] * months
    for m in range(months):
        src = m - delay
        if src < 0:
            continue
        lo = int(src)
        frac = src - lo
        r_lo = runrate[lo] if lo < months else runrate[-1]
        r_hi = runrate[lo + 1] if (lo + 1) < months else runrate[-1]
        rate = r_lo * (1 - frac) + r_hi * frac
        monthly_contrib[m] = rate * unit_margin * vol_factor

    annual_contribution = [
        sum(monthly_contrib[y * 12:(y + 1) * 12]) for y in range(horizon)
    ]

    fixed = float(baseline["fixed_opex_annual"])
    net = [c - fixed for c in annual_contribution]
    if net:
        net[0] -= scenario.extra_opex  # extra OPEX una-tantum imputato all'anno 1

    return {
        "annual_contribution": annual_contribution,
        "net_cashflows": net,
        "unit_margin": unit_margin,
        "delay_months": delay,
    }


def npv(net_cashflows: list[float], rate: float, investment: float) -> float:
    """NPV = somma dei CF scontati - investimento iniziale (a t=0)."""
    total = -investment
    for t, cf in enumerate(net_cashflows, start=1):
        total += cf / (1.0 + rate) ** t
    return total


def irr(net_cashflows: list[float], investment: float) -> Optional[float]:
    """IRR via bisezione robusta. None se non esiste cambio di segno nell'intervallo."""
    flows = [-investment] + list(net_cashflows)

    def _npv_at(r: float) -> float:
        return sum(cf / (1.0 + r) ** t for t, cf in enumerate(flows))

    lo, hi = -0.9, 5.0
    f_lo, f_hi = _npv_at(lo), _npv_at(hi)
    if f_lo * f_hi > 0:
        return None
    for _ in range(200):
        mid = (lo + hi) / 2.0
        f_mid = _npv_at(mid)
        if abs(f_mid) < 1e-6:
            return mid
        if f_lo * f_mid < 0:
            hi, f_hi = mid, f_mid
        else:
            lo, f_lo = mid, f_mid
    return (lo + hi) / 2.0


def payback_years(net_cashflows: list[float], investment: float) -> Optional[float]:
    """Payback period (anni) sul cumulato non scontato, con interpolazione lineare."""
    cumulative = -investment
    for t, cf in enumerate(net_cashflows, start=1):
        prev = cumulative
        cumulative += cf
        if cumulative >= 0:
            if cf == 0:
                return float(t)
            return (t - 1) + (-prev) / cf
    return None


def cumulative_curve(net_cashflows: list[float], investment: float) -> list[float]:
    """Curva del cash flow cumulato non scontato, da t=0 (investimento) a t=H."""
    curve = [-investment]
    running = -investment
    for cf in net_cashflows:
        running += cf
        curve.append(running)
    return curve


# ----------------------------------------------------------------------------- simulate
def simulate(baseline: dict, scenario: Scenario) -> dict:
    """Esegue la simulazione completa e restituisce le metriche chiave."""
    rate = scenario.wacc_override if scenario.wacc_override is not None else float(baseline["wacc"])
    investment = float(baseline["investment"]) + scenario.extra_investment
    cf = project_cashflows(baseline, scenario)
    net = cf["net_cashflows"]
    return {
        "npv": npv(net, rate, investment),
        "irr": irr(net, investment),
        "payback_years": payback_years(net, investment),
        "net_cashflows": net,
        "annual_contribution": cf["annual_contribution"],
        "cumulative_curve": cumulative_curve(net, investment),
        "unit_margin": cf["unit_margin"],
        "investment": investment,
        "wacc": rate,
        "delay_months": cf["delay_months"],
    }


def baseline_scenario() -> Scenario:
    """Scenario neutro (nessun gap): coincide con il baseline."""
    return Scenario(label="Baseline")


# ----------------------------------------------------------------------------- gaps -> scenario
def scenario_from_gaps(gaps: list[dict], label: str = "Scenario gap rilevati") -> Scenario:
    """Aggrega una lista di gap (ognuno con le sue leve) in un unico scenario."""
    agg = Scenario(label=label)
    for g in gaps or []:
        for lever in LEVERS:
            setattr(agg, lever, getattr(agg, lever) + float(g.get(lever, 0) or 0))
    return agg


def waterfall_from_gaps(baseline: dict, gaps: list[dict]) -> dict:
    """Decompone la variazione di NPV (baseline -> scenario) gap per gap.

    Ogni gap contribuisce per il suo effetto *marginale*: i gap sono applicati in sequenza
    e la differenza di NPV introdotta da ciascuno e' la sua barra. La somma delle barre
    coincide esattamente con (NPV_scenario - NPV_baseline).
    """
    base = simulate(baseline, baseline_scenario())
    steps = []
    applied = Scenario(label="cumulato")
    prev_npv = base["npv"]
    for g in gaps or []:
        for lever in LEVERS:
            val = float(g.get(lever, 0) or 0)
            if val:
                setattr(applied, lever, getattr(applied, lever) + val)
        cur = simulate(baseline, replace(applied))
        delta = cur["npv"] - prev_npv
        steps.append({
            "label": g.get("label") or g.get("name") or "Gap",
            "delta_npv": delta,
            "severity": g.get("severity", "major"),
        })
        prev_npv = cur["npv"]

    final = simulate(baseline, scenario_from_gaps(gaps))
    return {
        "baseline_npv": base["npv"],
        "final_npv": final["npv"],
        "total_delta": final["npv"] - base["npv"],
        "steps": steps,
    }


# ----------------------------------------------------------------------------- sensitivity
def sensitivity_curve(baseline: dict, lever: str, values: list[float],
                      base_scenario: Optional[Scenario] = None) -> list[dict]:
    """NPV al variare di una singola leva (per il What-If interattivo).

    Parte da ``base_scenario`` (default: neutro) e sostituisce il valore della leva.
    """
    base_scenario = base_scenario or baseline_scenario()
    out = []
    for v in values:
        sc = replace(base_scenario)
        setattr(sc, lever, v)
        res = simulate(baseline, sc)
        out.append({"value": v, "npv": res["npv"], "payback_years": res["payback_years"]})
    return out


def tornado(baseline: dict, swings: Optional[dict] = None) -> list[dict]:
    """Analisi tornado: impatto sull'NPV di uno swing +/- per ciascuna leva chiave.

    ``swings`` mappa leva -> ampiezza dello swing (es. {'bom_delta_pct': 10}).
    """
    swings = swings or {
        "delay_months": 3, "bom_delta_pct": 10, "volume_delta_pct": 15,
        "price_delta_pct": 5, "extra_opex": 50_000,
    }
    base_npv = simulate(baseline, baseline_scenario())["npv"]
    rows = []
    for lever, amp in swings.items():
        low = simulate(baseline, replace(baseline_scenario(), **{lever: -amp}))["npv"]
        high = simulate(baseline, replace(baseline_scenario(), **{lever: amp}))["npv"]
        rows.append({
            "lever": lever, "label": LEVER_LABEL.get(lever, lever), "swing": amp,
            "npv_low": low, "npv_high": high,
            "delta_low": low - base_npv, "delta_high": high - base_npv,
            "span": abs(high - low),
        })
    rows.sort(key=lambda r: r["span"], reverse=True)
    return rows


# ----------------------------------------------------------------------------- inputs / summary
def get_simulation_inputs(analysis: dict) -> tuple[dict, list[dict]]:
    """Restituisce (baseline, gaps) per la simulazione a partire dall'analisi.

    Precedenza al blocco ``simulation`` pre-calcolato (Demo); altrimenti baseline di
    default e gaps vuoti (modalita' Live deriva i gaps a monte).
    """
    sim = analysis.get("simulation") or {}
    baseline = {**DEFAULT_BASELINE, **(sim.get("baseline") or {})}
    gaps = sim.get("gaps") or []
    return baseline, gaps


def summarize_impact(baseline: dict, gaps: list[dict]) -> dict:
    """Sintesi pronta per la UI: confronto baseline vs scenario con i delta chiave."""
    base = simulate(baseline, baseline_scenario())
    scen = simulate(baseline, scenario_from_gaps(gaps))
    delay = sum(float(g.get("delay_months", 0) or 0) for g in gaps or [])
    extra_opex = sum(float(g.get("extra_opex", 0) or 0) for g in gaps or [])

    npv_delta = scen["npv"] - base["npv"]
    npv_pct = (npv_delta / abs(base["npv"]) * 100.0) if base["npv"] else 0.0
    pay_base = base["payback_years"]
    pay_scen = scen["payback_years"]

    return {
        "baseline": base,
        "scenario": scen,
        "delay_months": delay,
        "extra_opex": extra_opex,
        "npv_delta": npv_delta,
        "npv_delta_pct": npv_pct,
        "payback_delta": (pay_scen - pay_base) if (pay_base is not None and pay_scen is not None) else None,
        "below_breakeven": scen["npv"] < 0,
    }


def headline_from_impact(impact: dict, currency: str = "EUR") -> str:
    """Frase di sintesi (per report/Demo) coerente coi numeri calcolati."""
    base, scen = impact["baseline"], impact["scenario"]
    delay = impact["delay_months"]
    sym = "EUR" if currency == "EUR" else currency
    pay = ""
    if impact["payback_delta"] is not None and base["payback_years"] and scen["payback_years"]:
        pay = f" e il payback passa da ~{base['payback_years']:.1f} a ~{scen['payback_years']:.1f} anni"
    return (
        f"I gap rilevati generano uno slittamento stimato di {delay:.0f} mesi: "
        f"l'NPV scende da {base['npv']/1000:+.0f}k a {scen['npv']/1000:+.0f}k {sym} "
        f"({impact['npv_delta']/1000:+.0f}k, {impact['npv_delta_pct']:+.0f}%){pay}."
    )
