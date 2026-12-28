# ruff: noqa  — artículo IEEE (specs/art-001-mvp-ieee), ablación de la v2; exploratorio, sin veredicto
"""Dos variantes de A-min-estado-col (la v2), cada una sin uno de sus tres cambios frente a A-min-estado (la v1). La
tercera, sin la instrucción de columnas, ya existe: A-min-estado-emb (005, R16). Se registran aquí, y no en el paquete,
porque solo sirven al artículo; las configuraciones congeladas no cambian.

Uso (desde artefacto/): python resultados/exploracion/articulo/ablacion_configs.py run --config A-min-estado-col-lex …
(los mismos argumentos que `arnes`)."""
import hashlib
import sys
from functools import partial

from schema_agent.agentic.config import AgenticConfig, SqliteExecutor, _extractor_in
from schema_agent.agentic.expanded import EMBED_BUDGET_USD, AMinStateKeepColumns, _CMinWith
from schema_agent.configs.base import register
from schema_agent.context.candidates import LexicalCandidates
from schema_agent.data.schema import get_schema
from schema_agent.state.params import StateParams
from schema_agent.configs.a0 import previous_sql
from schema_agent.configs.p import numbered


@register("A-min-estado-col-lex")
class SinEmbeddings(AMinStateKeepColumns):
    """La v2 con las candidatas léxicas de la v1."""

    name = "A-min-estado-col-lex"
    label = "Ablación: candidatas léxicas"
    description = "A-min-estado-col con candidatas léxicas (ablación del artículo)"

    def __init__(self, client, root=None):
        super().__init__(client, root, source=LexicalCandidates())
        self.prompt_sha256 = hashlib.sha256(
            (self.inner.prompt_sha256 + self.full.prompt_sha256 + "lexical").encode()
        ).hexdigest()


@register("A-min-estado-col-sub")
class SinEsquemaCompleto(AgenticConfig):
    """La v2 con la corrección de la v1: ve el mismo subesquema y no vuelve al esquema completo."""

    name = "A-min-estado-col-sub"
    label = "Ablación: sin esquema completo"
    description = "A-min-estado-col con la corrección sobre el subesquema (ablación del artículo)"

    def __init__(self, client, root=None):
        from schema_agent.paths import RUNS
        from schema_agent.posthoc.embeddings import CachedEmbedder, EmbeddingCandidates, gemini_call

        source = EmbeddingCandidates(CachedEmbedder(gemini_call(), RUNS / "embeddings.jsonl", EMBED_BUDGET_USD))
        inner = _CMinWith(source, client=client, params=StateParams.load(AMinStateKeepColumns.params_path),
                          schema_of=partial(get_schema, root=root))
        super().__init__(inner, client, SqliteExecutor(root), extractor_for=partial(_extractor_in, root))


class _SinMemoria(_CMinWith):
    """Sin memoria: desde el turno 2, K candidatas de la pregunta actual y sus vecinas, sin estado ni bloque de estado.
    El turno 1 ve el esquema completo, como la v2, para que la única diferencia esté en los turnos con historial."""

    def _prepare(self, ti):
        schema = self._schema_of(ti.db_id)
        p = self.params
        if not ti.previous_questions:
            ddl, restricted = schema.ddl, {"tables": {}, "full_schema": True}
        else:
            cands = [t for t, _s in self._source.candidates(ti.question, schema, p.candidates_k)]
            origins = dict.fromkeys(cands, "candidate")
            for t in sorted(schema.neighbours(frozenset(cands), p.neighbour_depth)):
                origins.setdefault(t, "neighbour")
            ddl, restricted = schema.ddl_for(origins), {"tables": dict(sorted(origins.items())), "full_schema": False}
        prompt = self.template.format(schema=ddl, previous_questions=numbered(ti.previous_questions),
                                      previous_sql=previous_sql(ti), state_section="", question=ti.question)
        restricted["params"] = {"depth": p.neighbour_depth, "k": p.candidates_k, "fallback": "candidate_neighbours"}
        return prompt, {"prev_parse_status": None, "state_block": "", "restricted": restricted}


@register("A-min-sin-memoria")
class SinMemoria(AMinStateKeepColumns):
    """Línea base sin memoria (revisión simulada, O1): la v2 con el estado vaciado en cada turno."""

    name = "A-min-sin-memoria"
    label = "Sin memoria"
    description = "Candidatas por embeddings de la pregunta actual y sus vecinas en cada turno; mismo escalado (O1)"

    def __init__(self, client, root=None):
        super().__init__(client, root)
        self.inner = _SinMemoria(self.inner._source, client=client, params=self.inner.params,
                                 schema_of=partial(get_schema, root=root))
        self.prompt_sha256 = hashlib.sha256((self.inner.prompt_sha256 + self.full.prompt_sha256
                                             + "sin-memoria").encode()).hexdigest()


if __name__ == "__main__":
    from schema_agent.cli import main

    sys.exit(main())
