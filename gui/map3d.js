// 總覽的 3D 地圖：模型發布了，就真的立在自己的底座上。index.html 切到「3D」時才會載入這個檔案。
// 不跟 Godot、AI 搶顯示卡：平常是一張靜止的畫面，有東西在動（拖曳、滑到模型上、剛立起來）才重畫；貼圖縮小後才放進去；關掉就還回顯示記憶體
import * as T from './vendor/three.js';

const PAD = 1.6, STEP = 2.1, BIG = 2.4, TOP = 0.2;      // 模型底座的寬、左右間隔、程式和組合底座的寬、底座的高
const TEXTURE = 512, PIXELS = 2;                          // 貼圖最大邊長、螢幕最多畫幾倍細
const SHAPES = {                                          // 用方塊排出來的擺設：[x, y, z, 寬, 高, 深, 哪一種顏色]
  code: [[0, .07, 0, 1.1, .1, .5, 'body'], [0, .28, 0, .16, .4, .12, 'body'], [0, .98, 0, 1.7, 1.1, .14, 'body'], [0, .98, .08, 1.52, .92, .02, 'screen'],
    [-.42, 1.24, .1, .4, .08, .02, 'light'], [.05, 1.24, .1, .34, .08, .02, 'text'], [-.3, 1.06, .1, .36, .08, .02, 'text'], [.24, 1.06, .1, .5, .08, .02, 'light'], [-.24, .88, .1, .48, .08, .02, 'light'], [-.44, .7, .1, .36, .08, .02, 'text']],
  run: [[0, .06, 0, 1.2, .12, .9, 'body'], [0, .55, 0, 1.05, .9, .8, 'body'], [0, 1.45, -.12, 1.05, .95, .56, 'body'], [0, 1.45, .17, .86, .74, .02, 'screen'], [0, 2.02, -.02, 1.05, .22, .76, 'light'],
    [0, 1.03, .3, 1.05, .08, .5, 'body'], [-.25, 1.17, .34, .05, .2, .05, 'text'], [-.25, 1.29, .34, .13, .1, .13, 'light'], [.14, 1.09, .34, .13, .05, .13, 'light'], [.34, 1.09, .26, .13, .05, .13, 'text'],
    [-.2, 1.5, .19, .12, .12, .02, 'light'], [.02, 1.38, .19, .12, .12, .02, 'light'], [.24, 1.5, .19, .12, .12, .02, 'light']],
};
const still = () => matchMedia('(prefers-reduced-motion:reduce)').matches;
const ease = t => 1 - (1 - t) ** 3;

