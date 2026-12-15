import type { ThreeEvent } from '@react-three/fiber';
import type { Member } from '@keel/schema';
import { Html, TransformControls } from '@react-three/drei';
import { useEffect, useMemo, useRef, useState, type ReactNode } from 'react';
import * as THREE from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import type { MemberBox } from '../place';
import { sectionOutline } from '../section';
import { addEdges } from './Studio';

const HIGHLIGHT = new THREE.Color('#2f6fe0');
/** Hover (ADR 027): a light tint towards this colour shows what a click would select. */
const HOVER = new THREE.Color('#7fb0ff');
/** Members a change to "all of this kind" reaches (ADR 030). */
const MARKED = new THREE.Color('#f0883e');
const UNCHECKED = '#b8c0c8';
/** Section caps (ADR 045): the member colour pulled towards this, so cuts read as cuts. */
const CAP = new THREE.Color('#1b232c');
const OUTLINE = '#0b1016';

export type Axis = 'x' | 'y' | 'z';

/**
 * Generated members, one glTF node per member (member id in the node's extras). glTF is Y-up, so
 * rotate back to ship axes like the hull. Clicking a member reports its id.
 *
 * Section view: a clipping plane at x = ``section`` (metres) removes everything fore of it;
 * back faces drawn in a dark colour fill the cut solids, so plate thickness shows.
 * Move: an arrow on the selected member along ``moveAxis``; the drag is reported in mm.
 */
/**
 * Prepared member meshes by mesh key, shared by every render. A member's key changes only
 * when its geometry changes, so after an edit only the changed members are fetched.
 */
const meshCache = new Map<string, THREE.Mesh>();
const loader = new GLTFLoader();

function prepare(mesh: THREE.Mesh) {
  // Own material per mesh so highlighting one member does not colour the rest.
  mesh.material = (mesh.material as THREE.Material).clone();
  const m = mesh.material as THREE.MeshStandardMaterial;
  m.userData.baseColor = m.color.clone();
  m.userData.transparent = m.transparent;
  m.userData.opacity = m.opacity;
  m.userData.side = m.side;
  m.envMapIntensity = 0.6;
  // Push faces back a little so their edge lines draw cleanly on top.
  m.polygonOffset = true;
  m.polygonOffsetFactor = 1;
  m.polygonOffsetUnits = 1;
  if (m.transparent) m.depthWrite = false;
  addEdges(mesh, '#1f2a36', m.transparent ? 0.25 : 0.7);
  // Section cap: the inside of the solid, only visible where the clip plane cuts it.
  const cap = new THREE.Mesh(
    mesh.geometry,
    // Pushed well back so it never beats a front face, only shows through the cut.
    new THREE.MeshBasicMaterial({
      color: m.color.clone().lerp(CAP, 0.45),
      side: THREE.BackSide,
      polygonOffset: true,
      polygonOffsetFactor: 8,
      polygonOffsetUnits: 8,
    }),
  );
  cap.raycast = () => {};
  cap.visible = false;
  cap.userData.cap = true;
  mesh.add(cap);
}

async function loadMeshes(shellId: string, keys: string[]) {
  const res = await fetch(`/api/shells/${shellId}/meshes`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ keys }),
  });
  if (!res.ok) throw new Error(`Meshes: ${res.status} ${res.statusText}`);
  const gltf = await loader.parseAsync(await res.arrayBuffer(), '');
  const found: THREE.Mesh[] = [];
  gltf.scene.traverse((o) => {
    if ((o as THREE.Mesh).isMesh && typeof o.userData.key === 'string') found.push(o as THREE.Mesh);
  });
  for (const mesh of found) {
    prepare(mesh);
    meshCache.set(mesh.userData.key as string, mesh);
  }
}

/** Drop cached meshes no longer in use once the cache grows well past the structure. */
function prune(inUse: Set<string>) {
  if (meshCache.size < 2 * inUse.size + 200) return;
  for (const [key, mesh] of meshCache) {
    if (inUse.has(key)) continue;
    mesh.traverse((o) => {
      const any = o as THREE.Mesh;
      if (any.geometry) any.geometry.dispose();
      const mat = any.material as THREE.Material | undefined;
      mat?.dispose();
    });
    meshCache.delete(key);
  }
}

