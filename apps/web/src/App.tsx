import type {
  AgentReply,
  AgentStatus,
  GridView,
  Member,
  Operation,
  Profile,
  Shell,
  Structure,
  StructureProgress,
  MemberOverride,
  Production,
} from '@keel/schema';
import { useCallback, useEffect, useRef, useState, type MouseEvent } from 'react';
import {
  applyOperation,
  askAgent,
  fetchAgentStatus,
  fetchDemoShell,
  fetchGrid,
  fetchProduction,
  fetchOperations,
  fetchProfiles,
  fetchStructure,
  redo,
  rollback,
  undo,
  uploadShell,
  type GridOp,
} from './api';
import { AgentBar } from './components/AgentBar';
import { askPlaceholder, touchedBy } from './assistant';
import { ContextMenu, type MenuItem } from './components/ContextMenu';
import { FeatureDialog } from './components/FeatureDialog';
import { FeaturePanel, type Node } from './components/FeaturePanel';
import { Icon, type IconName } from './components/Icons';
import { toFeatures, visibleMembers, type Feature } from './features';
import { hint, loadChecked, ROUTE, saveChecked, steps, type StepId } from './guide';
import { RouteCard } from './components/RouteCard';
import { SuperstructureCard } from './components/SuperstructureCard';
import { Steps } from './components/Steps';
import { Wizard, WizardPending } from './components/Wizard';
import { currentAnswers, wizardOps, type WizardAnswers } from './wizard';
import type { Axis } from './components/StructureModel';
import { MemberCard, NO_CHANGE } from './components/MemberCard';
import { PlaceTool } from './components/PlaceTool';
import {
  EMPTY_FORM,
  positionDim,
  previewAt,
  toAddMember,
  withPreview,
  withRef,
  type MemberBox,
  type PlaceAxis,
  type PlaceForm,
  type PlaceKind,
} from './place';
import { PlaceGhost } from './components/PlaceGhost';
import { ProductionCard } from './components/ProductionCard';
import { ProductionLines } from './components/ProductionLines';
import { blockColors, blockWeights } from './production';
import { DimLabel } from './components/DimLabel';
import { StatusPill } from './components/StatusPill';
import { modelStatus } from './status';
import { kindLabel, StructureCard } from './components/StructureCard';
import { GridCard } from './components/GridCard';
import { ShellCard } from './components/ShellCard';
import { mainDimensions, metres } from './format';
import { Viewport } from './components/Viewport';
import { SelectionBar } from './components/SelectionBar';
import { RangeBar } from './components/RangeBar';
import { copyTargets } from './copy';
import { mergeEdits, moveLabel, ringOf, similarTo, snapToFrame } from './selection';

/** Plaatsen menu (ADR 034): what to place, each on its own plane. */
const PLACE_PRESETS: [PlaceKind, PlaceAxis, string][] = [
  ['plate', 'x', 'Dwarsschot'],
  ['plate', 'y', 'Langsschot'],
  ['plate', 'z', 'Platform / dek'],
  ['stiffener', 'x', 'Spant'],
  ['stiffener', 'y', 'Langsspant (y-vlak)'],
  ['stiffener', 'z', 'Langsspant (z-vlak)'],
];

