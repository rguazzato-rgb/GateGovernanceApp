"""Genera i documenti sorgente REALI multiformato per la Demo (tab Ingestion).

Materializza i deliverable del Gate G1 di "New Energy Metering" in file reali —
Word (.docx), Excel (.xlsx) e Markdown (.md) — con metadati (autore, versione, data) e
le cifre chiave che combaciano con i check di coerenza dei dataset pre-calcolati:

  v1 (Bozza):  lancio Q1 2027 (BC) vs Q3 2027 (Plan) · budget 700k vs 740k ·
               volumi 72k (Req) vs 66k (BC) · BOM 25,5 € vs target 23 € · normativa MID assente
  v2 (Corretta): tutto riconciliato, normativa MID pianificata, BOM a target.

Cosi' l'agente di Ingestion & Alignment puo' davvero parsare i file e mostrarne i metadati.

Uso:  python data/build_source_docs.py
"""

from __future__ import annotations

from pathlib import Path

import docx
import openpyxl

ROOT = Path(__file__).resolve().parent / "new_energy_metering"


# ----------------------------------------------------------------------------- writers
def write_word(path: Path, *, title, author, version, date, intro, sections, table=None):
    d = docx.Document()
    try:
        d.core_properties.author = author
    except Exception:
        pass
    d.add_heading(title, level=0)
    d.add_paragraph(f"Autore: {author}    |    Versione: {version}    |    Data: {date}")
    if intro:
        d.add_paragraph(intro)
    for head, paras in sections:
        d.add_heading(head, level=1)
        for p in paras:
            d.add_paragraph(p, style=None)
    if table:
        header, rows = table
        t = d.add_table(rows=1, cols=len(header))
        t.style = "Light Grid Accent 1"
        for j, h in enumerate(header):
            t.rows[0].cells[j].text = str(h)
        for r in rows:
            cells = t.add_row().cells
            for j, v in enumerate(r):
                cells[j].text = str(v)
    path.parent.mkdir(parents=True, exist_ok=True)
    d.save(str(path))


def write_excel(path: Path, *, title, author, version, date, sheets):
    wb = openpyxl.Workbook()
    try:
        wb.properties.creator = author
        wb.properties.title = title
    except Exception:
        pass
    first = True
    for sname, rows in sheets:
        ws = wb.active if first else wb.create_sheet()
        ws.title = sname[:31]
        first = False
        ws.append([title])
        ws.append([f"Autore: {author}", f"Versione: {version}", f"Data: {date}"])
        ws.append([])
        for r in rows:
            ws.append(r)
    path.parent.mkdir(parents=True, exist_ok=True)
    wb.save(str(path))


def write_md(path: Path, *, title, author, version, date, body):
    txt = f"# {title}\n\n_Autore: {author} · Versione: {version} · Data: {date}_\n\n{body}\n"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(txt, encoding="utf-8")


