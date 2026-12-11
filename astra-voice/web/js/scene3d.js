// Astra's 3D backdrop: a living "voice core", orbit rings, a starfield and the
// 11 language scripts circling the core. Purely decorative (aria-hidden, no
// pointer events). On the call screen the core sits behind the phone's mic and
// reacts to the call: idle, thinking, listening, speaking.
import * as THREE from "/vendor/three/three.module.js";

const GLYPHS = [
  ["en", "A"], ["hi", "अ"], ["kn", "ಕ"], ["ta", "த"], ["te", "తె"], ["mr", "म"],
  ["bn", "বা"], ["gu", "ગુ"], ["ml", "മ"], ["pa", "ਪੰ"], ["or", "ଓ"],
];
// state -> [energy, hue A, hue B, speed]
const MOODS = {
  idle:      [0.18, 0x6d5dfc, 0x22d3ee, 0.35],
  thinking:  [0.40, 0xf59e0b, 0xf472b6, 0.55],
  listening: [0.65, 0x10b981, 0x22d3ee, 0.9],
  speaking:  [1.00, 0x8b5cf6, 0xec4899, 1.25],
};

// Ashima 3D simplex noise (public domain), for the core's rippling surface.
const NOISE = /* glsl */`
vec3 mod289(vec3 x){return x-floor(x*(1.0/289.0))*289.0;}
vec4 mod289(vec4 x){return x-floor(x*(1.0/289.0))*289.0;}
vec4 permute(vec4 x){return mod289(((x*34.0)+1.0)*x);}
vec4 taylorInvSqrt(vec4 r){return 1.79284291400159-0.85373472095314*r;}
float snoise(vec3 v){
  const vec2 C=vec2(1.0/6.0,1.0/3.0); const vec4 D=vec4(0.0,0.5,1.0,2.0);
  vec3 i=floor(v+dot(v,C.yyy)); vec3 x0=v-i+dot(i,C.xxx);
  vec3 g=step(x0.yzx,x0.xyz); vec3 l=1.0-g; vec3 i1=min(g.xyz,l.zxy); vec3 i2=max(g.xyz,l.zxy);
  vec3 x1=x0-i1+C.xxx; vec3 x2=x0-i2+C.yyy; vec3 x3=x0-D.yyy; i=mod289(i);
  vec4 p=permute(permute(permute(i.z+vec4(0.0,i1.z,i2.z,1.0))+i.y+vec4(0.0,i1.y,i2.y,1.0))+i.x+vec4(0.0,i1.x,i2.x,1.0));
  float n_=0.142857142857; vec3 ns=n_*D.wyz-D.xzx; vec4 j=p-49.0*floor(p*ns.z*ns.z);
  vec4 x_=floor(j*ns.z); vec4 y_=floor(j-7.0*x_); vec4 x=x_*ns.x+ns.yyyy; vec4 y=y_*ns.x+ns.yyyy;
  vec4 h=1.0-abs(x)-abs(y); vec4 b0=vec4(x.xy,y.xy); vec4 b1=vec4(x.zw,y.zw);
  vec4 s0=floor(b0)*2.0+1.0; vec4 s1=floor(b1)*2.0+1.0; vec4 sh=-step(h,vec4(0.0));
  vec4 a0=b0.xzyw+s0.xzyw*sh.xxyy; vec4 a1=b1.xzyw+s1.xzyw*sh.zzww;
  vec3 p0=vec3(a0.xy,h.x); vec3 p1=vec3(a0.zw,h.y); vec3 p2=vec3(a1.xy,h.z); vec3 p3=vec3(a1.zw,h.w);
  vec4 norm=taylorInvSqrt(vec4(dot(p0,p0),dot(p1,p1),dot(p2,p2),dot(p3,p3)));
  p0*=norm.x; p1*=norm.y; p2*=norm.z; p3*=norm.w;
  vec4 m=max(0.6-vec4(dot(x0,x0),dot(x1,x1),dot(x2,x2),dot(x3,x3)),0.0); m=m*m;
  return 42.0*dot(m*m,vec4(dot(p0,x0),dot(p1,x1),dot(p2,x2),dot(p3,x3)));
}`;

