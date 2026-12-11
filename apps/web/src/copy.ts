import type { Member } from '@keel/schema';

/** The id without its frame number: 'bkt:bottom:32' -> 'bkt:bottom'. Copies of a member's
 * edits go to members of the same family (ADR 025). */
export function family(id: string): string {
  return id.replace(/:-?\d+$/, '');
}

/** Members of the same family as ``member`` on frames from..to, without itself. */
export function copyTargets(member: Member, members: Member[], from: number, to: number) {
  const [lo, hi] = from <= to ? [from, to] : [to, from];
  const fam = family(member.id);
  return members
    .filter(
      (m) =>
        m.id !== member.id &&
        m.kind === member.kind &&
        family(m.id) === fam &&
        m.frame != null &&
        m.frame >= lo &&
        m.frame <= hi,
    )
    .map((m) => m.id);
}
