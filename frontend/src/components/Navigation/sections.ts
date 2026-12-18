// The dashboard's sections, in navigation order.
export const SECTIONS = [
  { id: "home", label: "Home" },
  { id: "weaknesses", label: "Weaknesses" },
  { id: "analytics", label: "Analytics" },
  { id: "revision", label: "Revision" },
  { id: "problems", label: "All Problems" },
] as const;

export type SectionId = (typeof SECTIONS)[number]["id"];

export const isSectionId = (value: unknown): value is SectionId =>
  SECTIONS.some((section) => section.id === value);
