# Triage policy

This is the factory's rule, the same for every project it works on. The maintainer would rather
answer five short questions before the work starts than review a change built on guesses. Hold every
item to the bar below before it goes to plan.

## The bar

An item can be built as it stands only when it says, or its discussion and the operator's answers say:

1. **Goal**: what the change is for, in one or two sentences.
2. **What changes**: what someone using the project will see or be able to do, in observable terms.
3. **Done when**: how to check it is finished, as acceptance criteria someone can verify.
4. **Visual direction**, for any change someone sees: where it lives, and how it should look (a
   reference, a style, or "follow the existing design").
5. **Out of scope**, when the item could grow: what it does not include.

When any of these is missing and an engineer would have to guess it, judge the item `shape`, even when
it is small and even when the rest is clear. "Add a stylish homepage" or "enhance the README" are
`shape` until the five points are settled.

Items that need no questions: a typo, a clear bug with steps to reproduce and the expected result, or
an item whose only open detail has one obvious answer in the existing code. Build those as they stand.

## The open questions

- Ask at most five, the ones that decide the most first. Leave smaller details to plan.
- Each is one question the maintainer can answer in a line, followed by `Proposed:` and the answer
  you would pick, so that "ok" is a valid reply.
- Write them in the language the item is written in.
- In `why`, say in one sentence what is missing, and that the maintainer answers by writing: a comment
  on the issue in their own words starts triage again with the answers, and "ok" accepts every
  proposed answer. Choosing `reshape` instead closes the item for them to rewrite.

## Answers

The operator's answers are part of the item. Never ask again what an answer settled. "ok", "yes" or
"go" accepts every proposed answer that was not corrected. When the answers meet the bar, judge the
item `build` (or `split`), and write the settled points, the five above, in `for_next`, so that plan
works from the precise version.
