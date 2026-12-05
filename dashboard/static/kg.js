/* Knowledge-graph mind map for the investigation dashboard.
 * mode "attack": replays the Neo4j subgraph step by step (time order),
 *                then lights up the reconstructed attack path.
 * mode "live":   fixed lab map; hosts pulse when events arrive.
 * All labels/tooltips are plain strings (vis-network 9 renders string
 * titles as text, not HTML), so host names from syslog cannot inject markup.
 */
(function () {
  const D = window.KG_DATA, C = D.colors;
  const nodes = new vis.DataSet(), edges = new vis.DataSet();
  const el = document.getElementById("net");
  const live = D.mode === "live";

  const net = new vis.Network(el, { nodes, edges }, {
    autoResize: true,
    // fixed layouts in both modes: positions are computed below, so no
    // arrow can drift behind an unrelated host and nothing leaves the frame
    physics: false,
    interaction: { hover: true, tooltipDelay: 100, zoomView: true, dragView: true },
    nodes: {
      font: { face: "Segoe UI, sans-serif", color: C.ink, size: 14, strokeWidth: 4, strokeColor: C.cream },
      borderWidth: 4, borderWidthSelected: 5,
      shapeProperties: { useBorderWithImage: true, interpolation: true },
    },
    edges: {
      smooth: { type: "curvedCW", roundness: 0.12 },
      font: { face: "Segoe UI, sans-serif", size: 11, color: C.ink, strokeWidth: 4, strokeColor: "#ffffff", align: "middle" },
      arrows: { to: { enabled: true, scaleFactor: 0.65 } },
      selectionWidth: 1.5,
    },
  });

  // ------------------------------------------------------------ helpers
  const sensColor = (s) => ({ low: C.mist, medium: C.ochre, high: C.terra }[s] || C.mist);
  const hhmm = (ts) => (ts || "").slice(11, 19);
  const pulses = [];            // travelling dots: {edge, t0, dur, color}
  const glow = new Set();       // node ids with a pulsing halo
  const glowColor = {};

  // node "pop-in": each call supersedes any earlier one for the same node,
  // and a timeout guarantees the final size even if frames are throttled
  const growGen = {};
  function setSize(id, size) { growGen[id] = (growGen[id] || 0) + 1; nodes.update({ id, size }); }
  function grow(id, target) {
    const gen = (growGen[id] || 0) + 1; growGen[id] = gen;
    const t0 = performance.now();
    function tick() {
      if (growGen[id] !== gen) return;
      const k = Math.min(1, Math.max(0, (performance.now() - t0) / 450));
      const ease = 1 - Math.pow(1 - k, 3);
      nodes.update({ id, size: Math.max(3, target * Math.min(ease * 1.12, 1.12)) });
      if (k < 1) requestAnimationFrame(tick); else nodes.update({ id, size: target });
    }
    requestAnimationFrame(tick);
    setTimeout(() => { if (growGen[id] === gen) setSize(id, target); }, 650);
  }

  function hostNode(h, x, y) {
    const info = D.hosts[h] || { type: "unknown", sens: "low", icon: D.icons.unknown };
    const n = {
      id: "h:" + h, label: h, shape: "circularImage", image: info.icon, size: live ? 30 : 2,
      color: { border: sensColor(info.sens), background: "#ffffff",
               highlight: { border: C.sky, background: "#ffffff" },
               hover: { border: C.sky, background: "#ffffff" } },
      title: h + "\n" + info.type + " · " + info.sens + " sensitivity" +
             (info.ip ? "\n" + info.ip : ""),
    };
    if (x !== undefined) { n.x = x; n.y = y; n.fixed = live; }
    return n;
  }

  const POS = {};               // attack mode: host -> {x, y}, filled by layoutAttack()
  function addHost(h) {
    const id = "h:" + h;
    if (nodes.get(id)) return false;
    const p = POS[h] || { x: 0, y: 0 };
    nodes.add(hostNode(h, p.x, p.y));
    grow(id, 30);
    return true;
  }

  // particles + halos drawn on the canvas every frame
  net.on("afterDrawing", (ctx) => {
    const now = performance.now();
    const pos = net.getPositions();
    for (let i = pulses.length - 1; i >= 0; i--) {
      const p = pulses[i], e = edges.get(p.edge);
      if (!e) { pulses.splice(i, 1); continue; }
      let k = (now - p.t0) / p.dur;
      if (k >= 1) { if (p.loop) { p.t0 = now; k = 0; } else { pulses.splice(i, 1); continue; } }
      const a = pos[e.from], b = pos[e.to];
      if (!a || !b) continue;
      for (const off of [0, 0.12, 0.24]) {
        const kk = k - off; if (kk < 0) continue;
        const x = a.x + (b.x - a.x) * kk, y = a.y + (b.y - a.y) * kk;
        ctx.beginPath(); ctx.arc(x, y, off ? 3.2 - off * 6 : 5, 0, 2 * Math.PI);
        ctx.fillStyle = p.color; ctx.globalAlpha = 1 - off * 2.5; ctx.fill(); ctx.globalAlpha = 1;
      }
    }
    for (const id of glow) {
      const q = pos[id]; if (!q) continue;
      const ph = (now % 1600) / 1600;
      ctx.beginPath(); ctx.arc(q.x, q.y, 34 + ph * 22, 0, 2 * Math.PI);
      ctx.strokeStyle = glowColor[id] || C.terra; ctx.lineWidth = 3;
      ctx.globalAlpha = 0.55 * (1 - ph); ctx.stroke(); ctx.globalAlpha = 1;
    }
  });
  (function loop() { if (pulses.length || glow.size) net.redraw(); requestAnimationFrame(loop); })();

  // ================================================================ LIVE
  if (live) {
    D.nodes.forEach((n) => {
      nodes.add(hostNode(n.id, n.x, n.y));
      if (n.age_s !== null && n.age_s < 90) { glow.add("h:" + n.id); glowColor["h:" + n.id] = n.alerted ? C.terra : C.sky; }
    });
    D.links.forEach((l, i) => {
      const color = l.alerted ? C.terra : (l.n_ok ? C.sky : C.ochre);
      const id = "l" + i;
      edges.add({ id, from: "h:" + l.src, to: "h:" + l.dst, color: { color, highlight: color },
                  width: l.alerted ? 4 : 2.2, dashes: !l.n_ok,
                  label: (l.n_ok ? l.n_ok + " ok" : "") + (l.n_fail ? (l.n_ok ? " · " : "") + l.n_fail + " failed" : ""),
                  title: l.src + " → " + l.dst + "\nsuccessful: " + l.n_ok + "\nfailed: " + l.n_fail +
                         (l.alerted ? "\nALERT raised" : "") + "\nlast: " + l.last });
      if (l.age_s !== null && l.age_s < 180) pulses.push({ edge: id, t0: performance.now() + i * 150, dur: 1300, color, loop: true });
    });
    net.once("afterDrawing", () => net.fit({ animation: false }));
    return;
  }

  // ================================================================ ATTACK
  const moves = D.moves;
  const cap = document.getElementById("caption");
  const bar = document.getElementById("bar");
  const scoreEl = document.getElementById("score");
  const btn = document.getElementById("play");
  const done = document.getElementById("done");
  let step = 0, playing = false, timer = null, speed = 1;

  // ---- repeated moves between the same two hosts share ONE arrow
  const groups = {};
  moves.forEach((m) => {
    const key = m.src + ">" + m.dst;
    const g = groups[key] || (groups[key] = { key, src: m.src, dst: m.dst, moves: [], path: null });
    g.moves.push(m);
    if (m.on_path) g.path = m;
  });
  const shown = {};             // group key -> moves drawn so far

  // ---- layered layout: kill-chain left to right, the alert's host on the right
  const COL = 270, ROW = 150;
  let ACTOR_POS = { x: 0, y: -170 }, ORIGINS = new Set();
  (function layoutAttack() {
    const hosts = [];
    const see = (h) => { if (!hosts.includes(h)) hosts.push(h); };
    moves.forEach((m) => { see(m.src); see(m.dst); });
    D.chain.forEach(see); see(D.dst);
    const col = {};
    hosts.forEach((h) => (col[h] = 0));
    for (let it = 0; it < hosts.length; it++) {          // longest-chain depth, cycle-safe
      let changed = false;
      moves.forEach((m) => {
        if (m.src !== m.dst && col[m.dst] < col[m.src] + 1 && col[m.src] + 1 < hosts.length) {
          col[m.dst] = col[m.src] + 1; changed = true;
        }
      });
      if (!changed) break;
    }
    const chainCol = {};
    D.chain.forEach((h, i) => (chainCol[h] = i));
    const maxCol = Math.max(0, D.chain.length - 1, ...hosts.map((h) => col[h]));
    hosts.forEach((h) => { if (h in chainCol) col[h] = chainCol[h]; });
    col[D.dst] = maxCol;                                  // the alert's host is always rightmost

    // within a column: path hosts on the centre line, the others above/below,
    // ordered next to the hosts they connect to (fewer crossings)
    const y = {};
    const slots = [0, 1, -1, 2, -2, 3, -3, 4, -4, 5, -5];
    for (let c = 0; c <= maxCol; c++) {
      const inCol = hosts.filter((h) => col[h] === c);
      const used = new Set();
      inCol.filter((h) => h in chainCol || h === D.dst).forEach((h) => { y[h] = 0; used.add(0); });
      const pref = (h) => {
        const ys = moves.filter((m) => m.dst === h && m.src in y).map((m) => y[m.src])
          .concat(moves.filter((m) => m.src === h && m.dst in y).map((m) => y[m.dst]));
        return ys.length ? ys.reduce((a, b) => a + b, 0) / ys.length : hosts.indexOf(h);
      };
      inCol.filter((h) => !(h in y)).sort((a, b) => pref(a) - pref(b)).forEach((h) => {
        const want = pref(h) / ROW;
        const free = slots.filter((s) => !used.has(s));
        const s = free.reduce((best, s2) => (Math.abs(s2 - want) < Math.abs(best - want) ? s2 : best), free[0]);
        used.add(s); y[h] = s * ROW;
      });
    }
    hosts.forEach((h) => (POS[h] = { x: (col[h] - maxCol / 2) * COL, y: y[h] || 0 }));
    // bob sits left of column 0, level with the hosts he started from; his
    // spokes go only to those origin hosts, so they never cross another host
    const origins = hosts.filter((h) => !moves.some((m) => m.dst === h));
    const oy = origins.length ? origins.reduce((a, h) => a + POS[h].y, 0) / origins.length : 0;
    ACTOR_POS = { x: -(maxCol / 2) * COL - COL * 0.75, y: oy };
    ORIGINS = new Set(origins.length ? origins : [D.dst]);
  })();

  function addActor() {
    nodes.add({ id: "actor", x: ACTOR_POS.x, y: ACTOR_POS.y, label: D.actor + "\n(actor)", shape: "circularImage",
                image: D.icons.actor, size: 2, color: { border: C.ochre, background: "#fff" },
                title: "Acting user " + D.actor + "\nall logons in the 24 h before the alert" });
    grow("actor", 24);
  }

  function spoke(acct, host) {
    if (acct === D.actor) {
      if (!ORIGINS.has(host)) return;
      const id = "s:" + host;
      if (!edges.get(id)) edges.add({ id, from: "actor", to: "h:" + host, arrows: { to: { enabled: false } },
        dashes: [3, 6], width: 1, color: { color: C.sand, highlight: C.mist }, smooth: false,
        title: D.actor + " started from " + host });
      return;
    }
    const uid = "u:" + acct;
    if (!nodes.get(uid)) {
      const k = nodes.get().filter((n) => n.id.startsWith("u:")).length + 1;
      nodes.add({ id: uid, x: ACTOR_POS.x, y: ACTOR_POS.y + k * 110,
                  label: acct + "\n(account)", shape: "circularImage", image: D.icons.user, size: 2,
                  color: { border: C.ochre, background: "#fff" },
                  title: "Account " + acct + " used by " + D.actor + " (credential switch)" });
      grow(uid, 18);
      edges.add({ id: "k:" + acct, from: "actor", to: uid, label: "🔑 uses", dashes: [6, 4], width: 2,
                  color: { color: C.ochre }, smooth: false, title: D.actor + " switched to account " + acct });
    }
    const id = "a:" + acct + ":" + host;
    if (!edges.get(id)) edges.add({ id, from: uid, to: "h:" + host, arrows: { to: { enabled: false } },
      dashes: [3, 6], width: 1, color: { color: C.ochre }, smooth: false });
  }

  function describe(m) {
    const tags = [];
    if (m.new_host) tags.push("new host");
    if (m.sensitive) tags.push("sensitive");
    if (m.switch) tags.push("credential switch as " + m.acct);
    return "<b>" + hhmm(m.ts) + "</b> &nbsp;" + esc(D.actor) + ": " + esc(m.src) + " → " + esc(m.dst) +
           (tags.length ? ' &nbsp;<span class="tag">' + tags.map(esc).join("</span> <span class=\"tag\">") + "</span>" : "");
  }
  function esc(s) { const d = document.createElement("div"); d.textContent = String(s); return d.innerHTML; }

  function doStep(i) {
    if (i === 0) { addActor(); }
    if (moves.length === 0) {
      addHost(D.dst); spoke(D.actor, D.dst); return;
    }
    const m = moves[i];
    const newSrc = addHost(m.src), newDst = addHost(m.dst);
    if (m.acct !== D.actor) spoke(m.acct, m.dst);
    spoke(D.actor, m.src);
    const g = groups[m.src + ">" + m.dst];
    const seen = (shown[g.key] = (shown[g.key] || []).concat([m]));
    const id = "g:" + g.key;
    const sw = seen.some((x) => x.switch);
    const color = sw ? C.ochre : C.sky;
    const edge = { id, from: "h:" + m.src, to: "h:" + m.dst, width: 2.6 + Math.min(seen.length - 1, 3) * 0.6,
                   color: { color, highlight: color, hover: color },
                   smooth: { type: "curvedCW", roundness: Math.abs(POS[m.src].x - POS[m.dst].x) > COL * 1.5 ? 0.3 : 0.1 },
                   label: (sw ? "🔑 " : "") + edgeLabel(seen), title: edgeTitle(g, seen) };
    if (edges.get(id)) edges.update(edge); else edges.add(edge);
    pulses.push({ edge: id, t0: performance.now(), dur: 900, color });
  }

  function edgeLabel(seen) {
    if (seen.length === 1) return hhmm(seen[0].ts);
    return hhmm(seen[0].ts) + " – " + hhmm(seen[seen.length - 1].ts) + "  ×" + seen.length;
  }
  function edgeTitle(g, seen) {
    return g.src + " → " + g.dst + "  (" + seen.length + " logon" + (seen.length > 1 ? "s" : "") + ")\n" +
      seen.map((x) => (x.on_path ? "★ " : "• ") + x.ts.slice(0, 19) + "  event " + x.event_id +
                      (x.switch ? "  as " + x.acct : "")).join("\n") +
      (g.path ? "\n★ = the logon on the attack path" : "");
  }

  function finish() {
    const onPath = new Set(D.chain.map((h) => "h:" + h));
    Object.values(groups).forEach((g) => {
      const id = "g:" + g.key;
      if (g.path) edges.update({ id, width: 5.5, color: { color: C.terra, highlight: C.terra, hover: C.terra },
        font: { color: C.terra },
        label: "★ " + hhmm(g.path.ts) + (g.moves.length > 1 ? "  (1 of " + g.moves.length + ")" : "") });
      else edges.update({ id, width: 1.4, color: { color: C.sand, highlight: C.mist, hover: C.mist }, font: { color: "#a9a19c" } });
    });
    nodes.forEach((n) => {
      if (n.id.startsWith("h:")) {
        if (onPath.has(n.id)) {
          setSize(n.id, 36);
          nodes.update({ id: n.id, shadow: { enabled: true, color: "rgba(192,103,90,.45)", size: 22, x: 0, y: 0 } });
        } else nodes.update({ id: n.id, opacity: 0.55 });
      }
    });
    const last = D.chain.length ? "h:" + D.chain[D.chain.length - 1] : null;
    if (last) { glow.add(last); glowColor[last] = C.terra; }
    moves.filter((m) => m.on_path).forEach((m, i) =>
      pulses.push({ edge: "g:" + m.src + ">" + m.dst, t0: performance.now() + i * 350, dur: 1500, color: C.terra, loop: true }));
    countScore();
    done.style.display = "block";
    cap.innerHTML = D.chain.length > 1
      ? "<b>Attack path</b> &nbsp;" + D.chain.map(esc).join(" → ") +
        " &nbsp;·&nbsp; " + (D.chain.length - 1) + " hop(s)"
      : "<b>No multi-host chain</b> in the 24 h window: a single-host alert.";
    bar.style.width = "100%";
    setPlaying(false);
    setTimeout(() => net.fit({ animation: { duration: 700, easingFunction: "easeInOutQuad" } }), 200);
  }

  function countScore() {
    const a = D.base_score, b = D.final_score, t0 = performance.now();
    function paint(v) { scoreEl.textContent = v; scoreEl.style.color = v >= 80 ? C.terra : v >= 65 ? C.ochre : C.sky; }
    function tick() {
      const k = Math.min(1, Math.max(0, (performance.now() - t0) / 1200));
      paint(Math.round(a + (b - a) * (1 - Math.pow(1 - k, 3))));
      if (k < 1) requestAnimationFrame(tick);
    }
    requestAnimationFrame(tick);
    setTimeout(() => paint(b), 1300);
  }

  const total = Math.max(1, moves.length);
  function next() {
    if (!playing) return;
    if (step < total) {
      doStep(step);
      const m = moves[step];
      cap.innerHTML = "Step " + (step + 1) + "/" + total + " &nbsp;·&nbsp; " +
                      (m ? describe(m) : "single host " + esc(D.dst));
      step += 1;
      bar.style.width = (100 * step / (total + 1)) + "%";
      if (step === 1 || step % 2 === 0) net.fit({ animation: { duration: 500, easingFunction: "easeInOutQuad" } });
      timer = setTimeout(next, 1400 / speed);
    } else {
      finish();
    }
  }

  function reset() {
    clearTimeout(timer); pulses.length = 0; glow.clear();
    nodes.clear(); edges.clear(); step = 0; bar.style.width = "0%";
    scoreEl.textContent = D.base_score; scoreEl.style.color = C.sky; done.style.display = "none";
    cap.innerHTML = "Building the subgraph from Neo4j…";
  }
  function setPlaying(p) { playing = p; btn.textContent = p ? "❚❚ Pause" : "▶ Play"; }

  btn.onclick = () => {
    if (step >= total && !playing) { reset(); setPlaying(true); setTimeout(next, 300); return; }
    setPlaying(!playing); if (playing) next(); else clearTimeout(timer);
  };
  document.getElementById("replay").onclick = () => { reset(); setPlaying(true); setTimeout(next, 300); };
  document.getElementById("speed").onchange = (e) => { speed = parseFloat(e.target.value); };
  document.getElementById("skip").onclick = () => {
    clearTimeout(timer); setPlaying(false);
    while (step < total) { doStep(step); step += 1; }
    finish();
  };

  reset(); setPlaying(true); setTimeout(next, 500);
})();
