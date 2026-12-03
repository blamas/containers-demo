import { describe, expect, it } from "vitest";
import { checkDraft, formatCreated, MAX_BODY, MAX_TITLE, newestFirst, type Note } from "../src/lib/notes";

const note = (id: string, created: string): Note => ({ id, title: id, body: "", created });

describe("checkDraft", () => {
  it("trims both fields", () => {
    expect(checkDraft("  Hi ", " there\n")).toEqual({ ok: true, draft: { title: "Hi", body: "there" } });
  });

  it("accepts an empty body", () => {
    expect(checkDraft("Hi", "")).toEqual({ ok: true, draft: { title: "Hi", body: "" } });
  });

  it("requires a title once trimmed", () => {
    expect(checkDraft("   ", "body")).toEqual({ ok: false, error: "A title is required" });
  });

  it("accepts a title at the limit and refuses one past it", () => {
    expect(checkDraft("x".repeat(MAX_TITLE), "").ok).toBe(true);
    expect(checkDraft("x".repeat(MAX_TITLE + 1), "").ok).toBe(false);
  });

  it("measures the title after trimming", () => {
    expect(checkDraft(" ".repeat(10) + "x".repeat(MAX_TITLE), "").ok).toBe(true);
  });

  it("accepts a body at the limit and refuses one past it", () => {
    expect(checkDraft("t", "x".repeat(MAX_BODY)).ok).toBe(true);
    expect(checkDraft("t", "x".repeat(MAX_BODY + 1)).ok).toBe(false);
  });
});

describe("newestFirst", () => {
  it("sorts by creation time, newest first", () => {
    const sorted = newestFirst([
      note("a", "2025-01-01T10:00:00Z"),
      note("c", "2025-03-01T10:00:00Z"),
      note("b", "2025-02-01T10:00:00Z"),
    ]);
    expect(sorted.map((n) => n.id)).toEqual(["c", "b", "a"]);
  });

  it("compares instants, not strings", () => {
    const sorted = newestFirst([note("a", "2025-01-01T10:00:00.5Z"), note("b", "2025-01-01T10:00:00.25Z")]);
    expect(sorted.map((n) => n.id)).toEqual(["a", "b"]);
  });

  it("does not mutate its input", () => {
    const input = [note("a", "2025-01-01T00:00:00Z"), note("b", "2025-02-01T00:00:00Z")];
    newestFirst(input);
    expect(input.map((n) => n.id)).toEqual(["a", "b"]);
  });
});

describe("formatCreated", () => {
  it("formats in UTC regardless of the host zone", () => {
    expect(formatCreated("2025-03-04T23:30:00.000Z")).toBe("4 Mar 2025, 23:30 UTC");
  });

  it("returns an unparseable value unchanged", () => {
    expect(formatCreated("not a date")).toBe("not a date");
  });
});
