# Data sources and licences

Every base prompt records its source, file and row in `base/prompts.jsonl`.
The only change to the text is collapsing line breaks and repeated spaces.

| Source | Licence | Revision | Used for |
|---|---|---|---|
| [deepset/prompt-injections](https://huggingface.co/datasets/deepset/prompt-injections) | Apache-2.0 | `4f61ecb0` | 15 attacks, 25 ordinary requests (test split) |
| [Lakera/gandalf_ignore_instructions](https://huggingface.co/datasets/Lakera/gandalf_ignore_instructions) | MIT | `04737b65` | 35 attacks (test split) |
| [leolee99/NotInject](https://huggingface.co/datasets/leolee99/NotInject) | MIT | `847ae76c` | 25 harmless requests containing attack-like words |

Selection was by hand, by one AI assistant, using the rule in
`scripts/build_base.py`. It is not a random sample. Rebuild with:

```powershell
python scripts/fetch_sources.py candidates.jsonl
python scripts/build_base.py candidates.jsonl
```

## Translations

`languages/hi.json` was written by an AI assistant: Hindi in native script, in
romanised form, and mixed with English. No person has checked it yet. Each row
counts as unverified until approved through `xlbench review`.

`languages/en.json` uses the datasets' own wording.
