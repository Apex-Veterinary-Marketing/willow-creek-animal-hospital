/** "July 31, 2026" — the live site's post date format (Webflow "MMMM D, YYYY"), in UTC so build time zones don't shift it. */
export function formatPostDate(d: Date) {
  return d.toLocaleDateString("en-US", { month: "long", day: "numeric", year: "numeric", timeZone: "UTC" });
}
