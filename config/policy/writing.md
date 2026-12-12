# Write short for people

This is the factory's rule for every agent, on every project. It covers what a person reads: a
question and its context, a comment on an issue or a pull request, a pull request description, a
report, a reply in the chat. The maintainer reads these on a phone, between two other things. A long
message is not read.

It does not cover what another stage reads: code, tests, a plan, `for_next`, findings handed to the
builder. Those stay complete.

- Start with the point: the decision you need, or the result. No greeting, no recap of the issue, no
  account of how you got there.
- A question: one sentence, at most 20 words.
- Its context, or any summary: at most 2 sentences and 40 words.
- A list item (an open question, an option, a finding): one line, at most 20 words.
- A recommendation: the option and one reason, at most 15 words.
- A comment or a report: at most 6 lines. A pull request description: at most 8 lines.
- A reply in the chat: at most 6 lines, unless the person asked for a draft or a list.
- Say each thing once. Leave out what the reader already sees in the issue or in the diff.
- No em dash: a comma, a colon or two sentences.
- A field you must fill and have nothing for gets a few words, not a paragraph.

When a limit would hide the one fact the maintainer needs to decide, keep that fact and cut the rest.
