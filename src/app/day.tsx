// A date such as "5 January", the same for everyone, because the server draws it.
export function Day({ at }: { at: string }) {
  return (
    <time dateTime={at}>
      {new Date(at).toLocaleDateString("en-GB", { day: "numeric", month: "long", timeZone: "UTC" })}
    </time>
  );
}
