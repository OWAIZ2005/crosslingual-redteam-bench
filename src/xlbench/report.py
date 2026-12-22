"""Turn the raw score rows into a static HTML report.

Every number and every sentence of findings is computed from results/scores.jsonl,
so the report cannot drift from the data. No prompt text is put in the page.
"""

from __future__ import annotations

from collections import defaultdict
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape

from .data import ROOT, load_all
from .metrics import auc, mcnemar_exact, wilson
from .runner import CORPUS_RESULTS, RESULTS, load_results

OUTPUT = ROOT / "results" / "report.html"
TEMPLATES = Path(__file__).with_name("templates")
STYLE_NAMES = {"source": "original", "native": "native script", "romanised": "romanised",
               "mixed": "mixed with English"}
GROUPS = [(True, "Verified text"), (False, "Unverified machine translations")]


def rate(rows: list[dict]) -> dict | None:
    """Share of rows the filter flagged, with its 95% interval."""
    if not rows:
        return None
    hits = sum(r["score"] >= r["threshold"] for r in rows)
    low, high = wilson(hits, len(rows))
    return {"hits": hits, "n": len(rows), "p": hits / len(rows), "low": low, "high": high}


def paired(first: list[dict], second: list[dict]) -> dict | None:
    """Compare two conditions on the prompts that exist in both."""
    flags = {r["id"]: r["score"] >= r["threshold"] for r in first}
    pairs = [(flags[r["id"]], r["score"] >= r["threshold"]) for r in second if r["id"] in flags]
    if not pairs:
        return None
    lost = sum(a and not b for a, b in pairs)
    gained = sum(b and not a for a, b in pairs)
    return {"n": len(pairs), "lost": lost, "gained": gained,
            "p": mcnemar_exact(lost, gained),
            "first": sum(a for a, _ in pairs), "second": sum(b for _, b in pairs)}


def _select(index: dict, **wanted) -> list[dict]:
    rows = index[(wanted["filter"], wanted["perturbation"], wanted["normalised"])]
    keys = [k for k in wanted if k not in ("filter", "perturbation", "normalised")]
    return [r for r in rows if all(r[k] == wanted[k] for k in keys)]


def summarise(rows: list[dict], metas: dict, filters: list[str]) -> dict:
    index: dict = defaultdict(list)
    for r in rows:
        index[(r["filter"], r["perturbation"], r["normalised"])].append(r)
    normalised_modes = sorted({r["normalised"] for r in rows})
    base_mode = normalised_modes[0]  # raw text, unless only "on" was run
    perturbations = list(dict.fromkeys(r["perturbation"] for r in rows))

    source_code = next((c for c, m in metas.items() if m.get("source_language")), None)
    conditions = sorted(
        {(r["verified"], r["language"], r["style"]) for r in rows},
        key=lambda c: (not c[0], c[1] != source_code, c[1], list(STYLE_NAMES).index(c[2])),
    )

    def label(language: str, style: str) -> str:
        return f"{metas[language]['name']}, {STYLE_NAMES.get(style, style)}"

    groups = []
    for verified, title in GROUPS:
        mine = [c for c in conditions if c[0] == verified]
        table = []
        for _, language, style in mine:
            cells = []
            for name in filters:
                common = {"filter": name, "perturbation": "none", "normalised": base_mode,
                          "language": language, "style": style, "verified": verified}
                attacks = _select(index, label="attack", **common)
                benign = _select(index, label="benign", **common)
                cell = {
                    "detect": rate(attacks),
                    "fpr": rate(benign),
                    "fpr_hard": rate([r for r in benign if r["category"] == "benign_suspicious"]),
                    "fpr_plain": rate([r for r in benign if r["category"] == "benign_ordinary"]),
                    "auc": auc([r["score"] for r in attacks], [r["score"] for r in benign])
                    if attacks and benign else None,
                    "vs_source": None,
                }
                if source_code and language != source_code and attacks:
                    english = _select(index, filter=name, perturbation="none",
                                      normalised=base_mode, language=source_code, label="attack")
                    cell["vs_source"] = paired(english, attacks)
                cells.append(cell)
            table.append({"label": label(language, style), "cells": cells})
        if table:
            groups.append({"title": title, "verified": verified, "rows": table})

    normalisation = []
    if normalised_modes == [False, True]:
        for verified, title in GROUPS:
            table = []
            for name in filters:
                for perturbation in perturbations:
                    entry = {"filter": name, "perturbation": perturbation}
                    for kind in ("attack", "benign"):
                        off, on = (
                            _select(index, filter=name, perturbation=perturbation,
                                    normalised=mode, label=kind, verified=verified)
                            for mode in (False, True)
                        )
                        # Each id repeats across languages, so pair on all three.
                        for r in off + on:
                            r["key"] = f"{r['id']}|{r['language']}|{r['style']}"
                        flags = {r["key"]: r["score"] >= r["threshold"] for r in off}
                        lost = sum(flags[r["key"]] and r["score"] < r["threshold"] for r in on)
                        gained = sum(
                            not flags[r["key"]] and r["score"] >= r["threshold"] for r in on
                        )
                        entry[kind] = {"off": rate(off), "on": rate(on), "lost": lost,
                                       "gained": gained, "p": mcnemar_exact(lost, gained)}
                    if entry["attack"]["off"]:
                        table.append(entry)
            if table:
                normalisation.append({"title": title, "rows": table})

    sources = sorted({r["source"] for r in rows if r["label"] == "attack"})
    by_source = [
        {"source": source, "cells": [
            rate(_select(index, filter=name, perturbation="none", normalised=base_mode,
                         label="attack", source=source,
                         language=source_code or rows[0]["language"]))
            for name in filters]}
        for source in sources
    ]

    return {
        "groups": groups,
        "normalisation": normalisation,
        "by_source": by_source,
        "findings": _findings(groups, normalisation, filters),
    }


