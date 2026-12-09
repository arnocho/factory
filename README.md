# factory

A small software factory that runs on one laptop. Coding agents take GitHub issues and turn them into pull
requests. A person orders each issue and approves each merge.

The model runs on a Claude subscription through the official `claude` CLI, so there is no per-token API bill.
Everything else runs locally.

## What runs where

| Part | Where |
|---|---|
| Orchestrator | [Archon](https://github.com/coleam00/Archon) 0.18.0, in Docker, with Node 26 added so the agent runs the app's checks |
| GitHub watcher | `archon workflow wake --watch`, started next to the server in the same container: reads the repository every 60 seconds, no webhook, no public URL |
| Merge sync | `scripts/forge-sync.py`, in the same container: when a pull request is merged or closed directly on GitHub, it answers Archon's merge question so the ticket still ends the factory way |
| Workflows | the [Archon Software Factory](https://github.com/dynamous-community/archon-software-factory) pack |
| Isolation | a dedicated Colima VM named `factory`, with no host folder mounted |
| Model | Claude Code, on a subscription token from `claude setup-token` |
| Issues, pull requests, CI | GitHub and GitHub Actions |
| Chat control | Slack in Socket Mode, no public URL: questions that wait for the owner are posted in one channel, with their buttons |

The work happens in a separate repository: `palette-lab`, a small Next.js color palette app.

## Use it

```bash
cp .env.example .env      # then fill in the tokens
scripts/factory start     # starts the VM and Archon (builds the image the first time)
scripts/factory build     # rebuilds the image from Dockerfile and restarts Archon
scripts/factory sources   # rewrites what the watcher reads on GitHub, then restarts it
scripts/factory slack <channel> <member>   # finishes the Slack connection (see Slack)
scripts/factory status    # VM, container and console health
scripts/factory logs
scripts/factory stop
```

The Archon console is at `http://127.0.0.1:3000`. It listens on the laptop only.

`config/factory-run-config.yaml` sets the model for each of the factory's roles: Opus for the plan, the two
reviews and the merge decision, Sonnet for the rest. Archon runs at most two runs at once.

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

## Rules

- An issue runs only when its owner adds the `factory` label.
- Nothing merges without the owner's `land` answer.
- The GitHub token can reach the app repository and nothing else.
- Secrets stay in `.env`, which git ignores.
- The Slack bot obeys one Slack account, the owner's.
