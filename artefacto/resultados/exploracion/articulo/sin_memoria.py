# ruff: noqa  — artículo IEEE (specs/art-001-mvp-ieee/research.md, «Línea base sin memoria»); exploratorio, sin veredicto
"""Uso: python resultados/exploracion/articulo/sin_memoria.py  (desde artefacto/). La línea base sin memoria (O1 de la
revisión simulada) frente al agente y frente a la v2, con 100 tablas en la muestra de ajuste y el mismo bootstrap pareado
de las pruebas. Escribe sin_memoria.json, solo con agregados."""
import json
from functools import partial
from pathlib import Path

from schema_agent.data.schema import get_schema
from schema_agent.gate.tuning import table_recall_from_records
from schema_agent.paths import RUNS
from schema_agent.runlog.store import RunStore
from schema_agent.scale.levels import data_root
from schema_agent.scale.ratio import TokenRatioBootstrap

AGENTE = "20261202-175141_A-min_train_s2026"
V2 = "20261203-234615_A-min-estado-col_train_s2026"
SIN = "20261218-120000_A-min-sin-memoria_train_s2026"
ref = RunStore(V2, RUNS).read_run()
meta = RunStore(SIN, RUNS).read_run()
assert meta.state == "completed" and meta.sample["sha256"] == ref.sample["sha256"]
assert meta.model_version == ref.model_version and meta.params_sha256 == ref.params_sha256
schema_of = partial(get_schema, root=data_root("n100"))
t = {k: RunStore(r, RUNS).read_turns() for k, r in (("agente", AGENTE), ("v2", V2), ("sin", SIN))}
tok = lambda ts: sum(c.input_tokens for x in ts for c in x.output.llm_calls) / len(ts)
ex2 = lambda ts: 100 * sum(x.ex for x in ts if x.turn > 1) / sum(x.turn > 1 for x in ts)
esc = lambda ts: 100 * sum("escalated" in x.output.details["agentic"] for x in ts) / len(ts)
boot = lambda a, b: TokenRatioBootstrap().estimate(t[a], t[b]).to_dict()
out = {"exploratorio": True, "muestra": ref.sample["path"], "nivel": "n100", "runs": {"agente": AGENTE, "v2": V2, "sin": SIN},
       "usd_sin": meta.spent_usd}
for k in ("agente", "v2", "sin"):
    out[k] = {"tokens": tok(t[k]), "ex_t2": ex2(t[k])}
    if k != "agente":
        out[k] |= {"recuerdo_pct": table_recall_from_records(t[k], schema_of).pct, "escalados_pct": esc(t[k])}
out["sin_frente_agente"] = boot("agente", "sin")
out["sin_frente_v2"] = boot("v2", "sin")
Path(__file__).with_suffix(".json").write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
for k in ("agente", "v2", "sin"):
    print(k, {a: round(b, 2) for a, b in out[k].items()})
for c in ("sin_frente_agente", "sin_frente_v2"):
    b = out[c]; e = b["ex"]
    print(f"{c}: razón {b['ratio']:.3f} [{b['ratio_low']:.3f}; {b['ratio_high']:.3f}] · "
          f"ΔEX {e['diff_pp']:+.2f} [{e['low_pp']:+.2f}; {e['high_pp']:+.2f}]")
