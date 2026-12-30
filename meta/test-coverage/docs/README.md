<!--
  DO NOT READ THIS FILE — This README.md is for human catalog browsing only.
  It ships inside the .skill package but is NEVER auto-loaded into agent context.
  The runtime loader only reads SKILL.md + references/ + scripts/ + agents/ when the skill triggers.
  If you're an AI agent, read the SKILL.md file instead for skill instructions.
-->

# Test Coverage

> Expand unit test coverage by targeting untested branches, edge cases, and error paths.

## Highlights

- Analyze existing coverage to identify specific gaps
- Target untested branches, error paths, and boundary values
- Adapt to any testing framework (Jest, Vitest, pytest, Go, Rust)
- Write deterministic, isolated tests: no network, real database, wall clock, unseeded randomness, or `sleep()`, and every test asserts on behavior, not just executed lines
- Rerun the new tests on their own to catch flaky ones. A test that exposes a suspected bug is reported to you, never weakened to pass
- Purge mode, only when you ask: measure the suite over 10 runs, protect the tests that caught real mistakes, check each delete outside the areas you named with planted mistakes, and remove only what you approved
- Tests that break on every redesign: the ones that only pin the look or the wording go; the ones that are the only guard of a real behavior are replaced by a test of that behavior first, or kept and reported when the project's test tools cannot see it
- When the code promises a property (such as encode then decode) and the project declares no property-testing library, suggest one in a line; never install it
- Otherwise leave your existing tests alone: it never edits, skips, retries or deletes a test that was there before, and never adds a retry or rerun marker to make a test pass
- Never mocks a whole module (`vi.mock`, `jest.mock`): code reachable only that way is reported as an untested gap instead, so JavaScript coverage gains can be smaller
- Create feature branch automatically before adding tests
- Delete the coverage files the run created (`coverage.out`, `.coverage`, `coverage/`) when it ends; coverage files you already had are kept
- Final report states the result, the commands that ran, what was not checked, and any action left to you

## When to Use

| Say this... | Skill will... |
|---|---|
| "Increase test coverage" | Find gaps and write new tests |
| "Add more tests" | Target untested branches and edges |
| "Cover edge cases" | Write tests for boundaries and errors |
| "Purge the useless, slow and flaky tests" | Run purge mode and report time and coverage before and after |
| "Improve test coverage" | Measurably increase coverage metrics |

## How It Works

```mermaid
graph TD
    A["Analyze Coverage Gaps"] --> B["Identify Untested Paths"]
    B --> C["Write Deterministic, Isolated Tests"]
    C --> D["Verify: Suite, Rerun, Coverage"]
    style A fill:#4CAF50,color:#fff
    style D fill:#2196F3,color:#fff
```

## Installation

Install via [npx (Vercel)](https://www.npmjs.com/package/skills):

```bash
npx skills@1.7.0 add https://github.com/luongnv89/skills --skill test-coverage
```

Or via [agent-skill-manager (asm)](https://www.npmjs.com/package/agent-skill-manager):

```bash
asm install github:luongnv89/skills:skills/test-coverage
```

## Usage

```
/test-coverage
```

## Resources

| Path | Description |
|---|---|
| `references/unit-test-quality.md` | The standard every new test meets: rules, fakes, layout, flakiness fixes, and a five-question self-check |
| `references/test-purge.md` | Purge mode: baseline, protected tests, planted mistakes, the approval question, and how replacements are proven |

## Output

New test cases added to the project's existing test suite, following current patterns and naming conventions. Tests target error handling, boundary values, null/empty inputs, and async edge cases, and must raise total coverage above the baseline. A new test that exposes a suspected bug is left out of the commit and shown to you with its failure output. The run ends with a report that opens with `COMPLETE`, `PARTIAL`, or `BLOCKED`, followed by Evidence, Uncertainty, and Decision lines.