function glowTexture() {
  const c = document.createElement("canvas");
  c.width = c.height = 128;
  const g = c.getContext("2d");
  const r = g.createRadialGradient(64, 64, 0, 64, 64, 64);
  r.addColorStop(0, "rgba(255,255,255,1)");
  r.addColorStop(0.25, "rgba(255,255,255,.45)");
  r.addColorStop(1, "rgba(255,255,255,0)");
  g.fillStyle = r;
  g.fillRect(0, 0, 128, 128);
  return new THREE.CanvasTexture(c);
}

function glyphTexture(text) {
  const c = document.createElement("canvas");
  c.width = c.height = 128;
  const g = c.getContext("2d");
  g.shadowColor = "rgba(167,139,250,.95)";
  g.shadowBlur = 18;
  g.fillStyle = "#f5f3ff";
  g.font = `600 ${text.length > 1 ? 58 : 70}px "Nirmala UI", "Noto Sans", system-ui, sans-serif`;
  g.textAlign = "center";
  g.textBaseline = "middle";
  g.fillText(text, 64, 68);
  const t = new THREE.CanvasTexture(c);
  t.colorSpace = THREE.SRGBColorSpace;
  return t;
}

export function startScene({ reducedMotion = false } = {}) {
  const canvas = document.createElement("canvas");
  canvas.id = "scene3d";
  canvas.setAttribute("aria-hidden", "true");
  let renderer;
  try {
    renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true, powerPreference: "low-power" });
  } catch {
    return null;                                   // no WebGL: the CSS gradient background stays
  }
  document.body.prepend(canvas);
  renderer.setPixelRatio(Math.min(devicePixelRatio || 1, 1.5));
  renderer.setClearColor(0x000000, 0);

  const scene = new THREE.Scene();
  scene.fog = new THREE.FogExp2(0x070816, 0.045);
  const camera = new THREE.PerspectiveCamera(45, 1, 0.1, 100);
  camera.position.set(0, 0, 9);

  const page = document.body.dataset.page || "app";
  const weak = (navigator.hardwareConcurrency || 4) <= 2;
  const glow = glowTexture();

  // ------------------------------------------------ the voice core
  const core = new THREE.Group();
  scene.add(core);
  const uniforms = {
    uTime: { value: 0 }, uEnergy: { value: 0.2 },
    uColA: { value: new THREE.Color(MOODS.idle[1]) }, uColB: { value: new THREE.Color(MOODS.idle[2]) },
  };
  const coreMat = new THREE.ShaderMaterial({
    uniforms,
    vertexShader: NOISE + /* glsl */`
      uniform float uTime; uniform float uEnergy;
      varying float vNoise; varying vec3 vNormal; varying vec3 vView;
      void main(){
        float n = snoise(normal * 1.6 + vec3(uTime * 0.35));
        float ripple = snoise(normal * 4.0 - vec3(uTime * 1.1)) * 0.35;
        vNoise = n;
        vec3 p = position + normal * (n + ripple) * (0.12 + 0.30 * uEnergy);
        vec4 mv = modelViewMatrix * vec4(p, 1.0);
        vNormal = normalize(normalMatrix * normal);
        vView = normalize(-mv.xyz);
        gl_Position = projectionMatrix * mv;
      }`,
    fragmentShader: /* glsl */`
      uniform vec3 uColA; uniform vec3 uColB; uniform float uEnergy;
      varying float vNoise; varying vec3 vNormal; varying vec3 vView;
      void main(){
        float fres = pow(1.0 - max(dot(vNormal, vView), 0.0), 2.2);
        vec3 col = mix(uColA, uColB, smoothstep(-0.6, 0.8, vNoise));
        col = col * (0.35 + 0.5 * fres) + fres * (0.55 + 0.6 * uEnergy);
        gl_FragColor = vec4(col, 0.92);
      }`,
    transparent: true,
  });
  const coreMesh = new THREE.Mesh(new THREE.IcosahedronGeometry(1.25, weak ? 24 : 48), coreMat);
  core.add(coreMesh);

  const shell = new THREE.LineSegments(
    new THREE.WireframeGeometry(new THREE.IcosahedronGeometry(1.95, 2)),
    new THREE.LineBasicMaterial({ color: 0x8b85ff, transparent: true, opacity: 0.16, blending: THREE.AdditiveBlending }),
  );
  core.add(shell);

  const halo = new THREE.Sprite(new THREE.SpriteMaterial({
    map: glow, color: 0x7c6cff, transparent: true, opacity: 0.55, blending: THREE.AdditiveBlending, depthWrite: false,
  }));
  halo.scale.setScalar(6.5);
  core.add(halo);

  // ------------------------------------------------ orbit rings + ring dust
  const rings = new THREE.Group();
  core.add(rings);
  [[2.55, 1.15, 0.25, 0x22d3ee], [2.9, -0.95, -0.4, 0xa78bfa], [3.2, 1.3, 0.55, 0xf472b6]].forEach(([r, rx, rz, color]) => {
    const m = new THREE.Mesh(new THREE.TorusGeometry(r, 0.006, 6, 220),
      new THREE.MeshBasicMaterial({ color, transparent: true, opacity: 0.45, blending: THREE.AdditiveBlending }));
    m.rotation.set(rx, 0, rz);
    rings.add(m);
  });
  const dustN = weak ? 300 : 700;
  const dustPos = new Float32Array(dustN * 3);
  for (let i = 0; i < dustN; i++) {
    const a = Math.random() * Math.PI * 2, r = 2.4 + Math.random() * 1.2;
    dustPos.set([Math.cos(a) * r, (Math.random() - 0.5) * 0.25, Math.sin(a) * r], i * 3);
  }
  const dustGeo = new THREE.BufferGeometry();
  dustGeo.setAttribute("position", new THREE.BufferAttribute(dustPos, 3));
  const dust = new THREE.Points(dustGeo, new THREE.PointsMaterial({
    size: 0.05, map: glow, color: 0xc4b5fd, transparent: true, opacity: 0.8, blending: THREE.AdditiveBlending, depthWrite: false,
  }));
  dust.rotation.x = 0.45;
  core.add(dust);

  // ------------------------------------------------ the 11 language scripts in orbit
  const glyphs = new THREE.Group();
  core.add(glyphs);
  const glyphSprites = {};
  GLYPHS.forEach(([code, text], i) => {
    const s = new THREE.Sprite(new THREE.SpriteMaterial({ map: glyphTexture(text), transparent: true, depthWrite: false, opacity: 0.85 }));
    s.userData = { a: (i / GLYPHS.length) * Math.PI * 2 };
    s.scale.setScalar(0.5);
    glyphs.add(s);
    glyphSprites[code] = s;
  });
  glyphs.rotation.x = -0.28;

  // ------------------------------------------------ starfield
  const starN = weak ? 700 : 1600;
  const sp = new Float32Array(starN * 3), seed = new Float32Array(starN);
  for (let i = 0; i < starN; i++) {
    const r = 14 + Math.random() * 30, th = Math.random() * Math.PI * 2, ph = Math.acos(2 * Math.random() - 1);
    sp.set([r * Math.sin(ph) * Math.cos(th), r * Math.sin(ph) * Math.sin(th), -Math.abs(r * Math.cos(ph)) - 2], i * 3);
    seed[i] = Math.random() * 100;
  }
  const starGeo = new THREE.BufferGeometry();
  starGeo.setAttribute("position", new THREE.BufferAttribute(sp, 3));
  starGeo.setAttribute("seed", new THREE.BufferAttribute(seed, 1));
  const starMat = new THREE.ShaderMaterial({
    uniforms: { uTime: uniforms.uTime, uPR: { value: renderer.getPixelRatio() } },
    vertexShader: /* glsl */`
      attribute float seed; uniform float uTime; uniform float uPR; varying float vTw;
      void main(){
        vTw = 0.55 + 0.45 * sin(uTime * (0.6 + fract(seed) * 1.6) + seed);
        vec4 mv = modelViewMatrix * vec4(position, 1.0);
        gl_PointSize = (1.2 + fract(seed * 7.0) * 2.2) * uPR * (22.0 / -mv.z);
        gl_Position = projectionMatrix * mv;
      }`,
    fragmentShader: /* glsl */`
      varying float vTw;
      void main(){
        float d = length(gl_PointCoord - 0.5);
        float a = smoothstep(0.5, 0.0, d) * vTw;
        gl_FragColor = vec4(vec3(0.85, 0.88, 1.0), a);
      }`,
    transparent: true, depthWrite: false, blending: THREE.AdditiveBlending,
  });
  const stars = new THREE.Points(starGeo, starMat);
  scene.add(stars);

  // ------------------------------------------------ layout per page
  const view = { w: 1, h: 1 };
  function visible() {
    const h = 2 * Math.tan(THREE.MathUtils.degToRad(camera.fov / 2)) * camera.position.z;
    return { h, w: h * camera.aspect };
  }
  function resize() {
    view.w = innerWidth; view.h = innerHeight;
    renderer.setSize(view.w, view.h, false);
    camera.aspect = view.w / view.h;
    camera.updateProjectionMatrix();
  }
  resize();
  addEventListener("resize", () => { resize(); if (reducedMotion) frame(0); });

  // The core is pinned to a page element, so it lands in the same place on every screen size:
  //   call screen -> behind the phone's mic, login -> behind the login card,
  //   other pages -> the reserved slot beside the page title (added by fx.js).
  // data-core-fit = how much of the element's width the language orbit may span.
  const anchorEl = page === "call" ? document.getElementById("orb") : null;
  const ORBIT = 3.75;                                   // glyph orbit radius in core units
  let worldPerPx = 0.01;
  const target = new THREE.Vector3(), targetScale = { v: 1 };
  function findAnchor() {
    if (anchorEl && anchorEl.offsetParent) return [anchorEl, 0.95];
    const el = document.querySelector("[data-core-anchor]");
    return el && el.offsetParent ? [el, Number(el.dataset.coreFit || 0.5)] : [null, 0];
  }
  function place() {
    const vis = visible();
    worldPerPx = vis.h / view.h;
    const [el, fit] = findAnchor();
    // No slot on this page (builders, editors): tuck the core away so it never covers the work.
    if (!el) { target.set(vis.w * 0.62, vis.h * 0.62, 0); targetScale.v = 0.001; return; }
    const r = el.getBoundingClientRect();
    const cx = r.left + r.width / 2, cy = r.top + r.height / 2;
    target.set((cx / view.w - 0.5) * vis.w, -(cy / view.h - 0.5) * vis.h, 0);
    targetScale.v = Math.max(0.12, (r.width * fit * worldPerPx) / ORBIT);
  }

  // ------------------------------------------------ interaction + call state
  const pointer = { x: 0, y: 0, tx: 0, ty: 0 };
  addEventListener("pointermove", (e) => {
    pointer.tx = e.clientX / view.w - 0.5;
    pointer.ty = e.clientY / view.h - 0.5;
  }, { passive: true });

  let mood = MOODS.idle;
  const colA = new THREE.Color(mood[1]), colB = new THREE.Color(mood[2]);
  if (anchorEl) {
    const read = () => {
      const c = anchorEl.classList;
      mood = MOODS[["speaking", "listening", "thinking"].find((m) => c.contains(m)) || "idle"];
      colA.setHex(mood[1]); colB.setHex(mood[2]);
    };
    new MutationObserver(read).observe(anchorEl, { attributes: true, attributeFilter: ["class"] });
    read();
  }
  let activeLang = null;
  const langSel = document.getElementById("lang");
  const setLang = (code) => { activeLang = code in glyphSprites ? code : null; };
  if (langSel) { setLang(langSel.value); langSel.addEventListener("change", () => setLang(langSel.value)); }
  addEventListener("astra:lang", (e) => setLang(e.detail));

  // ------------------------------------------------ loop
  let last = performance.now();
  const delta = () => { const now = performance.now(), d = (now - last) / 1000; last = now; return d; };
  let t = 0, speed = mood[3], first = true;
  function frame(dtIn) {
    const dt = Math.min(dtIn, 0.05);
    speed += (mood[3] - speed) * Math.min(dt * 2, 1);
    t += dt * speed;
    uniforms.uTime.value = t;
    uniforms.uEnergy.value += (mood[0] + (mood === MOODS.speaking ? Math.sin(t * 9) * 0.18 : 0) - uniforms.uEnergy.value) * Math.min(dt * 4, 1);
    uniforms.uColA.value.lerp(colA, Math.min(dt * 3, 1));
    uniforms.uColB.value.lerp(colB, Math.min(dt * 3, 1));
    halo.material.color.copy(uniforms.uColA.value);
    halo.material.opacity = 0.38 + uniforms.uEnergy.value * 0.35;

    place();
    const k = first ? 1 : Math.min(dt * 5, 1);
    core.position.lerp(target, k);
    core.scale.setScalar(core.scale.x + (targetScale.v - core.scale.x) * k);
    first = false;

    pointer.x += (pointer.tx - pointer.x) * Math.min(dt * 3, 1);
    pointer.y += (pointer.ty - pointer.y) * Math.min(dt * 3, 1);
    camera.position.x = pointer.x * 0.25;            // gentle: keep the core on its anchor
    camera.position.y = -pointer.y * 0.18;
    camera.lookAt(0, 0, 0);

    coreMesh.rotation.y += dt * 0.25;
    shell.rotation.y -= dt * 0.12; shell.rotation.x += dt * 0.05;
    rings.rotation.y += dt * 0.18; rings.rotation.z = Math.sin(t * 0.3) * 0.1;
    dust.rotation.y -= dt * 0.22;
    core.rotation.x = pointer.y * 0.35; core.rotation.y = pointer.x * 0.5;
    stars.rotation.y = t * 0.01;

    glyphs.children.forEach((s, i) => {
      const a = s.userData.a + t * 0.22;
      s.position.set(Math.cos(a) * ORBIT, Math.sin(t * 0.9 + i) * 0.22, Math.sin(a) * ORBIT);
      const on = activeLang && glyphSprites[activeLang] === s;
      const px = on ? 34 : 22;                         // glyph size on screen, whatever the core's size
      const want = (px * worldPerPx) / Math.max(core.scale.x, 0.05);
      s.scale.setScalar(s.scale.x + (want - s.scale.x) * Math.min(dt * 4, 1));
      s.material.opacity = on ? 1 : activeLang ? 0.4 : 0.8;
    });
    renderer.render(scene, camera);
  }

  if (reducedMotion) {
    frame(0);
    return { stop() {} };
  }
  let running = true;
  renderer.setAnimationLoop(() => frame(delta()));
  document.addEventListener("visibilitychange", () => {
    if (document.hidden) { renderer.setAnimationLoop(null); }
    else if (running) { delta(); renderer.setAnimationLoop(() => frame(delta())); }
  });
  return {
    stop() { running = false; renderer.setAnimationLoop(null); canvas.remove(); renderer.dispose(); },
  };
}
