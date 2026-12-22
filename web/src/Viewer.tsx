import { useEffect, useRef, useState } from "react";
import * as T from "three";
import { RoomEnvironment } from "three/addons/environments/RoomEnvironment.js";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";
import {
  Box,
  Boxes,
  Scan,
  Maximize,
  Minus,
  Plus,
  Ruler,
  RotateCcw,
  Expand,
  Shrink,
  ChevronDown,
} from "lucide-react";
import type { Model, MeshData } from "./types";

const modes = ["Solid", "Exploded", "X-ray"];
const views = ["Isometric", "Front", "Top", "Right"];
function makeGeometry(data: MeshData) {
  const g = new T.BufferGeometry();
  g.setAttribute("position", new T.Float32BufferAttribute(data.vertices, 3));
  g.setIndex(data.indices);
  const flat = g.toNonIndexed();
  g.dispose();
  flat.computeVertexNormals();
  return flat;
}

function init(
  host: HTMLDivElement,
  overlay: SVGSVGElement,
  model: Model,
  onOrbit: () => void,
) {
  const scene = new T.Scene(),
    camera = new T.OrthographicCamera(-1, 1, 1, -1, 0.01, 500);
  camera.up.set(0, 0, 1);
  const renderer = new T.WebGLRenderer({
    antialias: true,
    alpha: true,
    preserveDrawingBuffer: true,
  });
  renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = T.PCFSoftShadowMap;
  renderer.toneMapping = T.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.06;
  host.appendChild(renderer.domElement);
  const pmrem = new T.PMREMGenerator(renderer),
    room = new RoomEnvironment();
  const env = pmrem.fromScene(room, 0.04);
  scene.environment = env.texture;
  scene.environmentIntensity = 0.72;
  room.dispose();
  pmrem.dispose();
  const { body, pin, grid } = model.geometry;
  const [L, D, H] = model.size,
    h = H - model.spec.tail;
  const plastic = new T.MeshStandardMaterial({
    color: 0x222e40,
    roughness: 0.56,
    metalness: 0.12,
    side: T.DoubleSide,
  });
  const gold = new T.MeshStandardMaterial({
    color: 0xffbb42,
    metalness: 0.71,
    roughness: 0.26,
  });
  // A subtle cavity tint keeps the recessed floor legible at every zoom level.
  for (const material of [plastic, gold]) {
    material.onBeforeCompile = (shader) => {
      shader.vertexShader =
        "varying vec3 localPos;\n" +
        shader.vertexShader.replace(
          "#include <begin_vertex>",
          "#include <begin_vertex>\nlocalPos=position;",
        );
      const tint =
        material === plastic
          ? `float inset = (1. - smoothstep(${(L / 2 - model.spec.wall - 0.4).toFixed(3)},${(L / 2 - 0.4).toFixed(3)},abs(localPos.x))) * (1. - smoothstep(${(D / 2 - model.spec.wall - 0.4).toFixed(3)},${(D / 2 - 0.4).toFixed(3)},abs(localPos.y)));
        outgoingLight *= (0.72+0.28*smoothstep(0.,${h.toFixed(2)},localPos.z)) * (1.-0.74*inset*(1.-smoothstep(${(h * 0.2).toFixed(3)},${h.toFixed(2)},localPos.z)));`
          : `outgoingLight *= (.34+.88*smoothstep(0.,${h.toFixed(2)},localPos.z)+.45*(1.-smoothstep(-3.,0.,localPos.z)));`;
      shader.fragmentShader =
        "varying vec3 localPos;\n" +
        shader.fragmentShader.replace(
          "#include <opaque_fragment>",
          tint + "\n#include <opaque_fragment>",
        );
    };
    material.customProgramCacheKey = () =>
      material === plastic ? "body" : "metal";
  }
  const shell = new T.Mesh(makeGeometry(body), plastic),
    pinGeo = makeGeometry(pin);
  const contacts = new T.Group();
  for (const [x, y] of grid) {
    const part = new T.Mesh(pinGeo, gold);
    part.position.set(x, y, 0);
    part.castShadow = part.receiveShadow = true;
    contacts.add(part);
  }
  shell.castShadow = shell.receiveShadow = true;
  scene.add(shell, contacts);
  const edgeMat = new T.LineBasicMaterial({
    color: 0xcee1ff,
    transparent: true,
    opacity: 0.13,
  });
  const edges = new T.LineSegments(
    new T.EdgesGeometry(shell.geometry, 26),
    edgeMat,
  );
  shell.add(edges);
  const key = new T.DirectionalLight(0xfff8ef, 2.3);
  key.position.set(-24, -33, 44);
  key.castShadow = true;
  const size = Math.max(L * 0.7, 16);
  Object.assign(key.shadow.camera, {
    left: -size,
    right: size,
    top: size,
    bottom: -size,
    near: 1,
    far: 110,
  });
  key.shadow.camera.updateProjectionMatrix();
  key.shadow.mapSize.set(2048, 2048);
  key.shadow.bias = -0.00016;
  key.shadow.normalBias = 0.017;
  const rim = new T.DirectionalLight(0xe0edff, 2.1);
  rim.position.set(-10, 8, 10);
  scene.add(rim, key);
  const c = document.createElement("canvas");
  c.width = c.height = 256;
  const ctx = c.getContext("2d")!;
  const gradient = ctx.createRadialGradient(128, 128, 0, 128, 128, 128);
  gradient.addColorStop(0, "rgba(23,43,70,.31)");
  gradient.addColorStop(0.65, "rgba(39,62,84,.13)");
  gradient.addColorStop(1, "rgba(40,60,80,0)");
  ctx.fillStyle = gradient;
  ctx.fillRect(0, 0, 256, 256);
  const texture = new T.CanvasTexture(c);
  const shadow = new T.Mesh(
    new T.PlaneGeometry(L * 1.65, D * 2.3),
    new T.MeshBasicMaterial({
      map: texture,
      transparent: true,
      depthWrite: false,
    }),
  );
  shadow.position.set(0.2, 0.1, -model.spec.tail - 0.045);
  scene.add(shadow);
  const orbit = new OrbitControls(camera, renderer.domElement);
  orbit.minZoom = 0.3;
  orbit.maxZoom = 6;
  orbit.addEventListener("start", onOrbit);
  let width = 0,
    height = 0,
    mode = 0,
    dim = true,
    disposed = false,
    frame = 0;
  const V = T.Vector3;
  const project = (x: number, y: number, z: number) => {
    const p = new V(x, y, z).project(camera);
    return [((p.x + 1) * width) / 2, ((1 - p.y) * height) / 2];
  };
  function dimension(a: number[], b: number[], label: string, offset: number) {
    const [x, y] = a,
      [u, v] = b,
      dx = u - x,
      dy = v - y,
      r = Math.hypot(dx, dy);
    if (r < 42) return "";
    const nx = (-dy / r) * offset,
      ny = (dx / r) * offset;
    const line = (
      x: number,
      y: number,
      u: number,
      v: number,
      stroke = "#6282ab",
    ) =>
      `<line x1="${x}" y1="${y}" x2="${u}" y2="${v}" stroke="${stroke}" stroke-width="1"/>`;
    const mid = Math.max(41, Math.min(width - 41, (x + u) / 2 + nx)),
      top = (y + v) / 2 + ny;
    const end = (a: number, b: number) =>
      line(
        a + nx * 0.12,
        b + ny * 0.12,
        a + nx * 1.17,
        b + ny * 1.17,
        "#8faac8",
      ) + `<circle cx="${a + nx}" cy="${b + ny}" r="2.3" fill="#4771aa"/>`;
    return (
      line(x + nx, y + ny, u + nx, v + ny) +
      end(x, y) +
      end(u, v) +
      `<rect x="${mid - 39}" y="${top - 12}" width="78" height="24" rx="5" fill="#f8fbff" stroke="#c5d5e8"/>
      <text x="${mid}" y="${top + 4}" text-anchor="middle" font-size="11.5" font-weight="550" fill="#305982">${label} mm</text>`
    );
  }
  function draw() {
    if (disposed || !width) return;
    shadow.visible = camera.position.z > 2 && mode !== 1;
    renderer.render(scene, camera);
    const x = L / 2,
      y = D / 2,
      z = -model.spec.tail;
    let svg = "";
    if (dim && mode !== 1) {
      const s = camera.position.y <= 0 ? 1 : -1,
        t = camera.position.x >= 0 ? 1 : -1;
      const bottom = camera.position.z > 0 ? z : h;
      svg += dimension(
        project(-x, -s * y, bottom),
        project(x, -s * y, bottom),
        L.toFixed(2),
        s * 27,
      );
      svg += dimension(
        project(t * x, -y, bottom),
        project(t * x, y, bottom),
        D.toFixed(2),
        t * (width < 550 ? 23 : 42),
      );
      svg += dimension(
        project(-t * x, -s * y, z),
        project(-t * x, -s * y, h),
        H.toFixed(2),
        -t * s * 34,
      );
    }
    const cx = 49,
      cy = height - 53;
    const axes = [new V(1, 0, 0), new V(0, 1, 0), new V(0, 0, 1)];
    axes.forEach((p, i) => {
      p.applyQuaternion(camera.quaternion.clone().invert());
      const color = ["#e05e5c", "#1d9c79", "#2d6bea"][i];
      svg += `<path d="M${cx} ${cy} l${p.x * 25} ${-p.y * 25}" stroke="${color}" stroke-width="2" stroke-linecap="round"/>
        <text x="${cx + p.x * 35}" y="${cy - p.y * 35 + 4}" text-anchor="middle" font-size="11" font-weight="700" fill="${color}">${"XYZ"[i]}</text>`;
    });
    overlay.innerHTML =
      svg + `<circle cx="${cx}" cy="${cy}" r="3" fill="#627589"/>`;
  }
  function fit() {
    const extra = mode === 1 ? H * 1.34 : 0;
    const extents = new T.Box3();
    for (const x of [-L / 2, L / 2])
      for (const y of [-D / 2, D / 2])
        for (const z of [-(H + extra) / 2, (H + extra) / 2])
          extents.expandByPoint(
            new V(x, y, z).applyQuaternion(camera.quaternion.clone().invert()),
          );
    const span = extents.getSize(new V());
    const scale = Math.min(
      (width * (width < 550 ? 0.66 : 0.74)) / span.x,
      (height * 0.66) / span.y,
    );
    Object.assign(camera, {
      left: -width / (2 * scale),
      right: width / (2 * scale),
      top: height / (2 * scale),
      bottom: -height / (2 * scale),
      zoom: 1,
    });
    camera.updateProjectionMatrix();
    draw();
  }
  function view(i = 0) {
    orbit.target.set(0, 0, (h - model.spec.tail) / 2);
    camera.position.copy(orbit.target).add(
      new V(
        ...[
          [0.56, -1, 0.7],
          [0, -1, 0],
          [0, -0.00001, 1],
          [1, 0, 0],
        ][i],
      )
        .normalize()
        .multiplyScalar(100),
    );
    orbit.update();
    fit();
  }
  function resize() {
    width = host.clientWidth;
    height = host.clientHeight;
    if (!width || !height) return;
    renderer.setSize(width, height);
    fit();
  }
  const observer = new ResizeObserver(resize);
  observer.observe(host);
  resize();
  view();
  orbit.addEventListener("change", draw);
  return {
    view,
    fit,
    zoom(n: number) {
      camera.zoom = T.MathUtils.clamp(camera.zoom * n, 0.3, 6);
      camera.updateProjectionMatrix();
      draw();
    },
    dimensions(value: boolean) {
      dim = value;
      draw();
    },
    mode(m: number) {
      mode = m;
      plastic.transparent = m === 2;
      plastic.opacity = m === 2 ? 0.22 : 1;
      plastic.depthWrite = m !== 2;
      plastic.needsUpdate = true;
      shell.castShadow = m !== 2;
      edgeMat.opacity = m === 2 ? 0.55 : 0.13;
      const target = m === 1 ? H * 0.67 : 0,
        start = shell.position.z,
        ts = performance.now();
      cancelAnimationFrame(frame);
      if (target === start) {
        draw();
        return;
      }
      fit();
      function move(now: number) {
        const f = Math.min(1, (now - ts) / 360);
        shell.position.z = start + (target - start) * (1 - (1 - f) ** 3);
        contacts.position.z = -shell.position.z;
        draw();
        if (f < 1) frame = requestAnimationFrame(move);
      }
      frame = requestAnimationFrame(move);
    },
    dispose() {
      disposed = true;
      observer.disconnect();
      cancelAnimationFrame(frame);
      orbit.dispose();
      for (const res of [
        shell.geometry,
        pinGeo,
        edges.geometry,
        edgeMat,
        gold,
        plastic,
        shadow.geometry,
        shadow.material,
        texture,
        env,
        key.shadow,
        renderer,
      ])
        res.dispose();
      renderer.domElement.remove();
    },
  };
}

