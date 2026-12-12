# Review policy

This is the factory's rule, the same for every project it works on. It adds to the pack's default policy,
which holds for everything this file does not say.

- **The item is the contract.** Triage settled the item's goal, what changes, its "Done when", its visual
  direction and what is out of scope. For each line of "Done when", say what you ran or looked at that
  shows it holds. A line the change does not meet returns the change. So does work that the item's
  "Out of scope" excludes.
- **What someone sees follows the item's visual direction.** For a change someone sees, what it shows
  against the visual direction the item states returns the change. A difference from the project's design
  document returns it in the first round only; after that it is a note. On a new screen, only the
  lines of that document that speak for the whole product count: a size or a layout it gives for
  another screen does not bind the new one, and a line the item lifts is lifted. Taste beyond what
  they state is always a note.
- **A control works without a mouse.** A control the change adds that cannot be reached and used with the
  keyboard alone, or that has no text name, returns the change. So does a control whose keyboard access
  or name the change breaks. A control that already lacked them before the change is noticed, not
  returned.
- **No check is switched off to pass.** A lint or type suppression, or an untyped escape where the type
  was known, returns the change, unless the line says why and the reason holds.
- **No error is swallowed.** An error the change catches and neither shows, records nor passes on returns
  the change, unless falling back is the intended behaviour and the code says so.
- **A security filter is run, never only read.** When the change adds or alters a filter that keeps
  something out for safety (the redaction of secrets, a list of allowed paths or commands, the refusal
  of unsafe input), call the filter itself on a batch of made-up values shaped like real ones, and look
  for what gets through. A case that gets through returns the change. Never run the command the filter
  guards, and never put a real secret in a finding.
- **What was declined stays declined.** Do not raise again what an earlier round raised and the builder
  declined with a reason. If it still matters, write it once as a note. The exception is a line of the
  item's "Done when": a declined line is not dropped, it goes to the verdict as it stands.

This file takes the place of a review policy the project could name in its settings file
(`.archon/packs/dynamous-community.archon-software-factory.yaml` in its repository). When that file names
one, read that document too and hold the change to it.

The factory's rulings are in `rulings.md`, beside this file. Read them now. A question a ruling answers
is not asked again, and nothing is asked of a change against a ruling. A ruling never removes what the
work item itself asks for.
