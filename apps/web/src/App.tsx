import type {
  AgentReply,
  AgentStatus,
  Cutout,
  DetailKind,
  GeneratorParams,
  GridView,
  Member,
  MemberOverride,
  Operation,
  Production,
  Profile,
  Shell,
  Structure,
  StructureProgress,
} from '@keel/schema';
import { useCallback, useEffect, useMemo, useRef, useState, type MouseEvent } from 'react';
import {
  applyOperation,
  askAgent,
  fetchAgentStatus,
  fetchDemoShell,
  fetchGrid,
  fetchOperations,
  fetchProduction,
  fetchProfiles,
  fetchStructure,
  redo,
  rollback,
  undo,
  uploadShell,
  type GridOp,
} from './api';
import { askPlaceholder, touchedBy } from './assistant';
import { AgentBar } from './components/AgentBar';
import { ContextMenu, type MenuItem } from './components/ContextMenu';
import { DetailMarks } from './components/DetailMarks';
import { DimLabel } from './components/DimLabel';
import { FeaturePanel, type Node } from './components/FeaturePanel';
import { FrameRuler } from './components/FrameRuler';
import { GridCard } from './components/GridCard';
import { Icon, type IconName } from './components/Icons';
import { MemberCard, NO_CHANGE } from './components/MemberCard';
import {
  DetailPanel,
  Inspector,
  KIND_LABEL,
  ProductionPanel,
  ReadyFoot,
  Section,
  ShellPanel,
  SketchPanel,
  StructureSummary,
} from './components/Panels';
import { PlaceGhost } from './components/PlaceGhost';
import { PlaceTool } from './components/PlaceTool';
import { ProductionLines } from './components/ProductionLines';
import { RangeBar } from './components/RangeBar';
import { SelectionBar } from './components/SelectionBar';
import { SketchLayer } from './components/SketchLayer';
import { kindLabel, StructureCard } from './components/StructureCard';
import { SuperstructureCard } from './components/SuperstructureCard';
import { ToolRail } from './components/ToolRail';
import { TopBar } from './components/TopBar';
import { sectionPlanes, Viewport } from './components/Viewport';
import { sectionSlab } from './section';
import { Wizard } from './components/Wizard';
import { copyTargets } from './copy';
import { toFeatures, visibleMembers, type Feature } from './features';
import { mainDimensions, metres } from './format';
import {
  EMPTY_FORM,
  positionDim,
  previewAt,
  toAddMember,
  withPreview,
  withRef,
  type MemberBox,
  type PlaceForm,
} from './place';
import { blockColors, blockWeights } from './production';
import { mergeEdits, moveLabel, ringOf, similarTo, snapToFrame } from './selection';
import { modelStatus, tonnes } from './status';
import { currentAnswers, wizardOps, type WizardAnswers } from './wizard';
import {
  applyTheme,
  frameTicks,
  initialTheme,
  loadSetupDone,
  memberOnFrame,
  mirrorOp,
  PHASES,
  PLACE_TOOL,
  phaseStates,
  placedBy,
  saveSetupDone,
  sketchCutout,
  sketchPlate,
  toolForKey,
  type Phase,
  type SketchShape,
  type Theme,
  type ToolId,
} from './workbench';
import type { Axis } from './components/StructureModel';

const PLATES = new Set(['shell_plate', 'deck_plate', 'wall_plate']);
type CtxId = 'all' | 'ring' | 'move' | 'copy' | 'mirror' | 'sketch' | 'isolate' | 'delete';
const ALL_DETAILS: DetailKind[] = [
  'slot',
  'collar',
  'scallop',
  'drain',
  'lightening',
  'manhole',
  'slot_weld',
  'cutout',
];

/**
 * Keel (ADR 042): five workbenches from skin to production. Top bar with the phases, a tool
 * rail per phase on the left, one inspector on the right, the frame ruler at the bottom and
 * a context bar at the selection. Everything is in English.
 */
