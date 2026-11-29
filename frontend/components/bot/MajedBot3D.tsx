"use client";
// MAJED's 3D bot (three.js, built from simple shapes, AFI colours). Original design.
// - Head, eyes and body turn towards the mouse anywhere in the window (not only over the canvas).
// - Moods (lib/botStore): idle, listening, thinking, speaking, happy, sad, shy (hands over the eyes).
// - Click: jump + spin + wave. Hover: squint. No mouse for a while: looks around on its own.
// - Leans in the direction it moves when it follows the mouse (FloatingBot moves the canvas).
// - Pauses when off-screen or the tab is hidden; reduced motion: no jumps / bobbing.
import { useEffect, useRef } from "react";
import * as THREE from "three";
import type { BotMood } from "@/lib/botStore";

const C = {
  shell: 0xfffdf8,
  body: 0x1f4d3f,
  visor: 0x0e1f1a,
  eye: 0x04b4e3,
  copper: 0x9c5426,
  yellow: 0xffed00,
  red: 0xe94e1b,
  green: 0x008d36,
};

export interface BotProps {
  mood: BotMood;
  size?: number;
  onClick?: () => void;
  className?: string;
  title?: string;
}

const clamp = (v: number, a: number, b: number) => Math.min(b, Math.max(a, v));
const damp = (cur: number, target: number, k: number, dt: number) => cur + (target - cur) * (1 - Math.exp(-k * dt));

// Last pointer position, shared by every bot on the page.
const pointer = { x: -1, y: -1, t: 0 };
if (typeof window !== "undefined") {
  window.addEventListener(
    "pointermove",
    (e) => {
      pointer.x = e.clientX;
      pointer.y = e.clientY;
      pointer.t = performance.now();
    },
    { passive: true },
  );
}

