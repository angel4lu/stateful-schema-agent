# ruff: noqa  — artículo IEEE (specs/art-001-mvp-ieee), figura de escala; exploratorio, sin veredicto
"""Uso: python escala_v2.py  (desde artefacto/). A-min frente a A-min-estado-col con 20, 50 y 100 tablas en la muestra de
ajuste (225 diálogos). Mismo bootstrap pareado por diálogo que las pruebas (10 000 remuestras, semilla 2026).
Escribe escala_v2.json, solo con agregados."""
import json
from functools import partial
from pathlib import Path

from schema_agent.data.schema import get_schema
from schema_agent.factorial.report import state_provenance
from schema_agent.gate.tuning import table_recall_from_records
from schema_agent.paths import ARTEFACTO, RUNS
from schema_agent.runlog.store import RunStore
from schema_agent.scale.levels import data_root
from schema_agent.scale.ratio import TokenRatioBootstrap
from schema_agent.state.params import StateParams

N100 = "20261203-234615_A-min-estado-col_train_s2026"
params = StateParams.load(ARTEFACTO / "config" / "estado_col.toml")
ref = RunStore(N100, RUNS).read_run()


def run_v2(nivel):
    """La ejecución completa de A-min-estado-col en el nivel con la misma muestra, modelo, prompt y parámetros que n100."""
    ok = []
    for d in sorted(RUNS.glob("*_A-min-estado-col_train_s2026")):
        r = json.loads((d / "run.json").read_text())
        if (r["data"] or {}).get("level") == nivel and r["sample"]["sha256"] == ref.sample["sha256"] and r["model"] == ref.model:
            assert r["state"] == "completed" and r["model_version"] == ref.model_version, d.name
            assert r["prompt_sha256"] == ref.prompt_sha256 and r["params_sha256"] == ref.params_sha256, d.name
            ok.append(d.name)
    assert len(ok) == 1, (nivel, ok)
    return ok[0]


out = {"exploratorio": True, "muestra": ref.sample["path"], "niveles": {}}
for nivel in ("n20", "n50", "n100"):
    inf = json.loads((ARTEFACTO / f"resultados/escala/{nivel}_s2_tuning_s2026_n225_gemini-2.5-flash-lite/informe.json").read_text())
    ra, rb = inf["runs"]["A-min"], run_v2(nivel)
    a, b = RunStore(ra, RUNS).read_turns(), RunStore(rb, RUNS).read_turns()
    schema_of = partial(get_schema, root=data_root(nivel))
    tok = lambda ts: sum(c.input_tokens for t in ts for c in t.output.llm_calls) / len(ts)
    out["niveles"][nivel] = {
        "a": ra, "b": rb, "turnos": len(b), "tokens_a": tok(a), "tokens_b": tok(b),
        "bootstrap": TokenRatioBootstrap().estimate(a, b).to_dict(),
        "recuerdo_pct": table_recall_from_records(b, schema_of).pct,
        "procedencia_pct": state_provenance(b, schema_of, params.theta)["pct"],
        "turno1_pct": 100 * sum(c.input_tokens for t in b if t.turn == 1 for c in t.output.llm_calls) / (tok(b) * len(b)),
        "escalados_pct": 100 * sum("escalated" in t.output.details["agentic"] for t in b) / len(b),
        "usd": RunStore(rb, RUNS).read_run().spent_usd,
    }
Path(__file__).with_suffix(".json").write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
for n, v in out["niveles"].items():
    print(n, {k: (round(x, 3) if isinstance(x, float) else x) for k, x in v.items() if k != "bootstrap"}, v["bootstrap"])
