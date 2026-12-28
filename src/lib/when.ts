const DAY = 86_400_000;

// Says how far off a time is, without naming a date, because the server doesn't know the learner's
// time zone.
export function when(time: string, now = Date.now()): string {
  const days = Math.ceil((Date.parse(time) - now) / DAY);
  return days <= 1 ? "within a day" : `in ${days} days`;
}
