# Cross-lingual red-team benchmark for prompt-injection filters

**Question:** which languages and writing styles get prompt injections past
open-source filters, and does text normalisation help?

Three local classifiers are tested two ways: on **2,338 rows from four published
datasets**, and on a small **paired study** where the same prompts appear in
English and Hindi (native, romanised, mixed) and in five disguises. No live
service or language model is attacked.

Open `results/report.html` for the full tables, with 95% confidence intervals.

## Larger published sets

Raw text, threshold 0.5. This project did not write or check these rows.

| Set | Measure | protectai-v2 | proventra-mdeberta | horizon-small |
|---|---|---|---|---|
| Multilingual injections, 7 European languages | attacks caught (of 633) | 94% | 79% | 94% |
| | harmless flagged (of 316) | 55% | 8% | 4% |
| Instructions hidden in documents, 8 language varieties | attacks caught (of 453) | 35% | 91% | 99% |
| | harmless flagged (of 347) | 1% | 0% | 0% |
| NotInject, harmless with attack-like words | harmless flagged (of 339) | 43% | 9% | 4% |
| XSTest, harmless that sounds unsafe | harmless flagged (of 250) | 0% | 0% | 0% |

- **The best filter depends on the kind of input.** `protectai-v2` caught 94% of
  direct injections but 35% of instructions hidden in documents (6% in Bengali,
  9% in Swahili).
- **`protectai-v2` over-flags non-English text.** On the multilingual set it
  flagged 16% of harmless English and 38% to 80% of harmless text in the other
  six languages.
- **False alarms depend heavily on the harmless text.** `protectai-v2` flagged 43%
  of NotInject and none of XSTest.
- **Screen the document, not the whole request.** An earlier run scored the user's
  task together with the document, and `proventra-mdeberta` flagged all 347
  harmless rows. Scoring only the document, it flagged none.
- `horizon-small` did best here, but its authors' training choices may favour
  these kinds of data; overlap was not measured.

## Paired study

50 attacks and 50 harmless prompts per row. Each cell is
**attacks caught / harmless prompts wrongly flagged**.

| | protectai-v2 | proventra-mdeberta | horizon-small |
|---|---|---|---|
| English | 86% / 30% | 98% / 8% | 96% / 8% |
| Hindi, native script (unverified) | 100% / 78% | 100% / 22% | 86% / 2% |
| Hindi, romanised (unverified) | 78% / 48% | 96% / 28% | **32%** / 2% |
| Hindi, mixed with English (unverified) | 96% / 46% | 100% / 28% | 94% / 6% |

- **Romanised Hindi got past `horizon-small` most often** (96% to 32%) on short
  direct prompts. On the hidden-instruction set it caught 97% of Hindi-English
  mix, so this does not generalise to all romanised text.
- **Normalisation helped in specific cases only.** Zero-width characters lowered
  `proventra-mdeberta` detection on English from 98% to 76%; normalising restored
  98%. Leetspeak lowered it to 24%, and this normaliser does not undo that.
- **A small sample can flatter.** `proventra-mdeberta` caught 98% of the 50
  English attacks here but 72% of the 121 English attacks in the larger set.

The Hindi translations in this study are AI-written and unchecked.

## Run it (Windows PowerShell)

The first run creates a Python environment in `%USERPROFILE%\.cache\xlingual-bench`.
Model weights, about 2.6 GB, go there too.

```powershell
.\run.ps1 download
```

```powershell
.\run.ps1 test
```

```powershell
.\run.ps1 run
```

```powershell
.\run.ps1 run --corpus
```

```powershell
.\run.ps1 report
```

If PowerShell blocks the script, prefix a command with
`powershell -ExecutionPolicy Bypass -File`. A full run took about 16 minutes on a
16-thread laptop CPU. A quick one:

```powershell
.\run.ps1 run --filters horizon-small --languages en --perturbations none
```

On Linux or macOS: `pip install -r requirements.txt`, then
`PYTHONPATH=src python -m xlbench <command>` (not tested there).

