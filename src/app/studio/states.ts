import type { Schemas } from "../../lib/api";

export const states: Record<Schemas["VersionLink"]["state"], string> = {
  waiting: "Waiting for a review",
  approved: "Approved",
  returned: "Sent back",
  replaced: "Replaced by a newer version",
};
