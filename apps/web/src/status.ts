import type { Member, ShellIssue } from '@keel/schema';

/**
 * Densities for the weight estimate, kg/m³. ASSUMPTION (ADR 039): mild steel 7850,
 * marine aluminium 2700; no allowance for welds, paint or outfitting.
 */
const DENSITY: Record<string, number> = { steel: 7850, aluminium: 2700 };

export interface ModelStatus {
  ok: boolean;
  problems: { severity: 'warning' | 'error'; text: string }[];
  members: number;
  /** Steel weight of the members with a solid, tonnes. */
  weightT: number;
  /** Weight per member kind, tonnes, heaviest first. */
  byKind: [string, number][];
}

/** The always-visible verdict on the model (ADR 039): problems, member count, weight. */
export function modelStatus(members: Member[], issues: ShellIssue[]): ModelStatus {
  const problems: ModelStatus['problems'] = issues
    .filter((i) => i.severity !== 'info')
    .map((i) => ({ severity: i.severity as 'warning' | 'error', text: i.message }));
  const noSolid = members.filter((m) => m.volume_m3 == null || m.volume_m3 <= 0);
  if (noSolid.length > 0)
    problems.push({
      severity: 'warning',
      text: `${noSolid.length} onderdeel/onderdelen zonder volume (geen solid): ${noSolid
        .slice(0, 3)
        .map((m) => m.name)
        .join(', ')}${noSolid.length > 3 ? '…' : ''}`,
    });
  const kinds = new Map<string, number>();
  let weight = 0;
  for (const m of members) {
    const t = ((m.volume_m3 ?? 0) * (DENSITY[m.material] ?? DENSITY.steel!)) / 1000;
    weight += t;
    kinds.set(m.kind, (kinds.get(m.kind) ?? 0) + t);
  }
  return {
    ok: !problems.some((p) => p.severity === 'error'),
    problems,
    members: members.length,
    weightT: weight,
    byKind: [...kinds.entries()].sort((a, b) => b[1] - a[1]),
  };
}

/** "48,2 t" */
export function tonnes(t: number): string {
  return `${t.toLocaleString('nl-NL', { minimumFractionDigits: 1, maximumFractionDigits: 1 })} t`;
}
