"""Document Ingestion & Alignment — parsing multiformato.

Gestisce l'importazione di file eterogenei (Excel, PDF, Word, Markdown/testo) inviati in
tempi diversi e ne estrae:
- **metadati** (nome, tipo, autore, data, versione, codice prodotto, n. pagine/fogli/tabelle);
- **testo** e **tabelle** per l'analisi a valle;
- **cifre chiave** (date di lancio, budget, volumi, costi) usate dal motore di coerenza
  cross-documento (vedi ``core.agents.run_coherence_checks``).

Le dipendenze di parsing sono opzionali: se ``openpyxl`` / ``python-docx`` / ``pypdf`` non
sono installati, l'app continua a funzionare (la Demo usa JSON pre-calcolati) e i file non
supportati vengono marcati come tali invece di sollevare eccezioni.
"""

from __future__ import annotations

import re
from datetime import datetime
from pathlib import Path

SUPPORTED_EXT = {".xlsx", ".xlsm", ".pdf", ".docx", ".md", ".txt", ".csv", ".json"}

_TYPE_LABEL = {
    ".xlsx": "Excel", ".xlsm": "Excel", ".pdf": "PDF", ".docx": "Word",
    ".md": "Markdown", ".txt": "Testo", ".csv": "CSV", ".json": "JSON",
}


# ----------------------------------------------------------------------------- per-format readers
def _read_docx(path: Path) -> dict:
    try:
        import docx
    except ImportError:
        return {"text": "", "tables": 0, "author": None, "error": "python-docx non installato"}
    d = docx.Document(str(path))
    text = "\n".join(p.text for p in d.paragraphs if p.text.strip())
    for tb in d.tables:
        for row in tb.rows:
            text += "\n" + " | ".join(c.text.strip() for c in row.cells)
    author = None
    try:
        author = d.core_properties.author or None
    except Exception:
        pass
    return {"text": text, "tables": len(d.tables), "author": author}


def _read_xlsx(path: Path) -> dict:
    try:
        import openpyxl
    except ImportError:
        return {"text": "", "tables": 0, "author": None, "error": "openpyxl non installato"}
    wb = openpyxl.load_workbook(str(path), data_only=True, read_only=True)
    lines, n_tables = [], 0
    for ws in wb.worksheets:
        n_tables += 1
        lines.append(f"# Foglio: {ws.title}")
        for row in ws.iter_rows(values_only=True):
            vals = [str(c) for c in row if c is not None]
            if vals:
                lines.append(" | ".join(vals))
    author = None
    try:
        author = wb.properties.creator or None
    except Exception:
        pass
    return {"text": "\n".join(lines), "tables": n_tables, "author": author,
            "sheets": [ws.title for ws in wb.worksheets]}


def _read_pdf(path: Path) -> dict:
    try:
        from pypdf import PdfReader
    except ImportError:
        try:
            from PyPDF2 import PdfReader  # type: ignore
        except ImportError:
            return {"text": "", "tables": 0, "author": None, "pages": None,
                    "error": "pypdf non installato"}
    reader = PdfReader(str(path))
    text = "\n".join((pg.extract_text() or "") for pg in reader.pages)
    author = None
    try:
        author = (reader.metadata or {}).get("/Author") or None
    except Exception:
        pass
    return {"text": text, "tables": 0, "author": author, "pages": len(reader.pages)}


