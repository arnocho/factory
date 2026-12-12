# Plan policy

This is the factory's rule, the same for every project it works on. It adds to the pack's default policy,
which holds for everything this file does not say.

The project's own agent guidance, and the documents that points to, say how this project is built: its
stack, its design, its commands. They hold as they are, and on those matters they win over this file.

Hold the plan to the lines below, and write each one into the plan in a line or two. One that does not
apply to this change gets "none" and a few words of reason.

- **Every "Done when" line has its proof.** Triage settled the item's "Done when". In `proves`, give each
  line the way the builder shows it holds: a test wherever a test can drive the line; a look at the
  running software, with the sizes and the inputs to try, for how something looks; a command and the
  result to expect for the rest. A line that cannot be checked as written gets the check the plan holds
  it to. It is an ask only when two readings of the line would build different things.
- **One test per behaviour, written first.** For each behaviour "Done when" names that a test can drive,
  the plan's first step is one test that fails today, and the change that makes it pass follows. The
  states and the failures below are decided in the plan. They get a test only where "Done when" names
  them.
- **What must keep working is named.** Where the change shares an element, a state, a route, a stored
  value or a command with behaviour that already exists, find that behaviour in the code and list it,
  with how the builder checks each one after the change. For anything under a pointer, list the
  neighbours on each side of a border it shares.
- **For a change a person sees, each state it creates is decided.** The states are: nothing to show,
  one, many and the most allowed; waiting and failed; the narrowest and the widest screen the project
  supports; pointer, keyboard and touch; reduced motion. For each one the change can be in, the plan
  says what a person sees. Where the item is silent, decide from the project's design and name the
  place you read it. Where the design is silent too, follow the nearest existing element. A state alone
  is never an ask, and deciding one adds no feature the item does not name.
- **A change a person sees gets its design contract.** Read `design.md`, beside this file, and write the
  contract it describes into the plan. The states above are part of it. For a new screen that presents,
  the contract opens with its idea. When the project's own instructions name something to read before
  a change to the interface (a design document, a guide, a skill), read it whole first, and name in a
  line one thing you took from it. It adds no colour or typeface to the project and creates no ask:
  where it says to confirm something with someone, decide and say what you decided.
- **Each failure has an answer.** For each thing in the change that can fail (a network call, a read or
  a write, input that does not parse, a permission refused), the plan says what the person sees and what
  is recorded, the way the project already handles such a failure.
- **Input is checked where it enters.** What comes from a person, the network, a file or another program
  is checked once at each boundary it crosses, and the plan names each one. Past it the code relies on
  the checked shape.
- **Stored data and outside readers.** When the change alters a schema, the shape of stored data, a
  public API or a file format, the plan gives the shape before and after, what happens to what is
  already stored, and how the change is undone.
- **What the project has comes before a new dependency.** Plan with the language, the libraries and the
  tools the project already uses. A new dependency is one option among the others: weigh its size, its
  upkeep and its license, and say what doing without it would take. A version you choose or raise is
  checked at its source on the day (the registry, the tags of its repository): that it exists, and
  which one is the newest. It is never taken from another project.
- **A library is read at the installed version.** What the plan says an API does comes from the source
  or the documentation of the version installed in the project, and the plan names the file it read.
  When the dependencies are not installed in your checkout, take the version from the lockfile and say
  what you could not read. Write no version, flag or signature from memory.
- **The land policy is read before an option is chosen.** It is `land.md`, beside this file. A plan that
  touches one of its protected paths, or goes past its size guide, says so in its first lines with the
  reason, so the maintainer knows before the build that the land gate will ask. That line is a notice
  and leaves no ask. When another way delivers the item without that, it is one of the options.
- **The size is stated.** The plan gives the files it expects to change, and about how many lines
  outside tests.

This file takes the place of a plan policy the project could name in its settings file
(`.archon/packs/dynamous-community.archon-software-factory.yaml` in its repository). When that file names
one, read that document too and hold the plan to it.

The factory's rulings are in `rulings.md`, beside this file. Read them now. A question a ruling answers
is not asked again, and nothing is asked of a change against a ruling. A ruling never removes what the
work item itself asks for.
