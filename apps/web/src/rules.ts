import type { CheckStatus, RuleCheck, RuleReport } from '@keel/schema';

const ORDER: CheckStatus[] = ['not_checked', 'ok', 'tight', 'fail'];

export const STATUS_COLOR: Record<CheckStatus, string> = {
  ok: '#2e9e5b',
  tight: '#e39b2d',
  fail: '#d64545',
  not_checked: '#b8c0c8',
};

export const STATUS_LABEL: Record<CheckStatus, string> = {
  ok: 'voldoet',
  tight: 'krap',
  fail: 'voldoet niet',
  not_checked: 'niet getoetst',
};

export const QUANTITY_LABEL: Record<string, string> = {
  thickness_mm: 'Dikte',
  section_modulus_cm3: 'Weerstandsmoment',
  shear_area_cm2: 'Lijfoppervlak',
};

export const QUANTITY_UNIT: Record<string, string> = {
  thickness_mm: 'mm',
  section_modulus_cm3: 'cm³',
  shear_area_cm2: 'cm²',
};

/** Worst status per member id (a member is as good as its weakest check). */
export function memberStatus(report: RuleReport): Map<string, CheckStatus> {
  const out = new Map<string, CheckStatus>();
  for (const c of report.checks) {
    const prev = out.get(c.member_id);
    if (prev === undefined || ORDER.indexOf(c.status) > ORDER.indexOf(prev)) {
      out.set(c.member_id, c.status);
    }
  }
  return out;
}

/** Number of members per worst status. */
export function statusCounts(report: RuleReport): Record<CheckStatus, number> {
  const counts: Record<CheckStatus, number> = { ok: 0, tight: 0, fail: 0, not_checked: 0 };
  for (const s of memberStatus(report).values()) counts[s] += 1;
  return counts;
}

export function memberColors(report: RuleReport): Map<string, string> {
  const out = new Map<string, string>();
  for (const [id, s] of memberStatus(report)) out.set(id, STATUS_COLOR[s]);
  return out;
}

export function checksFor(report: RuleReport | null, memberId: string): RuleCheck[] {
  return report ? report.checks.filter((c) => c.member_id === memberId) : [];
}
