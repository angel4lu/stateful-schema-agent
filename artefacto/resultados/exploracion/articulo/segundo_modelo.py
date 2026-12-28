# ruff: noqa  — artículo IEEE (specs/art-001-mvp-ieee/research.md, «Segundo modelo»); exploratorio, sin veredicto
"""Uso: python segundo_modelo.py  (desde artefacto/). Agente sin estado frente a la v2 con gemini-3.1-flash-lite, 100 tablas,
muestra de ajuste; con el mismo bootstrap pareado de las pruebas. Escribe segundo_modelo.json, solo con agregados."""
import json
from functools import partial
from pathlib import Path

from schema_agent.data.schema import get_schema
from schema_agent.gate.tuning import table_recall_from_records
from schema_agent.paths import RUNS
from schema_agent.runlog.store import RunStore
from schema_agent.scale.levels import data_root
from schema_agent.scale.ratio import TokenRatioBootstrap

PRIMERO = {"a": "20261202-175141_A-min_train_s2026", "b": "20261203-234615_A-min-estado-col_train_s2026"}
SEGUNDO = {"a": "20261217-170200_A-min_train_s2026", "b": "20261217-170201_A-min-estado-col_train_s2026"}
ref = RunStore(PRIMERO["b"], RUNS).read_run()
schema_of = partial(get_schema, root=data_root("n100"))
out = {"exploratorio": True, "muestra": ref.sample["path"], "nivel": "n100", "modelos": {}}
for nombre, runs in (("primero", PRIMERO), ("segundo", SEGUNDO)):
    meta = {k: RunStore(r, RUNS).read_run() for k, r in runs.items()}
    for m in meta.values():
        assert m.state == "completed" and m.sample["sha256"] == ref.sample["sha256"], m.run_id
    assert meta["b"].prompt_sha256 == ref.prompt_sha256 and meta["b"].params_sha256 == ref.params_sha256
    a, b = (RunStore(runs[k], RUNS).read_turns() for k in "ab")
    tok = lambda ts: sum(c.input_tokens for t in ts for c in t.output.llm_calls) / len(ts)
    t2 = lambda ts: 100 * sum(t.ex for t in ts if t.turn > 1) / sum(t.turn > 1 for t in ts)
    out["modelos"][nombre] = {
        "modelo": meta["b"].model, "a": runs["a"], "b": runs["b"],
        "tokens_a": tok(a), "tokens_b": tok(b), "ex_a": t2(a), "ex_b": t2(b),
        "usd_a": meta["a"].spent_usd, "usd_b": meta["b"].spent_usd,
        "recuerdo_pct": table_recall_from_records(b, schema_of).pct,
        "escalados_pct": 100 * sum("escalated" in t.output.details["agentic"] for t in b) / len(b),
        "bootstrap": TokenRatioBootstrap().estimate(a, b).to_dict(),
    }
Path(__file__).with_suffix(".json").write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
for n, v in out["modelos"].items():
    b = v["bootstrap"]; e = b["ex"]
    print(n, v["modelo"], f"tok {v['tokens_a']:.0f}→{v['tokens_b']:.0f}", f"EX {v['ex_a']:.1f}→{v['ex_b']:.1f}",
          f"razón {b['ratio']:.3f} [{b['ratio_low']:.3f}; {b['ratio_high']:.3f}]",
          f"ΔEX {e['diff_pp']:+.2f} [{e['low_pp']:+.2f}; {e['high_pp']:+.2f}]",
          f"rec {v['recuerdo_pct']:.1f} esc {v['escalados_pct']:.1f} usd {v['usd_a']:.3f}/{v['usd_b']:.3f}")