export function App() {
  const [shell, setShell] = useState<Shell | null>(null);
  const [grid, setGrid] = useState<GridView | null>(null);
  const [showGrid, setShowGrid] = useState(false);
  const [structure, setStructure] = useState<Structure | null>(null);
  const [showStructure, setShowStructure] = useState(true);
  const [selected, setSelected] = useState<string | null>(null);
  const [profiles, setProfiles] = useState<Profile[]>([]);
  const [agent, setAgent] = useState<AgentStatus | null>(null);
  const [agentReply, setAgentReply] = useState<AgentReply | null>(null);
  // Assistant answer shown in the model until kept or undone (ADR 035): log head before
  // and after the answer.
  const [agentPreview, setAgentPreview] = useState<{ base: number; after: number } | null>(null);
  const [node, setNode] = useState<Node | null>(null);
  const [section, setSection] = useState<number | null>(null);
  const [fit, setFit] = useState(0);
  const [place, setPlace] = useState<PlaceForm | null>(null);
  const [placeError, setPlaceError] = useState<string | null>(null);
  // Click-to-add (ADR 034): member boxes from the viewer and the point under the cursor.
  const [boxes, setBoxes] = useState<Map<string, MemberBox>>(() => new Map());
  // Production view (ADR 041): plate seams, blocks, block colours.
  const [prodOn, setProdOn] = useState(false);
  const [production, setProduction] = useState<Production | null>(null);
  const [placeHover, setPlaceHover] = useState<{ x: number; y: number; z: number } | null>(null);
  const [ops, setOps] = useState<Operation[]>([]);
  const [hidden, setHidden] = useState<ReadonlySet<string>>(new Set());
  const [hiddenKinds, setHiddenKinds] = useState<ReadonlySet<string>>(new Set());
  const [menu, setMenu] = useState<{
    x: number;
    y: number;
    title: string;
    items: MenuItem[];
  } | null>(null);
  // History position when the open dialog was opened: Annuleren rolls back to it.
  const [openedAt, setOpenedAt] = useState(0);
  // Guided workflow (ADR 019): which steps the user confirmed for this hull.
  const [checked, setChecked] = useState<ReadonlySet<StepId>>(new Set());
  // Set-up wizard (ADR 021): opens by itself for a hull whose set-up was never done.
  const [wizard, setWizard] = useState(false);
  // ADR 027: the full member card only on "Meer"; the side panel folds to a rail.
  const [more, setMore] = useState(false);
  const [panel, setPanel] = useState<'features' | 'parts' | null>(null);
  // ADR 030: does a change in the context bar apply to this member or to all of its kind?
  const [scope, setScope] = useState<'one' | 'all'>('one');
  // ADR 031: more members selected with Shift or a double click (the primary is `selected`).
  const [extra, setExtra] = useState<ReadonlySet<string>>(new Set());
  // ADR 032: copy the selected member's changes to a range of frames picked in the model.
  const [range, setRange] = useState<{ from: number | null; hover: number | null } | null>(null);

  useEffect(() => {
    fetchAgentStatus()
      .then(setAgent)
      .catch(() => setAgent(null));
  }, []);

  useEffect(() => {
    fetchProfiles()
      .then(setProfiles)
      .catch(() => setProfiles([]));
  }, []);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const input = useRef<HTMLInputElement>(null);

  // Show the demo hull on start, unless the user has loaded one in the meantime.
  useEffect(() => {
    let cancelled = false;
    fetchDemoShell()
      .then((s) => {
        if (s && !cancelled)
          setShell((current) => {
            if (current) return current;
            const c = loadChecked(s.id);
            setChecked(c);
            setWizard(!c.has('grid'));
            return s;
          });
      })
      .catch(() => {
        // No demo is fine: the user can still load a hull.
      });
    return () => {
      cancelled = true;
    };
  }, []);

  async function run<T>(task: () => Promise<T>): Promise<T | undefined> {
    setBusy(true);
    setError(null);
    try {
      return await task();
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
      return undefined;
    } finally {
      setBusy(false);
    }
  }

  // The structure is always live: it is loaded with the shell and refreshed after every
  // change. Only the latest request may set it (an older, slower answer is dropped).
  const structureSeq = useRef(0);
  const [generating, setGenerating] = useState(false);
  const [progress, setProgress] = useState<StructureProgress | null>(null);
  async function refreshStructure(shellId: string) {
    const seq = ++structureSeq.current;
    setGenerating(true);
    try {
      const s = await fetchStructure(shellId, fetch, {
        onProgress: (p) => {
          if (seq === structureSeq.current) setProgress(p);
        },
      });
      if (seq === structureSeq.current) setStructure(s);
    } catch (e) {
      if (seq === structureSeq.current) setError(e instanceof Error ? e.message : String(e));
    } finally {
      if (seq === structureSeq.current) {
        setGenerating(false);
        setProgress(null);
      }
    }
  }

  useEffect(() => {
    if (!shell) return;
    let cancelled = false;
    fetchGrid(shell.id)
      .then((g) => !cancelled && setGrid(g))
      .catch((e: unknown) => !cancelled && setError(e instanceof Error ? e.message : String(e)));
    queueMicrotask(() => void refreshStructure(shell.id));
    return () => {
      cancelled = true;
    };
  }, [shell]);

  // The feature list follows the operation log: reload it whenever the history moves.
  const head = grid?.history?.head ?? 0;
  const total = grid?.history?.total ?? 0;
  useEffect(() => {
    if (!shell) return;
    let cancelled = false;
    fetchOperations(shell.id)
      .then((o) => !cancelled && setOps(o))
      .catch(() => !cancelled && setOps([]));
    return () => {
      cancelled = true;
    };
  }, [shell, head, total]);

  async function onFile(file: File | undefined) {
    if (!file) return;
    const s = await run(() => uploadShell(file));
    if (s) {
      setGrid(null);
      setStructure(null);
      setSelected(null);
      setAgentReply(null);
      setHidden(new Set());
      setHiddenKinds(new Set());
      setChecked(loadChecked(s.id));
      setWizard(true);
      setShell(s);
    }
    if (input.current) input.current.value = '';
  }

  async function onOperation(op: GridOp) {
    if (!shell) return;
    const g = await run(() => applyOperation(shell.id, op));
    if (g) setGrid(g);
    // Always refresh, also after a refused edit: a dragged member then snaps back.
    await refreshStructure(shell.id);
  }

  // Place a member by hand (ADR 015), show the structure and select the new member.
  async function onPlace(op: GridOp): Promise<boolean> {
    if (!shell) return false;
    setPlaceError(null);
    let failed: string | null = null;
    const g = await run(() =>
      applyOperation(shell.id, op).catch((e: unknown) => {
        failed = e instanceof Error ? e.message : String(e);
        throw e;
      }),
    );
    if (!g) {
      setError(null);
      setPlaceError(failed);
      return false;
    }
    setGrid(g);
    await refreshStructure(shell.id);
    if (g.history) setSelected(`manual:${g.history.total}`);
    return true;
  }

  async function ask(prompt: string) {
    if (!shell) return;
    const base = head;
    const r = await run(() => askAgent(shell.id, prompt, fetch, selectionIds));
    if (!r) return;
    setAgentReply(r);
    setAgentPreview(null);
    if (r.operations.length > 0) {
      const g = await run(() => fetchGrid(shell.id));
      if (g) {
        setGrid(g);
        setAgentPreview({ base, after: g.history?.head ?? base });
      }
    }
    await refreshStructure(shell.id);
  }

  async function history(direction: 'undo' | 'redo') {
    if (!shell || busy) return;
    const g = await run(() => (direction === 'undo' ? undo(shell.id) : redo(shell.id)));
    if (g) setGrid(g);
    await refreshStructure(shell.id);
  }

  async function rollTo(seq: number) {
    if (!shell || busy) return;
    const g = await run(() => rollback(shell.id, seq));
    if (g) setGrid(g);
    await refreshStructure(shell.id);
  }

  /** Open a member's dialog (from the model, the parts list or a feature). */
  function selectMember(id: string | null) {
    if (id && id !== selected) setOpenedAt(head);
    if (id !== selected) {
      setMore(false);
      setScope('one');
    }
    setExtra(new Set());
    setRange(null);
    setSelected(id);
  }

  /** A click in the model: plain, Shift adds or removes, double click takes the frame ring. */
  function selectFromModel(id: string | null, mode?: 'add' | 'ring') {
    const all = structure?.members ?? [];
    if (mode === 'add' && id && selected && id !== selected) {
      setScope('one');
      setExtra(toggleIn(extra, id));
      return;
    }
    const m = all.find((o) => o.id === id);
    if (mode === 'ring' && m) {
      selectMember(m.id);
      setExtra(
        new Set(
          ringOf(m, all)
            .slice(1)
            .map((o) => o.id),
        ),
      );
      return;
    }
    selectMember(id);
  }

  function openNode(n: Node | null) {
    setSelected(null);
    if (n) setOpenedAt(head);
    setNode(n);
  }

  /** ✓ in the Raster or Constructie dialog: that step of the guide is done. */
  function confirm(step: StepId) {
    if (shell && !checked.has(step)) {
      const next = new Set(checked).add(step);
      setChecked(next);
      saveChecked(shell.id, next);
    }
    closeDialog();
  }

  async function applyWizard(answers: WizardAnswers) {
    if (!shell || !grid || !structure) return;
    const ops = wizardOps(
      answers,
      currentAnswers(structure.resolved, grid.grid),
      structure.params,
      grid.grid,
    );
    let g: GridView | undefined;
    for (const op of ops) {
      g = await run(() => applyOperation(shell.id, op));
      if (!g) break;
    }
    if (g) setGrid(g);
    setWizard(false);
    closeDialog();
    if (!checked.has('grid')) {
      const next = new Set(checked).add('grid');
      setChecked(next);
      saveChecked(shell.id, next);
    }
    if (ops.length) await refreshStructure(shell.id);
  }

  function onStep(id: StepId) {
    if (id === 'grid') {
      closeDialog();
      setWizard(true);
      return;
    }
    if (id === 'shell') {
      if (shell) openNode('shell');
      else input.current?.click();
    } else openNode(dialogNode === id ? null : id);
  }

  function closeDialog() {
    setSelected(null);
    setNode(null);
    setMore(false);
    setExtra(new Set());
  }

  // Annuleren: undo whatever this dialog changed.
  async function cancelDialog() {
    const back = openedAt < head ? openedAt : null;
    closeDialog();
    if (back != null) await rollTo(back);
  }

  function onFeature(f: Feature) {
    const t = f.target;
    if (t.kind === 'member') selectMember(t.id);
    else if (t.kind === 'grid' || t.kind === 'structure') openNode(t.kind);
  }

  function startPlace(kind: PlaceKind, axis: PlaceAxis) {
    setPlaceError(null);
    closeDialog();
    setPlaceHover(null);
    setPlace({ ...EMPTY_FORM, kind, axis });
  }

  const toggleIn = (set: ReadonlySet<string>, key: string) => {
    const n = new Set(set);
    if (n.has(key)) n.delete(key);
    else n.add(key);
    return n;
  };
  const closeMenu = useCallback(() => setMenu(null), []);

  function memberMenu(m: Member, x: number, y: number) {
    const all = structure?.members ?? [];
    const anyHidden = hidden.size > 0 || hiddenKinds.size > 0;
    setMenu({
      x,
      y,
      title: m.name,
      items: [
        { label: 'Bewerken', icon: 'edit', onClick: () => selectMember(m.id) },
        ...(ringOf(m, all).length > 1
          ? [
              {
                label: `Selecteer spantring Fr ${m.frame} (${ringOf(m, all).length})`,
                icon: 'edit' as const,
                onClick: () => selectFromModel(m.id, 'ring'),
              },
            ]
          : []),
        {
          label: `Selecteer gelijke (${similarTo(m, all).length})`,
          icon: 'edit',
          onClick: () => {
            selectMember(m.id);
            setScope('all');
          },
        },
        {
          label: 'Verbergen',
          icon: 'eyeOff',
          onClick: () => {
            if (selected === m.id) setSelected(null);
            setHidden(toggleIn(hidden, m.id));
          },
        },
        {
          label: 'Isoleren',
          icon: 'eye',
          onClick: () => {
            setHiddenKinds(new Set());
            setHidden(new Set(all.filter((o) => o.id !== m.id).map((o) => o.id)));
          },
        },
        {
          label: `Alle ${kindLabel(m.kind).toLowerCase()} isoleren`,
          icon: 'eye',
          onClick: () => {
            setHidden(new Set());
            setHiddenKinds(new Set(all.filter((o) => o.kind !== m.kind).map((o) => o.kind)));
          },
        },
        ...(anyHidden
          ? [
              {
                label: 'Alles tonen',
                icon: 'eye' as const,
                onClick: () => {
                  setHidden(new Set());
                  setHiddenKinds(new Set());
                },
              },
            ]
          : []),
        {
          label: 'Verwijderen',
          icon: 'delete',
          danger: true,
          disabled: busy,
          onClick: () => {
            setSelected(null);
            void onOperation({ kind: 'delete_member', member_id: m.id });
          },
        },
      ],
    });
  }

  function featureMenu(f: Feature, e: MouseEvent) {
    setMenu({
      x: e.clientX,
      y: e.clientY,
      title: f.label,
      items: [
        {
          label: 'Bewerken',
          icon: 'edit',
          disabled: f.target.kind === 'none',
          onClick: () => onFeature(f),
        },
        { label: 'Terugrollen tot hier', icon: 'restore', onClick: () => void rollTo(f.seq) },
        {
          label: 'Terugrolbalk naar het einde',
          icon: 'redo',
          disabled: head === total,
          onClick: () => {
            const last = ops.filter((o) => !o.discarded).at(-1);
            if (last) void rollTo(last.seq);
          },
        },
      ],
    });
  }

  // Ctrl/Cmd+Z undo, Ctrl/Cmd+Shift+Z or Ctrl+Y redo (not while typing in a field).
  useEffect(() => {
    function onKey(e: KeyboardEvent) {
      const tag = (e.target as HTMLElement).tagName;
      if (e.key === 'Escape' && place && !menu && tag !== 'INPUT' && tag !== 'SELECT') {
        setPlace(null);
        return;
      }
      if (
        e.key === 'Escape' &&
        tag !== 'INPUT' &&
        tag !== 'SELECT' &&
        selected &&
        !place &&
        !menu
      ) {
        if (more) setMore(false);
        else setSelected(null);
        return;
      }
      if (!(e.ctrlKey || e.metaKey)) return;
      if (tag === 'INPUT') return;
      const key = e.key.toLowerCase();
      if (key === 'z' && !e.shiftKey) {
        e.preventDefault();
        void history('undo');
      } else if ((key === 'z' && e.shiftKey) || key === 'y') {
        e.preventDefault();
        void history('redo');
      }
    }
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  });

  const member = structure?.members.find((m) => m.id === selected) ?? null;
  const h = grid?.history;
  const frames = grid?.frames ?? [];
  /** What a click at ``p`` would place (ADR 034), bounded by the body the point lies in. */
  function placePreview(p: { x: number; y: number; z: number }) {
    if (!place || !shell) return null;
    const inside = (b: { min: { x: number; y: number; z: number }; max: typeof b.min }) =>
      (['x', 'y', 'z'] as const).every((k) => b.min[k] - 50 <= p[k] && p[k] <= b.max[k] + 50);
    const body = structure?.bodies.find((b) => inside(b.bbox));
    const bb = body?.bbox ?? shell.bbox;
    return previewAt(p, place, frames, structure?.members ?? [], boxes, {
      min: [bb.min.x, bb.min.y, bb.min.z],
      max: [bb.max.x, bb.max.y, bb.max.z],
    });
  }
  const preview = place && !place.picking && placeHover ? placePreview(placeHover) : null;
  const moveAxis: Axis | null =
    member &&
    member.plane &&
    (member.body ?? 'hull') === 'hull' &&
    !['shell_plate', 'deck_plate', 'wall_plate'].includes(member.kind)
      ? member.plane.axis
      : null;

  // Drag in the viewport: transverse members snap to frames, the rest to 10 mm.
  function onMove(deltaMm: number) {
    if (!member?.plane) return;
    const target = member.plane.position_mm + deltaMm;
    const changes: MemberOverride = { ...NO_CHANGE };
    if (member.plane.axis === 'x') {
      const snap = snapToFrame(target, frames);
      if (!snap) return;
      changes.frame = snap.frame;
      changes.offset_mm = snap.offset;
    } else {
      changes.position_mm = Math.round(target / 10) * 10;
    }
    void onOperation({ kind: 'override_member', member_id: member.id, changes });
  }

  useEffect(() => {
    if (!prodOn || !shell || !structure) return;
    if (production?.state_key === structure.state_key) return;
    let cancelled = false;
    fetchProduction(shell.id)
      .then((p) => !cancelled && setProduction(p))
      .catch((e: unknown) => !cancelled && setError(e instanceof Error ? e.message : String(e)));
    return () => {
      cancelled = true;
    };
  }, [prodOn, shell, structure, production?.state_key]);

  function toggleSection() {
    if (section != null) return setSection(null);
    if (!shell) return;
    const turning = structure?.resolved.turning_frame;
    const f = frames.find((fr) => fr.number === turning);
    setSection(f ? f.x + 1 : (shell.bbox.min.x + shell.bbox.max.x) / 2);
  }

  /**
   * Tools that change with the selection (ADR 037): what makes sense for the selected member,
   * or the most used things to add when nothing is selected.
   */
  type ToolId =
    'wall' | 'platform' | 'long' | 'section' | 'similar' | 'ring' | 'copy' | 'isolate' | 'delete';
  function contextTools(): {
    id: ToolId;
    label: string;
    tip: string;
    icon: IconName;
    on?: boolean;
  }[] {
    if (place || range) return [];
    const all = structure?.members ?? [];
    if (!member) {
      if (!structure) return [];
      return [
        {
          id: 'wall',
          label: 'Schot',
          tip: 'Dwarsschot plaatsen: klik in het model',
          icon: 'plate',
        },
        {
          id: 'platform',
          label: 'Platform',
          tip: 'Platform of dek plaatsen: klik in het model',
          icon: 'plate',
        },
        {
          id: 'long',
          label: 'Langs',
          tip: 'Langsspant plaatsen: klik in het model',
          icon: 'stiffener',
        },
        {
          id: 'section',
          label: 'Snede',
          tip: 'Doorsnede aan/uit',
          icon: 'section',
          on: section != null,
        },
      ];
    }
    const ring = ringOf(member, all).length;
    const tools: { id: ToolId; label: string; tip: string; icon: IconName; on?: boolean }[] = [
      {
        id: 'similar',
        label: 'Gelijke',
        tip: `Alle ${kindLabel(member.kind).toLowerCase()} (${similar.length}) tegelijk aanpassen`,
        icon: 'similar',
        on: scope === 'all',
      },
    ];
    if (ring > 1)
      tools.push({
        id: 'ring',
        label: 'Ring',
        tip: `Selecteer spantring Fr ${member.frame} (${ring})`,
        icon: 'ring',
        on: extra.size > 0,
      });
    if (member.frame != null && detailed)
      tools.push({
        id: 'copy',
        label: 'Kopieer',
        tip: 'Aanpassingen kopiëren naar een spantbereik',
        icon: 'copy',
      });
    if (sectionAt(member) != null)
      tools.push({
        id: 'section',
        label: 'Snede',
        tip: 'Doorsnede op dit onderdeel',
        icon: 'section',
        on: section != null,
      });
    tools.push(
      {
        id: 'isolate',
        label: 'Isoleer',
        tip: 'Alleen dit soort onderdelen tonen',
        icon: 'isolate',
        on: hiddenKinds.size > 0,
      },
      {
        id: 'delete',
        label: 'Wis',
        tip: 'Verwijderen (terug te halen in de geschiedenis)',
        icon: 'delete',
      },
    );
    return tools;
  }

  /** Section position (mm) through a member on a frame plane. */
  function sectionAt(m: Member): number | null {
    const x =
      m.plane?.axis === 'x' ? m.plane.position_mm : frames.find((f) => f.number === m.frame)?.x;
    return x == null ? null : x + 1;
  }

  function runTool(id: ToolId) {
    const all = structure?.members ?? [];
    if (id === 'wall') return startPlace('plate', 'x');
    if (id === 'platform') return startPlace('plate', 'z');
    if (id === 'long') return startPlace('stiffener', 'y');
    if (id === 'section')
      return member && section == null ? setSection(sectionAt(member)) : toggleSection();
    if (!member) return;
    if (id === 'similar') return setScope(scope === 'all' ? 'one' : 'all');
    if (id === 'ring') return selectFromModel(member.id, 'ring');
    if (id === 'copy') return setRange({ from: null, hover: null });
    if (id === 'isolate') {
      setHidden(new Set());
      setHiddenKinds(
        hiddenKinds.size > 0
          ? new Set()
          : new Set(all.filter((o) => o.kind !== member.kind).map((o) => o.kind)),
      );
      return;
    }
    setSelected(null);
    void onOperation({ kind: 'delete_member', member_id: member.id });
  }

  const d = shell ? mainDimensions(shell.bbox) : null;
  const dialogNode = member || place ? null : node;
  const features = mergeEdits(toFeatures(ops, structure?.members ?? []), head);
  const guide = steps(!!shell, checked);
  const current = guide.find((g) => g.state === 'current')?.id ?? null;
  const help = hint({
    hasShell: !!shell,
    step: current,
    dialog: dialogNode,
    member: member && !place ? { name: member.name, movable: moveAxis != null } : null,
    place: place ? { kind: place.kind, picking: place.picking != null } : null,
    busy: busy || generating,
    wizard,
    progress,
    range: range != null,
  });
  const similar = member ? similarTo(member, structure?.members ?? []) : [];
  const rangeEnd = range ? (range.hover ?? range.from) : null;
  const rangeTargets =
    member && range && rangeEnd != null
      ? copyTargets(member, structure?.members ?? [], range.from ?? rangeEnd, rangeEnd)
      : [];
  const detailed = !!member?.overridden.some(
    (f) => !['frame', 'offset_mm', 'position_mm'].includes(f),
  );
  /** Members tinted as going along: the copy range, all of the kind, or the extra selection. */
  let marked: ReadonlySet<string> | null = null;
  if (member && range) marked = new Set(rangeTargets);
  else if (member && !place && scope === 'all') marked = new Set(similar.map((m) => m.id));
  else if (member && !place && extra.size > 0) marked = extra;
  /** What the assistant is asked about (ADR 035): the selection as the user sees it. */
  const selectionIds = !member
    ? []
    : scope === 'all'
      ? similar.map((m) => m.id)
      : [member.id, ...[...extra].filter((id) => id !== member.id)];
  // The assistant's answer stays tinted while it is the last thing in the log.
  const previewing =
    agentPreview && agentReply && agentPreview.after === head ? agentPreview : null;
  if (previewing && agentReply && structure)
    marked = touchedBy(agentReply.operations, structure.members);
  const tools = contextTools();
  const status = structure ? modelStatus(structure.members, structure.issues) : null;
  const memberBox = member ? boxes.get(member.id) : undefined;
  const dim =
    member && memberBox && !place && !range && !previewing ? positionDim(member, memberBox) : null;
  const shown = structure ? visibleMembers(structure.members, hidden, hiddenKinds) : [];

  return (
    <div className="app">
      <header className="toolbar">
        <span className="brand">Keel</span>
        {shell && d && (
          <span className="doc" title={shell.filename}>
            {shell.filename}{' '}
            <span className="muted">
              {metres(d.length)} × {metres(d.beam)}
            </span>
          </span>
        )}
        <Tool
          label={shell ? 'Andere romp' : 'Romp laden'}
          tip="Een romp inlezen (STEP of IGES)"
          icon="open"
          onClick={() => input.current?.click()}
          disabled={busy}
          iconOnly={!!shell}
        />
        {shell && (
          <>
            <span className="sep" />
            <Tool
              label="Ongedaan maken"
              tip="Ongedaan maken (⌘Z)"
              icon="undo"
              onClick={() => void history('undo')}
              disabled={busy || !h?.can_undo}
              iconOnly
            />
            <Tool
              label="Opnieuw"
              tip="Opnieuw (⇧⌘Z)"
              icon="redo"
              onClick={() => void history('redo')}
              disabled={busy || !h?.can_redo}
              iconOnly
            />
            <Tool
              label="Passend"
              tip="Alles passend in beeld"
              icon="fit"
              onClick={() => setFit(fit + 1)}
              iconOnly
            />
            <span className="grow" />
            <Tool
              label="Genereer"
              tip="Automatische constructie: opzet, raster, hoofdconstructie, opbouw"
              icon="generate"
              on={wizard || ['grid', 'structure', 'superstructure'].includes(dialogNode ?? '')}
              disabled={!grid}
              onClick={(e) =>
                setMenu({
                  ...below(e),
                  title: 'Genereer',
                  items: [
                    {
                      label: 'Opzet (vragen)',
                      icon: 'generate',
                      onClick: () => {
                        closeDialog();
                        setWizard(true);
                      },
                    },
                    { label: 'Raster', icon: 'grid', onClick: () => openNode('grid') },
                    {
                      label: 'Hoofdconstructie',
                      icon: 'generate',
                      onClick: () => openNode('structure'),
                    },
                    {
                      label: 'Opbouw',
                      icon: 'structure',
                      onClick: () => openNode('superstructure'),
                    },
                  ],
                })
              }
            />
            <Tool
              label="Plaatsen"
              tip="Zelf een plaat of verstijver plaatsen"
              icon="plate"
              on={place != null}
              disabled={busy && !place}
              onClick={(e) =>
                place
                  ? setPlace(null)
                  : setMenu({
                      ...below(e),
                      title: 'Plaatsen',
                      items: PLACE_PRESETS.map(([kind, axis, label]) => ({
                        label,
                        icon: kind === 'plate' ? 'plate' : 'stiffener',
                        onClick: () => startPlace(kind, axis),
                      })),
                    })
              }
            />
            <Tool
              label="Productie"
              tip="Productie: plaatnaden, plaatverdeling en blokken in 3D"
              icon="grid"
              on={prodOn}
              disabled={!structure}
              onClick={() => setProdOn(!prodOn)}
            />
            <Tool
              label="Doorsnede"
              tip="Doorsnede op een spant: toont de echte plaatdiktes"
              icon="section"
              onClick={toggleSection}
              on={section != null}
            />
            {section != null && (
              <span className="section-ctl">
                <input
                  type="range"
                  aria-label="Doorsnede x"
                  min={shell.bbox.min.x}
                  max={shell.bbox.max.x}
                  step={10}
                  value={section}
                  onChange={(e) => setSection(Number(e.target.value))}
                />
                <span className="muted small">x {Math.round(section)}</span>
              </span>
            )}
          </>
        )}
        {(busy || generating) && <span className="spinner" aria-label="Bezig" />}
      </header>
      <div className="main">
        {shell && !panel && (
          <nav className="rail" aria-label="Panelen">
            <button
              className="rail-btn"
              aria-label="Geschiedenis"
              title="Geschiedenis: alle wijzigingen, terugrollen"
              onClick={() => setPanel('features')}
            >
              <Icon name="history" />
              {features.length > 0 && <span className="rail-count">{features.length}</span>}
            </button>
            <button
              className="rail-btn"
              aria-label="Onderdelen"
              title="Onderdelen: zoeken, tonen en verbergen"
              onClick={() => setPanel('parts')}
            >
              <Icon name="parts" />
            </button>
            {tools.length > 0 && <span className="rail-sep" />}
            {tools.map((t) => (
              <button
                key={t.label}
                className={`rail-btn rail-tool${t.on ? ' on' : ''}`}
                title={t.tip}
                aria-label={t.tip}
                aria-pressed={t.on ?? undefined}
                disabled={busy}
                onClick={() => runTool(t.id)}
              >
                <Icon name={t.icon} />
                <span className="rail-label">{t.label}</span>
              </button>
            ))}
          </nav>
        )}
        {shell && panel && (
          <FeaturePanel
            key={panel}
            initialParts={panel === 'parts'}
            onClose={() => setPanel(null)}
            shell={shell}
            features={features}
            head={head}
            members={structure?.members ?? []}
            node={dialogNode}
            selected={selected}
            showStructure={showStructure}
            hidden={hidden}
            hiddenKinds={hiddenKinds}
            onNode={(n) => openNode(dialogNode === n ? null : n)}
            onFeature={onFeature}
            onRollback={(seq) => void rollTo(seq)}
            onSelect={(id) => selectMember(id)}
            onToggleStructure={() => setShowStructure(!showStructure)}
            onToggleKind={(k) => setHiddenKinds(toggleIn(hiddenKinds, k))}
            onToggleMember={(id) => setHidden(toggleIn(hidden, id))}
            onMemberMenu={(m, e) => memberMenu(m, e.clientX, e.clientY)}
            onFeatureMenu={featureMenu}
          />
        )}
        <div className="view" onContextMenu={(e) => e.preventDefault()}>
          <Viewport
            meshUrl={shell?.mesh_url ?? null}
            gridLines={(showGrid || dialogNode === 'grid') && grid ? grid.lines : null}
            structure={
              showStructure && shell && structure ? { shellId: shell.id, members: shown } : null
            }
            onError={setError}
            selected={selected}
            onSelect={selectFromModel}
            dragLabel={
              member?.plane && moveAxis
                ? (d) => moveLabel(moveAxis, member.plane!.position_mm + d, frames)
                : undefined
            }
            sectionMm={section}
            moveAxis={moveAxis}
            onMove={onMove}
            fitSignal={fit}
            marked={marked}
            onHoverPoint={
              range
                ? (pt) => {
                    const f = pt ? snapToFrame(pt.x, frames) : null;
                    setRange((r) => (r ? { ...r, hover: f ? f.frame : null } : r));
                  }
                : place && !place.picking
                  ? setPlaceHover
                  : undefined
            }
            onBoxes={setBoxes}
            memberColors={
              prodOn && production && structure
                ? blockColors(structure.members, boxes, production.blocks)
                : null
            }
            overlay={
              <>
                {preview && !busy && <PlaceGhost preview={preview} />}
                {prodOn && production && (
                  <ProductionLines seams={production.seams} blocks={production.block_lines} />
                )}
                {dim && member && (
                  <DimLabel
                    key={`${member.id}:${dim.value}`}
                    dim={dim}
                    busy={busy}
                    onSet={(v) =>
                      void onOperation({
                        kind: 'override_member',
                        member_id: member.id,
                        changes: {
                          ...NO_CHANGE,
                          ...(dim.field === 'frame'
                            ? { frame: Math.round(v) }
                            : { position_mm: v }),
                        },
                      })
                    }
                  />
                )}
              </>
            }
            selectionBar={
              member && range ? (
                <RangeBar
                  member={member}
                  from={range.from}
                  to={rangeEnd}
                  count={rangeTargets.length}
                  onCancel={() => setRange(null)}
                />
              ) : member && !place && !more && !previewing ? (
                <SelectionBar
                  member={member}
                  profiles={profiles}
                  busy={busy}
                  onOperation={(op) => void onOperation(op)}
                  onMore={() => setMore(true)}
                  onClose={() => setSelected(null)}
                  similar={similar.length}
                  scope={scope}
                  onScope={setScope}
                  others={[...extra]}
                  onRange={
                    member.frame != null && detailed
                      ? () => setRange({ from: null, hover: null })
                      : undefined
                  }
                />
              ) : null
            }
            onMenu={(id, x, y) => {
              const m = structure?.members.find((o) => o.id === id);
              if (m) memberMenu(m, x, y);
            }}
            onPick={
              range && member
                ? (pt) => {
                    const f = snapToFrame(pt.x, frames);
                    if (!f) return;
                    if (range.from == null) return setRange({ from: f.frame, hover: f.frame });
                    const targets = copyTargets(
                      member,
                      structure?.members ?? [],
                      range.from,
                      f.frame,
                    );
                    setRange(null);
                    if (targets.length > 0)
                      void onOperation({
                        kind: 'copy_member_edits',
                        member_id: member.id,
                        targets: targets as [string, ...string[]],
                      });
                  }
                : place
                  ? (p, ids) => {
                      if (!place.picking) {
                        // Click-to-add (ADR 034): place right away, bounded by neighbours.
                        const pv = placePreview(p);
                        if (!pv) return;
                        const op = toAddMember(withPreview(place, pv));
                        if (typeof op === 'string') return setPlaceError(op);
                        void onPlace(op).then((ok) => ok && setPlace(null));
                        return;
                      }
                      const next = withRef(place, structure?.members ?? [], ids);
                      setPlaceError(typeof next === 'string' ? next : null);
                      if (typeof next !== 'string') setPlace(next);
                    }
                  : undefined
            }
          />
          {prodOn && structure && (
            <ProductionCard
              production={production?.state_key === structure.state_key ? production : null}
              weights={production ? blockWeights(structure.members, boxes, production.blocks) : []}
              params={structure.resolved}
              busy={busy}
              onParams={(patch) =>
                void onOperation({
                  kind: 'set_generator_params',
                  params: { ...structure.params, ...patch },
                })
              }
              onClose={() => setProdOn(false)}
            />
          )}
          {place && (
            <PlaceTool
              form={place}
              onChange={setPlace}
              profiles={profiles}
              busy={busy}
              error={placeError}
              onPlace={(op) => void onPlace(op)}
              onClose={() => setPlace(null)}
            />
          )}
          {!place && member && more && (
            <FeatureDialog
              title={member.name}
              icon={member.source === 'manual' ? 'plate' : 'edit'}
              onOk={() => setMore(false)}
              onCancel={() => void cancelDialog()}
            >
              <MemberCard
                member={member}
                profiles={profiles}
                busy={busy}
                onOperation={(op) => void onOperation(op)}
                onClose={closeDialog}
                frames={frames}
                members={structure?.members ?? []}
                templates={structure?.templates ?? []}
              />
            </FeatureDialog>
          )}
          {dialogNode === 'shell' && shell && (
            <FeatureDialog title="Romp" icon="hull" onOk={closeDialog} onCancel={closeDialog}>
              <ShellCard shell={shell} />
            </FeatureDialog>
          )}
          {dialogNode === 'grid' && grid && (
            <FeatureDialog
              title="Raster"
              icon="grid"
              onOk={() => confirm('grid')}
              onCancel={() => void cancelDialog()}
            >
              <GridCard
                view={grid}
                busy={busy}
                visible={showGrid}
                onToggle={() => setShowGrid(!showGrid)}
                onOperation={(op) => void onOperation(op)}
              />
            </FeatureDialog>
          )}
          {dialogNode === 'structure' && grid && (
            <FeatureDialog
              title="Hoofdconstructie"
              icon="generate"
              onOk={() => confirm('structure')}
              onCancel={() => void cancelDialog()}
            >
              <StructureCard
                structure={structure}
                grid={grid.grid}
                busy={busy}
                onOperation={(op) => void onOperation(op)}
              />
            </FeatureDialog>
          )}
          {dialogNode === 'superstructure' && (
            <FeatureDialog
              title="Opbouw"
              icon="structure"
              onOk={() => confirm('superstructure')}
              onCancel={() => void cancelDialog()}
            >
              <SuperstructureCard
                structure={structure}
                busy={busy}
                onOperation={(op) => void onOperation(op)}
                onIsolate={(bodyId) => {
                  setHiddenKinds(new Set());
                  setHidden(
                    new Set(
                      bodyId == null
                        ? []
                        : (structure?.members ?? [])
                            .filter((m) => (m.body ?? 'hull') !== bodyId)
                            .map((m) => m.id),
                    ),
                  );
                }}
              />
            </FeatureDialog>
          )}
          {(dialogNode === 'detail' || dialogNode === 'production') && (
            <FeatureDialog
              title={`${ROUTE.find((r) => r.id === dialogNode)?.label ?? ''} (komt nog)`}
              icon="feature"
              onOk={closeDialog}
              onCancel={closeDialog}
            >
              <RouteCard step={ROUTE.find((r) => r.id === dialogNode)!} />
            </FeatureDialog>
          )}
          {wizard && shell && !(grid && structure) && (
            <WizardPending progress={progress} onClose={() => setWizard(false)} />
          )}
          {wizard && shell && grid && structure && (
            <Wizard
              initial={currentAnswers(structure.resolved, grid.grid)}
              lengthM={mainDimensions(shell.bbox).length}
              hasSuperstructure={structure.bodies.some((b) => b.kind === 'deckhouse')}
              profiles={profiles}
              busy={busy}
              onApply={(a) => void applyWizard(a)}
              onClose={() => setWizard(false)}
            />
          )}
          {!shell && (
            <div className="empty">
              <button className="primary" disabled={busy} onClick={() => input.current?.click()}>
                Romp laden (STEP / IGES)
              </button>
            </div>
          )}
          {shell && !wizard && !place && !member && !dialogNode && (
            <Steps steps={guide} onStep={onStep} />
          )}
          <div className="statusbar" role="status">
            {status && <StatusPill status={status} />}
            <span className="status-hint">{help}</span>
            <span className="status-mouse">
              Draaien: linker muisknop · Schuiven: rechter · Zoomen: scrollen
            </span>
          </div>
          <div className="bottom">
            {error && <div className="issue error">{error}</div>}
            {shell && agent?.available && (
              <AgentBar
                status={agent}
                busy={busy}
                reply={agentReply}
                onAsk={(p) => void ask(p)}
                onDismiss={() => {
                  setAgentReply(null);
                  setAgentPreview(null);
                }}
                placeholder={askPlaceholder(
                  member ? { name: member.name, count: selectionIds.length } : null,
                )}
                previewing={previewing != null}
                onKeep={() => setAgentPreview(null)}
                onUndo={() => {
                  if (!previewing) return;
                  setAgentPreview(null);
                  void rollTo(previewing.base);
                }}
              />
            )}
          </div>
        </div>
      </div>
      {menu && (
        <ContextMenu
          x={menu.x}
          y={menu.y}
          title={menu.title}
          items={menu.items}
          onClose={closeMenu}
        />
      )}
      <input
        ref={input}
        type="file"
        accept=".step,.stp,.iges,.igs"
        hidden
        data-testid="file-input"
        onChange={(e) => void onFile(e.target.files?.[0])}
      />
    </div>
  );
}

function Tool({
  label,
  tip,
  icon,
  onClick,
  on = false,
  disabled = false,
  iconOnly = false,
}: {
  label: string;
  tip: string;
  icon: IconName;
  onClick: (e: MouseEvent<HTMLButtonElement>) => void;
  on?: boolean;
  disabled?: boolean;
  iconOnly?: boolean;
}) {
  return (
    <button
      className={`tool icon-tool${on ? ' on' : ''}`}
      aria-label={label}
      title={tip}
      disabled={disabled}
      onClick={onClick}
    >
      <Icon name={icon} />
      {!iconOnly && <span className="tool-text">{label}</span>}
    </button>
  );
}

/** Open a toolbar menu just under the button that was clicked. */
function below(e: MouseEvent<HTMLButtonElement>): { x: number; y: number } {
  const r = e.currentTarget.getBoundingClientRect();
  return { x: r.left, y: r.bottom + 4 };
}
