# Product policy

This is the factory's rule, the same for every project it works on. It adds to the pack's default policy,
which holds for everything this file does not say.

- **The browser tool is `agent-browser`.** It is installed on this machine; `agent-browser --help` says
  how to use it. Close the browser before you end.
- **Port 3000 on this machine is not yours.** The factory's own console listens there and shows other
  work. Never open it and never take a picture of it.

## A change someone sees is shown on its pull request

When the change alters what a person sees in a browser, and it is proposed as a pull request, leave a
picture of it there. A maintainer who opens the pull request sees the result without running anything.

### Starting the app

- Start it from your copy of the checkout under your scratch directory, as your instructions say, never
  in the checkout itself. Reuse the dependencies the checkout already has installed when you can;
  install, with the lockfile locked, only when you must.
- Start it the way a developer of the project runs it while working, never by its build: the build is
  the host's to run.
- Give it an environment of its own: `PATH`, a `HOME` under your scratch directory and the port, and
  nothing else of this machine's (`env -i` does that). The change is not merged yet, and this machine's
  environment holds the factory's credentials.
- Choose a free port that is not 3000, and pass it the way the project's command takes a port. A command
  that reads `PORT` would otherwise be given 3000.
- Start it as the leader of a process group of its own (`setsid`), and end that whole group by its id as
  soon as the pictures are taken, before you do anything else. Then check that nothing listens on your
  port any more.

### Taking the picture

- First check that the page is the app's: it answers on your port, and its title or text is the
  project's.
- Bring the page to the state the item asks for: the page itself, or the page after the key press, with
  the menu open, with the new value. Take one screenshot of it as a PNG. Take a second one only when the
  item names a second state someone sees. Never more than two.
- A page that shows an error, a stack trace or a development overlay is never stored: it can show paths
  and settings. Say what it showed in words, where your result asks for it.
- A badge the framework lays over the page while it runs in development is not the app. Hide it before
  the picture when you can, and never report it.

### Leaving it on the pull request

- `archon forge pr.view`, given the checkout's branch as the head, names the pull request. Go on only
  when it is open and its head commit is the commit you are on. Otherwise leave no picture.
- Store each picture with `archon forge attachment.put`, as your instructions say.
- Write the one comment marked `<!-- factory:seen -->` with `archon forge workitem.comment.upsert`: the
  marker on its first line, the heading `## What it looks like`, then for each picture one line that
  says what it shows, and the picture as an image. Nothing else.
- A round with no picture, on a pull request that already carries that comment
  (`archon forge workitem.comments` shows it), replaces it with the heading and one sentence that says
  why there is none, so that an old picture does not stand for the new state. It writes no comment where
  there was none.

### What the picture is and is not

- It shows the change as it is, also when you return the change for what it shows: then it shows the
  fault.
- It shows scratch data only and nothing secret. It is as visible as the repository.
- A change nobody sees in a browser (documentation, configuration, tests, code that runs on a server
  only) gets no picture and no comment.
- A picture never decides your outcome. When you could not take it, store it or write the comment, say
  why in one sentence of your summary and judge the change as you would have without it. An app that
  does not start because of the change is a finding of its own, as it always was.

This file takes the place of a product policy the project could name in its settings file
(`.archon/packs/dynamous-community.archon-software-factory.yaml` in its repository). When that file names
one, read that document too, and the product and design documents it points to.

The factory's rulings are in `rulings.md`, beside this file. Read them now. A question a ruling answers
is not asked again, and nothing is asked of a change against a ruling. A ruling never removes what the
work item itself asks for.
