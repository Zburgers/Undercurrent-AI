import React from "react";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, expect, it, vi } from "vitest";

import IntakePage from "./page";
import { api } from "@/lib/api";

const push = vi.fn();
vi.mock("next/navigation", () => ({ useRouter: () => ({ push }) }));
vi.mock("@/lib/api", () => ({ api: { createVideo: vi.fn() } }));

beforeEach(() => {
  push.mockReset();
  vi.mocked(api.createVideo).mockReset();
});
afterEach(cleanup);

it("submits a YouTube URL and navigates to the job", async () => {
  vi.mocked(api.createVideo).mockResolvedValue({ video_id: "video", job_id: "job", status: "queued" });
  render(<IntakePage />);
  fireEvent.change(screen.getByLabelText("YouTube URL"), {
    target: { value: "https://youtu.be/dQw4w9WgXcQ" },
  });
  fireEvent.click(screen.getByRole("button", { name: "Analyze" }));
  await waitFor(() => expect(push).toHaveBeenCalledWith("/jobs/job"));
});

it("renders API errors", async () => {
  vi.mocked(api.createVideo).mockRejectedValue(new Error("Unsupported URL"));
  render(<IntakePage />);
  fireEvent.change(screen.getByLabelText("YouTube URL"), {
    target: { value: "https://example.com/video" },
  });
  fireEvent.click(screen.getByRole("button", { name: "Analyze" }));
  expect(await screen.findByText("Unsupported URL")).toBeInTheDocument();
});