// host：放地圖的元素。load(model)：回傳模型檔（ArrayBuffer）。pick(name)：點了模型。go(tab)：點了程式、組合
export function createMap(host, {load, pick, go}) {
  const canvas = document.createElement('canvas'), tags = document.createElement('div');
  canvas.setAttribute('aria-hidden', 'true'); tags.className = 'map-tags'; host.append(canvas, tags);
  const gl = new T.WebGLRenderer({canvas, alpha: true, antialias: true, powerPreference: 'low-power'});
  gl.shadowMap.enabled = true; gl.shadowMap.type = T.PCFShadowMap; gl.toneMapping = T.NeutralToneMapping;
  const scene = new T.Scene(), cam = new T.PerspectiveCamera(26, 1, .1, 400), ray = new T.Raycaster();
  const home = () => ({turn: -.2, tilt: wide ? .68 : .8, zoom: 1, off: new T.Vector3()}), view = {}, models = new Map(), shown = new Set(), moves = new Set();
  let board = null, spots = [], path = [], state = null, sig = '', C = {}, hover = null, frame = 0, last = 0, dead = false, wide = null, frames = 0;
  const mid = new T.Vector3();                            // 整張地圖的中心；view.off 是放大以後，看的地方離中心多遠
  let reach = 1;

  // ---------- 光線 ----------
  const sky = new T.HemisphereLight(0xffffff, 0x445566, 1.1), sun = new T.DirectionalLight(0xffffff, 2.4);
  sun.castShadow = true; sun.shadow.mapSize.set(1024, 1024); sun.shadow.bias = -.0006; sun.shadow.normalBias = .02;
  scene.add(sky, sun, sun.target);
  {                                                       // 金屬要有東西可以反射，不然會是黑的
    const room = new T.Scene(), glow = (x, y, z, s, c) => { const m = new T.Mesh(new T.BoxGeometry(s, s, .1), new T.MeshBasicMaterial({color: new T.Color(c, c, c)})); m.position.set(x, y, z); m.lookAt(0, 0, 0); room.add(m); };
    room.background = new T.Color(.22, .24, .27); glow(0, 9, 2, 9, 5); glow(-9, 3, 4, 6, 2.5); glow(8, 2, 6, 5, 1.6);
    const pm = new T.PMREMGenerator(gl); scene.environment = pm.fromScene(room, .04).texture; scene.environmentIntensity = .8; pm.dispose(); drop(room);
  }

  function drop(o) {                                      // 還回顯示記憶體
    o.traverse(n => { n.geometry?.dispose(); for (const m of [n.material].flat()) if (m) { for (const v of Object.values(m)) if (v?.isTexture) { v.image?.close?.(); v.dispose(); } m.dispose(); } n.dispose?.(); n.skeleton?.dispose(); });
  }
  function colors() {
    const css = getComputedStyle(document.documentElement), c = n => new T.Color(css.getPropertyValue(n).trim());
    const light = document.documentElement.dataset.theme === 'light';
    C = {slab: c(light ? '--line' : '--raised'), top: c('--panel-2'), line: c('--line-strong'), key: c('--key'), wait: c('--warn'), bad: c('--bad'), text: c('--muted'), code: c('--code'), light};
  }

  // ---------- 模型 ----------
  function shrink(tex) {
    const im = tex.image, w = im?.width, h = im?.height; if (!w || Math.max(w, h) <= TEXTURE) return;
    const k = TEXTURE / Math.max(w, h), c = document.createElement('canvas'); c.width = Math.max(1, w * k); c.height = Math.max(1, h * k);
    c.getContext('2d').drawImage(im, 0, 0, c.width, c.height); im.close?.(); tex.image = c; tex.needsUpdate = true;
  }
  async function fetchModel(m) {
    const g = await new T.GLTFLoader().parseAsync(await load(m), ''), o = g.scene, seen = new Set();
    o.traverse(n => { if (!n.isMesh) return; n.castShadow = n.receiveShadow = true; for (const t of [n.material].flat()) for (const v of Object.values(t)) if (v?.isTexture && !seen.has(v)) { seen.add(v); shrink(v); } });
    // 有動作的：平常擺在待機的第一格（不是張開雙手的樣子），滑到它才播，先挑看得出在動的
    const clip = re => g.animations.find(a => re.test(a.name)), rest = clip(/idle|待機/i) || g.animations[0], show = clip(/wave|揮手/i) || clip(/walk|run|走|跑/i) || rest, mixer = rest && new T.AnimationMixer(o);
    const act = on => { if (mixer) { mixer.stopAllAction(); mixer.clipAction(on ? show : rest).play(); mixer.setTime(0); } }; act(false);
    o.updateMatrixWorld(true);
    const box = new T.Box3().setFromObject(o, true), size = box.getSize(new T.Vector3()), mid = box.getCenter(new T.Vector3());
    const k = Math.min(1.2 / Math.max(size.x, size.z, 1e-6), 1.75 / Math.max(size.y, 1e-6)), body = new T.Group(), turn = new T.Group();
    o.position.set(-mid.x, -box.min.y, -mid.z); body.scale.setScalar(k); body.add(o); turn.add(body);
    return {turn, mixer, act, height: size.y * k, wide: Math.max(size.x, size.z) * k, ghost: null};
  }
  function ghost(it) {                                     // 通過檢查、等你確認的：半透明的投影
    const mat = new T.MeshStandardMaterial({color: C.wait, transparent: true, depthWrite: true});
    mat.onBeforeCompile = s => { s.fragmentShader = s.fragmentShader.replace('#include <opaque_fragment>', `float rim = 1. - abs(dot(normalize(normal), normalize(vViewPosition)));
      outgoingLight = diffuse * (.55 + rim); diffuseColor.a = (.2 + .75 * rim) * (.72 + .28 * step(.5, fract(gl_FragCoord.y / 5.)));
      #include <opaque_fragment>`); };
    it.ghost = mat; it.turn.traverse(n => { if (n.isMesh) { drop({traverse: f => f({material: n.material})}); n.material = mat; n.castShadow = false; } });
  }

  // ---------- 底座、路、擺設 ----------
  function slab(w, rim) {
    const g = new T.Group(), plate = (s, h, y, color) => {
      const a = s / 2, c = s * .17, p = new T.Shape(); p.moveTo(-a, a); p.lineTo(a - c, a); p.lineTo(a, a - c); p.lineTo(a, -a); p.lineTo(-a + c, -a); p.lineTo(-a, -a + c); p.closePath();
      const m = new T.Mesh(new T.ExtrudeGeometry(p, {depth: h, bevelEnabled: false}), new T.MeshStandardMaterial({color, roughness: .85})); m.rotation.x = -Math.PI / 2; m.position.y = y; m.receiveShadow = m.castShadow = true; g.add(m); return m;
    };
    plate(w, TOP * .8, 0, C.slab);
    const edge = plate(w * .97, TOP * .1, TOP * .8, rim); edge.material.emissive = rim; edge.material.emissiveIntensity = C.light ? .15 : .55;
    plate(w * .9, TOP * .2, TOP * .8, C.top); return g;
  }
  function boxes(kind, on) {
    const g = new T.Group(), look = {body: {color: on ? C.line : C.slab}, screen: {color: C.light ? new T.Color('#16241f') : C.code}, light: on ? {color: C.key, emissive: C.key, emissiveIntensity: .5} : {color: C.line}, text: {color: on ? new T.Color('#dfe9e5') : C.line}};
    for (const k in look) look[k] = new T.MeshStandardMaterial({roughness: .7, ...look[k]});
    for (const [x, y, z, w, h, d, k] of SHAPES[kind]) { const m = new T.Mesh(new T.BoxGeometry(w, h, d), look[k]); m.position.set(x, y, z); m.castShadow = m.receiveShadow = true; g.add(m); }
    return g;
  }
  function road(points, on) {                             // 一格一格的路，過關才亮
    const at = [], gap = .36;
    points.slice(1).forEach((b, i) => { const a = points[i], n = Math.max(1, Math.round(Math.hypot(b[0] - a[0], b[1] - a[1]) / gap)); for (let k = i ? 1 : 0; k <= n; k++) at.push([a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n]); });
    const mat = new T.MeshStandardMaterial({color: on ? C.key : C.line, roughness: .8, ...(on && {emissive: C.key, emissiveIntensity: C.light ? .15 : .5})});
    const m = new T.InstancedMesh(new T.BoxGeometry(.24, .06, .24), mat, at.length); at.forEach(([x, z], i) => m.setMatrixAt(i, new T.Matrix4().makeTranslation(x, .03, z))); m.receiveShadow = true; return m;
  }
  function frameBox(color) {                              // 正在做：先看到一個框
    const g = new T.Group(), m = new T.LineSegments(new T.EdgesGeometry(new T.BoxGeometry(.9, 1, .9)), new T.LineBasicMaterial({color})); m.position.y = .5; g.add(m); return g;
  }
  function tag(cls, name, note, click) {
    const b = document.createElement('button'), n = document.createElement('b'); b.className = 'map-tag ' + cls; n.textContent = name; b.append(n);
    if (note) { const s = document.createElement('span'); s.textContent = note; b.append(s); }
    b.onclick = click; tags.append(b); return b;
  }

  function build() {
    if (board) { for (const s of spots) if (s.item) s.hold.remove(s.item.turn); scene.remove(board); drop(board); }
    colors(); tags.replaceChildren(); spots = []; path = []; hover = null; board = new T.Group(); scene.add(board);
    sky.intensity = C.light ? 1.6 : 1.5; sky.groundColor.set(C.light ? 0xb9c6c1 : 0x39424e);
    // 寬的畫面排寬一點、少幾排：前後（ROW）也留空：前排的模型才不會被後排的名稱蓋到
    const list = state.models, n = Math.max(list.length, 1), most = Math.max(3, Math.ceil(Math.sqrt(n * (wide ? 1.6 * host.clientWidth / host.clientHeight : .8)))), rows = Math.ceil(n / most), cols = wide ? Math.ceil(n / rows) : Math.min(n, most), W = cols * STEP, ROW = wide ? 3.6 : 3, D = rows * ROW;
    const put = (x, z, w, rim, height, el, act) => { const g = slab(w, rim), hold = new T.Group(); g.position.set(x, 0, z); hold.position.y = TOP; g.add(hold); board.add(g); const s = {x, z, w, height, el, act, hold, g}; g.userData.spot = s; spots.push(s); return s; };
    const color = {released: C.key, ready: C.wait, bad: C.bad};
    list.forEach((m, i) => {
      const act = () => pick(m.name), s = put((i % cols + .5) * STEP - W / 2, (Math.floor(i / cols) + .5) * ROW - D / 2, PAD, color[m.state] || C.line, 1.2, tag(m.state, m.name, m.note, act), act);
      s.model = m; if (m.state === 'running') s.hold.add(frameBox(C.key)); if (m.file) stand(s);
    });
    // 兩條路匯到組合。寬的畫面：程式在左、組合在右；手機：都在前面
    const z = D / 2 + 2.1, big = (x, zz, kind, st) => { const act = () => go(kind === 'code' ? 'code' : 'combine'), s = put(x, zz, BIG, st.done ? C.key : C.line, kind === 'run' ? 2.3 : 1.7, tag('stage-tag' + (st.done ? ' released' : ''), kind === 'code' ? '② 程式' : '③ 組合', st.text, act), act); s.hold.add(boxes(kind, st.done)); return s; };
    const {code, run} = state, both = state.done && code.done;
    // 好幾個計畫：每個計畫自己一個底座、自己一條路接到組合，接進遊戲了才亮。前面的小方塊是任務：完成、等你試玩、還沒做
    const plans = () => {
      const PW = 2, PS = 2.75, LANE = .46, list = state.plans, np = list.length, tone = {joined: C.key, ready: C.wait, wait: C.wait, running: C.key, bad: C.bad}, cls = {joined: ' released', ready: ' ready', wait: ' ready', running: ' running', bad: ' bad'};
      const plan = (p, i, x, z) => {
        const act = () => go('code', p.id), s = put(x, z, PW, tone[p.state] || C.line, 1.5, tag('stage-tag' + (cls[p.state] || ''), p.name, p.text, act), act), b = boxes('code', p.state === 'joined' || p.state === 'ready');
        b.scale.setScalar(.8); b.position.z = -.25; s.hold.add(b);
        const n = Math.min(p.total, 12), step = Math.min(.24, 1.5 / Math.max(n, 1)), done = p.total > n ? Math.floor(p.done / p.total * n) : p.done;
        for (let j = 0; j < n; j++) { const on = j < done, now = j === done && p.state === 'wait', c = new T.Mesh(new T.BoxGeometry(step * .72, .16, .2), new T.MeshStandardMaterial({color: on ? C.key : now ? C.wait : C.line, roughness: .7, emissive: on ? C.key : now ? C.wait : 0, emissiveIntensity: on || now ? .35 : 0})); c.position.set((j - (n - 1) / 2) * step, .08, PW / 2 - .28); s.hold.add(c); }
      };
      if (wide) {                                          // 模型在後、計畫在前排成一排，中間一條一條的路走到右邊的組合
        const PT = (np - 1) * PS + PW, b0 = D / 2 + .95, lane = i => b0 + i * LANE, bus = lane(np - 1), pz = bus + .62 + PW / 2, left = -Math.max(W, PT) / 2, jx = left + Math.max(W, PT) + .75, rx = jx + 1 + BIG / 2, end = rx - BIG / 2 - .15;
        list.forEach((p, i) => { const x = left + PW / 2 + i * PS; plan(p, i, x, pz); board.add(road([[x, pz - PW / 2 - .12], [x, lane(i)], [end, lane(i)]], p.state === 'joined')); });
        big(rx, (b0 - LANE + bus) / 2, 'run', run); board.add(road([[W / 2 - .1, 0], [jx - .5, 0], [jx - .5, b0 - LANE], [end, b0 - LANE]], state.done)); path = [[left, bus], [jx, bus]];
      } else {                                             // 手機：計畫兩個一排，中間一條路往前走到組合
        const x = 1.9, at = i => D / 2 + 3.1 + Math.floor(i / 2) * 4.8, zr = at(np - 1) + 4.6;
        list.forEach((p, i) => { const sx = i % 2 ? x : -x, z = at(i); plan(p, i, sx, z); board.add(road([[sx + (i % 2 ? -1 : 1) * (PW / 2 + .1), z], [i % 2 ? .3 : -.3, z]], p.state === 'joined')); });
        big(0, zr, 'run', run); board.add(road([[0, D / 2 - .1], [0, zr - BIG / 2 - .15]], state.done && list.some(p => p.state === 'joined')));
      }
    };
    if (state.plans) plans();
    else if (wide) {
      const cx = -W / 2 - .5 - BIG / 2, jx = W / 2 + .9, rx = jx + 1.1 + BIG / 2, front = D / 2 + .55, rz = rows > 1 ? 0 : -.4; big(cx, Math.max(front - BIG / 2 + .4, 0), 'code', code); big(rx, rz, 'run', run);
      board.add(road([[W / 2 - .1, rz], [jx - .36, rz]], state.done), road([[cx + BIG / 2 + .2, front], [jx, front], [jx, rz + .36]], code.done), road([[jx, rz], [rx - BIG / 2 - .15, rz]], both)); path = [[-W / 2, front], [jx, front]];
    } else {
      const x = Math.max(W / 2 - BIG / 2 + .2, 1.75); big(-x, z, 'code', code); big(x, z, 'run', run);
      board.add(road([[0, D / 2 - .1], [0, z - .36]], state.done), road([[-x + BIG / 2 + .2, z], [-.36, z]], code.done), road([[0, z], [x - BIG / 2 - .2, z]], both));
    }
    const el = tag('stage-tag' + (state.done ? ' released' : ''), '① 模型', state.text, () => go('models')); spots.push({x: 0, z: -D / 2 + .5, w: W, height: 2, el, back: true});
    const all = new T.Box3().setFromObject(board), c = all.getCenter(new T.Vector3()), r = all.getSize(new T.Vector3()).length() / 2 + 1.5;
    const floor = new T.Mesh(new T.PlaneGeometry(r * 3, r * 3), new T.ShadowMaterial({opacity: C.light ? .16 : .38})); floor.rotation.x = -Math.PI / 2; floor.position.set(c.x, 0, c.z); floor.receiveShadow = true; board.add(floor);
    sun.position.set(c.x - r * .7, r * 1.5, c.z + r * .8); sun.target.position.copy(c); Object.assign(sun.shadow.camera, {left: -r, right: r, top: r, bottom: -r, near: .1, far: r * 4}); sun.shadow.camera.updateProjectionMatrix();
    draw();
  }

  async function stand(s) {
    const m = s.model, id = m.name + '|' + m.file;
    if (!models.has(id)) models.set(id, fetchModel(m).then(it => { if (dead) { drop(it.turn); return null; } if (m.state === 'ready') ghost(it); return it; }, e => { console.warn('3D 地圖讀不到模型', m.name, e.message); return null; }));
    const it = await models.get(id); if (dead || !spots.includes(s)) return;
    if (!it) { s.el.append(Object.assign(document.createElement('span'), {textContent: '模型檔讀不到'})); return; }
    s.item = it; it.ghost?.color.copy(C.wait); s.height = Math.max(it.height, .5); s.hold.add(it.turn);
    if (!shown.has(id)) {                                 // 第一次出現：從底座升起來
      shown.add(id);
      if (!still()) { let t = -.08 * spots.indexOf(s); it.turn.scale.setScalar(.001); moves.add(dt => { t += dt / .6; const k = ease(Math.min(Math.max(t, 0), 1)); it.turn.scale.setScalar(Math.max(k, .001)); it.turn.rotation.y = (1 - k) * -2.4; return t < 1; }); }
    }
    draw();
  }

  // ---------- 畫面 ----------
  const P = new T.Vector3();
  function aim() {                                        // 不管怎麼轉，整張地圖都放得進畫面
    const w = host.clientWidth, h = host.clientHeight, pts = spots.flatMap(s => [-1, 1].flatMap(i => [-1, 1].flatMap(j => [0, s.height + TOP].map(y => new T.Vector3(s.x + i * s.w / 2, y, s.back ? s.z : s.z + j * s.w / 2))))).concat(path.map(([x, z]) => new T.Vector3(x, 0, z + .2)));
    const dir = new T.Vector3(Math.sin(view.turn) * Math.cos(view.tilt), Math.sin(view.tilt), Math.cos(view.turn) * Math.cos(view.tilt)), at = new T.Box3().setFromPoints(pts).getCenter(new T.Vector3());
    let d = 20; cam.aspect = w / h; cam.updateProjectionMatrix();
    const up = new T.Vector3(), side = new T.Vector3(), room = [1 - 28 / w, 1 - 76 / h];
    for (let i = 0; i < 8; i++) {
      cam.position.copy(at).addScaledVector(dir, d); cam.lookAt(at); cam.updateMatrixWorld();
      let a = [9, -9, 9, -9]; for (const p of pts) { P.copy(p).project(cam); a = [Math.min(a[0], P.x), Math.max(a[1], P.x), Math.min(a[2], P.y), Math.max(a[3], P.y)]; }
      const tan = Math.tan(cam.fov * Math.PI / 360) * d; side.setFromMatrixColumn(cam.matrixWorld, 0); up.setFromMatrixColumn(cam.matrixWorld, 1);
      at.addScaledVector(side, (a[0] + a[1]) / 2 * tan * cam.aspect).addScaledVector(up, (a[2] + a[3]) / 2 * tan);
      d *= Math.max((a[1] - a[0]) / 2 / room[0], (a[3] - a[2]) / 2 / room[1]);
    }
    mid.copy(at); reach = Math.max(...pts.map(p => p.distanceTo(at)));
    cam.position.copy(at).add(view.off).addScaledVector(dir, d / view.zoom).addScaledVector(up, -8 / h * d * .23 / view.zoom); cam.updateMatrixWorld();
    for (const s of spots) {
      P.set(s.x, s.back ? s.height : 0, s.z).addScaledVector(new T.Vector3(Math.sin(view.turn), 0, Math.cos(view.turn)), s.back ? 0 : s.w * .56).project(cam); const x = (P.x + 1) / 2 * w, y = (1 - P.y) / 2 * h;
      P.set(s.x, 0, s.z).project(cam); const x0 = P.x; P.set(s.x, 0, s.z).addScaledVector(side, STEP).project(cam);
      s.el.style.transform = `translate(${x.toFixed(1)}px,${y.toFixed(1)}px) translate(-50%,${s.back ? '-100%' : '0'})`; s.el.style.maxWidth = s.model ? Math.max(48, (P.x - x0) / 2 * w - 4).toFixed(0) + 'px' : '';
    }
  }
  function draw() { if (!frame && !dead) frame = requestAnimationFrame(paint); }
  function paint(now) {
    frame = 0; if (!host.clientWidth || !board) { last = 0; return; }        // 換到別頁時不畫
    const dt = last ? Math.min((now - last) / 1000, .1) : 0; last = now;
    const w = host.clientWidth, h = host.clientHeight, ratio = Math.min(devicePixelRatio, PIXELS);
    if ((w >= 700) !== wide) { wide = w >= 700; Object.assign(view, home()); build(); }
    if (canvas.width !== Math.floor(w * ratio) || canvas.height !== Math.floor(h * ratio)) { gl.setPixelRatio(ratio); gl.setSize(w, h, false); }
    for (const f of moves) if (!f(dt)) moves.delete(f);
    if (hover?.item && !still()) { hover.item.mixer ? hover.item.mixer.update(dt) : hover.item.turn.rotation.y += dt * 1.6; }
    aim(); gl.render(scene, cam); frames++;
    if (moves.size || (hover?.item && !still())) draw(); else last = 0;
  }
  function over(s) {
    if (s === hover) return;
    hover?.el.classList.remove('hot'); hover?.item?.act(false); hover = s; s?.el.classList.add('hot'); s?.item?.act(true); canvas.style.cursor = s ? 'pointer' : ''; draw();
  }
  // 放大縮小：spot 是滑鼠指著的那一點，縮放前後都留在滑鼠底下；沒有就用畫面中心。縮回原本大小時，中心也慢慢回到原位
  function zoom(k, spot) {
    const next = Math.min(4, Math.max(.6, view.zoom * k)), q = view.zoom / next;
    if (spot) view.off.multiplyScalar(q).addScaledVector(spot.sub(mid), 1 - q);
    view.zoom = next; view.off.clampLength(0, reach * Math.max(0, 1 - 1 / next)); draw();
  }
  function under(e) {                                     // 滑鼠指著哪一點：模型或底座，沒有就是地板，再沒有（指到遠方）就是畫面中心那個深度
    const s = hit(e), far = s ? s.far : -ray.ray.origin.y / ray.ray.direction.y, c = P.copy(mid).add(view.off).sub(ray.ray.origin).length();
    return ray.ray.at(far > 0 && far < c * 2 ? far : c, new T.Vector3());
  }
  function hit(e) {
    const r = canvas.getBoundingClientRect(); ray.setFromCamera(new T.Vector2((e.clientX - r.left) / r.width * 2 - 1, 1 - (e.clientY - r.top) / r.height * 2), cam);
    const box = (s, w, y) => { const p = ray.ray.intersectBox(new T.Box3(new T.Vector3(s.x - w / 2, 0, s.z - w / 2), new T.Vector3(s.x + w / 2, y, s.z + w / 2)), P); return p ? p.distanceTo(cam.position) : Infinity; };
    for (const s of spots) if (s.g) s.far = Math.min(box(s, s.w, TOP), box(s, s.item ? s.item.wide * .8 : s.w * .6, TOP + s.height));      // 底座，加上站在上面的東西
    return spots.filter(s => s.g && s.far < Infinity).sort((a, b) => a.far - b.far)[0] || null;
  }
  let drag = null, two = 0;                               // two：觸控螢幕兩根手指現在的距離
  canvas.onpointerdown = e => { drag = {x: e.clientX, y: e.clientY, moved: false}; canvas.setPointerCapture(e.pointerId); };
  canvas.onpointermove = e => {
    if (two) return; if (!drag) return over(hit(e));
    const x = e.clientX - drag.x, y = e.clientY - drag.y; if (!drag.moved && Math.hypot(x, y) < 6) return;
    Object.assign(drag, {x: e.clientX, y: e.clientY, moved: true}); view.turn -= x * .006; view.tilt = Math.min(1.35, Math.max(.2, view.tilt + y * .005)); draw();
  };
  canvas.onpointerup = e => { const d = drag; drag = null; if (d && !d.moved) hit(e)?.act(); };
  canvas.onpointercancel = () => drag = null; canvas.onpointerleave = () => drag || over(null);
  const gap = t => Math.hypot(t[0].clientX - t[1].clientX, t[0].clientY - t[1].clientY);      // 觸控螢幕的兩指縮放（觸控板的在 index.html）
  host.addEventListener('touchstart', e => { if (e.touches.length === 2) { e.preventDefault(); drag = null; two = gap(e.touches); } }, {passive: false});
  host.addEventListener('touchmove', e => {
    if (!two || e.touches.length !== 2) return;
    const g = gap(e.touches), [a, b] = e.touches; e.preventDefault(); zoom(g / two, under({clientX: (a.clientX + b.clientX) / 2, clientY: (a.clientY + b.clientY) / 2})); two = g;
  }, {passive: false});
  host.addEventListener('touchend', () => two = 0); host.addEventListener('touchcancel', () => two = 0);
  tags.addEventListener('pointerover', e => over(spots.find(s => s.el === e.target.closest('button')) || null)); tags.addEventListener('pointerout', () => over(null));
  tags.addEventListener('focusin', e => over(spots.find(s => s.el === e.target) || null)); tags.addEventListener('focusout', () => over(null));
  const size = new ResizeObserver(draw); size.observe(host);
  const info = gl.getContext().getExtension('WEBGL_debug_renderer_info'), card = info ? gl.getContext().getParameter(info.UNMASKED_RENDERER_WEBGL) : '';

  return {
    card: (card.match(/ANGLE \([^,]+, (.+?)(?: \(0x|\s+Direct3D|,|\)$)/) || [])[1] || card,        // 現在是哪一張顯示卡在畫
    update(next) {
      const s = JSON.stringify(next); if (s === sig) return; sig = s; state = next;
      const keep = new Set(next.models.filter(m => m.file).map(m => m.name + '|' + m.file));
      if (wide === null) { wide = host.clientWidth >= 700; Object.assign(view, home()); } build();
      for (const [id, p] of models) if (!keep.has(id)) { models.delete(id); p.then(it => it && drop(it.turn)); }
    },
    theme() { if (state) build(); },
    zoom: k => zoom(k),
    // 觸控板兩指縮放：瀏覽器給的 deltaY 是 -100 × ln(手指張開的倍數)，照著還原，地圖就跟著手指走。滑鼠滾輪一格很大（50 以上），固定成 1.28 倍
    pinch(e) { const d = e.deltaY * (e.deltaMode ? 33 : 1); if (board && frames) zoom(Math.exp(-(Math.abs(d) < 50 ? d : Math.sign(d) * 25) / 100), under(e)); },
    reset() { Object.assign(view, home()); draw(); },
    get frames() { return frames; },                      // 畫過幾次、立起來的有哪些：測試用
    get standing() { return spots.filter(s => s.item).map(s => s.model.name); },
    get view() { return {zoom: view.zoom, off: view.off.length()}; },
    at(name) { const r = host.getBoundingClientRect(), s = spots.find(s => s.model?.name === name); P.set(s.x, TOP, s.z).project(cam); return [r.left + (P.x + 1) / 2 * r.width, r.top + (1 - P.y) / 2 * r.height]; },
    get memory() { return {...gl.info.memory, triangles: gl.info.render.triangles}; },
    close() {
      dead = true; cancelAnimationFrame(frame); size.disconnect(); for (const p of models.values()) p.then(it => it && drop(it.turn)); if (board) drop(board);
      scene.environment.dispose(); gl.forceContextLoss(); gl.dispose(); host.replaceChildren();
    },
  };
}
