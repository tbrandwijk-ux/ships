import type { Member, Operation } from '@keel/schema';
import { describe, expect, it } from 'vitest';
import { answerPrompt, askPlaceholder, touchedBy } from './assistant';

const m = (id: string, kind: string, body = 'hull') => ({ id, kind, body }) as unknown as Member;
const op = (seq: number, kind: string, params: Record<string, unknown>) =>
  ({ seq, kind, params }) as unknown as Operation;
const members = [
  m('web:10', 'web_frame'),
  m('web:14', 'web_frame'),
  m('frame:11', 'frame'),
  m('frame:12', 'frame'),
  m('manual:7', 'bulkhead'),
];

describe('touchedBy', () => {
  it('collects members from every kind of member edit', () => {
    expect(touchedBy([op(1, 'override_member', { member_id: 'frame:11' })], members)).toEqual(
      new Set(['frame:11']),
    );
    expect(
      touchedBy([op(2, 'override_members', { member_ids: ['frame:11', 'frame:12'] })], members),
    ).toEqual(new Set(['frame:11', 'frame:12']));
    expect(touchedBy([op(3, 'override_kind', { member_kind: 'web_frame' })], members)).toEqual(
      new Set(['web:10', 'web:14']),
    );
    expect(
      touchedBy(
        [op(4, 'copy_member_edits', { member_id: 'web:10', targets: ['web:14'] })],
        members,
      ),
    ).toEqual(new Set(['web:14']));
    expect(touchedBy([op(7, 'add_member', {})], members)).toEqual(new Set(['manual:7']));
    expect(touchedBy([op(8, 'set_frame_spacing', { zone_id: 'mid' })], members).size).toBe(0);
  });
});

describe('askPlaceholder', () => {
  it('talks about the selection', () => {
    expect(askPlaceholder({ name: 'Webspant Fr 10', count: 3 })).toMatch(
      /Vraag over Webspant Fr 10 en 2 andere/,
    );
    expect(askPlaceholder(null)).toMatch(/bodemlangsspanten/);
  });
});

describe('answerPrompt', () => {
  it('carries the earlier prompt with the clicked answer', () => {
    expect(answerPrompt('verschuif het schot', 'Welke kant op?', 'Naar voren')).toBe(
      'verschuif het schot\n\nAntwoord op "Welke kant op?": Naar voren',
    );
  });
});