/**
 * The structure, one mesh per member (member id in the glTF node's extras). glTF is Y-up, so
 * rotate back to ship axes like the hull. Clicking a member reports its id.
 *
 * Meshes are fetched by mesh key and cached, so an edit only transfers the changed members.
 * Section view: a clipping plane at x = ``section`` (metres) removes everything fore of it;
 * back faces drawn in a dark colour fill the cut solids, so plate thickness shows.
 * Move: an arrow on the selected member along ``moveAxis``; the drag is reported in mm and
 * the member stays where it was dropped until the updated structure arrives.
 */
export function StructureModel({
  shellId,
  members,
  selected,
  onSelect,
  colors = null,
  clip = null,
  moveAxis = null,
  onMove,
  onPick,
  onMenu,
  onError,
  bar = null,
  marked = null,
  dragLabel,
  onHoverPoint,
  onBoxes,
}: {
  shellId: string;
  members: Member[];
  selected: string | null;
  /** Click: plain, Shift (add to the selection) or double click (the whole frame ring). */
  onSelect: (id: string | null, mode?: 'add' | 'ring') => void;
  /** Colour per member id (e.g. rule-check status); members not in the map are grey. */
  colors?: Map<string, string> | null;
  clip?: THREE.Plane[] | null;
  moveAxis?: Axis | null;
  onMove?: (deltaMm: number) => void;
  /** Place tool: report the clicked point and every member under the cursor, nearest first. */
  onPick?: (point: { x: number; y: number; z: number }, memberIds: string[]) => void;
  /** Right click (without dragging) on a member: open its context menu at the cursor. */
  onMenu?: (id: string, clientX: number, clientY: number) => void;
  onError?: (message: string) => void;
  /** Context bar shown next to the selected member (ADR 027). */
  bar?: ReactNode;
  /** Members to tint as "goes along" with the selection. */
  marked?: ReadonlySet<string> | null;
  /** Live dimension while dragging the move arrow (ADR 031), from the drag in mm. */
  dragLabel?: (deltaMm: number) => string;
  /** Range tools (ADR 032): the model point under the cursor, ship axes in mm. */
  onHoverPoint?: (point: { x: number; y: number; z: number } | null) => void;
  /** Click-to-add (ADR 034): every member's box in ship axes (mm), after each load. */
  onBoxes?: (boxes: Map<string, MemberBox>) => void;
}) {
  const [dragMm, setDragMm] = useState<number | null>(null);
  const [hovered, setHovered] = useState<string | null>(null);
  const object = useMemo(() => new THREE.Group(), []);
  const [version, setVersion] = useState(0);
  useEffect(() => {
    let cancelled = false;
    const keys = members.map((m) => m.mesh_key).filter((k): k is string => !!k);
    const missing = keys.filter((k) => !meshCache.has(k));
    (missing.length > 0 ? loadMeshes(shellId, missing) : Promise.resolve())
      .then(() => {
        if (cancelled) return;
        object.clear();
        for (const key of keys) {
          const mesh = meshCache.get(key);
          if (!mesh) continue;
          // Undo a drag preview: the member now comes from the server at its new place.
          const u = mesh.userData as { p0?: THREE.Vector3 };
          if (u.p0) mesh.position.copy(u.p0);
          u.p0 = undefined;
          object.add(mesh);
        }
        prune(new Set(keys));
        setVersion((v) => v + 1);
      })
      .catch((e: unknown) => {
        if (!cancelled) onError?.(e instanceof Error ? e.message : String(e));
      });
    return () => {
      cancelled = true;
    };
  }, [shellId, members, object, onError]);

  useEffect(() => {
    object.traverse((o) => {
      const mesh = o as THREE.Mesh;
      if (!mesh.isMesh && !(o as THREE.LineSegments).isLineSegments) return;
      const mat = mesh.material as THREE.Material;
      mat.clippingPlanes = clip;
      if (mesh.userData.cap) {
        mesh.visible = clip !== null;
        return;
      }
      if (!mesh.isMesh || mesh.userData.edges) return;
      const m = mat as THREE.MeshStandardMaterial;
      // In section everything is solid, so the cut shows real thickness.
      m.transparent = clip ? false : (m.userData.transparent as boolean);
      m.opacity = clip ? 1 : (m.userData.opacity as number);
      // Members are closed solids: in section only their front faces draw, so the inside
      // shows the cap colour where the plane cuts them (the glTF is double sided).
      m.side = clip ? THREE.FrontSide : (m.userData.side as THREE.Side);
      m.depthWrite = !m.transparent;
      m.needsUpdate = true;
    });
  }, [object, clip, version]);

  // Section outline (ADR 045): where the front clip plane cuts each member, as lines.
  const [outline, setOutline] = useState<THREE.BufferGeometry | null>(null);
  useEffect(() => {
    const front = clip?.[0];
    if (!front || !group.current) return setOutline(null);
    group.current.updateMatrixWorld(true);
    const geo = new THREE.BufferGeometry();
    geo.setAttribute('position', new THREE.BufferAttribute(sectionOutline(object, front), 3));
    setOutline(geo);
    return () => geo.dispose();
  }, [object, clip, version]);

  useEffect(() => {
    object.traverse((o) => {
      const mesh = o as THREE.Mesh;
      if (!mesh.isMesh || mesh.userData.cap) return;
      const m = mesh.material as THREE.MeshStandardMaterial;
      const id = memberId(mesh);
      if (id !== null && id === selected) m.color.copy(HIGHLIGHT);
      else if (colors) m.color.set((id !== null && colors.get(id)) || UNCHECKED);
      else m.color.copy(m.userData.baseColor as THREE.Color);
      if (id !== null && id !== selected && marked?.has(id)) m.color.lerp(MARKED, 0.6);
      if (id !== null && id === hovered && id !== selected) m.color.lerp(HOVER, 0.45);
    });
  }, [object, selected, hovered, marked, colors, version]);

  useEffect(() => {
    document.body.style.cursor = hovered ? 'pointer' : '';
    return () => {
      document.body.style.cursor = '';
    };
  }, [hovered]);

  useEffect(() => {
    if (!onBoxes || !group.current) return;
    group.current.updateMatrixWorld(true);
    const boxes = new Map<string, MemberBox>();
    const box = new THREE.Box3();
    for (const mesh of object.children) {
      const id = memberId(mesh);
      if (!id) continue;
      box.setFromObject(mesh);
      if (box.isEmpty()) continue;
      boxes.set(id, {
        min: [box.min.x * 1000, box.min.y * 1000, box.min.z * 1000],
        max: [box.max.x * 1000, box.max.y * 1000, box.max.z * 1000],
      });
    }
    onBoxes(boxes);
  }, [object, version, onBoxes]);

  // Gizmo anchor: centre of the selected member, in world (ship axes, metres).
  const selectedMesh = useMemo(() => {
    let found: THREE.Object3D | null = null;
    if (selected && version >= 0)
      object.traverse((o) => {
        if (!found && (o as THREE.Mesh).isMesh && memberId(o) === selected) found = o;
      });
    return found as THREE.Object3D | null;
  }, [object, selected, version]);
  const [anchor, setAnchor] = useState<THREE.Vector3 | null>(null);
  const group = useRef<THREE.Group>(null);
  const proxy = useRef<THREE.Group | null>(null);
  const [proxyReady, setProxyReady] = useState(false);
  const dragged = useRef<THREE.Object3D | null>(null);
  useEffect(() => {
    dragged.current = selectedMesh;
    if (!selectedMesh || !group.current) return setAnchor(null);
    group.current.updateMatrixWorld(true);
    setAnchor(new THREE.Box3().setFromObject(selectedMesh).getCenter(new THREE.Vector3()));
  }, [selectedMesh]);

  function onClick(e: ThreeEvent<MouseEvent>) {
    e.stopPropagation();
    // Plates are see-through: prefer the first opaque member under the cursor.
    const hit =
      e.intersections.find(
        (i) => !((i.object as THREE.Mesh).material as THREE.Material).transparent,
      ) ?? e.intersections[0];
    const id = hit ? memberId(hit.object) : null;
    if (onPick) {
      const ids = e.intersections.map((i) => memberId(i.object)).filter((m): m is string => !!m);
      onPick({ x: e.point.x * 1000, y: e.point.y * 1000, z: e.point.z * 1000 }, ids);
      return;
    }
    onSelect(id, e.nativeEvent.shiftKey ? 'add' : undefined);
  }

  function onDoubleClick(e: ThreeEvent<MouseEvent>) {
    if (onPick) return;
    e.stopPropagation();
    const hit =
      e.intersections.find(
        (i) => !((i.object as THREE.Mesh).material as THREE.Material).transparent,
      ) ?? e.intersections[0];
    const id = hit ? memberId(hit.object) : null;
    if (id) onSelect(id, 'ring');
  }

  // Right drag pans the view; only a right click that stays put opens the menu.
  const rightDown = useRef<{ x: number; y: number } | null>(null);
  function onPointerDown(e: ThreeEvent<PointerEvent>) {
    if (e.button === 2) rightDown.current = { x: e.clientX, y: e.clientY };
  }
  function onPointerUp(e: ThreeEvent<PointerEvent>) {
    const down = rightDown.current;
    rightDown.current = null;
    if (e.button !== 2 || !down || !onMenu) return;
    if (Math.hypot(e.clientX - down.x, e.clientY - down.y) > 4) return;
    const hit =
      e.intersections.find(
        (i) => !((i.object as THREE.Mesh).material as THREE.Material).transparent,
      ) ?? e.intersections[0];
    const id = hit ? memberId(hit.object) : null;
    if (!id) return;
    e.stopPropagation();
    onMenu(id, e.clientX, e.clientY);
  }

  // Hover: the member a click would select, never while a button is held (orbit, drag).
  function onPointerMove(e: ThreeEvent<PointerEvent>) {
    if (e.buttons !== 0) return;
    // The handler runs once per member under the cursor: report the nearest hit, as a click.
    const near = e.intersections[0]?.point ?? e.point;
    onHoverPoint?.({ x: near.x * 1000, y: near.y * 1000, z: near.z * 1000 });
    const hit =
      e.intersections.find(
        (i) => !((i.object as THREE.Mesh).material as THREE.Material).transparent,
      ) ?? e.intersections[0];
    const id = hit ? memberId(hit.object) : null;
    if (id !== hovered) setHovered(id);
  }

  function delta(): THREE.Vector3 {
    return proxy.current && anchor
      ? proxy.current.position.clone().sub(anchor)
      : new THREE.Vector3();
  }

  return (
    <>
      <group ref={group} rotation={[Math.PI / 2, 0, 0]}>
        <primitive
          object={object}
          onClick={onClick}
          onDoubleClick={onDoubleClick}
          onPointerDown={onPointerDown}
          onPointerUp={onPointerUp}
          onPointerMove={onPointerMove}
          onPointerOut={() => {
            setHovered(null);
            onHoverPoint?.(null);
          }}
          onPointerMissed={() => !onPick && onSelect(null)}
        />
      </group>
      {outline && (
        <lineSegments geometry={outline} renderOrder={2} raycast={() => null}>
          <lineBasicMaterial color={OUTLINE} />
        </lineSegments>
      )}
      {anchor && dragMm != null && dragLabel && (
        <Html position={anchor} zIndexRange={[30, 0]} style={{ pointerEvents: 'none' }}>
          <div className="drag-label">{dragLabel(dragMm)}</div>
        </Html>
      )}
      {anchor && selectedMesh && bar && dragMm == null && (
        <Html position={anchor} zIndexRange={[20, 0]} style={{ pointerEvents: 'none' }}>
          <div className="selbar-anchor">{bar}</div>
        </Html>
      )}
      {anchor && moveAxis && selectedMesh && (
        <group
          ref={(g) => {
            proxy.current = g;
            setProxyReady(g !== null);
          }}
          position={anchor}
        />
      )}
      {anchor && moveAxis && selectedMesh && proxyReady && (
        <TransformControls
          object={proxy as React.RefObject<THREE.Object3D>}
          mode="translate"
          showX={moveAxis === 'x'}
          showY={moveAxis === 'y'}
          showZ={moveAxis === 'z'}
          size={0.8}
          onObjectChange={() => {
            // Drag the member along (local axes of the Y-up glTF: ship y = -z, ship z = y).
            const mesh = dragged.current;
            if (!mesh) return;
            const d = delta();
            const u = mesh.userData as { p0?: THREE.Vector3 };
            u.p0 ??= mesh.position.clone();
            mesh.position.set(u.p0.x + d.x, u.p0.y + d.z, u.p0.z - d.y);
            if (moveAxis) setDragMm(d[moveAxis] * 1000);
          }}
          onMouseUp={() => {
            setDragMm(null);
            const d = delta()[moveAxis] * 1000;
            const mesh = dragged.current;
            proxy.current?.position.copy(anchor);
            if (Math.abs(d) > 1) {
              // Keep the member where it was dropped until the server answers.
              onMove?.(d);
            } else if (mesh) {
              const u = mesh.userData as { p0?: THREE.Vector3 };
              if (u.p0) mesh.position.copy(u.p0);
              u.p0 = undefined;
            }
          }}
        />
      )}
    </>
  );
}

/**
 * The member id travels in the node's glTF extras (three puts them in userData). Node names
 * can't be used: three strips ':' from them.
 */
function memberId(o: THREE.Object3D): string | null {
  let cur: THREE.Object3D | null = o;
  while (cur) {
    const id = (cur.userData as { id?: unknown }).id;
    if (typeof id === 'string') return id;
    cur = cur.parent;
  }
  return null;
}
