import type { Schemas } from "../../lib/api";

export const states: Record<Schemas["VersionLink"]["state"], string> = {
  waiting: "Waiting for a review",
  approved: "Approved",
  returned: "Sent back",
  replaced: "Replaced by a newer version",
};

export const suggestionStates: Record<Schemas["SuggestionOut"]["state"], string> = {
  waiting: "AI is about to start",
  working: "AI is working on it",
  ready: "Ready for you to check",
  failed: "AI couldn't finish it",
  added: "Added to the course",
  discarded: "Discarded",
};

export const FAILED = { problem: "That didn't work. Check your connection, then try again." };

export const isWorking = (state: Schemas["SuggestionOut"]["state"]) => state === "waiting" || state === "working";
