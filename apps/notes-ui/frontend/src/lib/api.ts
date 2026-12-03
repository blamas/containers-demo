import type { Draft, Note } from "./notes";

async function call(path: string, init?: RequestInit): Promise<Response> {
  const response = await fetch(`./api/${path}`, init);
  if (!response.ok) {
    const detail = await response.json().catch(() => ({}));
    throw new Error(detail.error ?? `Request failed (${response.status})`);
  }
  return response;
}

export async function listNotes(): Promise<Note[]> {
  return (await call("notes")).json();
}

export async function addNote(draft: Draft): Promise<Note> {
  const init = { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(draft) };
  return (await call("notes", init)).json();
}

export async function deleteNote(id: string): Promise<void> {
  await call(`notes/${id}`, { method: "DELETE" });
}
