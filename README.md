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
| Chat control | Slack in Socket Mode, no public URL (not set up yet) |

The work happens in a separate repository: `palette-lab`, a small Next.js color palette app.

## Use it

```bash
cp .env.example .env      # then fill in the tokens
scripts/factory start     # starts the VM and Archon (builds the image the first time)
scripts/factory build     # rebuilds the image from Dockerfile and restarts Archon
scripts/factory sources   # rewrites what the watcher reads on GitHub, then restarts it
scripts/factory status    # VM, container and console health
scripts/factory logs
scripts/factory stop
```

The Archon console is at `http://127.0.0.1:3000`. It listens on the laptop only.

`config/factory-run-config.yaml` sets the model for each of the factory's roles: Opus for the plan, the two
reviews and the merge decision, Sonnet for the rest. Archon runs at most two runs at once.

## Rules

- An issue runs only when its owner adds the `factory` label.
- Nothing merges without the owner's `land` answer.
- The GitHub token can reach the app repository and nothing else.
- Secrets stay in `.env`, which git ignores.
