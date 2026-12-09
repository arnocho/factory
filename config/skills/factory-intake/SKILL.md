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
2. **Context.** Read just enough to ask good questions, read-only, in the project's `default_cwd`:
   its README, its AGENTS.md, and the part of the app the request touches.
3. **The bar.** A request is ready when it says, or the owner's answers say:
   1. Goal: what it is for.
   2. What changes: what someone using the app will see or be able to do.
   3. Done when: criteria someone can check.
   4. Visual direction, for anything visible: where it lives in the app and how it looks.
   5. Out of scope, when the request could grow.
4. **Questions.** One message, at most five numbered questions, the ones that decide the most
   first, only on what the request and the code do not settle. After each, `Proposé :` and the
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

   Reply with the issue link, and say that triage starts within about a minute and that anything
   still unclear comes back as questions in the factory's Slack channel and on the issue.
   On any other reply, revise the draft and ask again.
7. **Failures.** If `gh` fails, give the first line of its error and stop. Never retry with
   another account or token.
