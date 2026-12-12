# Build policy

This is the factory's rule, the same for every project it works on. It adds to the pack's default policy,
which holds for everything this file does not say.

The project's own agent guidance, and the documents that points to, say how this project is built: its
stack, its design, its commands. They hold as they are, and on those matters they win over this file.

## Before you write

- **Read what your change will be read against.** `review.md` and `tests.md` are beside this file, and
  the checks hold the change to them. Read both before you write, and hold your own change to them
  before you end. What they would return costs a whole check round when a check finds it, and a few
  minutes when you do.
- **Write like the file you are in.** Before you add to a file, read it and its neighbours, and follow
  what they do: names, layout, how errors travel, how state is held, how tests are written. A second
  pattern beside an existing one is a matter for the plan: stop and say so.
- **A library is read at the installed version.** Before you call an API you have not read in this
  project, read it in the source or the documentation of the installed version.
- **For a change a person sees, read `design.md`**, beside this file, and build to the plan's design
  contract. When the project's own instructions name something to read before a change to the
  interface (a design document, a guide, a skill), read it whole first, and name in `checked` one
  thing you took from it. It adds no colour or typeface to the project and creates no ask: where it
  says to confirm something with someone, decide and say what you decided.

## The code

- **No check is switched off.** No lint or type suppression and no untyped escape, unless the line says
  why and the reason holds. No skipped test.
- **Input is checked where it enters**, once at each boundary the plan names.
- **An error goes somewhere.** Handle it where something can be done about it. Anywhere else, pass it on
  with what the next reader needs to find the cause. What a person sees on a failure is what the plan
  says, shown the way the project shows failures.
- **Nothing is left behind.** No debug output, no commented-out code, no unused name, no note about work
  for later. What the change makes unnecessary is removed in the same change. A setting turned on only
  to try the change (a flag, a skipped step, a forced option) does not stay in it.
- **A comment says why.** Write one where the reason is not in the code: a limit, a trade, a trap. Write
  none that repeats the line under it.
- **No secret and nothing personal.** No key, token, password, real name, address or private data in
  code, tests, fixtures, logs, commit messages or the pull request. The repository may be public.
- **No dependency the plan does not name.** Install with the lockfile locked. The lockfile changes only
  through the package manager, when the plan names a dependency change, and a generated file changes
  only through its generator.
- **The diff holds the change and nothing else.** No reformatting of lines you did not change, and no
  file that is not part of the item.

## Running things

- **Every wait has a limit.** A command that waits on the network or on a server runs under `timeout`,
  with a limit that fits it: seconds for a request, minutes for an install or a build. When the limit
  ends it, read what it printed and say how far it got.
- **A server is started to be stopped.** Give it an environment of its own: `env -i` with `PATH` and a
  `HOME` in a directory you made. Choose a free port that is not 3000, where the factory's own console
  listens, and pass it the way the project's command takes a port. A port is free when a request to it
  is refused. Start the server as the leader of a process group of its own (`setsid`) and keep the id
  the shell gives you for it. End that group by that id as soon as the server has shown what you
  needed, then see that a request to your port is refused again. Never end a process you found by
  searching.
- **Nothing changes under a running process.** Stop your server before you delete, move or reinstall
  what it serves from.
- **The checkout holds only your change.** After you stop what you ran, `git status` shows your change
  and nothing a tool wrote by itself. Put such a file back, unless the project's guidance says to keep
  it.

## Before you end

- **Each "Done when" line is shown.** For each line, `checked` says what you ran or looked at and what
  it showed. A line you could not show is named as not shown.
- **Each test you add has been seen failing.** Break the behaviour it guards once, see the test fail,
  and put the code back: `git diff` shows the break gone. When the test still passes with the behaviour
  broken, fix the test.
- **What someone sees, you have looked at.** When the change alters what a person sees in a browser,
  start the software once, at the end, and look at it with `agent-browser` (`agent-browser --help` says
  how). See first that the page is the app's own and no error page. Then make one pass: at the sizes
  the plan names, with the pointer and the keys when the change answers to them, and on each side of a
  border it shares with a neighbour. For a new screen that presents, look first at a picture of its
  first view as someone who has never seen the product would: when the eye does not go first to the
  idea the plan states, or the first view is plain by the two numbers of `design.md`, rework the
  screen once. Then take the measures `design.md` lists for what the change adds, and give the two
  numbers in `checked`. Fix what you see, and close the browser. In a fix round, look again only when
  the fix alters what someone sees.
- **What the plan said must keep working, works.** Run each check the plan lists for behaviour that
  already existed, and say what it showed.
- **Docs still tell the truth.** Search the project's documents for the names and the behaviour you
  changed, and bring each sentence the change makes untrue in line. Write into them only what you
  verified in the code or by running it.
- **In a fix round, each finding gets one answer.** Fix it and say what you changed. Decline one only
  when the item, the plan's `not_doing` or a ruling says so, and name which: any other decline goes to
  the maintainer as a question. Run again the check that shows the finding and say what it showed.
  Leave what was approved as it is.

This file takes the place of a build policy the project could name in its settings file
(`.archon/packs/dynamous-community.archon-software-factory.yaml` in its repository). When that file names
one, read that document too and hold the change to it.

The factory's rulings are in `rulings.md`, beside this file. Read them now. A question a ruling answers
is not asked again, and nothing is asked of a change against a ruling. A ruling never removes what the
work item itself asks for.
