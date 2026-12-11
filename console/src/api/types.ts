// The shapes Kalvis reads, taken from the description Archon publishes (api/openapi.json).
// Nothing here is written by hand: when Archon changes a field, `npm run api:types` then `npm run build` says where.
import type { paths } from './schema';

type Get<P extends keyof paths> = paths[P] extends {
  get: { responses: { 200: { content: { 'application/json': infer R } } } };
}
  ? R
  : never;
type Post<P extends keyof paths> = paths[P] extends {
  post: { responses: { 200: { content: { 'application/json': infer R } } } };
}
  ? R
  : never;
type Body<P extends keyof paths> = paths[P] extends {
  post: { requestBody?: { content: { 'application/json': infer B } } };
}
  ? B
  : never;

export type Codebase = Get<'/api/codebases'>[number];
export type PackGraph = Get<'/api/packs/{pack}/graph'>;
export type ItemsWindow = Get<'/api/items/window'>;
export type ApiItem = ItemsWindow['items'][number];
export type ApiRun = ApiItem['runs'][number];
export type ForgeSubjects = Get<'/api/forge/subjects'>;

export type AttentionAnswer = Get<'/api/runs/attention'>;
export type AttentionList = Extract<AttentionAnswer, { items: unknown }>;
export type AttentionItem = AttentionList['items'][number];
/** A question an agent asks, with the answers it accepts. */
export type Ask = Extract<AttentionItem, { kind: 'attention' }>;

export type AnswerBody = Body<'/api/attention/answer'>;
export type AnswerResult = Post<'/api/attention/answer'>;
export type EndBody = Body<'/api/items/ends'>;
export type RunActionResult = Post<'/api/workflows/runs/{runId}/resume'>;
