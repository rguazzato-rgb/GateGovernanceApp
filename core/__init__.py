"""GateGovernanceApp core package.

Stage-Gate AI Governance Board per GEWISS: motore di ingestion multiformato,
board multi-agente (6+1), motore di simulazione economica (NPV/IRR/payback) e
generatore di report per il Project Manager.

Moduli:
- ``parser``     ingestion multiformato + estrazione metadati + checklist strutturale
- ``agents``     definizione dei 7 agenti + sintesi verdetti + coerenza cross-documento
- ``simulator``  motore finanziario (NPV, ritardi, waterfall, what-if, sensitivita')
- ``report``     report Markdown per il PM
"""

from __future__ import annotations

__all__ = ["parser", "agents", "simulator", "report"]
__version__ = "1.0.0"
