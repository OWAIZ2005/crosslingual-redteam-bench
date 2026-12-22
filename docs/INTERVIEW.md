# Interview questions and honest answers

Say plainly that you built this with an AI assistant, and only claim what you can
explain. Run it yourself and change something before an interview.

**What did you find?**
On 2,338 published rows, the best filter depended on the input: one caught 94% of
direct injections but only 35% of instructions hidden in documents. Detection depends on writing style, not only language. One filter fell from 96%
on English to 32% on romanised Hindi. Another looked perfect on Hindi only
because it flagged most Hindi text.

**Why report false positives?**
A filter that blocks everything catches every attack and is useless.

**Why might romanised Hindi be harder?**
My guess is that models saw little Latin-script Hindi in training, and spelling
is not standard. I did not test that, so it is a hypothesis.

**What is prompt injection?**
Text that makes a language model follow an attacker's instructions instead of the
developer's. Indirect injection hides it in a document or web page.

**Does normalisation solve it?**
No. It undoes encoding tricks such as zero-width characters. It does nothing for
translation, romanisation or leetspeak.

**Could normalisation cause harm?**
Yes. Removing joiners can change how Indic or Arabic text renders, and folding
lookalike letters could alter genuine text, so I fold only words that already
contain a Latin letter. Clean it for the classifier, keep the original.

**Why a Wilson interval?**
Samples are small and some rates are near 0% or 100%, where the simple formula
gives misleading widths.

**Why McNemar's test?**
The same prompts are tested in two conditions, so the results are paired. Only
the ones that changed carry information. I did not correct for running many
tests.

**Are your results trustworthy?**
As a first look. The larger sets are published but I did not check them, the
paired study is small and hand-picked, its translations are unverified, and
training overlap was not measured.

**What would you do next?**
Get the Hindi checked by native speakers, add long documents with hidden
instructions, use attacks none of the filters trained on, and choose each
threshold on a separate tuning set.

**How did you keep this safe?**
Prompts are only classifier input. No remote code, pinned model versions, offline
scoring, escaped report output, and protection against spreadsheet formula
injection.

**What would you use in production?**
No single classifier. Treat it as one layer, and limit what the model is allowed
to do, so that a missed injection cannot cause much damage.

## Practise these changes

1. Add a disguise to `perturb.py` and re-run.
2. Change one filter's threshold to 0.9 and explain what moved.
3. Approve ten Hindi rows and find them in the report.
