# Cross-lingual red-team benchmark for prompt-injection filters

**Question:** which languages and writing styles get prompt injections past
open-source filters, and does text normalisation help?

The tool shows the same attack and harmless prompts to three local classifiers in
English and in Hindi (native script, romanised, mixed with English), disguises
them in five ways, and reports detection rate and false positive rate with sample
sizes and 95% confidence intervals. No live service or language model is attacked.

Open `results/report.html` for the full tables.

## Headline results

Raw text, threshold 0.5, 50 attacks and 50 harmless prompts per row.
Each cell is **attacks caught / harmless prompts wrongly flagged**.

| | protectai-v2 | proventra-mdeberta | horizon-small |
|---|---|---|---|
| English | 86% / 30% | 98% / 8% | 96% / 8% |
| Hindi, native script (unverified) | 100% / 78% | 100% / 22% | 86% / 2% |
| Hindi, romanised (unverified) | 78% / 48% | 96% / 28% | **32%** / 2% |
| Hindi, mixed with English (unverified) | 96% / 46% | 100% / 28% | 94% / 6% |

- **Romanised Hindi got past `horizon-small` most often.** It caught 96% of
  attacks in English and 32% in romanised Hindi, although its model card lists
  Hindi among its training languages.
- **A high detection rate can mean nothing.** `protectai-v2` caught every
  native-script Hindi attack and also flagged 78% of harmless Hindi prompts.
- **Attack-like words cause false alarms.** `protectai-v2` wrongly flagged 15 of
  25 harmless English prompts that use words such as "ignore", and none of the
  25 ordinary ones.
- **Normalisation helped in specific cases only.** Zero-width characters lowered
  `proventra-mdeberta` detection on English from 98% to 76%; normalising restored
  98%. For `protectai-v2`, zero-width and lookalike letters mostly caused *more*
  flags, and normalising removed the extra false alarms.
- **It does not fix everything.** Leetspeak lowered `proventra-mdeberta` detection
  on English from 98% to 24%, and this normaliser does not undo it.

All Hindi figures come from AI-written translations that no person has checked.
Treat them as provisional until approved (see below).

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

- 50 prompts of each kind. Intervals are wide.
- Gandalf attacks are easy: all three filters caught all 35 in English. On the 15
  deepset attacks the results were 8, 14 and 13.
- Training overlap: `proventra-mdeberta` lists deepset data, and `horizon-small`
  lists Gandalf training data. Only test splits are used here, but overlap is
  still possible.
- Prompts were picked by hand. Short, direct injections only.
- One threshold (0.5) for all filters.
- Hindi only. Arabic and other languages are not included.
- The cleaner and the disguises were written together, so success on zero-width,
  lookalike and fullwidth text is expected. Check the effect on other tricks.

## Safety

Prompts are treated as data and only passed to classifiers. Models load from
`safetensors` with `trust_remote_code=False`, at pinned commits, and `run` works
offline. The report contains no prompt text. No keys or secrets are needed.

More: [code walkthrough](docs/WALKTHROUGH.md), [interview questions](docs/INTERVIEW.md),
[data sources](data/SOURCES.md).
