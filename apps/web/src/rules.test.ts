import type { RuleCheck, RuleReport } from '@keel/schema';
import { describe, expect, it } from 'vitest';
import { checksFor, memberColors, memberStatus, STATUS_COLOR, statusCounts } from './rules';

function check(member_id: string, status: RuleCheck['status']): RuleCheck {
  return {
    member_id,
    rule: 'ISO 12215-5:2019',
    location: 'bodem',
    quantity: 'thickness_mm',
    required: 5,
    present: 6,
    utilisation: 0.83,
    status,
    pressure_kn_m2: 40,
    explanation: '',
  };
}

const report = {
  checks: [check('a', 'ok'), check('a', 'fail'), check('b', 'tight')],
} as RuleReport;

describe('rule check summary', () => {
  it('takes the worst check per member', () => {
    expect(memberStatus(report).get('a')).toBe('fail');
    expect(memberStatus(report).get('b')).toBe('tight');
  });
  it('counts members, not checks', () => {
    expect(statusCounts(report)).toEqual({ ok: 0, tight: 1, fail: 1, not_checked: 0 });
  });
  it('colours members by status and lists their checks', () => {
    expect(memberColors(report).get('a')).toBe(STATUS_COLOR.fail);
    expect(checksFor(report, 'a')).toHaveLength(2);
    expect(checksFor(null, 'a')).toEqual([]);
  });
});
