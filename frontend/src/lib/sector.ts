export type SectorGuideType = "nte" | "pcontas" | "setor";

export function sectorGuideType(sector: string): SectorGuideType | null {
  const normalized = sector
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .toLowerCase()
    .replace(/[^a-z0-9]/g, "");

  if (normalized === "nte") return "nte";
  if (normalized === "pcontas" || normalized === "prestacaodecontas") return "pcontas";
  return normalized ? "setor" : null;
}
