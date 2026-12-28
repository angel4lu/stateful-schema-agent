# ruff: noqa  — artículo IEEE (specs/art-001-mvp-ieee/revision.md, O4, O6, O10); exploratorio, sin veredicto
"""Uso: python resultados/exploracion/articulo/revision_cifras.py  (desde artefacto/). Cifras de la prueba principal (CoSQL,
100 tablas) pedidas por la revisión simulada: tasa de vuelta al esquema completo y EX con y sin ella, latencia y llamadas
por turno, cota del coste de *embeddings* e intervalo de ΔEX al 97,5 %. Escribe revision_cifras.json, solo con agregados."""
import json
import statistics
from pathlib import Path

import schema_agent.scale.ratio as ratio
from schema_agent.llm.client import cost_usd
from schema_agent.paths import RUNS
from schema_agent.posthoc.embeddings import MODEL as EMB_MODEL, table_text
from schema_agent.data.schema import get_schema
from schema_agent.runlog.store import RunStore
from schema_agent.scale.levels import data_root

A, B = "20261204-141158_A-min_train_s2026", "20261206-173146_A-min-estado-col_train_s2026"
meta = {k: RunStore(r, RUNS).read_run() for k, r in (("a", A), ("b", B))}
for m in meta.values():
    assert m.state == "completed", m.run_id
ta, tb = (RunStore(r, RUNS).read_turns() for r in (A, B))
ka = {(t.dialogue_index, t.turn): t for t in ta}
assert set(ka) == {(t.dialogue_index, t.turn) for t in tb}

esc = [t for t in tb if "escalated" in t.output.details["agentic"]]
disparos = {}
for t in esc:
    g = t.output.details["agentic"]["escalated"]["trigger"]
    disparos[g] = disparos.get(g, 0) + 1
esc_keys = {(t.dialogue_index, t.turn) for t in esc}


def ex(ts):
    return 100 * sum(t.ex for t in ts) / len(ts) if ts else None


def lat(ts):
    v = [sum(c.latency_s for c in t.output.llm_calls) for t in ts]
    return statistics.mean(v), statistics.median(v)


t2b = [t for t in tb if t.turn > 1]
sin_b = [t for t in t2b if (t.dialogue_index, t.turn) not in esc_keys]
con_b = [t for t in t2b if (t.dialogue_index, t.turn) in esc_keys]
# Cota del gasto en embeddings: la misma que usa `CachedEmbedder` (un token por cada dos caracteres), consultas una por
# turno y descripciones de las tablas una vez por base.
root = Path(meta["b"].data["root"])
consultas = sum(len(t.input["question"]) // 2 + 1 for t in tb)
bases = sorted({t.db_id for t in tb})
docs = sum(len(table_text(n, s.columns[n])) // 2 + 1 for d in bases for s in [get_schema(d, root=root)] for n in s.tables)
out = {
    "exploratorio": True, "a": A, "b": B, "turnos": len(tb),
    "escalados": len(esc), "escalados_pct": 100 * len(esc) / len(tb), "disparos": disparos,
    "ex_t2_sin_escalado": {"turnos": len(sin_b), "a": ex([ka[(t.dialogue_index, t.turn)] for t in sin_b]), "b": ex(sin_b)},
    "ex_t2_con_escalado": {"turnos": len(con_b), "a": ex([ka[(t.dialogue_index, t.turn)] for t in con_b]), "b": ex(con_b)},
    "ex_t1": {"a": ex([t for t in ta if t.turn == 1]), "b": ex([t for t in tb if t.turn == 1])},
    "latencia_s": {"a": lat(ta), "b": lat(tb)},
    "llamadas_por_turno": {"a": sum(len(t.output.llm_calls) for t in ta) / len(ta),
                           "b": sum(len(t.output.llm_calls) for t in tb) / len(tb)},
    "usd_generacion": {"a": meta["a"].spent_usd, "b": meta["b"].spent_usd},
}
if consultas is not None:
    out["usd_embeddings_cota"] = cost_usd(EMB_MODEL, consultas + docs, 0)
for nivel in (0.95, 0.975):
    ratio.LEVEL = nivel
    e = ratio.TokenRatioBootstrap().estimate(ta, tb).ex
    out[f"dex_{int(nivel * 1000)}"] = {"diff": e.diff_pp, "low": e.low_pp, "high": e.high_pp}
Path(__file__).with_suffix(".json").write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print(json.dumps(out, ensure_ascii=False, indent=1))