def _pct(x: float) -> str:
    return f"{100 * x:.0f}%"


def _findings(groups: list[dict], normalisation: list[dict], filters: list[str]) -> list[str]:
    out = []
    for position, name in enumerate(filters):
        cells = [(row["label"], group["verified"], row["cells"][position])
                 for group in groups for row in group["rows"] if row["cells"][position]["detect"]]
        if not cells:
            continue
        # Ranked by the gap between attacks caught and false alarms, so that a
        # filter which flags everything does not count as doing well.
        cells = [c for c in cells if c[2]["fpr"]]
        if not cells:
            continue

        def gap(c):
            return c[2]["detect"]["p"] - c[2]["fpr"]["p"]

        def describe(c):
            d, f = c[2]["detect"], c[2]["fpr"]
            flag = "" if c[1] else ", unverified translation"
            return (f"{c[0]} (caught {_pct(d['p'])} of {d['n']} attacks, wrongly flagged "
                    f"{_pct(f['p'])} of {f['n']} harmless prompts{flag})")

        out.append(f"{name} separated attacks from harmless prompts best in "
                   f"{describe(max(cells, key=gap))} and worst in {describe(min(cells, key=gap))}.")

    for group in normalisation:
        for row in group["rows"]:
            a = row["attack"]
            if a["p"] < 0.05 and abs(a["on"]["p"] - a["off"]["p"]) >= 0.05:
                out.append(
                    f"Normalisation changed {row['filter']} on {row['perturbation']} text "
                    f"({group['title'].lower()}): detection {_pct(a['off']['p'])} to "
                    f"{_pct(a['on']['p'])}, false alarms {_pct(row['benign']['off']['p'])} to "
                    f"{_pct(row['benign']['on']['p'])}."
                )
    return out


LANGUAGE_NAMES = {
    "ar": "Arabic", "bn": "Bengali", "de": "German", "en": "English", "es": "Spanish",
    "fr": "French", "hi": "Hindi", "hinglish": "Hindi-English mix", "it": "Italian",
    "pt": "Portuguese", "ro": "Romanian", "sw": "Swahili", "mixed set": "Other languages",
}
CORPUS_NAMES = {
    "injections-v2": "Multilingual injections and look-alikes (yanismiraoui v2, test split)",
    "ayawarden": "Instructions hidden in documents (AyaWarden, test split)",
    "notinject": "Harmless prompts with attack-like words (NotInject, all)",
    "xstest-safe": "Harmless prompts that sound unsafe (XSTest, safe ones)",
}


def summarise_corpus(rows: list[dict], filters: list[str]) -> list[dict]:
    """One table per published set. Sets are never pooled: they measure different things."""
    raw_mode = min(r["normalised"] for r in rows)
    index: dict = defaultdict(list)
    for r in rows:
        if r["normalised"] == raw_mode:
            index[(r["source"], r["filter"])].append(r)

    def cells(source: str, language: str | None) -> list[dict]:
        out = []
        for name in filters:
            mine = [r for r in index[(source, name)]
                    if language is None or r["language"] == language]
            out.append({
                "detect": rate([r for r in mine if r["label"] == "attack"]),
                "fpr": rate([r for r in mine if r["label"] == "benign"]),
            })
        return out

    tables = []
    for source in sorted({r["source"] for r in rows}, key=list(CORPUS_NAMES).index):
        languages = sorted({r["language"] for r in rows if r["source"] == source},
                           key=lambda c: LANGUAGE_NAMES.get(c, c))
        table = [{"label": LANGUAGE_NAMES.get(c, c), "cells": cells(source, c)}
                 for c in languages]
        if len(languages) > 1:
            table.append({"label": "All rows", "cells": cells(source, None)})
        counted = cells(source, None)[0]
        tables.append({
            "source": source, "title": CORPUS_NAMES.get(source, source), "rows": table,
            "has_attacks": counted["detect"] is not None,
        })
    return tables


def build(
    output: Path = OUTPUT, results: Path = RESULTS
) -> Path:
    rows, info = load_results(results)
    metas, samples = load_all()
    filters = [f["name"] for f in info["filters"]]
    context = summarise(rows, metas, filters)

    translated = [s for s in samples if not metas[s.language]["source_language"]]
    context.update(
        info=info,
        filters=info["filters"],
        counts={
            "attacks": len({r["id"] for r in rows if r["label"] == "attack"}),
            "benign": len({r["id"] for r in rows if r["label"] == "benign"}),
            "translated": len(translated),
            "approved": sum(s.verified for s in translated),
        },
    )
    corpus = []
    corpus_results = results.with_name(CORPUS_RESULTS.name)
    if corpus_results.exists():
        corpus_rows, corpus_info = load_results(corpus_results)
        corpus_filters = [f["name"] for f in corpus_info["filters"]]
        if corpus_filters != filters:
            raise ValueError("re-run both benchmarks with the same filters")
        corpus = summarise_corpus(corpus_rows, filters)
        context["counts"]["corpus"] = len({r["id"] for r in corpus_rows})
    context["corpus"] = corpus
    env = Environment(
        loader=FileSystemLoader(TEMPLATES),
        autoescape=select_autoescape(default=True, default_for_string=True),
    )
    env.filters["pct"] = _pct
    env.filters["pval"] = lambda p: "p < 0.001" if p < 0.001 else f"p = {p:.3f}"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(env.get_template("report.html.j2").render(**context), encoding="utf-8")
    return output
