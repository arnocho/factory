# Test policy

This is the factory's rule, the same for every project it works on. It adds to the pack's default policy,
which holds for everything this file does not say.

What returns a change, and what is only a note:

- **A behaviour that "Done when" names has a test that fails without it.** A behaviour is an action and
  its result, which a test can drive. One test for a line is enough. When you break exactly that
  behaviour and nothing fails, it returns the change, with one finding for the line, quoting it. A case,
  an input or a way in that the item does not name is a note. A line about how something looks (spacing,
  colour, layout) is the review's and the product check's: no test is asked for it.
- **A bug fix carries the test that shows the bug**, when the bug is a behaviour a test can drive: it
  fails on the code before the fix and passes after. For a fault that is only seen on screen, no test is
  asked for, and a test that pins a class name or a style to stand in for one is a note to remove.
- **A wrong test returns the change in any round.** A test is wrong when it cannot fail, when it passes
  or fails by chance (a real network call, the real clock, a sleep, the order of the tests), or when it
  asserts something false about the behaviour.
- **No test is deleted, skipped or loosened to make the change pass.** It returns the change, unless the
  item itself asks for that behaviour to change.
- **Everything else is a note.** A behaviour the item does not name and no test guards, a test that could
  be simpler, a test another test repeats, a fixture you would build differently.
- **After the first check round, a missing test is a note.** The first round is where a missing guard
  returns a change. From the second round on, return a change for a test only when a test this change
  added is wrong. One exception, in any round: a behaviour the item names that decides who may spend
  money, act with a permission or read a secret.
- **What was declined stays declined.** Do not raise again what an earlier round raised and the builder
  declined with a reason. If it still matters, write it once as a note. The exception is a behaviour that
  "Done when" names: a declined one is not dropped, it goes to the verdict as it stands.

This file takes the place of a test policy the project could name in its settings file
(`.archon/packs/dynamous-community.archon-software-factory.yaml` in its repository). When that file names
one, read that document too and hold the tests to it.

The factory's rulings are in `rulings.md`, beside this file. Read them now. A question a ruling answers
is not asked again, and nothing is asked of a change against a ruling. A ruling never removes what the
work item itself asks for.