# ----------------------------------------------------------------------------- content
def build_v1(base: Path):
    write_word(base / "01_business_requirements_rev1.docx",
        title="Business Requirements Rev 1 — New Energy Metering", author="M. Bianchi (Product Manager)",
        version="Rev 1", date="2027-02-10",
        intro="Contatore di energia DIN-rail MID. Aggiornamento Rev 1 dei requisiti business sulla base del POC.",
        sections=[("Volumi e marginalita'", [
            "Volume a regime: 72.000 unita'/anno (anno 3-4).",
            "Prezzo netto di vendita (ASP): 36 €. Costo prodotto target: 23 €. Margine di contribuzione target: 13 €.",
            "NOTA: il margine target assume un costo di 23 €; la BOM del POC e' attualmente a 25,5 €."])],
        table=(["Anno", "Volume (u)", "ASP (€)", "Costo target (€)", "Margine (€)"],
               [[1, "20.000", 36, 23, 13], [2, "40.000", 36, 23, 13], [3, "62.000", 36, 23, 13],
                [4, "72.000", 36, 23, 13], [5, "72.000", 36, 23, 13]]))

    write_word(base / "02_product_requirements_rev1.docx",
        title="Product Requirements (High Level) Rev 1", author="M. Bianchi (Product Manager)",
        version="Rev 1", date="2027-02-12",
        intro="Requisiti di prodotto su 7 categorie.",
        sections=[
            ("1. Tecnico", ["Accuratezza di misura Classe B. Tensione 230V, 5(80)A. Display LCD + Modbus RTU."]),
            ("2. Funzionale", ["Lettura energia attiva/reattiva, allarmi soglia, datalogging 12 mesi."]),
            ("3. Normativo", ["(DA DEFINIRE)"]),
            ("4. Logistica", ["Confezione singola DIN 1 modulo."]),
            ("5. Qualita'", ["MTBF target > 10 anni."]),
            ("6. Ambientale", ["(da completare)"]),
            ("7. Packaging", ["(da completare)"])])

    write_excel(base / "03_poc_bom.xlsx",
        title="POC Architecture & BOM (1st draft)", author="A. Verdi (R&D)", version="Draft 1", date="2027-02-20",
        sheets=[("BOM", [
            ["Componente", "Q.ta", "Costo unit. (€)", "Costo (€)"],
            ["Metering IC (single source)", 1, 6.80, 6.80],
            ["MCU", 1, 3.20, 3.20],
            ["Shunt + front-end", 1, 2.40, 2.40],
            ["Display LCD", 1, 2.10, 2.10],
            ["Alimentatore", 1, 3.50, 3.50],
            ["Modbus transceiver", 1, 1.30, 1.30],
            ["Case DIN + minuteria", 1, 4.20, 4.20],
            ["Assemblaggio", 1, 2.00, 2.00],
            ["ROLL-UP BOM", "", "", 25.50],
            ["Costo target (Business Req.)", "", "", 23.00],
            ["Scostamento", "", "", 2.50]])])

    write_excel(base / "04_competitor_list.xlsx",
        title="Competitor Product List (as of 2026)", author="M. Bianchi (Product Manager)",
        version="Rev 0", date="2027-01-30",
        sheets=[("Competitor", [
            ["Marca", "Modello", "Classe", "MID", "Prezzo listino (€)"],
            ["Competitor A", "EM-340", "B", "Si", 41],
            ["Competitor B", "DTS-238", "B", "Si", 38],
            ["GEWISS (target)", "New Energy Metering", "B", "Si", 36]])])

    write_md(base / "05_benchmark_report.md",
        title="Benchmark Report Rev 0", author="M. Bianchi (Product Manager)", version="Rev 0", date="2027-02-01",
        body="## Posizionamento\nGEWISS si posiziona a 36 € con Classe B e Modbus RTU, sotto i due rivali "
             "diretti. \n\n## Conclusione\nVantaggio prezzo del 5-12% a parita' di classe. Le specifiche GEWISS "
             "non sono ancora validate dal POC sull'accuratezza metrologica.")

    write_md(base / "06_market_share.md",
        title="Market Share", author="M. Bianchi (Product Manager)", version="Rev 0", date="2027-02-01",
        body="Mercato europeo contatori DIN MID stimato ~12 M unita'/anno. Quota target GEWISS a regime ~0,6%. "
             "Fonte: stima interna su dati di settore (da consolidare).")

    write_word(base / "07_risk_mitigation_plan.docx",
        title="Risk and Mitigation Plan", author="L. Conti (Project Manager)", version="Rev 1", date="2027-02-18",
        intro="Registro rischi tecnici e di mercato.",
        sections=[("Rischi", ["R1 Tecnico: accuratezza metrologica non raggiunta — Mitigazione: tuning front-end (owner R&D).",
                              "R2 Mercato: pressione prezzo competitor — Mitigazione: ottimizzazione BOM.",
                              "NOTA: i rischi normativi/compliance (MID, EMC) non sono ancora mappati."])])

    write_excel(base / "08_detailed_plan_g1_g2.xlsx",
        title="Detailed Plan G1->G2 + Overall G2->G6", author="L. Conti (Project Manager)",
        version="Rev 1", date="2027-02-22",
        sheets=[("Milestone", [
            ["Fase", "Milestone", "Data"],
            ["G1->G2 Sviluppo", "Design freeze", "Q3 2026"],
            ["G2->G6 Industrializzazione", "Stampi", "Q1 2027"],
            ["Lancio commerciale", "Go-to-market", "Q3 2027"],
            ["NOTA", "Iter certificazione MID non presente come long-lead", ""]])])

    write_excel(base / "09_budget_g1_g2.xlsx",
        title="Project Budget G1->G2 + Overall", author="L. Conti (Project Manager)",
        version="Rev 1", date="2027-02-22",
        sheets=[("Budget", [
            ["Voce", "Tipo", "Importo (€)"],
            ["Sviluppo R&D", "Opex", 420000],
            ["Stampi e attrezzaggio", "Capex", 220000],
            ["Certificazione (stima)", "Opex", 100000],
            ["TOTALE budget sviluppo", "", 740000]])])

    write_excel(base / "10_business_case_targets.xlsx",
        title="Business Case based on Targets (Rev 1)", author="F. Neri (Finance)", version="Rev 1", date="2027-02-25",
        sheets=[("BC Targets", [
            ["Voce", "Valore"],
            ["Volume a regime (u/anno)", "72.000"],
            ["ASP (€)", 36], ["Costo target (€)", 23], ["Margine (€)", 13],
            ["Investimento (€)", 760000], ["NPV (€)", "vedi caso stima"]])])

    write_word(base / "11_business_case_estimation.docx",
        title="Business Case based on Estimation (Rev 1)", author="F. Neri (Finance)",
        version="Rev 1", date="2027-02-25",
        intro="Business case su evidenze (costo POC, feedback vendite).",
        sections=[("Assunzioni", [
            "Lancio commerciale previsto: Q1 2027.",
            "Volume a regime: 66.000 unita'/anno (prudenziale su feedback vendite).",
            "Budget di sviluppo: 700.000 €.",
            "NPV / IRR / Payback: analisi di sensitivita' IN CORSO (non ancora disponibile)."])])


