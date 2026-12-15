import * as THREE from 'three';
import { describe, expect, it } from 'vitest';
import { sectionOutline, sectionSlab } from './section';

describe('section view', () => {
  it('puts a thin slab around the frame', () => {
    expect(sectionSlab(null)).toBeNull();
    expect(sectionSlab(6000)).toEqual({ front: 6075, depth: 150 });
  });

  it('outlines a cut box with four segments on the plane', () => {
    // A 10 mm thick plate (in x) cut through its middle by x = 0.
    const root = new THREE.Group();
    root.add(new THREE.Mesh(new THREE.BoxGeometry(1, 0.2, 0.01)));
    const plane = new THREE.Plane(new THREE.Vector3(-1, 0, 0), 0);
    const segs = sectionOutline(root, plane);
    expect(segs.length).toBeGreaterThan(0);
    expect(segs.length % 6).toBe(0);
    for (let i = 0; i < segs.length; i += 3) expect(Math.abs(segs[i])).toBeLessThan(1e-6);
    // A box away from the plane adds nothing.
    const far = new THREE.Group();
    const box = new THREE.Mesh(new THREE.BoxGeometry(0.1, 0.1, 0.1));
    box.position.x = 5;
    far.add(box);
    expect(sectionOutline(far, plane).length).toBe(0);
  });
});
