# ruff: noqa  — artículo IEEE (specs/art-001-mvp-ieee/research.md, «Ablación de la v2»); exploratorio, sin veredicto
"""Uso: python ablacion.py  (desde artefacto/). La v2 y sus tres variantes sin un cambio, con 100 tablas en la muestra de
ajuste: cada una frente al agente sin estado y cada variante frente a la v2. Escribe ablacion.json, solo con agregados."""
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
ref = RunStore(V2, RUNS).read_run()


def nueva(config):
    """La única ejecución completa de la variante, con la misma muestra, modelo y parámetros que la v2."""
    ok = []
    for d in sorted(RUNS.glob(f"*_{config}_train_s2026")):
        r = json.loads((d / "run.json").read_text())
        assert r["sample"]["sha256"] == ref.sample["sha256"] and r["model_version"] == ref.model_version, d.name
        assert r["data"]["level"] == "n100" and r["params_sha256"] == ref.params_sha256, d.name
        if r["state"] == "completed":
            ok.append(d.name)
    assert len(ok) == 1, (config, ok)
    return ok[0]


runs = {
    "v2": V2,
    "sin_columnas": "20261203-201715_A-min-estado-emb_train_s2026",
    "sin_embeddings": nueva("A-min-estado-col-lex"),
    "sin_esquema_completo": nueva("A-min-estado-col-sub"),
}
schema_of = partial(get_schema, root=data_root("n100"))
turnos = {k: RunStore(r, RUNS).read_turns() for k, r in {"agente": AGENTE, **runs}.items()}
tok = lambda ts: sum(c.input_tokens for t in ts for c in t.output.llm_calls) / len(ts)
boot = lambda a, b: TokenRatioBootstrap().estimate(turnos[a], turnos[b]).to_dict()
out = {"exploratorio": True, "muestra": ref.sample["path"], "nivel": "n100", "agente": AGENTE,
       "tokens_agente": tok(turnos["agente"]), "variantes": {}}
for k, run in runs.items():
    out["variantes"][k] = {
        "run": run, "tokens": tok(turnos[k]), "usd": RunStore(run, RUNS).read_run().spent_usd,
        "recuerdo_pct": table_recall_from_records(turnos[k], schema_of).pct,
        "frente_agente": boot("agente", k),
        "frente_v2": None if k == "v2" else boot("v2", k),
    }
Path(__file__).with_suffix(".json").write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
for k, v in out["variantes"].items():
    print(k, round(v["tokens"]), round(v["recuerdo_pct"], 1), round(v["usd"], 3))
    for c in ("frente_agente", "frente_v2"):
        if b := v[c]:
            e = b["ex"]
            print(f"   {c}: razón {b['ratio']:.3f} [{b['ratio_low']:.3f}; {b['ratio_high']:.3f}] · "
                  f"ΔEX {e['diff_pp']:+.2f} [{e['low_pp']:+.2f}; {e['high_pp']:+.2f}]")
