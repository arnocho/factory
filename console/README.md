# Kalvis

The factory's console. See "Kalvis, the console" in the README one folder up for what it does and how to run it.

- `src/model/flow.ts`: what the screen shows, worked out from Archon's answers (pure functions, tested).
- `src/api/`: the typed client, the live reading (a poll every 5 seconds plus Archon's attention stream), and `schema.d.ts`, generated from `api/openapi.json`.
- `api/openapi.json`: the API description Archon 0.18.0 serves at `/api/openapi.json`, kept as it came ([Archon](https://github.com/coleam00/Archon) is under the MIT licence). `npm run api:types` turns it into `schema.d.ts`.
- `src/components/`: the top bar, the flow and the ticket panel.
- `mock/server.ts`: the made-up factory behind `npm run dev:mock`.
