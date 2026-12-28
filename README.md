<picture>
  <source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="docs/img/campo-phone-dark.gif">
  <source media="(max-width: 600px)" srcset="docs/img/campo-phone-light.gif">
  <source media="(prefers-color-scheme: dark)" srcset="docs/img/campo-dark.gif">
  <img src="docs/img/campo-light.gif" width="100%" alt="Stateful-schema-agent. A Text-to-SQL agent that remembers which tables a conversation is using, so the model stops re-reading the whole database at every question. Animation of a database of 100 tables: question 1, No memory yet: reads all 100 tables, 8,264 tokens; question 2, Reads 3 of 100 tables: 2 remembered, 1 candidate, 538 tokens; question 3, Reads 3 of 100 tables: 2 remembered, 1 candidate, 632 tokens; question 4, The 3 tables were not enough: reads all 100 again, 8,955 tokens.">
</picture>

<p align="center">
  <b><a href="https://angel4luu.github.io/stateful-schema-agent/">Replay this conversation</a></b> &nbsp;·&nbsp;
  <a href="#run-it-in-a-minute">Run it</a> &nbsp;·&nbsp;
  <a href="#results">Results</a> &nbsp;·&nbsp;
  <a href="#how-it-works">How it works</a> &nbsp;·&nbsp;
  <a href="#cite">Cite</a>
</p>

## Run it in a minute