def build_v2(base: Path):
    write_word(base / "01_business_requirements_rev1.docx",
        title="Business Requirements Rev 1 — New Energy Metering", author="M. Bianchi (Product Manager)",
        version="Rev 1.2", date="2027-03-15",
        intro="Versione riconciliata con Finance e R&D. Contatore DIN-rail MID.",
        sections=[("Volumi e marginalita'", [
            "Volume a regime: 72.000 unita'/anno — concordato con Finance.",
            "ASP 36 €, costo prodotto 23 € (BOM rientrata a 22,8 €), margine 13 €."])],
        table=(["Anno", "Volume (u)", "ASP (€)", "Costo (€)", "Margine (€)"],
               [[3, "62.000", 36, 23, 13], [4, "72.000", 36, 23, 13], [5, "72.000", 36, 23, 13]]))

    write_word(base / "02_product_requirements_rev1.docx",
        title="Product Requirements (High Level) Rev 1", author="M. Bianchi (Product Manager)",
        version="Rev 1.2", date="2027-03-15",
        intro="Requisiti su 7 categorie — categoria normativa completata.",
        sections=[
            ("1. Tecnico", ["Classe B, 230V 5(80)A, Modbus RTU."]),
            ("2. Funzionale", ["Energia attiva/reattiva, allarmi, datalogging."]),
            ("3. Normativo", ["MID Direttiva 2014/32/UE (modulo B+D), EN 50470-1/-3, EMC EN 61326, sicurezza EN 61010."]),
            ("4. Logistica", ["DIN 1 modulo."]), ("5. Qualita'", ["MTBF > 10 anni, AQL 0,65."]),
            ("6. Ambientale", ["RoHS/REACH conforme."]), ("7. Packaging", ["Cartone riciclato FSC."])])

    write_excel(base / "03_poc_bom.xlsx",
        title="POC Architecture & BOM", author="A. Verdi (R&D)", version="Rev 1", date="2027-03-10",
        sheets=[("BOM", [
            ["Componente", "Q.ta", "Costo unit. (€)", "Costo (€)"],
            ["Metering IC (dual source)", 1, 6.10, 6.10],
            ["MCU", 1, 3.00, 3.00], ["Shunt + front-end", 1, 2.20, 2.20],
            ["Display LCD", 1, 2.00, 2.00], ["Alimentatore", 1, 3.30, 3.30],
            ["Modbus transceiver", 1, 1.20, 1.20], ["Case DIN + minuteria", 1, 3.10, 3.10],
            ["Assemblaggio", 1, 1.90, 1.90],
            ["ROLL-UP BOM", "", "", 22.80], ["Costo target", "", "", 23.00], ["Scostamento", "", "", -0.20]])])

    write_excel(base / "04_competitor_list.xlsx",
        title="Competitor Product List (as of 2026)", author="M. Bianchi (Product Manager)",
        version="Rev 1", date="2027-03-05",
        sheets=[("Competitor", [
            ["Marca", "Modello", "Classe", "MID", "Prezzo listino (€)"],
            ["Competitor A", "EM-340", "B", "Si", 41], ["Competitor B", "DTS-238", "B", "Si", 38],
            ["Competitor C (nuovo 2026)", "MX-1", "B", "Si", 37],
            ["GEWISS (POC-validated)", "New Energy Metering", "B", "Si", 36]])])

    write_md(base / "05_benchmark_report.md",
        title="Benchmark Report Rev 0", author="M. Bianchi (Product Manager)", version="Rev 1", date="2027-03-05",
        body="## Posizionamento\nSpecifiche GEWISS validate dal POC (accuratezza Classe B confermata). "
             "Prezzo 36 € competitivo includendo il nuovo entrante 2026.\n\n## Conclusione\nPosizionamento "
             "prezzo/prestazioni difendibile a regime.")

    write_md(base / "06_market_share.md",
        title="Market Share", author="M. Bianchi (Product Manager)", version="Rev 1", date="2027-03-05",
        body="TAM ~12 M u/anno, SAM ~3 M (Italia+DACH), SOM target ~72k u (quota ~2,4% del SAM). "
             "Fonti: report di settore 2025 + interviste canale.")

    write_word(base / "07_risk_mitigation_plan.docx",
        title="Risk and Mitigation Plan", author="L. Conti (Project Manager)", version="Rev 1.2", date="2027-03-12",
        intro="Registro rischi con dimensione normativa/compliance.",
        sections=[("Rischi", [
            "R1 Tecnico: accuratezza — Mitigazione tuning front-end (owner R&D, 2027-04).",
            "R2 Mercato: prezzo — Mitigazione BOM a 22,8 € (owner PdM, 2027-03).",
            "R3 Normativo: certificazione MID — Mitigazione iter modulo B+D pianificato (owner Quality, 2027-05).",
            "R4 Compliance: EMC/RoHS — Mitigazione pre-test EMC (owner Lab, 2027-04)."])])

    write_excel(base / "08_detailed_plan_g1_g2.xlsx",
        title="Detailed Plan G1->G2 + Overall G2->G6", author="L. Conti (Project Manager)",
        version="Rev 1.2", date="2027-03-12",
        sheets=[("Milestone", [
            ["Fase", "Milestone", "Data"],
            ["G1->G2 Sviluppo", "Design freeze", "Q3 2026"],
            ["Certificazione MID (long-lead)", "Slot lab accreditato prenotato", "Q4 2026"],
            ["G2->G6 Industrializzazione", "Stampi", "Q1 2027"],
            ["Lancio commerciale", "Go-to-market", "Q3 2027"]])])

    write_excel(base / "09_budget_g1_g2.xlsx",
        title="Project Budget G1->G2 + Overall", author="L. Conti (Project Manager)",
        version="Rev 1.2", date="2027-03-12",
        sheets=[("Budget", [
            ["Voce", "Tipo", "Importo (€)"],
            ["Sviluppo R&D", "Opex", 410000], ["Stampi e attrezzaggio", "Capex", 220000],
            ["Certificazione MID + EMC", "Opex", 130000],
            ["TOTALE budget sviluppo", "", 760000]])])

    write_excel(base / "10_business_case_targets.xlsx",
        title="Business Case based on Targets (Rev 1)", author="F. Neri (Finance)", version="Rev 1.2", date="2027-03-18",
        sheets=[("BC Targets", [
            ["Voce", "Valore"], ["Volume a regime (u/anno)", "72.000"], ["ASP (€)", 36],
            ["Costo (€)", 23], ["Margine (€)", 13], ["Investimento (€)", 760000],
            ["NPV (€)", 594922], ["IRR", "28%"], ["Payback (anni)", 3.1]])])

    write_word(base / "11_business_case_estimation.docx",
        title="Business Case based on Estimation (Rev 1)", author="F. Neri (Finance)",
        version="Rev 1.2", date="2027-03-18",
        intro="Business case su evidenze, riconciliato con i Business Requirements.",
        sections=[("Assunzioni", [
            "Lancio commerciale: Q3 2027 (allineato al Project Plan).",
            "Volume a regime: 72.000 unita'/anno (concordato con Product Manager).",
            "Budget di sviluppo: 760.000 € (allineato al Project Budget).",
            "NPV: +594.922 €, IRR 28%, Payback ~3,1 anni. Sensitivita' su prezzo/volumi/BOM disponibile."])])


def main():
    build_v1(ROOT / "v1")
    build_v2(ROOT / "v2")
    n1 = len(list((ROOT / "v1").iterdir()))
    n2 = len(list((ROOT / "v2").iterdir()))
    print(f"New Energy Metering: v1={n1} file, v2={n2} file generati in {ROOT}")


if __name__ == "__main__":
    main()
