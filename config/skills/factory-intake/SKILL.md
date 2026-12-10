---
name: factory-intake
description: |
  Use when the owner asks in chat (Slack or the Archon console) for something to be built, added,
  changed or fixed in a project, however loosely: "ajoute une homepage stylée", "the export is
  broken", "make the palette lockable". Interview the owner first, write a precise GitHub issue,
  and start the factory on it only after their explicit go. Takes precedence over starting a
  workflow for such a request. NOT for questions about a project or about runs.
---

# Factory intake

The owner would rather answer a few questions than get work built on guesses. A request typed in
chat becomes a precise GitHub issue, and the factory starts on that issue, never on the chat message.

## Rules

- Never start a workflow, edit code, commit or push for such a request. The factory does the work
  once the issue carries the `factory` label.
- Create nothing on GitHub before the owner's explicit go.
- Talk in the owner's language (French here), in short messages.

## Steps

1. **Project.** List the registered projects:
   `bun --cwd /app/packages/cli src/cli.ts project list --json`.
   A project whose `repository_url` is on github.com has its repository at its `key` (owner/name).
   With one such project, use it; with several, ask which one in the same message as step 4.
2. **Context.** The folder at the project's `default_cwd` is not kept up to date: it can be many
   merges behind, and a question asked from old code is one the owner already answered by merging.
   Bring it to the newest code first, from that folder, with this one command:
   `git fetch -q origin && git merge -q --ff-only "$(git symbolic-ref --short refs/remotes/origin/HEAD)"`.
   When it fails, change nothing there and read the code as GitHub has it instead:
   `git show origin/<branch>:<path>` for a file, `git grep -n <text> origin/<branch>` to search.
   Then read just enough to ask good questions, read-only: the README, the AGENTS.md, and the part
   of the app the request touches.
3. **The bar.** Read `/opt/factory/policy/triage.md`. Its section "The bar" lists what a request
   must settle before it is built. It is the rule triage applies to the issue afterwards, so an
   issue that meets it is not questioned a second time.
4. **Questions.** One message, at most five numbered questions, the ones that decide the most
   first, only on what the request and the code do not settle: a limit, a default or a behaviour
   the app already has is stated in the draft, never asked. After each, `Proposé :` and the
   answer you would pick, so that "ok" accepts it. End with: « Réponds dans ce fil en commençant
   par @factory. »
5. **Draft.** When the answers meet the bar (one more short round at most), post the issue draft:
   a title (imperative, under 70 characters), then the body:

   ```markdown
   ## Goal
   ## What changes
   ## Done when
   - [ ] …
   ## Visual direction
   ## Out of scope

   Requested in chat and clarified before ordering.
   ```

   Write it in the language the owner used. Then ask: « Je crée l'issue et je lance la factory ?
   (go / à modifier) »
6. **Go.** Only on an explicit go ("go", "ok", "oui", "vas-y", "lance"):
   - write the body to a temporary file;
   - `gh issue create -R <owner/name> --title "<title>" --body-file <file>` (it prints the URL);
   - `gh issue edit <number> -R <owner/name> --add-label factory`.

   Reply with the issue link, and say that triage starts within about a minute. If something is
   still unclear, its questions are posted on the issue and announced in the factory's Slack channel.
   On any other reply, revise the draft and ask again.
7. **Failures.** If `gh` fails, give the first line of its error and stop. Never retry with
   another account or token.