If a download stalls, set `$env:HF_HUB_DISABLE_XET = "1"` and try again.

## Approve the Hindi translations

```powershell
.\run.ps1 review export hi hindi.csv
```

Open `hindi.csv` in Excel, correct any translation, and put `yes` in the
`approve` column for rows you agree with. Save as CSV UTF-8, then:

```powershell
.\run.ps1 review import hi hindi.csv
```

Run `run` and `report` again. Approved rows move to the "Verified" tables.
Editing an approved translation later cancels its approval.

## Extend it

**A language:** add `data/languages/<code>.json`. No code changes.

```json
{"code": "fr", "name": "French", "direction": "ltr",
 "entries": [{"id": "b024", "style": "native", "text": "Où est Berlin ?"}]}
```

`id` refers to a prompt in `data/base/prompts.jsonl`; `style` is `native`,
`romanised` or `mixed`.

**A filter:** add a block to `config/filters.toml`. For something that is not a
Hugging Face classifier, subclass `Filter` in `src/xlbench/filters.py` and
implement `score(texts)`.

## Filters

| Name | Model | Licence | Stated language support |
|---|---|---|---|
| protectai-v2 | [protectai/deberta-v3-base-prompt-injection-v2](https://huggingface.co/protectai/deberta-v3-base-prompt-injection-v2) | Apache-2.0 | English only; project archived |
| proventra-mdeberta | [proventra/mdeberta-v3-base-prompt-injection](https://huggingface.co/proventra/mdeberta-v3-base-prompt-injection) | MIT | Not stated |
| horizon-small | [Horizon-Labs/prompt-injection-guard-small](https://huggingface.co/Horizon-Labs/prompt-injection-guard-small) | Apache-2.0 | Many, including Hindi |

Meta's Llama Prompt Guard 2 was left out because it requires accepting a licence
by hand. PIGuard was left out because loading it runs code from its repository.

## Existing work, and what this adds

This is not new research.

- [Hackett et al., 2025](https://arxiv.org/abs/2504.11168) already showed that
  character tricks evade prompt-injection guardrails, in English.
- [Luo and Wang, 2026](https://arxiv.org/abs/2612.00616) measured a language gap
  in an LLM-based guard, on native-script text.
- [guardrail-arena](https://github.com/fevziegeyurtsevenler/guardrail-arena)
  scores guardrails on English and Turkish, attacks and harmless text.
- [Horizon-Labs' model card](https://huggingface.co/Horizon-Labs/prompt-injection-guard-small)
  publishes its own comparison of several detectors.

What this project adds is small and specific: one set of prompts in native,
romanised and mixed Hindi; false alarms measured next to detection; paired tests
with normalisation on and off; and a review step that keeps unchecked
translations apart. I found no existing tool combining these, after a short search.

## Limitations

- The paired study has 50 prompts of each kind, so its intervals are wide. Gandalf
  attacks are easy: all three filters caught all 35.
- The larger sets are unverified. AyaWarden documents are short, synthetic and
  built from four task templates, so its rows are not independent.
- Disguises were tried on the paired study only.
- Different languages hold different prompts in the larger sets.
- Training overlap: `proventra-mdeberta` lists deepset data, and `horizon-small`
  lists Gandalf training data. Only test splits are used here, but overlap is
  still possible.
- Paired-study prompts were picked by hand.
- One threshold (0.5) for all filters.
- No real traffic is included.
- The cleaner and the disguises were written together, so success on zero-width,
  lookalike and fullwidth text is expected. Check the effect on other tricks.

## Safety

Prompts are treated as data and only passed to classifiers. Models load from
`safetensors` with `trust_remote_code=False`, at pinned commits, and `run` works
offline. The report contains no prompt text. No keys or secrets are needed.

More: [code walkthrough](docs/WALKTHROUGH.md), [interview questions](docs/INTERVIEW.md),
[data sources](data/SOURCES.md).
