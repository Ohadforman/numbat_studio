export function cls(...values: Array<string | false | null | undefined>): string {
  return values.filter(Boolean).join(" ");
}

export function prettyLabel(value: string): string {
  return value.replace(/_/g, " ").replace(/\b\w/g, (char) => char.toUpperCase());
}

export function shortDate(value?: string): string {
  if (!value) return "Unknown";
  return new Date(value).toLocaleString();
}
