# factory

A small software factory that runs on one laptop. Coding agents take GitHub issues and turn them into pull
requests. A person orders each issue. A small change that a written policy allows merges by itself; any
other waits for that person's answer.

The model runs on a Claude subscription through the official `claude` CLI, so there is no per-token API bill.
Everything else runs locally.

## What runs where

| Part | Where |
|---|---|
| Orchestrator | [Archon](https://github.com/coleam00/Archon) 0.18.0, in Docker, with Node 26 added so the agent runs the app's checks |
| GitHub watcher | `archon workflow wake --watch`, started next to the server in the same container: reads the repository every 60 seconds, no webhook, no public URL |
| GitHub sync | `scripts/forge-sync.py`, in the same container: answers Archon's merge question when a pull request is merged or closed directly on GitHub, announces in Slack every open question, every ticket that stopped, lost its run or waits for the usage limit, and every merge the factory made (with the picture the product check left on the pull request), and carries the answers to triage's questions between the issue and Archon |
| Console | Kalvis (`console/`), built into the image and served by Archon at `http://127.0.0.1:3000`; `FACTORY_CONSOLE: archon` serves Archon's own instead |
| Live app | `scripts/live.py`, in a second container with no token: keeps the app of the project's default branch running at `http://127.0.0.1:3100` |
| Request interview | `config/skills/factory-intake`, a skill of the chat agent: a request typed in Slack gets questions first, then becomes a precise issue on the owner's go |
| Workflows | the [Archon Software Factory](https://github.com/dynamous-community/archon-software-factory) pack |
| Isolation | a dedicated Colima VM named `factory`, with no host folder mounted |
| Model | Claude Code, on a subscription token from `claude setup-token` |
| Issues, pull requests, CI | GitHub and GitHub Actions |
| Chat control | Slack in Socket Mode, no public URL: what waits for the owner, and each merge, is announced in one channel |

The work happens in a separate repository: `palette-lab`, a small Next.js color palette app.

## Use it

```bash
cp .env.example .env      # then fill in the tokens
scripts/factory start     # starts the VM and Archon (builds the image the first time)
scripts/factory build     # rebuilds the image from Dockerfile and restarts Archon
scripts/factory sources   # rewrites what the watcher reads on GitHub, then restarts it
scripts/factory slack <channel> <member>   # finishes the Slack connection (see Slack)
scripts/factory tracker   # posts each ticket's status and questions on its issue
scripts/factory status    # VM, container, console and live app health
scripts/factory logs      # Archon's; `logs live` for the live app
scripts/factory live      # rebuilds the image and restarts the live app only
scripts/factory stop
scripts/factory autostart on|off|status   # brings the factory back at login and after a wake
```

`autostart on` installs a per-user launch agent that checks the console every minute and, when it does
not answer, starts the VM (with the same flags as `start`) and the container. It recreates nothing, and
it leaves a factory stopped with `scripts/factory stop` alone until the next `start`. Its script lives in
`~/.local/share/factory`, because macOS lets no launch agent read under `~/Documents`.

The console is at `http://127.0.0.1:3000`, served by Archon. It listens on the laptop only, and Archon's
API asks for no login. `WEB_UI_ORIGIN` keeps another site open in the browser from reading its answers; it does not
keep such a site from sending it a request, which Archon 0.18.0 accepts without checking where it comes
from.

`config/factory-run-config.yaml` sets the model for each of the factory's roles: Opus for the plan, the
build, the code review, the product check and the land gate, Sonnet for the rest. It ships in the image
and is installed at every start: change it, then run `scripts/factory build`. Archon runs at most four runs at once
(`concurrency: runs: 4`) and its chat answers with Sonnet (`assistants: claude: model: sonnet`); both are
in `/.archon/config.yaml`, which lives in the data volume only and is read when Archon starts.

## The live app

After a merge, the app at `http://127.0.0.1:3100` shows the change within two minutes, with nothing
published online. `scripts/live.py` asks GitHub every minute which commit the default branch is at.
When it changed, it installs and builds that commit in a new folder (`npm ci`, `npm run build`), and
only once the build passed does it stop the running app and start the new one (`npm start` on `$PORT`).
A commit that does not build or does not start leaves the running app as it was; `scripts/factory logs`
shows a `live_build_failed` or `live_start_failed` line.

The app is merged code, so it runs apart from Archon: a second container, with no token, none of
Archon's volumes, another network, and limits on memory, processors and processes. The project's
commands (git, npm, the app) run there as an unprivileged user, each build with a home of its own, so
a commit cannot change what the next one is built from. It reads the repository without credentials,
so it follows a public repository only. `FACTORY_LIVE_REPO` in `docker-compose.yml` names it; empty
turns it off.

What it can still do: use the network, and reach whatever listens on the laptop's own loopback through
the VM's gateway, Archon's console included. That holds for every container of this VM, the agents'
too, and Archon's API asks for no login.

Its tests run it for real against a local repository: `python3 -I tests/test_live.py scripts/live.py`.

## Kalvis, the console

`console/` holds Kalvis, the factory's own console, served at `http://127.0.0.1:3000` in place of
Archon's. Five cards run from left to right (Intake, Build, Check, Merge, Merged) with the tickets on
them; the open ticket sits on the right. From it a person answers an agent's question, runs a failed
run again, stops a run or closes a ticket. A new ticket is a GitHub issue: Kalvis fills the issue page
in and opens it. It has a light and a dark theme.

Each card lists its steps, with every ticket under the step it is on, so a ticket is seen going down
its card; a click on a card's head folds it. A ticket that goes on to another card rides the arrow
between the two. A ticket shows once Archon has it: Archon reads GitHub once a minute, so a new issue
appears up to a minute after it got its label. A ticket whose run was stopped, or on which nothing
ran for two minutes, reads stopped or idle: it counts among the tickets that need a look and can be
closed from its panel.

It reads and writes through Archon's HTTP API only, with types generated from the description Archon
publishes (`console/api/openapi.json`, a copy taken from 0.18.0). It keeps three choices in the
browser, the theme, the panel's width and the cards that are folded, and nothing else anywhere.

The image holds both consoles. `FACTORY_CONSOLE` in `docker-compose.yml` names the one Archon serves:
`kalvis`, or `archon` for Archon's as shipped. While Kalvis is served, Archon's own screens (chat, run
logs, settings) are not: change the line, then run `scripts/factory start` once no run works, to get
them back. The links in the Slack messages open whichever console is served. The image build
type-checks, tests and builds Kalvis, and stops on a failing test.

To work on it:

```bash
cd console
npm install          # install scripts are off (.npmrc)
npm run dev          # http://127.0.0.1:5180, on the Archon at 127.0.0.1:3000
npm run dev:mock     # http://127.0.0.1:5181, on a made-up factory: nothing real is read or changed
npm test             # the flow model and the API client
npm run build        # type-check, then the static files in console/dist
npm run api:types    # after an Archon upgrade: copy /api/openapi.json into api/ first, then this
```

The dev server listens on the laptop only. It forwards `/api` to Archon, whose API asks for no login,
so it refuses the calls a browser marks as sent by another website. A program that is no browser sends
no such mark and passes, as it would by calling Archon itself. `dev:mock` is there to try screens and
actions and is never part of a build. The built page carries a policy that lets it load its own files
only, and a ticket's links open only when they point to the project's own forge.

## Slack

Slack talks to the factory over Socket Mode: the factory opens the connection, so the laptop needs no public URL.

1. At https://api.slack.com/apps, choose Create New App, then From a manifest, and paste
   `config/slack-app-manifest.yaml`.
2. In Basic Information, under App-Level Tokens, generate a token with the `connections:write` scope
   (it starts with `xapp-`).
3. In Install App, install the app to the workspace and copy the Bot User OAuth Token (`xoxb-`).
4. Put both tokens in `.env`, with your member id (Slack profile, then Copy member ID) as
   `SLACK_ALLOWED_USER_IDS`.
5. Create a channel for the factory, invite the bot with `/invite @factory`, and copy the channel id
   (channel details, at the bottom).
6. Run `scripts/factory slack <channel-id> <member-id>`. It restarts Archon with the tokens, posts every
   question that waits for you in that channel, and lets your Slack account act as you in Archon.

## Questions before the work

A vague ticket gets questions before anyone builds it.

- **From an issue.** Triage holds every issue, in every project, to the factory's own bar
  (`config/policy/triage.md`, given to each project's triage at start by `scripts/apply-policies.py`): the goal,
  what changes, how to check it is done, where anything visible lives, and what is out of scope. How it
  should look is "follow the existing design" unless the issue says otherwise.
  When something is missing, it asks at most five questions, each with a proposed answer. Archon shows them
  in its console and posts them on the issue. It sends nothing to Slack for a question a finished stage left,
  so `scripts/forge-sync.py` announces each one in the Slack channel. Answer by writing a comment on the
  issue: "ok" accepts the proposed answers, and a comment whose first line is only `build`, `split`,
  `reshape` or `drop` picks that option. Or tell the bot in Slack. Triage then runs again with the answer
  and with the questions it replies to. `reshape`, the button Archon recommends in its console, builds
  nothing and leaves the issue open for you to rewrite.
- **From Slack.** `@factory add a stylish homepage` gets the same questions in the thread, then a draft
  issue. On your go, the bot creates the issue with the `factory` label and the pipeline starts.

The sync has offline tests, with every outside call replaced:
`python3 -I tests/test_forge_sync.py scripts/forge-sync.py`.

## Merging

When a change is built, checked and green on GitHub, the land gate judges it against the factory's land
policy (`config/policy/land.md`, the same for every project): green checks at the reviewed commit, a clean
merge, a small change that does one thing, no test deleted or skipped, no protected path (CI,
dependencies, the factory's settings, secrets, stored data), no new call to another host, a merge that a
revert undoes, and nothing left open by the checks.

Before it merges, the land stage makes sure the tree that lands was checked. A head that contains the
branch's newest commit was checked by the host. When the branch moved since, the stage builds the merged
tree in a scratch worktree and runs the project's `validate_command` on it: a pass merges, a failure
sends the change back to be brought up to date, unless the branch fails the same step alone, which stops
the landing and tells the owner. This closes the usual way two green changes break a branch together; a
push made by hand during the check can still slip in, which the landed check then catches.

- Every line holds: the change is merged with no question, and the landed check then reads the branch's
  checks after the merge.
- One line fails, or cannot be established: the gate asks, and its question names the line.

`FACTORY_LAND_GATE` in `docker-compose.yml` is the switch. `policy` is the behaviour above. `shadow` asks
before every merge and says what the policy would have done. Change the line, then run
`scripts/factory start` once no run is working: with a run at work the container is left as it is and the
old value stays (`FORCE=1 scripts/factory build` applies it at once and cuts that run). A change of
`config/policy/land.md` needs `scripts/factory build`, because the policy is copied into the image.

A change its builder rewrites after the checks approved it is read again before the gate. That happens on
two routes. On one, the land stage found the change behind its landing branch, and the builder brought it
up to date with lines that differ from what was approved. On the other, the host round sent the change
back (a pull request that conflicts, a failing check) and the builder fixed it. The pack sends both
straight to the host round and the gate, which then asks the owner, because no check read the rewrite.
The factory starts its own checks there instead (review, tests, product), as a second round: an approval
goes on to the host round and the gate, which compares the head with that newest approved commit, and a
finding goes back to the builder. A catch-up that leaves the change's own lines as they were still goes
straight to land. A change that fell behind a third time since it was planned asks, so that nothing goes
round for ever.

`FACTORY_CATCHUP_REREAD` and `FACTORY_HOSTFIX_REREAD` in `docker-compose.yml` are the switches, one for
each route. `check` is the behaviour above, any other value is the pack's route. They are changed and
applied as `FACTORY_LAND_GATE` is.

`scripts/apply-policies.py` writes the switches, the routes and the policy into the bindings at every
start (the land gate, the land stage, the landed check and the two routes above), where they win over a
project's own settings file. Its offline tests:
`python3 -I tests/test_apply_policies.py scripts/apply-policies.py`.

## Plan and build

`config/policy/plan.md` and `config/policy/build.md` hold what the factory asks of every plan and every
build, in every project, on top of the pack's defaults and of the project's own guidance, which keeps
the last word on its stack, its design and its commands. The plan gives each "Done when" line its proof,
names the existing behaviour the change must keep working, decides each state and each failure the
change brings, and says early when the change will touch a path the land policy protects. The builder
reads the review and test policies before it writes, follows the file it is in, sees each test fail
once, looks at what someone will see before the checks do, and leaves no process running.

## Design

`config/policy/design.md` holds what the factory asks of any change a person sees, in every project.
The plan reads it to write a design contract (idea, place, tokens, sizes, states, motion, words), the
builder builds to it, and the product check measures the result in the browser.

- **Whose design decides**: the item, then the project's design document, then the screens that exist.
  The project keeps one identity (its colours, typefaces, icons and voice).
- **A new screen that presents gets one strong idea**: the plan says it in a sentence and the first
  view carries it. A plain first view is returned, by two numbers measured in the browser: the largest
  text against the paragraphs, and the share of the view the largest element other than text covers.
  A change inside a screen that exists keeps that screen's design, a screen a person works in gives
  the room to the work, and a screen of long prose is set for reading.
- **A floor** that returns a change when what it adds does not meet it: contrast, keyboard, target
  sizes, nothing cut, reduced motion.
- **Defaults a person reads as made by a machine**, which are only ever a note.

The plan and the builder also read what the project's own instructions name before a change to the
interface, such as a design skill, and say that they did.

## Review and tests

`config/policy/review.md` and `config/policy/tests.md` hold what the factory asks of every change, in
every project, on top of the pack's defaults. The review holds a change to the five points triage
settled on its item, to a control that works with the keyboard, to no check switched off and no error
swallowed. The test check asks for one test for each behaviour "Done when" names, a failing test with a
bug fix, and no test deleted or loosened; a wrong test returns a change in any round, and after the first
round a missing test is only a note, except for what decides money, a permission or a secret. No test is
asked for how something looks. Both keep what a builder declined with a reason from coming back. A
security filter a change adds or alters is called on made-up values, never only read.

## A picture on the pull request

`config/policy/product.md` has the product review show a change someone sees. It starts the change's
app, brings the page to the state the item asks for, takes one screenshot with `agent-browser` (two at
most) and writes it into one comment on the pull request, headed "What it looks like". A later round
replaces the comment, with a new picture or with a sentence that says why there is none. The picture is
stored on the branch `archon-attachments` of the project's repository, so it is as visible as the
repository. A change nobody sees in a browser gets none, and a picture that could not be taken never
returns a change.

The app of a change is not merged code. It is started with an environment of its own, without the
factory's credentials, on a port that is not the console's, and an error page is never stored.

What answers to a pointer or to the keys is tried on the running page, not read in the code: the
pointer goes on what the change adds, then just outside it and on the neighbour's side of each border.
For that the browser of the checks has a mouse: `scripts/factory-chromium` starts Chromium with a
pointer that hovers, where headless Chromium alone is taken for a touch screen. The app starts from a
copy of the checkout that holds a copy of its dependencies, never a link to them.

## Rulings

`config/policy/rulings.md` holds the answers the owner has already given, the same for every project: one
entry per question, with the answer. A stage reads it before it asks or raises a finding, and does not
ask again what a ruling answers. Add an entry when the factory asks the same thing twice, then run
`scripts/factory build`.

A stage looks for that file beside the policy it was given. So every stage is given one from
`config/policy/`: triage, plan, build, review, the test check, the product review and the landing stages
have their own, and split and the host round get `common.md`, which adds no rule and points to the
rulings. To hold one of those stages to more in every project, write its policy there and name it in
`scripts/apply-policies.py`.

The factory's file takes the setting's place: a policy a project names for one of those stages in its own
settings file is no longer the one the stage is given. `common.md` tells the stage to read the project's
too. A rule that belongs to one project is safest in that project's `AGENTS.md`, which every stage follows.

## Short messages

What the factory writes for a person stays short. `config/policy/writing.md` is installed at every start
as Claude's user-level instructions (`~/.claude/CLAUDE.md` in the container), which every agent of every
stage and the chat load, whatever the project: a question is one sentence, a list item one line, a comment
six lines at most. What one stage writes for the next (a plan, findings) stays complete. The Slack
messages of `scripts/forge-sync.py` are a few lines: the open questions only, and where to answer.

Archon's own frame around a question on the issue (the list of options and the command to answer) is
fixed in Archon 0.18.0 and is not shortened here.

## Rules

- An issue runs only when its owner adds the `factory` label.
- A change merges by itself only when every line of the land policy holds; any other waits for the
  owner's `land` answer.
- The GitHub token can reach the app repository and nothing else.
- Secrets stay in `.env`, which git ignores.
- The Slack bot obeys one Slack account, the owner's.
