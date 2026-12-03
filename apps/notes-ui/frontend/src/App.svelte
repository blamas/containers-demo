<script lang="ts">
  import { onMount } from "svelte";
  import { addNote, deleteNote, listNotes } from "./lib/api";
  import { checkDraft, formatCreated, MAX_BODY, MAX_TITLE, newestFirst, type Note } from "./lib/notes";

  let notes = $state<Note[]>([]);
  let title = $state("");
  let body = $state("");
  let error = $state("");

  async function run(action: () => Promise<void>) {
    try {
      await action();
      error = "";
    } catch (err) {
      error = err instanceof Error ? err.message : String(err);
    }
  }

  async function add(event: SubmitEvent) {
    event.preventDefault();
    const checked = checkDraft(title, body);
    if (!checked.ok) {
      error = checked.error;
      return;
    }
    await run(async () => {
      const note = await addNote(checked.draft);
      notes = [...notes, note];
      title = "";
      body = "";
    });
  }

  const remove = (id: string) =>
    run(async () => {
      await deleteNote(id);
      notes = notes.filter((n) => n.id !== id);
    });

  onMount(() => run(async () => void (notes = await listNotes())));
</script>

<h1>Notes</h1>

<form onsubmit={add}>
  <input bind:value={title} placeholder="Title" maxlength={MAX_TITLE} aria-label="Title" />
  <textarea bind:value={body} placeholder="Body" rows="3" maxlength={MAX_BODY} aria-label="Body"></textarea>
  <button type="submit">Add note</button>
</form>

{#if error}<p class="error" role="alert">{error}</p>{/if}

<ul>
  {#each newestFirst(notes) as note (note.id)}
    <li>
      <header>
        <strong>{note.title}</strong>
        <time datetime={note.created}>{formatCreated(note.created)}</time>
      </header>
      {#if note.body}<p>{note.body}</p>{/if}
      <button type="button" onclick={() => remove(note.id)}>Delete</button>
    </li>
  {:else}
    <li>No notes yet.</li>
  {/each}
</ul>
