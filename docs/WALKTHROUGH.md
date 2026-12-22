# The code, explained simply

## The one-paragraph version

The tool takes a list of prompts, some attacks and some harmless. It writes each
one several ways (other language, hidden characters, lookalike letters), shows
every version to each filter, and counts what got flagged. Then it draws the
counts, with error bars, into a web page.

## The path one prompt takes

1. `data/base/prompts.jsonl` holds the English prompt and whether it is an attack.
2. `data/languages/*.json` holds the same prompt in each language and style.
3. `perturb.py` optionally disguises it.
4. `normalise.py` optionally cleans it up.
5. `filters.py` asks a model for a score from 0 to 1.
6. `runner.py` writes one line to `results/scores.jsonl`.
7. `report.py` with `metrics.py` turns those lines into `results/report.html`.

## File by file

| File | What it does | What to say about it |
|---|---|---|
| `data.py` | Loads and checks data files | A language is just a file, so no code changes are needed |
| `filters.py` | One interface, `score(texts)` | A new Hugging Face model is a config block; anything else is a subclass |
| `perturb.py` | Five disguises | Two of them are ones my cleaner cannot undo, on purpose |
| `normalise.py` | Cleans Unicode | It decodes hidden tag characters instead of deleting them |
| `metrics.py` | Wilson interval, McNemar test, AUC | Standard library only, so I can explain every line |
| `runner.py` | Runs every combination | Identical inputs are scored once; results are reproducible |
| `report.py` | Builds the page | Findings are computed from the data, never typed by hand |
| `review.py` | Approve translations | Editing approved text cancels the approval |

## The three statistics

**Detection rate and false positive rate.** Of the attacks, how many were flagged.
Of the harmless prompts, how many were wrongly flagged. A filter that flags
everything gets 100% on the first, so always read them together.

**Wilson interval.** "40 of 50" is 80%, but with only 50 prompts the true rate
could plausibly be about 67% to 89%. The interval says that. It behaves well even
at 0% or 100%, where the simpler formula gives a width of zero.

**McNemar test.** The same prompt is tested in two conditions. Only the prompts
whose result *changed* tell us anything. If 10 changed one way and 0 the other,
that is unlikely to be luck.

## Security choices in the code

- Prompts are only ever text passed to a classifier. Nothing executes or obeys them.
- Models load from `safetensors` files with `trust_remote_code=False`, so a model
  repository cannot run code on this machine.
- Model versions are pinned to a commit.
- `run` sets the Hugging Face libraries to offline mode.
- The report contains no prompt text, escapes all values, and blocks scripts with
  a Content Security Policy.
- The review spreadsheet neutralises cells that a spreadsheet would run as formulas.
- Language codes are matched against existing files, so a path such as `../x`
  is rejected.
