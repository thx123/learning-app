const HOUR = 3_600_000;

// Says how far off a time is, without naming a date, because the server doesn't know the learner's
// time zone.
export function when(time: string, now = Date.now()): string {
  const hours = Math.ceil((Date.parse(time) - now) / HOUR);
  if (hours <= 1) return "within an hour";
  return hours < 48 ? `in ${hours} hours` : `in ${Math.round(hours / 24)} days`;
}