def _read_text(path: Path) -> dict:
    text = path.read_text(encoding="utf-8", errors="ignore")
    return {"text": text, "tables": text.count("|") // 4, "author": None}


_READERS = {
    ".docx": _read_docx, ".xlsx": _read_xlsx, ".xlsm": _read_xlsx, ".pdf": _read_pdf,
    ".md": _read_text, ".txt": _read_text, ".csv": _read_text, ".json": _read_text,
}


# ----------------------------------------------------------------------------- metadata
_VERSION_RE = re.compile(r"\b(rev\.?\s*\d+(?:\.\d+)?|v\.?\s*\d+(?:\.\d+)?|revision\s*\d+|draft\s*\d*)\b", re.I)
_PRODUCT_CODE_RE = re.compile(r"\b([A-Z]{2,}[- ]?\d{2,}[A-Z0-9\-]*)\b")
_AUTHOR_RE = re.compile(r"(?:autore|author|owner|responsabile)\s*[:\-]\s*([^\n|]+)", re.I)
_DATE_RE = re.compile(r"\b(\d{1,2}[/\-.]\d{1,2}[/\-.]\d{2,4}|\d{4}-\d{2}-\d{2}|Q[1-4]\s?20\d{2})\b")


def _detect(text: str, regex: re.Pattern) -> str | None:
    m = regex.search(text or "")
    return m.group(1).strip() if m else None


def extract_metadata(path: Path, parsed: dict) -> dict:
    text = parsed.get("text", "") or ""
    head = text[:1500]
    version = _detect(head, _VERSION_RE) or _detect(path.stem, _VERSION_RE)
    author = parsed.get("author") or _detect(head, _AUTHOR_RE)
    product = _detect(head, _PRODUCT_CODE_RE)
    date_str = _detect(head, _DATE_RE)
    try:
        mtime = datetime.fromtimestamp(path.stat().st_mtime).strftime("%Y-%m-%d")
    except Exception:
        mtime = None
    return {
        "version": version, "author": author, "product_code": product,
        "doc_date": date_str, "modified": mtime,
    }


# ----------------------------------------------------------------------------- key figures
_MONEY_RE = re.compile(r"(\d{1,3}(?:[.\s]\d{3})+|\d+)\s*(?:k|K|mila|\.000)?\s*(?:€|eur|euro)", re.I)


def _parse_money(s: str) -> float | None:
    s = s.lower().replace("€", "").replace("eur", "").replace("euro", "").strip()
    mult = 1
    if s.endswith("k") or s.endswith("mila"):
        mult = 1000
        s = s.rstrip("k").replace("mila", "").strip()
    s = s.replace(".", "").replace(" ", "").replace(",", ".")
    try:
        return float(s) * mult
    except ValueError:
        return None


def extract_figures(text: str) -> dict:
    """Best-effort: estrae cifre chiave per la coerenza cross-documento."""
    figs: dict = {}
    t = text or ""

    m = re.search(r"(?:lancio|launch|go[- ]?to[- ]?market)[^\n]*?(Q[1-4]\s?20\d{2})", t, re.I)
    if m:
        figs["launch_date"] = m.group(1).replace(" ", " ").strip()

    m = re.search(r"(?:budget(?:\s+di)?\s+sviluppo|development\s+budget)[^\n]*?([\d.\s]+\s*(?:k|K|€|eur))", t, re.I)
    if m:
        v = _parse_money(m.group(1))
        if v:
            figs["dev_budget"] = v

    m = re.search(r"(?:volum[ei][^\n]*?(?:regime|anno|/anno|year))[^\n]*?(\d{1,3}(?:[.\s]\d{3})+|\d{2,})", t, re.I)
    if m:
        try:
            figs["regime_volume"] = float(m.group(1).replace(".", "").replace(" ", ""))
        except ValueError:
            pass

    m = re.search(r"(?:costo\s+(?:industriale|unitario|bom)|unit\s+cost|bom)[^\n]*?(\d{1,3}(?:[.,]\d{1,2})?)\s*(?:€|eur)", t, re.I)
    if m:
        try:
            figs["unit_cost"] = float(m.group(1).replace(",", "."))
        except ValueError:
            pass
    return figs


# ----------------------------------------------------------------------------- ingest
def ingest_file(path: str | Path) -> dict:
    """Ingerisce un singolo file e ne restituisce metadati + testo + cifre."""
    path = Path(path)
    ext = path.suffix.lower()
    record = {
        "name": path.name, "ext": ext, "type": _TYPE_LABEL.get(ext, ext or "?"),
        "supported": ext in SUPPORTED_EXT, "size_kb": round(path.stat().st_size / 1024, 1)
        if path.exists() else 0,
    }
    if not record["supported"]:
        record.update({"text": "", "tables": 0, "error": "Formato non supportato"})
        return record
    reader = _READERS.get(ext, _read_text)
    try:
        parsed = reader(path)
    except Exception as e:  # robustezza: un file rotto non blocca l'ingestion
        parsed = {"text": "", "tables": 0, "author": None, "error": str(e)}
    record.update(parsed)
    record["metadata"] = extract_metadata(path, parsed)
    record["figures"] = extract_figures(parsed.get("text", ""))
    record["chars"] = len(parsed.get("text", "") or "")
    return record


def ingest_folder(folder: str | Path) -> list[dict]:
    """Ingerisce tutti i file supportati in una cartella (ordine alfabetico)."""
    folder = Path(folder)
    if not folder.exists():
        return []
    files = sorted(p for p in folder.iterdir()
                   if p.is_file() and p.suffix.lower() in SUPPORTED_EXT)
    return [ingest_file(p) for p in files]


# ----------------------------------------------------------------------------- structural checklist
# Parole chiave per associare un file a un deliverable del gate (matching robusto su nome file).
_DELIVERABLE_KEYWORDS = {
    "business_req": ["business_req", "business-requirements", "requisiti_business", "business_requirements"],
    "product_req": ["product_req", "product-requirements", "requisiti_prodotto"],
    "poc_bom": ["poc", "bom", "bill_of_materials", "architettura"],
    "benchmark": ["benchmark", "competitor", "market_share", "mercato", "market"],
    "risk": ["risk", "rischi", "mitigation", "mitigazione"],
    "plan": ["plan", "piano", "schedule", "gantt", "wbs", "scheduling"],
    "budget": ["budget", "capex", "opex"],
    "business_case": ["business_case", "bc_", "npv", "case"],
    "gamma": ["gamma", "offer", "offerta", "pricing", "prezzo"],
    "phase_in_out": ["phase_in", "phase_out", "phasein", "phaseout"],
    "baseline": ["baseline", "kpi"],
    "regulatory": ["regulatory", "normativ", "compliance", "certif", "dossier", "mid"],
}


def _match_keyword(filename: str) -> str | None:
    low = filename.lower()
    for key, kws in _DELIVERABLE_KEYWORDS.items():
        if any(k in low for k in kws):
            return key
    return None


def structural_checklist(files: list[dict], gate: dict) -> list[dict]:
    """Per ogni deliverable del gate indica se un file corrispondente e' presente."""
    present_keys = {k for k in (_match_keyword(f["name"]) for f in files) if k}
    checklist = []
    for d in gate.get("deliverables", []):
        did, dname = d["id"], d["name"]
        key = _match_keyword(did) or _match_keyword(dname)
        present = bool(key and key in present_keys)
        checklist.append({"id": did, "name": dname, "present": present, "owner": d.get("owner")})
    return checklist


def build_ingestion_summary(folder: str | Path, gate: dict | None = None) -> dict:
    """Riepilogo completo dell'ingestion per la UI: file + metadati + checklist + cifre."""
    files = ingest_folder(folder)
    summary = {
        "files": files,
        "n_files": len(files),
        "n_supported": sum(1 for f in files if f.get("supported")),
        "by_type": {},
        "aggregated_figures": {},
    }
    for f in files:
        summary["by_type"][f["type"]] = summary["by_type"].get(f["type"], 0) + 1
        for k, v in (f.get("figures") or {}).items():
            summary["aggregated_figures"].setdefault(k, []).append({"doc": f["name"], "value": v})
    if gate:
        summary["checklist"] = structural_checklist(files, gate)
    return summary
