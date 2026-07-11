import { afterEach, describe, expect, it, vi } from "vitest";

import { api, timecode } from "./api";

afterEach(() => vi.unstubAllGlobals());

describe("API client", () => {
  it("submits the supported video payload", async () => {
    const fetchMock = vi.fn().mockResolvedValue({
      ok: true,
      json: async () => ({ video_id: "video", job_id: "job", status: "queued" }),
    });
    vi.stubGlobal("fetch", fetchMock);

    await api.createVideo("https://youtu.be/dQw4w9WgXcQ");

    expect(fetchMock).toHaveBeenCalledWith(
      expect.stringContaining("/api/videos"),
      expect.objectContaining({
        method: "POST",
        body: JSON.stringify({ url: "https://youtu.be/dQw4w9WgXcQ" }),
      }),
    );
  });

  it("surfaces API validation errors", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue({ ok: false, json: async () => ({ detail: "Unsupported URL" }) }),
    );
    await expect(api.createVideo("https://example.com")).rejects.toThrow("Unsupported URL");
  });
});

it("formats player timestamps", () => {
  expect(timecode(125)).toBe("2:05");
  expect(timecode(null)).toBe("0:00");
});
