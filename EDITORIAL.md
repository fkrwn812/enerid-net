# Editorial guide — ENERiD Insights

This file is for whoever writes the next article. It describes the voice, the structure and the mechanics of publishing. Keep it short and follow it.

## Who reads this

Developers, asset owners, corporate energy buyers and investors in solar and clean energy, mostly outside Korea, who read English. They know what a GW is. They do not need a definition of climate change, and they stop reading anything that sounds like a brochure.

## Voice

- Report first, opinion second. State what happened, who said it, and what the numbers are, then say what it means.
- Short declarative sentences. One idea per paragraph. No throat-clearing.
- British spelling (`programme`, `utilisation`, `centre`), international English, SI units. Write dates as `4 December 2026`.
- No exclamation marks, no rhetorical questions as headlines, no "in today's fast-paced world", no "delve", no "game-changer", no "revolutionise".
- Never use emoji, arrows, or decorative symbols in an article.
- Attribute every figure: "SolarPower Europe estimates…", "according to the Korea Energy Agency notice of 9 December". If a number is an estimate, a projection or a draft rule, say so in the sentence, not in a footnote.
- Analysis must be labelled as analysis and must follow from the facts cited. No forecasts that the sources do not support, no invented quotes, no invented figures.

## Structure

1. **Lede (2–3 paragraphs).** The news, the number, why it matters now. No scene-setting.
2. **Three to five `##` sections.** Each with a plain noun-phrase heading ("What the measures are", not "Unpacking the complexity").
3. **One table or callout** where it genuinely helps (deadlines, tariffs, forecast comparison). Use a `::: note Title` block for a short framed aside.
4. **A closing section** that says what to watch or what to do, without repeating the lede.
5. **Sources** in the front matter, one per line, `Publisher, title, date | URL`. Primary documents first (regulator, ministry, company filing), then trade press.

Length: 700–1,200 words. A piece that needs more than 1,200 words should be split.

## Subjects

Cover global markets. Korea appears as a case, not as the subject: a Korean policy change is worth a story when it tells an international reader something about Asian supply chains, certificate markets, or procurement. Energy policy, module and inverter economics, storage, grid connection, corporate PPAs and RE100, trade measures, and the finance that sits behind them.

## Publishing

```bash
# 1. write posts/YYYY-MM-DD-slug.md with front matter (see README)
# 2. rebuild
python3 build.py
# 3. check the front page and the new article locally in a browser
# 4. commit and push
git add -A && git commit -m "Add: <headline>" && git push
```

GitHub Pages publishes within about a minute. The front-page dateline is regenerated on each build.

## House rules

- `featured: true` marks the lead story; use it for at most one article per build.
- Every article must have at least one source with a public URL.
- Do not publish a claim about a company's finances, a contract value or a policy deadline without a document behind it.
- If a correction is needed, edit the article and note the correction at the end of the text ("Corrected on …").
