import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import App from "./App";
import { AuthProvider } from "./auth";
import { AnswerCard } from "./components/AnswerCard";
import { Answer } from "./api";

const answer: Answer = {
  conversation_id: "c1", message_id: "m1", answer: "Links are valid for 60 minutes. [1]", answerable: true, confidence: 0.71,
  sources: [{ n: 1, title: "Resetting a forgotten password", section: "Resetting > Request a reset link", passage: "p", supporting: ["The link is valid for 60 minutes."], score: 0.6, document_id: "d1" }],
  related: [], latency_ms: 12, degraded: false,
  trace: { decision: "answered", reformulated: "reset link valid", mode: "hybrid_rerank", threshold: 0.42, candidates: [] },
};

function mockFetch(routes: Record<string, (init?: RequestInit) => Response>) {
  vi.stubGlobal("fetch", vi.fn(async (url: string, init?: RequestInit) => {
    const key = Object.keys(routes).find((k) => url.startsWith(k));
    if (!key) return new Response(JSON.stringify({ error: { message: `unmocked ${url}` } }), { status: 404 });
    return routes[key](init);
  }));
}
const json = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });
const renderApp = (path = "/") => render(<MemoryRouter initialEntries={[path]}><AuthProvider><App /></AuthProvider></MemoryRouter>);

beforeEach(() => sessionStorage.clear());
afterEach(() => vi.unstubAllGlobals());

describe("AnswerCard", () => {
  it("shows the answer, its source quote and confidence", () => {
    render(<AnswerCard a={answer} text={answer.answer} />);
    expect(screen.getByText(/valid for 60 minutes\. \[1\]/)).toBeInTheDocument();
    expect(screen.getByText("The link is valid for 60 minutes.")).toBeInTheDocument();
    expect(screen.getByText("confidence 0.71")).toBeInTheDocument();
  });
  it("reveals the retrieval trace on demand and reports feedback", async () => {
    const onFeedback = vi.fn();
    render(<AnswerCard a={answer} text={answer.answer} onFeedback={onFeedback} />);
    expect(screen.queryByText("reset link valid")).not.toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: /how this answer was found/i }));
    expect(screen.getByText("reset link valid")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Helpful" }));
    expect(onFeedback).toHaveBeenCalledWith(1);
  });
  it("shows no sources for a refusal", () => {
    render(<AnswerCard a={{ ...answer, answerable: false, sources: [], related: [{ title: "Refund policy", section: "", document_id: "d" }] }} text="I couldn't find this" />);
    expect(screen.queryByText("Sources")).not.toBeInTheDocument();
    expect(screen.getByText(/Closest articles: Refund policy/)).toBeInTheDocument();
  });
});

describe("login flow", () => {
  it("shows the server's error for bad credentials", async () => {
    mockFetch({ "/api/auth/login": () => json({ error: { message: "Incorrect email or password" } }, 401) });
    renderApp();
    await userEvent.type(screen.getByLabelText("Email"), "a@b.co");
    await userEvent.type(screen.getByLabelText("Password"), "wrong");
    await userEvent.click(screen.getByRole("button", { name: "Sign in" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Incorrect email or password");
  });

  it("signs in and hides the Admin link from agents", async () => {
    mockFetch({
      "/api/auth/login": () => json({ access_token: "t", user: { id: "1", email: "agent@beacon.demo", name: "A", role: "agent" } }),
      "/api/analytics/overview": () => json({ questions: 0, answered: 0, refused: 0, answer_rate: null, avg_confidence: null, latency_ms: { p50: null, p95: null }, helpful: 0, not_helpful: 0, documents: 12, by_day: [], top_documents: [], latest_evaluation: null, unanswered_questions: [] }),
    });
    renderApp();
    await userEvent.type(screen.getByLabelText("Email"), "agent@beacon.demo");
    await userEvent.type(screen.getByLabelText("Password"), "pw");
    await userEvent.click(screen.getByRole("button", { name: "Sign in" }));
    expect(await screen.findByRole("heading", { name: "Dashboard" })).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "Admin" })).not.toBeInTheDocument();
    expect(screen.getByText(/No questions yet/)).toBeInTheDocument();
  });
});

describe("assistant page", () => {
  const signedIn = {
    "/api/auth/me": () => json({ id: "1", email: "a@b.co", name: "A", role: "admin" }),
    "/api/chat/conversations": () => json([]),
  };
  it("streams an answer and renders its sources", async () => {
    sessionStorage.setItem("beacon.token", "t");
    const sse = `event: token\ndata: ${JSON.stringify("Links are ")}\n\nevent: token\ndata: ${JSON.stringify("valid for 60 minutes. [1]")}\n\nevent: done\ndata: ${JSON.stringify(answer)}\n\n`;
    mockFetch({ ...signedIn, "/api/chat/stream": () => new Response(sse, { headers: { "Content-Type": "text/event-stream" } }) });
    renderApp("/assistant");
    await userEvent.type(await screen.findByLabelText("Question"), "How long is a reset link valid?");
    await userEvent.click(screen.getByRole("button", { name: "Send" }));
    expect(await screen.findByText("The link is valid for 60 minutes.")).toBeInTheDocument();
    expect(screen.getByText("How long is a reset link valid?")).toBeInTheDocument();
  });
  it("keeps the question and shows the error when the request fails", async () => {
    sessionStorage.setItem("beacon.token", "t");
    mockFetch({ ...signedIn, "/api/chat/stream": () => json({ error: { message: "Too many requests. Try again in 20 seconds." } }, 429) });
    renderApp("/assistant");
    const box = await screen.findByLabelText("Question");
    await userEvent.type(box, "How long is a reset link valid?");
    await userEvent.click(screen.getByRole("button", { name: "Send" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Too many requests");
    await waitFor(() => expect(box).toHaveValue("How long is a reset link valid?"));
  });
});