export default function Viewer({
  model,
  full,
  toggle,
}: {
  model: Model;
  full: boolean;
  toggle: () => void;
}) {
  const host = useRef<HTMLDivElement>(null),
    overlay = useRef<SVGSVGElement>(null),
    cad = useRef<ReturnType<typeof init> | null>(null);
  const [mode, setMode] = useState(0),
    [dim, setDim] = useState(true),
    [view, setView] = useState(0),
    [open, setOpen] = useState(false),
    [failed, setFailed] = useState(false);
  useEffect(() => {
    try {
      cad.current = init(host.current!, overlay.current!, model, () =>
        setView(-1),
      );
    } catch (e) {
      console.error(e);
      setFailed(true);
    }
    return () => cad.current?.dispose();
  }, [model.geometry]);
  function orient(i: number) {
    cad.current?.view(i);
    setView(i);
    setOpen(false);
  }
  return (
    <div className="viewer">
      <div ref={host} className="scene" />
      <svg ref={overlay} className="dimensions" />
      {failed && (
        <div className="failed">
          WebGL 2 is unavailable. Enable hardware acceleration or open the STEP
          file in a CAD viewer.
        </div>
      )}
      <div className="viewhead">
        <div className="orientation">
          <button className="float" onClick={() => setOpen(!open)}>
            <Box />
            {views[view] || "Custom view"}
            <ChevronDown size={14} />
          </button>
          {open && (
            <div className="menu">
              {views.map((v, i) => (
                <button key={v} onClick={() => orient(i)}>
                  {v}
                </button>
              ))}
            </div>
          )}
        </div>
        <div className="modes float">
          {[Box, Boxes, Scan].map((Icon, i) => (
            <button
              key={i}
              title={modes[i]}
              data-on={mode === i}
              onClick={() => {
                setMode(i);
                cad.current?.mode(i);
              }}
            >
              <Icon />
              <span>{modes[i]}</span>
            </button>
          ))}
        </div>
      </div>
      <div className="tools float">
        <button title="Zoom out" onClick={() => cad.current?.zoom(0.82)}>
          <Minus />
        </button>
        <button title="Zoom in" onClick={() => cad.current?.zoom(1 / 0.82)}>
          <Plus />
        </button>
        <button title="Fit model" onClick={() => cad.current?.fit()}>
          <Maximize />
        </button>
        <i />
        <button title="Reset camera" onClick={() => orient(0)}>
          <RotateCcw />
        </button>
        <button
          title="Overall dimensions"
          data-on={dim}
          onClick={() => {
            cad.current?.dimensions(!dim);
            setDim(!dim);
          }}
        >
          <Ruler />
        </button>
      </div>
      <button
        className="float expand"
        title={full ? "Exit focus view" : "Focus view"}
        onClick={toggle}
      >
        {full ? <Shrink /> : <Expand />}
      </button>
    </div>
  );
}