export default function MajedBot3D({ mood, size = 160, onClick, className, title = "MAJED" }: BotProps) {
  const hostRef = useRef<HTMLDivElement>(null);
  const moodRef = useRef<BotMood>(mood);
  const clickRef = useRef(0); // time of the last click (performance.now)
  const hoverRef = useRef(false);

  useEffect(() => {
    moodRef.current = mood;
  }, [mood]);

  useEffect(() => {
    const host = hostRef.current;
    if (!host) return;
    const reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

    let renderer: THREE.WebGLRenderer;
    try {
      renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true, powerPreference: "low-power" });
    } catch {
      host.dataset.nowebgl = "1"; // no WebGL: globals.css shows a flat MAJED badge instead
      return;
    }
    renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    renderer.setSize(size, size);
    renderer.setClearColor(0x000000, 0);
    host.appendChild(renderer.domElement);
    renderer.domElement.style.display = "block";

    const scene = new THREE.Scene();
    const camera = new THREE.PerspectiveCamera(32, 1, 0.1, 50);
    camera.position.set(0, 0.25, 7.4);
    camera.lookAt(0, -0.1, 0);

    scene.add(new THREE.HemisphereLight(0xffffff, 0xd9cbb0, 1.25));
    const key = new THREE.DirectionalLight(0xffffff, 1.6);
    key.position.set(2.5, 3, 4);
    scene.add(key);
    const rim = new THREE.DirectionalLight(0x9fd8ee, 0.9);
    rim.position.set(-3, 1, -2);
    scene.add(rim);

    const disposables: { dispose: () => void }[] = [];
    const mat = (color: number, o: Partial<THREE.MeshStandardMaterialParameters> = {}) => {
      const m = new THREE.MeshStandardMaterial({ color, roughness: 0.45, metalness: 0.05, ...o });
      disposables.push(m);
      return m;
    };
    const geo = <G extends THREE.BufferGeometry>(g: G) => {
      disposables.push(g);
      return g;
    };
    const mesh = (g: THREE.BufferGeometry, m: THREE.Material) => new THREE.Mesh(g, m);

    // ---------- model ----------
    const bot = new THREE.Group(); // whole bot: jump / spin / lean
    scene.add(bot);
    const torso = new THREE.Group();
    bot.add(torso);

    const body = mesh(geo(new THREE.CapsuleGeometry(0.62, 0.55, 8, 24)), mat(C.body, { roughness: 0.55 }));
    body.position.y = -1.05;
    torso.add(body);
    // AFI colour band on the chest
    const bandColors = [0x17598b, C.eye, C.green, C.yellow, C.red];
    bandColors.forEach((c, i) => {
      const seg = mesh(geo(new THREE.BoxGeometry(0.16, 0.07, 0.05)), mat(c, { emissive: c, emissiveIntensity: 0.25 }));
      seg.position.set(-0.32 + i * 0.16, -0.82, 0.6);
      torso.add(seg);
    });
    const belly = mesh(geo(new THREE.CircleGeometry(0.17, 32)), mat(C.eye, { emissive: C.eye, emissiveIntensity: 0.6 }));
    belly.position.set(0, -1.1, 0.625);
    torso.add(belly);

    // arms: pivot at the shoulder so they can wave / cover the eyes
    const arm = (side: 1 | -1) => {
      const pivot = new THREE.Group();
      pivot.position.set(0.68 * side, -0.72, 0);
      const limb = mesh(geo(new THREE.CapsuleGeometry(0.13, 0.5, 6, 12)), mat(C.body, { roughness: 0.55 }));
      limb.position.y = -0.34;
      const hand = mesh(geo(new THREE.SphereGeometry(0.17, 20, 16)), mat(C.shell));
      hand.position.y = -0.72;
      pivot.add(limb, hand);
      pivot.rotation.z = 0.18 * side;
      torso.add(pivot);
      return pivot;
    };
    const armL = arm(-1);
    const armR = arm(1);

    const neck = new THREE.Group(); // head pivot
    neck.position.y = -0.38;
    torso.add(neck);
    const head = new THREE.Group();
    head.position.y = 0.78;
    neck.add(head);

    const skull = mesh(geo(new THREE.SphereGeometry(0.86, 40, 32)), mat(C.shell, { roughness: 0.35 }));
    skull.scale.set(1.18, 0.95, 1);
    head.add(skull);
    const visor = mesh(geo(new THREE.SphereGeometry(0.7, 40, 32)), mat(C.visor, { roughness: 0.15, metalness: 0.3 }));
    visor.scale.set(1.12, 0.62, 0.55);
    visor.position.set(0, 0.02, 0.5);
    head.add(visor);

    const eyeMat = mat(C.eye, { emissive: C.eye, emissiveIntensity: 1.4, roughness: 0.2 });
    const eyes = new THREE.Group();
    eyes.position.set(0, 0.04, 0.86);
    head.add(eyes);
    const eye = (x: number) => {
      const e = mesh(geo(new THREE.CapsuleGeometry(0.075, 0.11, 6, 12)), eyeMat);
      e.position.x = x;
      eyes.add(e);
      return e;
    };
    const eyeL = eye(-0.27);
    const eyeR = eye(0.27);

    const mouthMat = mat(C.eye, { emissive: C.eye, emissiveIntensity: 1.1 });
    const mouth = mesh(geo(new THREE.TorusGeometry(0.13, 0.025, 8, 24, Math.PI)), mouthMat);
    mouth.position.set(0, -0.19, 0.84);
    mouth.rotation.z = Math.PI; // smile
    head.add(mouth);

    const ear = (side: 1 | -1) => {
      const e = mesh(geo(new THREE.CylinderGeometry(0.17, 0.17, 0.14, 24)), mat(C.copper, { metalness: 0.4, roughness: 0.35 }));
      e.rotation.z = Math.PI / 2;
      e.position.set(1.0 * side, 0, 0);
      head.add(e);
    };
    ear(-1);
    ear(1);

    const antenna = new THREE.Group();
    antenna.position.set(0, 0.8, 0);
    head.add(antenna);
    const stick = mesh(geo(new THREE.CylinderGeometry(0.03, 0.03, 0.34, 10)), mat(C.copper, { metalness: 0.4 }));
    stick.position.y = 0.17;
    const bulbMat = mat(C.yellow, { emissive: C.yellow, emissiveIntensity: 0.8 });
    const bulb = mesh(geo(new THREE.SphereGeometry(0.1, 20, 16)), bulbMat);
    bulb.position.y = 0.38;
    antenna.add(stick, bulb);

    // "thinking" dots orbiting the head
    const dots: THREE.Mesh[] = [];
    for (let i = 0; i < 3; i++) {
      const d = mesh(geo(new THREE.SphereGeometry(0.06, 12, 10)), mat(C.eye, { emissive: C.eye, emissiveIntensity: 1.2 }));
      d.visible = false;
      head.add(d);
      dots.push(d);
    }

    const shadowMat = new THREE.MeshBasicMaterial({ color: 0x28211a, transparent: true, opacity: 0.16, depthWrite: false });
    disposables.push(shadowMat);
    const shadow = mesh(geo(new THREE.CircleGeometry(0.85, 32)), shadowMat);
    shadow.rotation.x = -Math.PI / 2;
    shadow.position.y = -1.95;
    shadow.scale.set(1, 0.45, 1);
    scene.add(shadow);

    // ---------- animation ----------
    const s = { yaw: 0, pitch: 0, eyeX: 0, eyeY: 0, blink: 1, armL: 0, armR: 0, lean: 0, coverL: 0, coverR: 0 };
    let nextBlink = performance.now() + 2000;
    let wander = { x: 0, y: 0, until: 0 };
    let last = performance.now();
    let prevRectX = host.getBoundingClientRect().left;
    let visible = true;
    let raf = 0;

    const frame = (now: number) => {
      raf = requestAnimationFrame(frame);
      if (!visible || document.hidden) {
        last = now;
        return;
      }
      const dt = Math.min(0.05, (now - last) / 1000);
      last = now;
      const t = now / 1000;
      const m = moodRef.current;
      const rect = host.getBoundingClientRect();

      // where to look: the mouse (anywhere in the window), else wander
      let lx = 0;
      let ly = 0;
      const idleMouse = pointer.t === 0 || now - pointer.t > 5000;
      if (!idleMouse) {
        const cx = rect.left + rect.width / 2;
        const cy = rect.top + rect.height * 0.38;
        lx = clamp((pointer.x - cx) / (window.innerWidth * 0.45), -1, 1);
        ly = clamp((pointer.y - cy) / (window.innerHeight * 0.45), -1, 1);
      } else {
        if (now > wander.until) wander = { x: Math.random() * 1.4 - 0.7, y: Math.random() * 0.6 - 0.3, until: now + 1500 + Math.random() * 2500 };
        lx = wander.x;
        ly = wander.y;
      }
      if (m === "thinking") {
        lx = -0.5 + Math.sin(t * 1.3) * 0.15;
        ly = -0.6;
      } else if (m === "sad") {
        ly = 0.7;
        lx *= 0.3;
      } else if (m === "shy") {
        lx = 0; // face forward so the hands stay over the eyes
        ly = 0.15;
      }

      s.yaw = damp(s.yaw, lx * 0.75, 8, dt);
      s.pitch = damp(s.pitch, ly * 0.45, 8, dt);
      neck.rotation.y = s.yaw;
      neck.rotation.x = s.pitch;
      neck.rotation.z = m === "thinking" ? 0.18 : m === "listening" ? -0.08 : damp(neck.rotation.z, 0, 6, dt);
      torso.rotation.y = s.yaw * 0.35;
      s.eyeX = damp(s.eyeX, lx * 0.12, 12, dt);
      s.eyeY = damp(s.eyeY, -ly * 0.07, 12, dt);
      eyes.position.x = s.eyeX;
      eyes.position.y = 0.04 + s.eyeY;

      // blink (and squint on hover / happy)
      if (now > nextBlink) {
        s.blink = 0.08;
        nextBlink = now + 2200 + Math.random() * 3000;
      }
      s.blink = damp(s.blink, 1, 14, dt);
      const squint = hoverRef.current || m === "happy" ? 0.55 : m === "listening" ? 1.25 : m === "sad" ? 0.7 : 1;
      eyeL.scale.y = eyeR.scale.y = s.blink * squint;

      // mouth: smile / flat / talking
      if (m === "speaking") {
        mouth.scale.set(1, 0.6 + Math.abs(Math.sin(t * 14)) * 1.2, 1);
        mouth.rotation.z = Math.PI;
      } else if (m === "sad") {
        mouth.scale.set(0.9, 0.7, 1);
        mouth.rotation.z = 0; // frown
      } else {
        mouth.scale.set(m === "happy" ? 1.25 : 1, m === "happy" ? 1.3 : m === "thinking" ? 0.35 : 0.9, 1);
        mouth.rotation.z = Math.PI;
      }

      // antenna light
      const bulbColor = m === "sad" ? C.red : m === "thinking" ? C.eye : m === "happy" ? C.green : C.yellow;
      bulbMat.color.setHex(bulbColor);
      bulbMat.emissive.setHex(bulbColor);
      bulbMat.emissiveIntensity = m === "thinking" ? 0.7 + Math.sin(t * 9) * 0.6 : 0.8;
      antenna.rotation.z = Math.sin(t * 2.2) * (m === "speaking" ? 0.18 : 0.06);

      dots.forEach((d, i) => {
        d.visible = m === "thinking";
        const a = t * 3 + (i * Math.PI * 2) / 3;
        d.position.set(Math.cos(a) * 1.25, 0.9 + Math.sin(t * 4 + i) * 0.08, Math.sin(a) * 0.5);
      });

      // arms: wave after a click / when happy, cover the eyes when shy
      const sinceClick = (now - clickRef.current) / 1000;
      const waving = m === "happy" || sinceClick < 1.4;
      const shy = m === "shy";
      s.coverL = damp(s.coverL, shy ? 1 : 0, 9, dt);
      s.coverR = damp(s.coverR, shy ? 1 : 0, 9, dt);
      const wave = waving && !reduced ? Math.sin(t * 16) * 0.35 : 0;
      // shy: the shoulders move in front of the face and the arms point up, hands over the eyes
      const lerp = THREE.MathUtils.lerp;
      armR.position.set(lerp(0.68, 0.3, s.coverR), lerp(-0.72, -0.3, s.coverR), lerp(0, 0.95, s.coverR));
      armL.position.set(lerp(-0.68, -0.3, s.coverL), lerp(-0.72, -0.3, s.coverL), lerp(0, 0.95, s.coverL));
      armR.rotation.z = lerp(0.18 + (waving ? 2.5 + wave : 0), Math.PI - 0.15, s.coverR);
      armL.rotation.z = lerp(-0.18 + (m === "listening" ? -0.25 : 0), -Math.PI + 0.15, s.coverL);
      armL.rotation.x = lerp(Math.sin(t * 2) * 0.05, 0, s.coverL);

      // whole body: bob, jump + spin after a click, lean when moving (follow mode)
      const vx = (rect.left - prevRectX) / Math.max(dt, 0.001);
      prevRectX = rect.left;
      s.lean = damp(s.lean, clamp(-vx / 1800, -0.35, 0.35), 6, dt);
      let y = reduced ? 0 : Math.sin(t * 2.1) * 0.05;
      let spin = 0;
      if (!reduced && sinceClick < 0.9) {
        const k = sinceClick / 0.9;
        y += Math.sin(k * Math.PI) * 0.55;
        spin = k * Math.PI * 2;
      }
      if (m === "happy" && !reduced) y += Math.abs(Math.sin(t * 6)) * 0.12;
      if (m === "listening") torso.rotation.x = damp(torso.rotation.x, 0.08, 6, dt);
      else torso.rotation.x = damp(torso.rotation.x, m === "sad" ? 0.12 : 0, 6, dt);
      bot.position.y = y;
      bot.rotation.y = spin;
      bot.rotation.z = s.lean;
      shadow.scale.set(1 - y * 0.4, 0.45 - y * 0.15, 1);
      shadowMat.opacity = 0.16 - y * 0.12;

      renderer.render(scene, camera);
    };
    raf = requestAnimationFrame(frame);

    const io = new IntersectionObserver(([e]) => (visible = e.isIntersecting));
    io.observe(host);

    return () => {
      cancelAnimationFrame(raf);
      io.disconnect();
      disposables.forEach((d) => d.dispose());
      renderer.dispose();
      renderer.domElement.remove();
    };
  }, [size]);

  return (
    <div
      ref={hostRef}
      role={onClick ? "button" : "img"}
      tabIndex={onClick ? 0 : undefined}
      aria-label={title}
      title={title}
      className={className}
      style={{ width: size, height: size, cursor: onClick ? "pointer" : undefined }}
      onPointerEnter={() => (hoverRef.current = true)}
      onPointerLeave={() => (hoverRef.current = false)}
      onClick={() => {
        clickRef.current = performance.now();
        onClick?.();
      }}
      onKeyDown={(e) => {
        if (onClick && (e.key === "Enter" || e.key === " ")) {
          e.preventDefault();
          clickRef.current = performance.now();
          onClick();
        }
      }}
    />
  );
}
