# Step Completion Reports

After completing each major step, output a status report in this format. The seven reports
match the seven workflow steps in `SKILL.md`:

```
◆ [Step Name] (step N of 7 — [context])
··································································
  [Check 1]:          √ pass
  [Check 2]:          √ pass (note if relevant)
  [Check 3]:          × fail — [reason]
  [Check 4]:          √ pass
  Criteria:           √ N/M met
  ____________________________
  Result:             PASS | FAIL | PARTIAL
```

Adapt the check names to match what the step actually validates. Use `√` for pass, `×`
for fail, and `—` to add brief context. The `Criteria` line summarizes how many of the
step's checks passed. A step is `PASS` when every check passes, `PARTIAL` when it ends
with a recorded gap, `FAIL` when a check is blocked and the run cannot continue.

## Per-step checks

### Step 1 — Gather Product/Service Information

```
◆ Gather Information (step 1 of 7 — brief inputs)
··································································
  Core inputs present:     √ pass (name, audience, problem, CTA) | × fail — asked the user
  Proof points:            √ pass | — [proof needed] markers planned
  Customer questions:      √ pass (supplied: [source]) | — none supplied; FAQ questions assumed
  ____________________________
  Result:             PASS | FAIL | PARTIAL
```

### Step 2 — Choose Copywriting Framework

```
◆ Framework Selection (step 2 of 7 — PAS | AIDA | StoryBrand)
··································································
  Framework chosen:        √ pass (framework named)
  User told:               √ pass (override offered)
  ____________________________
  Result:             PASS | FAIL | PARTIAL
```

### Step 3 — Generate Landing Page Sections

```
◆ Generate Sections (step 3 of 7 — [framework] template)
··································································
  Template sections:       √ pass (every section of the template populated)
  Headline rule:           √ pass (hero headline <= 10 words)
  Headline options:        √ pass (3 written and checked against hooked-titles-and-media.md; chosen in Headline:, 2 in A/B ideas)
  Hero visual:             √ pass (real screenshot or demo with alt text, or a [proof needed] marker naming it)
  Hero rules:              √ pass (proof of work, problem, contrarian take or noted gap, one number or [proof needed])
  Copy test:               √ pass (every marketing line visualizable, falsifiable, only-we-can-say)
  Proof handling:          √ pass ([proof needed] where unsupported)
  FAQ:                     √ pass (supplied questions near verbatim, no personal data, one entry per question; or assumptions listed; each answer opens with the answer)
  ____________________________
  Result:             PASS | FAIL | PARTIAL
```

### Step 4 — Format Output

```
◆ Format Output (step 4 of 7 — deliverable assembly)
··································································
  Template order:          √ pass (section names and order match the template)
  Optimization notes:      √ pass (A/B test ideas + conversion tips)
  ____________________________
  Result:             PASS | FAIL | PARTIAL
```

### Step 5 — Copywriting Best Practices

```
◆ Best-Practices Review (step 5 of 7 — quality gate)
··································································
  CTA Button Rules:        √ pass (every CTA starts with an action verb, states the outcome)
  Anti-slop check:         √ pass (references/anti-slop-rules.md)
  Default Quality Bar:     √ pass (professional, production-ready, elegant, premium)
  ____________________________
  Result:             PASS | FAIL | PARTIAL
```

### Step 6 — Generate Companion Pages

```
◆ Companion Pages (step 6 of 7 — privacy, terms, changelog, docs, about)
··································································
  Pages decided:           √ pass (delivered: Privacy Policy, Changelog — skipped: Terms, Docs, with reasons) | — all skipped (single section or "landing page only")
  Facts traced:            √ pass (each fact from the brief or a [proof needed] marker)
  Companion checks:        √ pass (references/companion-pages.md)
  ____________________________
  Result:             PASS | FAIL | PARTIAL
```

### Step 7 — Build the Final Page

```
◆ Build the Final Page (step 7 of 7 — frontend-design)
··································································
  Build decided:           √ pass (page: built (landing-page/: index.html, privacy.html, ...)) | — page: skipped — <reason>
  frontend-design:         √ pass (acquired; direction stated in one line) | × fail — page: not built — <reason>; copy only
  Page checks:             √ pass (sections, CTAs, markers carried; nothing added; links resolve)
  Design checks:           √ pass (contrast, quality, build; visual check at [widths], [dark mode]) | — visual check untested ([reason]; CSS inspected)
  ____________________________
  Result:             PASS | FAIL | PARTIAL
```
