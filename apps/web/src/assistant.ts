import type { Member, Operation } from '@keel/schema';

/**
 * Members an assistant answer changed (ADR 035), to tint them in the model while the user
 * decides to keep or undo the answer. Grid and parameter changes reach everything and are
 * not tinted.
 */
export function touchedBy(ops: Operation[], members: Member[]): Set<string> {
  const ids = new Set<string>();
  const known = new Set(members.map((m) => m.id));
  const add = (v: unknown) => {
    if (typeof v === 'string' && known.has(v)) ids.add(v);
  };
  for (const op of ops) {
    const p = op.params as Record<string, unknown>;
    if (op.kind === 'override_kind') {
      for (const m of members)
        if (m.kind === p.member_kind && (p.body == null || m.body === p.body)) ids.add(m.id);
      continue;
    }
    if (op.kind === 'add_member') add(`manual:${op.seq}`);
    if (op.kind !== 'copy_member_edits') add(p.member_id);
    for (const key of ['member_ids', 'targets'])
      if (Array.isArray(p[key])) (p[key] as unknown[]).forEach(add);
  }
  return ids;
}

/** Placeholder of the prompt bar: about the selection when there is one. */
export function askPlaceholder(selection: { name: string; count: number } | null): string {
  if (!selection) return 'Vraag de assistent, bv. “maak de bodemlangsspanten HP 140x7”';
  const what =
    selection.count > 1 ? `${selection.name} en ${selection.count - 1} andere` : selection.name;
  return `Vraag over ${what}, bv. “maak deze 20 mm hoger”`;
}

/**
 * Follow-up prompt after a clicked answer to the assistant's question (ADR 036). Each ask
 * is a fresh conversation, so the earlier prompt goes along.
 */
export function answerPrompt(prompt: string, question: string, answer: string): string {
  return `${prompt}\n\nAntwoord op "${question}": ${answer}`;
}
