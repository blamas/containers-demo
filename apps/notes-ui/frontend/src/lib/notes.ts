export const MAX_TITLE = 80;
export const MAX_BODY = 2000;

export interface Note {
  id: string;
  title: string;
  body: string;
  created: string;
}

export interface Draft {
  title: string;
  body: string;
}

export type Checked = { ok: true; draft: Draft } | { ok: false; error: string };

export function checkDraft(title: string, body: string): Checked {
  const draft = { title: title.trim(), body: body.trim() };
  if (!draft.title) return { ok: false, error: "A title is required" };
  if (draft.title.length > MAX_TITLE) return { ok: false, error: `The title is limited to ${MAX_TITLE} characters` };
  if (draft.body.length > MAX_BODY) return { ok: false, error: `The body is limited to ${MAX_BODY} characters` };
  return { ok: true, draft };
}

export function newestFirst(notes: Note[]): Note[] {
  return [...notes].sort((a, b) => Date.parse(b.created) - Date.parse(a.created));
}

export function formatCreated(created: string, locale = "en-GB"): string {
  const date = new Date(created);
  if (Number.isNaN(date.getTime())) return created;
  return date.toLocaleString(locale, { dateStyle: "medium", timeStyle: "short", timeZone: "UTC" }) + " UTC";
}