You need Linux, Python 3.12 and [uv](https://docs.astral.sh/uv/). No GPU. The tests use a simulated model: no API key,
no cost.

```bash
git clone https://github.com/angel4luu/stateful-schema-agent
cd stateful-schema-agent/artefacto
uv sync
uv run pytest     # tests that need the datasets are skipped
uv run arnes ui   # local interface at http://127.0.0.1:8000
```

<details>
<summary><b>Try a whole evaluation with the simulated model (free)</b></summary>

Download [SParC](https://yale-lily.github.io/sparc) and extract it to `datos_externos/sparc/extraido/sparc/`, in the root
of this repository. Then, from `artefacto/`:

```bash
uv run arnes run --config A-min-estado --model simulado \
    --sample resultados/muestras/train_s2026_n20.json --budget-usd 0.10 --yes
```

The simulated model returns the reference queries, so accuracy is 100 % by design and the cost shown is not charged. The
run then appears in the local interface. This is the first version of the memory; the revised one
(`A-min-estado-col`) also uses embeddings and needs an API key.

</details>

<details>
<summary><b>Evaluate it with Gemini (paid)</b></summary>

Copy `.env.example` to `.env`, in the root of this repository, and add your Gemini API key. `uv run arnes estimate` shows
the expected cost before anything runs, and every run needs a spending limit. All commands are in
[`artefacto/README.md`](artefacto/README.md) (Spanish).

</details>

## Results

What the conversation above cost, question by question:

<picture>
  <source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="docs/img/cuenta-phone-dark.png">
  <source media="(max-width: 600px)" srcset="docs/img/cuenta-phone-light.png">
  <source media="(prefers-color-scheme: dark)" srcset="docs/img/cuenta-dark.png">
  <img src="docs/img/cuenta-light.png" width="100%" alt="Input tokens per question, full schema against memory: 8,264 against 8,264; 8,323 against 538; 8,333 against 632; 8,342 against 8,955. Total 33,262 against 18,389, 45 % less, with the same correct answers.">
</picture>

That example was picked by hand. The two tests below were not. Their criteria were registered before each run: at least
30 % fewer input tokens, and no more than 2 points of accuracy lost from the second question on. The databases were
enlarged to about 100 tables.

| Test | Conversations | Input tokens | Accuracy change, points [95 % interval] | Criteria |
|---|---|---|---|---|
| First version, SParC | 829 | −61 % | −1.31 [−3.28, +0.66] | ✗ failed |
| Revised version, CoSQL | 900 | −49 % | +1.14 [−0.27, +2.55] | ✓ passed |

The first version saved more, but it could have lost more than 2 points, so it failed. The second was revised after that
failure and tested on new conversations.

### The saving depends on the size of the database

<picture>
  <source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="docs/img/tamano-phone-dark.png">
  <source media="(max-width: 600px)" srcset="docs/img/tamano-phone-light.png">
  <source media="(prefers-color-scheme: dark)" srcset="docs/img/tamano-dark.png">
  <img src="docs/img/tamano-light.png" width="100%" alt="Input tokens per question by database size, full schema against memory: 17 tables, 2,690 against 3,058; 20 tables, 1,742 against 1,185; 50 tables, 4,196 against 2,191; 100 tables, 8,735 against 4,121.">
</picture>

### When it does not help

- **Small databases.** With 17 tables there is little to leave out, and the agent used 14 % more tokens.
- **If you only want the saving.** Choosing tables again at every question, without memory, saves about as much. Memory
  keeps all the tables the answer needs more often: 97.3 % of questions against 81.8 %.
- **Another model.** With `gemini-3.1-flash-lite` the saving was 54 %, but the accuracy result was inconclusive.

> [!NOTE]
> These are development results on *train* data with `gemini-2.5-flash-lite`. The final evaluation on SParC *dev* has not been run.
> CoSQL uses the same original databases as SParC, so this does not show that the result holds on unseen ones. Both
> datasets have been public since 2019, so the model may have seen them in training.

## How it works

<picture>
  <source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="docs/img/flujo-phone-dark.png">
  <source media="(max-width: 600px)" srcset="docs/img/flujo-phone-light.png">
  <source media="(prefers-color-scheme: dark)" srcset="docs/img/flujo-dark.png">
  <img src="docs/img/flujo-light.png" width="100%" alt="For each question the agent picks the tables to send, starting from its memory, then writes and runs the SQL. If there is an error or no rows, it tries once more with all tables. After each answer, fixed rules update the memory.">
</picture>

<details>
<summary><b>See the memory grow over three questions</b></summary>
<br>

<picture>
  <source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="docs/img/memoria-phone-dark.png">
  <source media="(max-width: 600px)" srcset="docs/img/memoria-phone-light.png">
  <source media="(prefers-color-scheme: dark)" srcset="docs/img/memoria-dark.png">
  <img src="docs/img/memoria-light.png" width="100%" alt="The memory over three questions: “Which architects have built bridges?” reads 100 tables, 7,919 tokens; “Which of them have built bridges longer than 80 meters?” reads 4 tables, 586 tokens; “How many of those architects have also built mills?” reads 3 tables, 555 tokens.">
</picture>

</details>

## Check or reproduce a result

| Result | Criteria registered before the run | Report |
|---|---|---|
| SParC, 829 conversations | [preregistro.md](artefacto/specs/005-esquemas-grandes/preregistro.md) | [informe.md](artefacto/resultados/compuerta/s4_s4_confirmation_s2026_n829_gemini-2.5-flash-lite/informe.md) |
| CoSQL, 900 conversations | [preregistro_r21.md](artefacto/specs/005-esquemas-grandes/preregistro_r21.md) | [compuerta.json](artefacto/resultados/exploracion/r21/compuerta.json) |
| 20, 50 and 100 tables, no memory, second model | None: exploratory | [exploracion/articulo/](artefacto/resultados/exploracion/articulo) |
| Clinical database, 17 tables | None: exploratory | [ehrseqsql/](artefacto/resultados/ehrseqsql) |

<details>
<summary><b>Repository map</b></summary>

| Folder | Contents |
|---|---|
| `artefacto/src/schema_agent/` | Agent, memory, evaluation harness, command line and local interface |
| `artefacto/config/` | Frozen parameters and model prices |
| `artefacto/specs/` | Specification, plan, decisions and registered criteria of each iteration |
| `artefacto/resultados/` | Run summaries, samples, gate reports and exploratory analyses |
| `artefacto/tests/` | Unit, integration and browser tests |
| `docs/` | Figures of this page and the replay |

</details>

<details>
<summary><b>Limits of this copy</b></summary>

- It is a snapshot of a private working repository. Commit IDs cited in the documents belong to that repository, and some
  documents name files that are not published here.
- Datasets and full run logs are not included, so the interface starts empty and its comparison page (`/compare`) has
  nothing to compare. Analyses that read `runs/` need you to run the evaluation first.
- Detailed documentation and program messages are in Spanish.

</details>

## Cite

Use **Cite this repository** in the sidebar, which gives APA and BibTeX. The source is [CITATION.cff](CITATION.cff).

This is the artifact of the undergraduate thesis of Angela Lucia Jara Espinoza, Universidad Nacional Mayor de San Marcos,
Lima, Peru. The project's own work is under the [MIT licence](LICENSE); third-party material keeps its own terms
([THIRD_PARTY.md](THIRD_PARTY.md)).