export function App() {
  const [theme, setTheme] = useState<Theme>(initialTheme);
  useEffect(() => applyTheme(theme), [theme]);

  const [shell, setShell] = useState<Shell | null>(null);
  const [grid, setGrid] = useState<GridView | null>(null);
  const [structure, setStructure] = useState<Structure | null>(null);
  const [ops, setOps] = useState<Operation[]>([]);
  const [profiles, setProfiles] = useState<Profile[]>([]);
  const [agent, setAgent] = useState<AgentStatus | null>(null);
  const [agentReply, setAgentReply] = useState<AgentReply | null>(null);
  const [agentPreview, setAgentPreview] = useState<{ base: number; after: number } | null>(null);
  const [askOpen, setAskOpen] = useState(false);

  const [phase, setPhase] = useState<Phase>('shell');
  const [setupDone, setSetupDone] = useState(false);
  const [setupTab, setSetupTab] = useState<'questions' | Node>('questions');
  const [tool, setTool] = useState<ToolId>('select');
  const [sectionOn, setSectionOn] = useState(false);
  const [gridOn, setGridOn] = useState(false);
  const [frame, setFrame] = useState<number | null>(null);
  const [drawer, setDrawer] = useState(false);

  const [selected, setSelected] = useState<string | null>(null);
  const [extra, setExtra] = useState<ReadonlySet<string>>(new Set());
  const [scope, setScope] = useState<'one' | 'all'>('one');
  const [moreOpen, setMoreOpen] = useState(false);
  const [range, setRange] = useState<{ from: number | null; hover: number | null } | null>(null);
  const [hidden, setHidden] = useState<ReadonlySet<string>>(new Set());
  const [hiddenKinds, setHiddenKinds] = useState<ReadonlySet<string>>(new Set());
  const [menu, setMenu] = useState<{
    x: number;
    y: number;
    title: string;
    items: MenuItem[];
  } | null>(null);

  const [place, setPlace] = useState<PlaceForm | null>(null);
  const [placeError, setPlaceError] = useState<string | null>(null);
  const [placeHover, setPlaceHover] = useState<{ x: number; y: number; z: number } | null>(null);
  const [boxes, setBoxes] = useState<Map<string, MemberBox>>(() => new Map());

  const [sketchShape, setSketchShape] = useState<SketchShape>('rect');
  const [sketchRadius, setSketchRadius] = useState(50);
  const [draft, setDraft] = useState<Cutout | null>(null);

  const [detailShown, setDetailShown] = useState<ReadonlySet<DetailKind>>(new Set(ALL_DETAILS));
  const [detailHi, setDetailHi] = useState<DetailKind | null>(null);
  const [production, setProduction] = useState<Production | null>(null);

  const [busy, setBusy] = useState(false);
  const [toast, setToast] = useState<{ text: string; error?: boolean } | null>(null);
  const input = useRef<HTMLInputElement>(null);

  useEffect(() => {
    if (!toast) return;
    const t = setTimeout(() => setToast(null), toast.error ? 6000 : 3000);
    return () => clearTimeout(t);
  }, [toast]);
  const fail = useCallback((text: string) => setToast({ text, error: true }), []);

  useEffect(() => {
    fetchAgentStatus()
      .then(setAgent)
      .catch(() => setAgent(null));
    fetchProfiles()
      .then(setProfiles)
      .catch(() => setProfiles([]));
  }, []);

  function openShell(s: Shell) {
    const done = loadSetupDone(s.id);
    setSetupDone(done);
    setPhase(done ? 'structure' : 'setup');
    setSetupTab('questions');
    setShell(s);
  }

  // The demo hull on start, unless the user loaded one in the meantime.
  useEffect(() => {
    let cancelled = false;
    fetchDemoShell()
      .then((s) => {
        if (s && !cancelled)
          setShell((current) => {
            if (current) return current;
            const done = loadSetupDone(s.id);
            setSetupDone(done);
            setPhase(done ? 'structure' : 'setup');
            return s;
          });
      })
      .catch(() => {
        // No demo: the user opens a shell.
      });
    return () => {
      cancelled = true;
    };
  }, []);

  async function run<T>(task: () => Promise<T>): Promise<T | undefined> {
    setBusy(true);
    try {
      return await task();
    } catch (e) {
      fail(e instanceof Error ? e.message : String(e));
      return undefined;
    } finally {
      setBusy(false);
    }
  }

  // The structure is always live; only the latest request may set it.
  const structureSeq = useRef(0);
  const [generating, setGenerating] = useState(false);
  const [progress, setProgress] = useState<StructureProgress | null>(null);
  async function refreshStructure(shellId: string) {
    const seq = ++structureSeq.current;
    setGenerating(true);
    try {
      const s = await fetchStructure(shellId, fetch, {
        onProgress: (p) => seq === structureSeq.current && setProgress(p),
      });
      if (seq === structureSeq.current) setStructure(s);
    } catch (e) {
      if (seq === structureSeq.current) fail(e instanceof Error ? e.message : String(e));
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
      .catch((e: unknown) => !cancelled && fail(e instanceof Error ? e.message : String(e)));
    queueMicrotask(() => void refreshStructure(shell.id));
    return () => {
      cancelled = true;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [shell]);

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

  // Plates and blocks for the production workbench and its readiness checks.
  useEffect(() => {
    if (phase !== 'production' || !shell || !structure) return;
    if (production?.state_key === structure.state_key) return;
    let cancelled = false;
    fetchProduction(shell.id)
      .then((p) => !cancelled && setProduction(p))
      .catch((e: unknown) => !cancelled && fail(e instanceof Error ? e.message : String(e)));
    return () => {
      cancelled = true;
    };
  }, [phase, shell, structure, production?.state_key, fail]);

  async function onFile(file: File | undefined) {
    if (!file) return;
    const s = await run(() => uploadShell(file));
    if (s) {
      setGrid(null);
      setStructure(null);
      setProduction(null);
      clearSelection();
      setAgentReply(null);
      setHidden(new Set());
      setHiddenKinds(new Set());
      setFrame(null);
      openShell(s);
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

  async function onPlace(op: GridOp): Promise<boolean> {
    if (!shell) return false;
    setPlaceError(null);
    let failed: string | null = null;
    setBusy(true);
    let g: GridView | null = null;
    try {
      g = await applyOperation(shell.id, op);
    } catch (e) {
      failed = e instanceof Error ? e.message : String(e);
    } finally {
      setBusy(false);
    }
    if (!g) {
      setPlaceError(failed);
      if (failed) fail(failed);
      return false;
    }
    setGrid(g);
    await refreshStructure(shell.id);
    if (g.history) selectMember(`manual:${g.history.total}`);
    return true;
  }

  const setParams = (patch: Partial<GeneratorParams>) =>
    structure &&
    void onOperation({ kind: 'set_generator_params', params: { ...structure.params, ...patch } });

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

  async function applyWizard(answers: WizardAnswers) {
    if (!shell || !grid || !structure) return;
    const list = wizardOps(
      answers,
      currentAnswers(structure.resolved, grid.grid),
      structure.params,
      grid.grid,
    );
    let g: GridView | undefined;
    for (const op of list) {
      g = await run(() => applyOperation(shell.id, op));
      if (!g) break;
    }
    if (g) setGrid(g);
    saveSetupDone(shell.id);
    setSetupDone(true);
    setPhase('structure');
    if (list.length) await refreshStructure(shell.id);
  }

  function clearSelection() {
    setSelected(null);
    setExtra(new Set());
    setRange(null);
    setMoreOpen(false);
    setScope('one');
    setDraft(null);
  }

  function selectMember(id: string | null) {
    if (id !== selected) {
      setScope('one');
      setMoreOpen(false);
      setDraft(null);
    }
    setExtra(new Set());
    setRange(null);
    setSelected(id);
    const m = structure?.members.find((o) => o.id === id);
    if (m?.frame != null) setFrame(m.frame);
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

  function goPhase(p: Phase) {
    setPhase(p);
    setTool('select');
    setPlace(null);
    setRange(null);
    setDraft(null);
    setDetailHi(null);
  }

  const frames = useMemo(() => grid?.frames ?? [], [grid]);
  const members = useMemo(() => structure?.members ?? [], [structure]);
  const member = members.find((m) => m.id === selected) ?? null;
  const similar = member ? similarTo(member, members) : [];
  const ticks = useMemo(() => frameTicks(frames, members), [frames, members]);

  function onTool(id: ToolId) {
    if (id === 'section') return setSectionOn(!sectionOn);
    if (id === 'grid') return setGridOn(!gridOn);
    setPlace(null);
    setRange(null);
    setDraft(null);
    setPlaceError(null);
    const placing = PLACE_TOOL[id];
    if (placing) {
      setSelected(null);
      setExtra(new Set());
      setPlaceHover(null);
      setPlace({ ...EMPTY_FORM, kind: placing[0], axis: placing[1] });
      setTool(id);
      return;
    }
    if (id === 'delete') return member && deleteMember(member);
    if (id === 'mirror') return member && mirror(member);
    if (id === 'copy') return member && startCopy(member);
    if (id === 'sketch' && !sketchHost(member)) {
      // Sketch on the current frame when nothing suitable is selected.
      const onFrame = frame != null ? memberOnFrame(frame, members) : null;
      if (onFrame) selectMember(onFrame.id);
    }
    setTool(tool === id && id !== 'select' ? 'select' : id);
  }

  function deleteMember(m: Member) {
    clearSelection();
    void onOperation({ kind: 'delete_member', member_id: m.id });
  }

  function mirror(m: Member) {
    const op = placedBy(m.id, ops);
    if (!op) {
      setToast({
        text: 'Generated members are already on both sides. Mirror works on members you placed.',
      });
      return;
    }
    const mirrored = mirrorOp(op);
    if (!mirrored) return setToast({ text: `${m.name} lies on the centre line.` });
    void onPlace(mirrored);
  }

  function startCopy(m: Member) {
    if (m.frame == null)
      return setToast({ text: 'Copy to a frame range works on members on a frame.' });
    if (!detailed(m))
      return setToast({
        text: `${m.name} has no edits of its own yet. Change it first, then copy.`,
      });
    setRange({ from: null, hover: null });
  }

  const detailed = (m: Member) =>
    m.overridden.some((f) => !['frame', 'offset_mm', 'position_mm'].includes(f));

  /** The member a sketch goes on: a planar member that is not skin plating. */
  function sketchHost(m: Member | null): Member | null {
    return m && m.plane && !PLATES.has(m.kind) ? m : null;
  }

  function onFrameClick(f: number) {
    setFrame(f);
    if (range && member) return finishRange(f);
    const m = memberOnFrame(f, members);
    if (m) selectMember(m.id);
    if (!sectionOn) setSectionOn(true);
  }

  function finishRange(f: number) {
    if (!member || !range) return;
    if (range.from == null) return setRange({ from: f, hover: f });
    const targets = copyTargets(member, members, range.from, f);
    setRange(null);
    if (targets.length > 0)
      void onOperation({
        kind: 'copy_member_edits',
        member_id: member.id,
        targets: targets as [string, ...string[]],
      });
  }

  const toggleIn = <T,>(set: ReadonlySet<T>, key: T) => {
    const n = new Set(set);
    if (n.has(key)) n.delete(key);
    else n.add(key);
    return n;
  };
  const closeMenu = useCallback(() => setMenu(null), []);

  function memberMenu(m: Member, x: number, y: number) {
    const anyHidden = hidden.size > 0 || hiddenKinds.size > 0;
    const ring = ringOf(m, members).length;
    const items: MenuItem[] = [
      { label: 'Select', icon: 'edit', onClick: () => selectMember(m.id) },
      ...(ring > 1
        ? [
            {
              label: `Select frame ring Fr ${m.frame} (${ring})`,
              icon: 'ring' as const,
              onClick: () => selectFromModel(m.id, 'ring'),
            },
          ]
        : []),
      {
        label: `Select all ${kindLabel(m.kind).toLowerCase()} (${similarTo(m, members).length})`,
        icon: 'similar',
        onClick: () => {
          selectMember(m.id);
          setScope('all');
        },
      },
      {
        label: 'Hide',
        icon: 'eyeOff',
        onClick: () => {
          if (selected === m.id) clearSelection();
          setHidden(toggleIn(hidden, m.id));
        },
      },
      {
        label: `Isolate ${kindLabel(m.kind).toLowerCase()}`,
        icon: 'isolate',
        onClick: () => {
          setHidden(new Set());
          setHiddenKinds(new Set(members.filter((o) => o.kind !== m.kind).map((o) => o.kind)));
        },
      },
      ...(anyHidden
        ? [
            {
              label: 'Show all',
              icon: 'eye' as const,
              onClick: () => {
                setHidden(new Set());
                setHiddenKinds(new Set());
              },
            },
          ]
        : []),
      {
        label: 'Delete',
        icon: 'delete',
        danger: true,
        disabled: busy,
        onClick: () => deleteMember(m),
      },
    ];
    setMenu({ x, y, title: m.name, items });
  }

  function featureMenu(f: Feature, e: MouseEvent) {
    setMenu({
      x: e.clientX,
      y: e.clientY,
      title: f.label,
      items: [
        {
          label: 'Select',
          icon: 'edit',
          disabled: f.target.kind !== 'member',
          onClick: () => onFeature(f),
        },
        { label: 'Roll back to here', icon: 'restore', onClick: () => void rollTo(f.seq) },
        {
          label: 'Roll forward to the end',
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

  function onFeature(f: Feature) {
    const t = f.target;
    if (t.kind === 'member') {
      if (phase !== 'structure' && phase !== 'detail') setPhase('structure');
      selectMember(t.id);
    } else if (t.kind === 'grid' || t.kind === 'structure') onNode(t.kind);
  }

  function onNode(n: Node) {
    if (n === 'shell') return goPhase('shell');
    goPhase('setup');
    setSetupTab(n);
  }

  // Keyboard: tools per workbench, ⌘K, undo/redo, Esc.
  useEffect(() => {
    function onKey(e: KeyboardEvent) {
      const tag = (e.target as HTMLElement).tagName;
      const typing = tag === 'INPUT' || tag === 'SELECT' || tag === 'TEXTAREA';
      const mod = e.ctrlKey || e.metaKey;
      if (mod && e.key.toLowerCase() === 'k') {
        e.preventDefault();
        if (shell && agent?.available) setAskOpen(!askOpen);
        return;
      }
      if (e.key === 'Escape' && !typing && !menu) {
        if (askOpen) return setAskOpen(false);
        if (range) return setRange(null);
        if (draft) return setDraft(null);
        if (tool !== 'select') {
          setPlace(null);
          return setTool('select');
        }
        if (moreOpen) return setMoreOpen(false);
        if (selected) return clearSelection();
        return;
      }
      if (typing) return;
      if (mod) {
        const key = e.key.toLowerCase();
        if (key === 'z' && !e.shiftKey) {
          e.preventDefault();
          void history('undo');
        } else if ((key === 'z' && e.shiftKey) || key === 'y') {
          e.preventDefault();
          void history('redo');
        }
        return;
      }
      if (!shell || e.altKey) return;
      if (e.key === 'ArrowLeft' || e.key === 'ArrowRight') {
        if (!sectionOn || ticks.length === 0) return;
        const i = ticks.findIndex((t) => t.frame === frame);
        const next =
          ticks[
            Math.max(
              0,
              Math.min(ticks.length - 1, (i < 0 ? 0 : i) + (e.key === 'ArrowLeft' ? -1 : 1)),
            )
          ];
        if (next) onFrameClick(next.frame);
        return;
      }
      const id = toolForKey(phase, e.key);
      if (id) {
        e.preventDefault();
        onTool(id);
      }
    }
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  });

  // ----- derived view state -----

  const turning = structure?.resolved.turning_frame ?? null;
  const memberFrame = member?.plane?.axis === 'x' ? member.frame : null;
  const viewFrame =
    memberFrame ?? frame ?? turning ?? ticks[Math.floor(ticks.length / 2)]?.frame ?? null;
  const frameIdx = ticks.findIndex((t) => t.frame === viewFrame);
  const frameX = frameIdx >= 0 ? ticks[frameIdx]!.x : null;
  // The member a sketch goes on, and its plane; on a frame member the section follows it.
  const host = tool === 'sketch' ? sketchHost(member) : null;
  const hostX = host?.plane?.axis === 'x' ? host.plane.position_mm : null;
  const sectionX = sectionOn ? (hostX ?? frameX) : null;
  // Thin slab around the frame (ADR 045): the frame itself plus short stubs of what it meets.
  const slab = sectionSlab(sectionX);
  const sectionMm = slab?.front ?? null;
  const slabMm = slab?.depth ?? null;
  const clip = useMemo(() => sectionPlanes(sectionMm, slabMm), [sectionMm, slabMm]);

  function placePreview(p: { x: number; y: number; z: number }) {
    if (!place || !shell) return null;
    const inside = (b: { min: { x: number; y: number; z: number }; max: typeof b.min }) =>
      (['x', 'y', 'z'] as const).every((k) => b.min[k] - 50 <= p[k] && p[k] <= b.max[k] + 50);
    const body = structure?.bodies.find((b) => inside(b.bbox));
    const bb = body?.bbox ?? shell.bbox;
    return previewAt(p, place, frames, members, boxes, {
      min: [bb.min.x, bb.min.y, bb.min.z],
      max: [bb.max.x, bb.max.y, bb.max.z],
    });
  }
  const preview = place && !place.picking && placeHover ? placePreview(placeHover) : null;
  const moveAxis: Axis | null =
    tool === 'move' &&
    member &&
    member.plane &&
    (member.body ?? 'hull') === 'hull' &&
    !PLATES.has(member.kind)
      ? member.plane.axis
      : null;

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

  const rangeEnd = range ? (range.hover ?? range.from) : null;
  const rangeTargets =
    member && range && rangeEnd != null
      ? copyTargets(member, members, range.from ?? rangeEnd, rangeEnd)
      : [];
  const rangeFrames = useMemo(() => {
    if (!range || rangeEnd == null) return null;
    const lo = Math.min(range.from ?? rangeEnd, rangeEnd);
    const hi = Math.max(range.from ?? rangeEnd, rangeEnd);
    return new Set(ticks.filter((t) => t.frame >= lo && t.frame <= hi).map((t) => t.frame));
  }, [range, rangeEnd, ticks]);

  let marked: ReadonlySet<string> | null = null;
  if (member && range) marked = new Set(rangeTargets);
  else if (member && scope === 'all') marked = new Set(similar.map((m) => m.id));
  else if (member && extra.size > 0) marked = extra;
  const selectionIds = !member
    ? []
    : scope === 'all'
      ? similar.map((m) => m.id)
      : [member.id, ...[...extra].filter((id) => id !== member.id)];
  const previewing =
    agentPreview && agentReply && agentPreview.after === head ? agentPreview : null;
  if (previewing && agentReply && structure)
    marked = touchedBy(agentReply.operations, structure.members);

  // Memoised: a new array on every render would reload the meshes in a loop (isolate hung).
  const shown = useMemo(
    () => visibleMembers(members, hidden, hiddenKinds),
    [members, hidden, hiddenKinds],
  );
  const states = phaseStates({
    hasShell: !!shell,
    shellErrors: shell?.issues.filter((i) => i.severity === 'error').length ?? 0,
    setupDone,
    structure,
    oversize:
      production && structure && production.state_key === structure.state_key
        ? production.oversize.length
        : null,
  });
  const prod =
    production && structure && production.state_key === structure.state_key ? production : null;
  const weights = prod && structure ? blockWeights(structure.members, boxes, prod.blocks) : [];
  const memberBox = member ? boxes.get(member.id) : undefined;
  const dim =
    member && memberBox && tool === 'move' && !previewing ? positionDim(member, memberBox) : null;
  const features = mergeEdits(toFeatures(ops, members), head);
  const status = structure ? modelStatus(structure.members, structure.issues) : null;

  const hint = (() => {
    if (!shell) return 'Open a STEP or IGES skin model to start.';
    if (generating)
      return progress && progress.total > 0
        ? `Building structure… ${progress.done} of ${progress.total} members`
        : 'Building structure…';
    if (range)
      return range.from == null
        ? 'Click the first frame of the range, in the model or the ruler.'
        : 'Now click the last frame.';
    if (place)
      return place.picking
        ? 'Click the member that bounds it.'
        : 'Click in the model where it goes. It is bounded by its neighbours.';
    if (tool === 'sketch')
      return host
        ? `Drag on ${host.name} to draw.`
        : 'Select a frame, bulkhead or deck to sketch on.';
    if (tool === 'move')
      return member
        ? 'Drag the arrow, or click the dimension to type a value.'
        : 'Select a member to move.';
    if (phase === 'setup') return 'Answer three questions; Keel builds the structure from them.';
    if (phase === 'detail')
      return 'Every slot, collar, scallop and drain hole is a dot. Click a kind to highlight it.';
    if (phase === 'production')
      return 'Seams, plates and blocks. Clear every check to mark it production ready.';
    if (member) return 'Edit it on the right. Shift-click adds, double-click takes the frame ring.';
    return 'Click a member to edit it, or a frame in the ruler for its section.';
  })();

  // ----- inspector -----

  function inspector() {
    if (!shell) return null;
    if (phase === 'shell')
      return (
        <Inspector
          eyebrow="Shell"
          title={shell.filename}
          lead="The skin model as read. Plating lies inside it."
          foot={
            <button className="k-btn primary block" onClick={() => goPhase('setup')}>
              Continue to Setup
            </button>
          }
        >
          <ShellPanel shell={shell} structure={structure} />
        </Inspector>
      );
    if (phase === 'setup') {
      const tabs: [typeof setupTab, string][] = [
        ['questions', 'Questions'],
        ['grid', 'Grid'],
        ['structure', 'Hull'],
        ['superstructure', 'Deckhouse'],
      ];
      return (
        <Inspector eyebrow="Setup" title="How the structure is laid out">
          <div className="k-seg full" role="tablist" aria-label="Setup">
            {tabs.map(([id, label]) => (
              <button
                key={id}
                role="tab"
                aria-selected={setupTab === id}
                className={setupTab === id ? 'on' : ''}
                onClick={() => setSetupTab(id)}
              >
                {label}
              </button>
            ))}
          </div>
          {!grid || !structure ? (
            <Section>
              <p className="k-lead">{hint}</p>
              <div className="k-progress">
                <i
                  style={{
                    width: `${progress && progress.total ? (100 * progress.done) / progress.total : 15}%`,
                  }}
                />
              </div>
            </Section>
          ) : setupTab === 'questions' ? (
            <Wizard
              key={structure.state_key}
              inline
              initial={currentAnswers(structure.resolved, grid.grid)}
              lengthM={mainDimensions(shell.bbox).length}
              hasSuperstructure={structure.bodies.some((b) => b.kind === 'deckhouse')}
              profiles={profiles}
              busy={busy}
              onApply={(a) => void applyWizard(a)}
              onClose={() => goPhase('structure')}
            />
          ) : setupTab === 'grid' ? (
            <div className="k-embed">
              <GridCard
                view={grid}
                busy={busy}
                visible={gridOn}
                onToggle={() => setGridOn(!gridOn)}
                onOperation={(op) => void onOperation(op)}
              />
            </div>
          ) : setupTab === 'structure' ? (
            <div className="k-embed">
              <StructureCard
                structure={structure}
                grid={grid.grid}
                busy={busy}
                onOperation={(op) => void onOperation(op)}
              />
            </div>
          ) : (
            <div className="k-embed">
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
                        : members.filter((m) => (m.body ?? 'hull') !== bodyId).map((m) => m.id),
                    ),
                  );
                }}
              />
            </div>
          )}
        </Inspector>
      );
    }
    if (!structure)
      return (
        <Inspector eyebrow={PHASES.find((p) => p.id === phase)!.label} title="Building structure">
          <p className="k-lead">{hint}</p>
        </Inspector>
      );
    if (tool === 'sketch')
      return (
        <Inspector
          eyebrow="Sketch on plane"
          title={host ? host.name : 'Pick a plane'}
          lead="Draw a rectangle or circle. Cut it out of the member, or make it a plate."
          onClose={() => onTool('select')}
        >
          <SketchPanel
            host={host}
            shape={sketchShape}
            onShape={setSketchShape}
            radius={sketchRadius}
            onRadius={setSketchRadius}
            draft={draft}
            onDraft={setDraft}
            busy={busy}
            onCut={() => {
              if (!host || !draft) return;
              void onOperation({
                kind: 'override_member',
                member_id: host.id,
                changes: { ...NO_CHANGE, cutouts: [...host.cutouts, draft] },
              });
              setDraft(null);
            }}
            onPlate={
              host?.plane?.axis === 'x' && host.frame != null
                ? () => {
                    if (!draft || host.frame == null) return;
                    void onPlace(sketchPlate(host.frame, draft, host.thickness_mm ?? null));
                    setDraft(null);
                  }
                : null
            }
          />
        </Inspector>
      );
    if (phase === 'structure' && place)
      return (
        <Inspector
          eyebrow="Add"
          title={PLACE_TITLE[tool] ?? 'Add member'}
          onClose={() => onTool('select')}
        >
          <div className="k-embed">
            <PlaceTool
              form={place}
              onChange={setPlace}
              profiles={profiles}
              busy={busy}
              error={placeError}
              onPlace={(op) =>
                void onPlace(op).then((ok) => {
                  if (!ok) return;
                  setPlace(null);
                  setTool('select');
                })
              }
              onClose={() => onTool('select')}
            />
          </div>
        </Inspector>
      );
    if (phase === 'detail')
      return (
        <Inspector
          eyebrow="Detail"
          title={member ? member.name : 'All details'}
          lead={
            member
              ? 'Details on this member. Press K to sketch a cut-out.'
              : `${status?.members ?? 0} members. Details follow every change.`
          }
          onClose={member ? clearSelection : undefined}
        >
          <DetailPanel
            structure={structure}
            members={member ? [member] : members}
            shown={detailShown}
            highlight={detailHi}
            busy={busy}
            onShow={(k) => setDetailShown(toggleIn(detailShown, k))}
            onHighlight={setDetailHi}
            onParams={setParams}
          />
        </Inspector>
      );
    if (phase === 'production')
      return (
        <Inspector
          eyebrow="Production"
          title={structure.production_ready ? 'Production ready' : 'Plates and blocks'}
          foot={
            <ReadyFoot
              structure={structure}
              production={prod}
              busy={busy}
              onMark={() => void onOperation({ kind: 'mark_production_ready' })}
            />
          }
        >
          <ProductionPanel
            structure={structure}
            production={prod}
            weights={weights}
            busy={busy}
            onParams={setParams}
          />
        </Inspector>
      );
    if (member)
      return (
        <Inspector
          eyebrow={kindLabel(member.kind)}
          title={
            <>
              {member.name}
              {extra.size > 0 && <span className="muted"> + {extra.size} more</span>}
            </>
          }
          lead={memberLead(member)}
          onClose={clearSelection}
        >
          <div className="k-embed">
            <SelectionBar
              member={member}
              profiles={profiles}
              busy={busy}
              onOperation={(op) => void onOperation(op)}
              similar={similar.length}
              scope={scope}
              onScope={setScope}
              others={[...extra]}
              onRange={
                member.frame != null && detailed(member) ? () => startCopy(member) : undefined
              }
            />
          </div>
          <button
            className="k-fold"
            aria-expanded={moreOpen}
            onClick={() => setMoreOpen(!moreOpen)}
          >
            {moreOpen ? '▾' : '▸'} All details
          </button>
          {moreOpen && (
            <div className="k-embed">
              <MemberCard
                member={member}
                profiles={profiles}
                busy={busy}
                onOperation={(op) => void onOperation(op)}
                onClose={clearSelection}
                frames={frames}
                members={members}
                templates={structure.templates}
              />
            </div>
          )}
        </Inspector>
      );
    return (
      <Inspector
        eyebrow="Structure"
        title={`${metres(mainDimensions(shell.bbox).length)} ${structure.bodies.length > 1 ? 'hull and deckhouse' : 'hull'}`}
        lead="Click a member to edit it, or add one with the tools on the left."
      >
        <StructureSummary structure={structure} />
      </Inspector>
    );
  }

  function memberLead(m: Member): string {
    const parts: string[] = [];
    if (m.frame != null) parts.push(`Fr ${m.frame}`);
    if (m.profile) parts.push(m.profile.designation);
    else if (m.thickness_mm != null) parts.push(`${m.thickness_mm} mm`);
    parts.push(m.material === 'aluminium' ? 'aluminium' : 'steel');
    if (m.source === 'manual') parts.push('placed by hand');
    else if (m.overridden.length > 0) parts.push('edited');
    return parts.join(' · ');
  }

  // ----- context bar at the selection -----

  function runCtx(id: CtxId) {
    if (!member) return;
    if (id === 'all') return setScope(scope === 'all' ? 'one' : 'all');
    if (id === 'ring') return selectFromModel(member.id, 'ring');
    if (id === 'move' || id === 'sketch') return onTool(id);
    if (id === 'copy') return startCopy(member);
    if (id === 'mirror') return mirror(member);
    if (id === 'delete') return deleteMember(member);
    setHidden(new Set());
    setHiddenKinds(
      hiddenKinds.size > 0
        ? new Set()
        : new Set(members.filter((o) => o.kind !== member.kind).map((o) => o.kind)),
    );
  }

  function contextBar() {
    if (!member || tool === 'sketch' || place || previewing) return null;
    if (range)
      return (
        <RangeBar
          member={member}
          from={range.from}
          to={rangeEnd}
          count={rangeTargets.length}
          onCancel={() => setRange(null)}
        />
      );
    const ring = ringOf(member, members).length;
    const items: { id: CtxId; label: string; icon: IconName; on?: boolean; danger?: boolean }[] = [
      { id: 'all', label: `All ${similar.length}`, icon: 'similar', on: scope === 'all' },
    ];
    if (ring > 1) items.push({ id: 'ring', label: 'Ring', icon: 'ring', on: extra.size > 0 });
    if (phase === 'structure') {
      items.push({ id: 'move', label: 'Move', icon: 'move', on: tool === 'move' });
      if (member.frame != null) items.push({ id: 'copy', label: 'Copy to…', icon: 'copy' });
      if (member.source === 'manual') items.push({ id: 'mirror', label: 'Mirror', icon: 'mirror' });
    }
    if (sketchHost(member)) items.push({ id: 'sketch', label: 'Sketch', icon: 'sketch' });
    items.push(
      { id: 'isolate', label: 'Isolate', icon: 'isolate', on: hiddenKinds.size > 0 },
      { id: 'delete', label: 'Delete', icon: 'delete', danger: true },
    );
    return <CtxBar name={member.name} items={items} disabled={busy} onRun={runCtx} />;
  }

  const d = shell ? mainDimensions(shell.bbox) : null;
  const askOn = askOpen && shell && agent?.available;
  const ctxBar = contextBar();
  // While sketching, clicks belong to the drawing plane.
  const ignoreSelect = () => {};

  return (
    <div className="k-app">
      <TopBar
        file={
          shell && d ? (
            <>
              <strong title={shell.filename}>{shell.filename}</strong>
              <span className="mono">
                {metres(d.length)} × {metres(d.beam)}
              </span>
              {status && <span className="mono">{tonnes(status.weightT)}</span>}
            </>
          ) : null
        }
        phase={phase}
        states={states}
        onPhase={goPhase}
        hasShell={!!shell}
        canUndo={!busy && !!grid?.history?.can_undo}
        canRedo={!busy && !!grid?.history?.can_redo}
        onUndo={() => void history('undo')}
        onRedo={() => void history('redo')}
        onAsk={() => setAskOpen(!askOpen)}
        askAvailable={!!agent?.available}
        theme={theme}
        onTheme={() => setTheme(theme === 'dark' ? 'light' : 'dark')}
        onOpen={() => input.current?.click()}
        onHistory={() => setDrawer(!drawer)}
        historyOpen={drawer}
        busy={busy || generating}
      />
      <div className="k-body">
        <div className="k-view" onContextMenu={(e) => e.preventDefault()}>
          <Viewport
            theme={theme}
            meshUrl={shell?.mesh_url ?? null}
            gridLines={
              (gridOn || (phase === 'setup' && setupTab === 'grid')) && grid ? grid.lines : null
            }
            structure={
              shell && structure && phase !== 'shell' ? { shellId: shell.id, members: shown } : null
            }
            onError={fail}
            selected={selected}
            onSelect={host ? ignoreSelect : selectFromModel}
            dragLabel={
              member?.plane && moveAxis
                ? (dm) => moveLabel(moveAxis, member.plane!.position_mm + dm, frames)
                : undefined
            }
            sectionMm={sectionMm}
            slabMm={slabMm}
            moveAxis={moveAxis}
            onMove={onMove}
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
              phase === 'production' && prod && structure
                ? blockColors(structure.members, boxes, prod.blocks)
                : null
            }
            onMenu={(id, x, y) => {
              const m = members.find((o) => o.id === id);
              if (m) memberMenu(m, x, y);
            }}
            onPick={
              tool === 'sketch'
                ? undefined
                : range && member
                  ? (pt) => {
                      const f = snapToFrame(pt.x, frames);
                      if (f) finishRange(f.frame);
                    }
                  : place
                    ? (p, ids) => {
                        if (!place.picking) {
                          const pv = placePreview(p);
                          if (!pv) return;
                          const op = toAddMember(withPreview(place, pv));
                          if (typeof op === 'string') return setPlaceError(op);
                          void onPlace(op).then((ok) => {
                            if (!ok) return;
                            setPlace(null);
                            setTool('select');
                          });
                          return;
                        }
                        const next = withRef(place, members, ids);
                        setPlaceError(typeof next === 'string' ? next : null);
                        if (typeof next !== 'string') setPlace(next);
                      }
                    : undefined
            }
            overlay={
              <>
                {preview && !busy && <PlaceGhost preview={preview} />}
                {phase === 'production' && prod && (
                  <ProductionLines seams={prod.seams} blocks={prod.block_lines} />
                )}
                {phase === 'detail' && structure && (
                  <DetailMarks
                    members={member ? [member, ...members.filter((m) => extra.has(m.id))] : shown}
                    kinds={detailShown}
                    highlight={detailHi}
                    clip={clip}
                  />
                )}
                {host?.plane && (
                  <SketchLayer
                    axis={host.plane.axis}
                    position={host.plane.position_mm}
                    shape={sketchShape}
                    size={shell ? Math.max(mainDimensions(shell.bbox).length, 10000) * 1.2 : 100000}
                    onSketch={(a, b) => {
                      const c = sketchCutout(a, b, sketchShape, sketchRadius);
                      if (c) setDraft(c);
                    }}
                  />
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
          />
        </div>

        {shell && (
          <ToolRail
            phase={phase}
            active={tool}
            on={
              new Set<ToolId>([
                ...(sectionOn ? (['section'] as ToolId[]) : []),
                ...(gridOn ? (['grid'] as ToolId[]) : []),
              ])
            }
            hasSelection={!!member}
            disabled={!structure && phase !== 'shell' && phase !== 'setup'}
            onTool={onTool}
          />
        )}

        {shell && (
          <div className="k-topbar">
            <div className={`k-hint${generating || busy ? ' busy' : ''}`} role="status">
              {hint}
            </div>
            {sectionOn && viewFrame != null && (
              <div className="k-seg" aria-label="Section">
                <button className="on" onClick={() => setSectionOn(false)} title="Section off (S)">
                  Section Fr {viewFrame} ✕
                </button>
              </div>
            )}
          </div>
        )}

        {inspector()}

        {ctxBar && <div className="k-ctx">{ctxBar}</div>}

        {shell && structure && ticks.length > 0 && phase !== 'shell' && (
          <FrameRuler
            ticks={ticks}
            current={sectionOn || member ? viewFrame : null}
            inRange={rangeFrames}
            onFrame={onFrameClick}
            onHover={range ? (f) => setRange((r) => (r ? { ...r, hover: f } : r)) : undefined}
          />
        )}

        {drawer && shell && (
          <div className="k-float k-drawer">
            <FeaturePanel
              initialParts={false}
              onClose={() => setDrawer(false)}
              shell={shell}
              features={features}
              head={head}
              members={members}
              node={null}
              selected={selected}
              showStructure
              hidden={hidden}
              hiddenKinds={hiddenKinds}
              onNode={onNode}
              onFeature={onFeature}
              onRollback={(seq) => void rollTo(seq)}
              onSelect={(id) => selectMember(id)}
              onToggleStructure={() => {
                setHidden(new Set());
                setHiddenKinds(
                  hiddenKinds.size > 0 ? new Set() : new Set(members.map((m) => m.kind)),
                );
              }}
              onToggleKind={(k) => setHiddenKinds(toggleIn(hiddenKinds, k))}
              onToggleMember={(id) => setHidden(toggleIn(hidden, id))}
              onMemberMenu={(m, e) => memberMenu(m, e.clientX, e.clientY)}
              onFeatureMenu={featureMenu}
            />
          </div>
        )}

        {askOn && (
          <div className="k-float k-ask">
            <AgentBar
              status={agent}
              busy={busy}
              reply={agentReply}
              autoFocus
              onAsk={(p) => void ask(p)}
              onDismiss={() => {
                setAgentReply(null);
                setAgentPreview(null);
                setAskOpen(false);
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
          </div>
        )}

        {!shell && (
          <div className="k-empty">
            <h1>Start with a skin model</h1>
            <p>STEP or IGES, hull and superstructure. Keel builds the structure inside it.</p>
            <button
              className="k-btn primary"
              disabled={busy}
              onClick={() => input.current?.click()}
            >
              <Icon name="open" size={16} />
              Open shell
            </button>
          </div>
        )}

        {toast && (
          <div className={`k-toast${toast.error ? ' error' : ''}`} role="alert">
            {toast.text}
          </div>
        )}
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

function CtxBar({
  name,
  items,
  disabled,
  onRun,
}: {
  name: string;
  items: { id: CtxId; label: string; icon: IconName; on?: boolean; danger?: boolean }[];
  disabled: boolean;
  onRun: (id: CtxId) => void;
}) {
  return (
    <div
      className="k-ctx-bar"
      role="toolbar"
      aria-label={`${name} actions`}
      onPointerDown={(e) => e.stopPropagation()}
    >
      {items.map((it) => (
        <button
          key={it.id}
          className={`${it.on ? 'on' : ''}${it.danger ? ' danger' : ''}`}
          disabled={disabled}
          onClick={() => onRun(it.id)}
        >
          <Icon name={it.icon} size={15} />
          {it.label}
        </button>
      ))}
    </div>
  );
}

const PLACE_TITLE: Partial<Record<ToolId, string>> = {
  bulkhead: 'Transverse bulkhead',
  long_bulkhead: 'Longitudinal bulkhead',
  platform: 'Deck or platform',
  frame: 'Frame',
  longitudinal: 'Longitudinal',
};

// Keep the label map reachable for the parts drawer and tests.
export { KIND_LABEL };
