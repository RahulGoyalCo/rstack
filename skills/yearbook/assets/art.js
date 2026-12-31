// Pick from a shuffled deck without replacement. Keep a motif stable across
// phone, desktop, print and exports, even when some chapters are absent.
function motifsFor(deck, seed) {
  const preferred = {
    Cover: "lake",
    "A recurring pattern": "orbits",
    "A second look": "routes",
    Lessons: "stairs",
    Wins: "rosette",
    "Carry forward": "paper",
    "Then and now": "eclipse",
    Milestones: "meadow",
    "Rabbit holes": "sea",
    Learning: "windows",
    "Dear me": "lake",
    "Recurring themes": "grove",
  };
  const pool = [
    "sea",
    "lake",
    "meadow",
    "windows",
    "eclipse",
    "grove",
    "stairs",
    "paper",
    "orbits",
    "routes",
    "rosette",
    "waves",
  ];
  const reserved = new Set(deck.map((d) => preferred[d[1]]).filter(Boolean));
  let free = pool.filter((x) => !reserved.has(x)),
    recent = [];
  return deck.map(([, topic], i) => {
    const fixed = preferred[topic];
    if (!free.length) free = pool.slice();
    let choices = free.filter(
      (x) =>
        !recent.slice(-4).includes(x) &&
        !deck.slice(i + 1, i + 3).some((d) => preferred[d[1]] === x),
    );
    if (!choices.length)
      choices = pool.filter((x) => !recent.slice(-3).includes(x));
    seed = (seed * 16807 + 37) % 2147483647;
    const motif = fixed || choices[seed % choices.length];
    free = free.filter((x) => x !== motif);
    recent.push(motif);
    return motif;
  });
}
// Original landscapes drawn in layers, with a deterministic paper texture.
const inks = [
  [
    "#f5e9cd",
    "#e8b478",
    "#ed673d",
    "#b29167",
    "#65877d",
    "#2c6564",
    "#103e43",
    "#092f31",
  ],
  [
    "#eee6cc",
    "#f1b17a",
    "#b23c2c",
    "#cc9269",
    "#ba6c4a",
    "#864935",
    "#552e2e",
    "#32222a",
  ],
  [
    "#eef0d9",
    "#c9d3a6",
    "#e07532",
    "#b2b071",
    "#849752",
    "#47684b",
    "#214b42",
    "#112e31",
  ],
  [
    "#182846",
    "#997c95",
    "#ffe6a3",
    "#5b6481",
    "#41486a",
    "#253958",
    "#162840",
    "#101a31",
  ],
  [
    "#ffefd1",
    "#eca88a",
    "#c93f27",
    "#cc8c7d",
    "#a46066",
    "#7a4356",
    "#4b3349",
    "#251e34",
  ],
];
function landscape(canvas, chapter, id, mode = "plate") {
  const c = canvas.getContext("2d"),
    W = canvas.width,
    H = canvas.height,
    colors = inks[chapter - 1];
  let seed = 9101 + editionSeed + id * 549;
  function rnd() {
    seed = (seed * 16807) % 2147483647;
    return seed / 2147483647;
  }
  const range = (a, b) => a + (b - a) * rnd(),
    pi = Math.PI;
  function path(points, color) {
    c.beginPath();
    for (const [x, y] of points) c.lineTo(x, y);
    c.closePath();
    c.fillStyle = color;
    c.fill();
  }
  function disk(x, y, r, color) {
    c.beginPath();
    c.arc(x, y, r, 0, pi * 2);
    c.fillStyle = color;
    c.fill();
  }
  function line(x, y, X, Y, w, col) {
    c.strokeStyle = col;
    c.lineWidth = w;
    c.beginPath();
    c.moveTo(x, y);
    c.lineTo(X, Y);
    c.stroke();
  }
  function wash(y, Y, a, b) {
    let g = c.createLinearGradient(0, y, 0, Y);
    g.addColorStop(0, a);
    g.addColorStop(1, b);
    return g;
  }
  const cover = mode === "cover",
    share = mode === "share",
    wide = W / H > 1.25;
  const motif = motifs[id];
  const abstract = [
    "orbits",
    "routes",
    "stairs",
    "eclipse",
    "rosette",
    "paper",
    "grove",
    "waves",
  ].includes(motif);
  if (abstract) {
    const night = chapter === 4;
    const bg = {
      orbits: "#162d49",
      routes: "#f0d6ad",
      stairs: "#bd492c",
      eclipse: "#3d3962",
      rosette: "#184d44",
      paper: "#c7d4c7",
      grove: "#efc080",
      waves: "#1f4756",
    }[motif];
    const cream = "#ffedc5",
      gold = "#ffc56c",
      navy = "#112e43",
      rust = "#c84c2e",
      teal = "#23726b";
    c.fillStyle = share
      ? wash(0, H * 0.62, night ? "#17243d" : colors[0], bg)
      : bg;
    c.fillRect(0, 0, W, H);
    c.save();
    c.translate(W / 2, H * (share ? 0.707 : 0.5));
    const unit = Math.min(W, H * (share ? 0.43 : 1)) / 1000;
    c.scale(unit, unit);
    const tilt = range(-0.14, 0.14);
    function ring(x, y, r, w, color) {
      c.beginPath();
      c.arc(x, y, r, 0, 2 * pi);
      c.lineWidth = w;
      c.strokeStyle = color;
      c.stroke();
    }
    function star(x, y, r, colour) {
      path(
        Array.from({ length: 8 }, (_, i) => [
          x + Math.cos((i * pi) / 4) * r * (i % 2 ? 0.24 : 1),
          y + Math.sin((i * pi) / 4) * r * (i % 2 ? 0.24 : 1),
        ]),
        colour,
      );
    }
    if (["orbits", "eclipse", "rosette"].includes(motif))
      for (let j = 0; j < 125; j++)
        star(range(-850, 850), range(-490, 490), range(1, 8), cream + "a0");
    if (motif === "orbits") {
      c.rotate(tilt - 0.45);
      for (let i = 0; i < 11; i++) {
        const r = 150 + i * 34,
          t = range(0, pi * 2);
        c.beginPath();
        c.ellipse(0, 0, r, 0.63 * r, i * 0.19, 0, 2 * pi);
        c.lineWidth = 2;
        c.strokeStyle = cream + "99";
        c.stroke();
        c.save();
        c.rotate(i * 0.19);
        disk(
          Math.cos(t) * r,
          Math.sin(t) * r * 0.63,
          range(6, 17),
          [cream, gold, "#f47c56"][i % 3],
        );
        c.restore();
      }
      disk(0, 0, 78, gold);
      star(0, 0, 60, navy);
      star(-320, -289, 46, cream);
      star(329, 251, 34, cream);
    } else if (motif === "routes") {
      c.rotate(tilt);
      for (let i = -3; i <= 3; i++) {
        const x = i * 123,
          y = -350 + Math.abs(i) * 56,
          a = [teal, navy, rust, gold, navy, teal, rust][i + 3];
        c.beginPath();
        c.moveTo(i * 32, share ? 550 : 1100);
        c.lineTo(i * 32, 265);
        c.bezierCurveTo(i * 32, -60, x, 70, x, y);
        c.strokeStyle = a;
        c.lineWidth = 23;
        c.stroke();
        disk(x, y, 42, a);
        disk(x, y, 20, bg);
      }
      for (let i = 0; i < 8; i++)
        line(-128, 290 + i * 24, 128, 290 + i * 24, 3, navy);
    } else if (motif === "stairs") {
      disk(190, -300, 118, cream);
      for (let i = 0; i < 9; i++) {
        const x = -600 + 130 * i,
          y = 456 - 75 * i;
        path(
          [
            [x, y],
            [x + 130, y - 75],
            [x + 253, y - 5],
            [x + 123, y + 70],
          ],
          gold,
        );
        path(
          [
            [x, y],
            [x + 123, y + 70],
            [x + 123, 1100],
            [x, 1100],
          ],
          i % 2 ? "#793534" : "#953634",
        );
        path(
          [
            [x + 123, y + 70],
            [x + 253, y - 5],
            [x + 253, 1100],
            [x + 123, 1100],
          ],
          navy,
        );
      }
      for (let i = 0; i < 5; i++)
        star(range(-380, -90), range(-330, -110), range(8, 23), gold);
    } else if (motif === "eclipse") {
      c.rotate(tilt + 0.32);
      for (let i = 0; i < 18; i++) ring(0, 0, 265 + i * 11, 1.6, cream + "94");
      disk(0, 0, 245, gold);
      disk(95, -30, 241, navy);
      for (let i = 0; i < 5; i++)
        star(range(30, 190), range(-135, 120), range(9, 36), cream);
    } else if (motif === "rosette") {
      c.rotate(tilt);
      for (const dir of [-1, 1])
        path(
          [
            [0, 120],
            [dir * 150, 105],
            [dir * 315, 470],
            [dir * 162, 417],
            [dir * 90, 534],
          ],
          rust,
        );
      for (let i = 0; i < 36; i++) {
        c.rotate(pi / 18);
        path(
          [
            [0, 0],
            [-43, -302],
            [0, -369],
            [43, -302],
          ],
          i % 2 ? gold : cream,
        );
      }
      disk(0, 0, 227, navy);
      ring(0, 0, 211, 4, gold);
      path(
        Array.from({ length: 10 }, (_, i) => [
          Math.sin((i * pi) / 5) * (i % 2 ? 76 : 180),
          -Math.cos((i * pi) / 5) * (i % 2 ? 76 : 180),
        ]),
        gold,
      );
    } else if (motif === "paper") {
      c.rotate(tilt - 0.12);
      disk(115, -60, 307, "#e99468");
      for (let i = 0; i < 25; i++)
        disk(-600 + i * 22, 260 + Math.sin(i * 0.19) * 92, 5, navy);
      path(
        [
          [-448, -97],
          [411, -262],
          [-120, 57],
        ],
        cream,
      );
      path(
        [
          [-120, 57],
          [411, -262],
          [-96, 302],
        ],
        teal,
      );
      path(
        [
          [-68, 128],
          [411, -262],
          [-96, 302],
        ],
        navy,
      );
      path(
        [
          [-68, 128],
          [411, -262],
          [173, 308],
        ],
        "#fff6db",
      );
    } else if (motif === "grove") {
      disk(0, -100, 295, cream);
      for (let j = -4; j <= 4; j++) {
        let x = j * 123,
          y = range(-285, 45);
        line(x, y, x, 900, 10, navy);
        for (let i = 0; i < 10; i++) {
          const sign = i % 2 ? 1 : -1;
          c.beginPath();
          c.ellipse(x + sign * 36, y + i * 48, 32, 85, sign * 0.63, 0, pi * 2);
          c.fillStyle = [teal, navy, rust][(j + 6) % 3];
          c.fill();
        }
      }
    } else {
      disk(100, -175, 171, gold);
      for (let i = 0; i < 42; i++) {
        c.beginPath();
        for (let x = -1400; x < 1401; x += 8)
          c.lineTo(x, 30 + Math.cos(x / 130 + i * 0.13) * 86 + i * 18);
        c.strokeStyle = i % 4 === 0 ? gold : cream;
        c.lineWidth = i % 4 === 0 ? 8 : 3;
        c.stroke();
      }
    }
    c.restore();
  } else {
    const horizon = H * (share ? 0.79 : cover ? 0.78 : 0.68),
      sunX = W * (cover ? 0.5 : range(0.32, 0.68)),
      sunY = horizon - H * (share ? 0.15 : cover ? 0.142 : 0.26);
    c.fillStyle = wash(0, horizon, colors[0], colors[1]);
    c.fillRect(0, 0, W, H);
    if (chapter === 4)
      for (let i = 0; i < 165; i++)
        disk(rnd() * W, rnd() * horizon, range(0.6, 2.1), "#fff1bf99");
    const radius = Math.min(W, H) * (cover ? 0.098 : share ? 0.092 : 0.148);
    disk(sunX, sunY, radius, colors[2]);
    for (let i = 0; i < 25; i++) {
      const x = rnd() * W,
        y = range(horizon * 0.59, horizon * 0.93),
        w = W * range(0.03, 0.19);
      for (let j = 0; j < 9; j++)
        line(
          x - rnd() * w,
          y + j * 1.8,
          x + rnd() * w,
          y + j * 1.8,
          1.6,
          "#ffefcb26",
        );
    }
    // Fractal ridges taper towards the water.
    function ridge(y, amp, edge, rough) {
      const phase = rnd() * 7,
        arr = [];
      let noise = 0;
      for (let x = 0; x <= W; x += 2) {
        let t = x / W;
        noise = noise * 0.95 + range(-1, 1) * rough;
        arr.push([
          x,
          y -
            amp *
              (0.33 * Math.sin(12 * t + phase) +
                0.13 * Math.cos(32 * t + phase) +
                0.045 * Math.cos(82 * t) +
                Math.pow(Math.abs(2 * t - 1), 1.45) * edge) +
            noise,
        ]);
      }
      return arr;
    }
    function tree(x, y, h, col) {
      const w = h * range(0.12, 0.22);
      line(x, y, x, y - h, h * 0.019, col);
      for (let j = 0; j < 25; j++) {
        const t = j / 25,
          b = y - h + h * t * 0.94,
          l = w * (0.09 + t) * range(0.5, 1.1);
        path(
          [
            [x, b - h * 0.047],
            [x - l, b + h * range(0.04, 0.13)],
            [x, b + h * 0.074],
            [x + l * 0.91, b + h * range(0.04, 0.13)],
          ],
          col,
        );
      }
    }
    const sea = motif === "sea",
      meadow = motif === "meadow",
      windows = motif === "windows";
    if (sea) {
      const y = H * (share ? 0.75 : 0.63);
      c.fillStyle = wash(y, H, colors[4], colors[7]);
      c.fillRect(0, y, W, H - y);
      for (let i = 0; i < 2400; i++) {
        let t = rnd(),
          x = rnd() * W,
          yy = y + t * (H - y);
        line(
          x,
          yy,
          x + range(1, W * 0.09),
          yy,
          range(0.5, 3),
          Math.abs(x - sunX) < radius * range(0.15, 1.5)
            ? "#fff1bca8"
            : "#fcdb9d30",
        );
      }
      const flip = rnd() < 0.5;
      c.save();
      if (flip) {
        c.translate(W, 0);
        c.scale(-1, 1);
      }
      const x = 0.72 * W,
        h = Math.min(W * 0.36, H * (share ? 0.18 : 0.34)),
        base = y - 0.026 * H;
      path(
        [
          [W, base - 0.11 * H],
          [x + 0.08 * W, base - 0.04 * H],
          [x - 0.1 * W, base],
          [x - 0.24 * W, y + 0.018 * H],
          [W, y + 0.012 * H],
        ],
        colors[6],
      );
      c.translate(x, base);
      c.scale(h, h);
      path(
        [
          [-0.12, 0],
          [-0.066, -0.77],
          [0.066, -0.77],
          [0.12, 0],
        ],
        "#fff0c7",
      );
      path(
        [
          [0.04, 0],
          [0.02, -0.77],
          [0.066, -0.77],
          [0.12, 0],
        ],
        colors[4],
      );
      for (const j of [0.36, 0.62]) {
        const w = 0.12 - j * 0.065;
        path(
          [
            [-w, -j],
            [w, -j],
            [w - 0.008, -j - 0.1],
            [-w + 0.008, -j - 0.1],
          ],
          colors[6],
        );
      }
      c.fillStyle = colors[7];
      c.fillRect(-0.103, -0.8, 0.206, 0.047);
      c.fillRect(-0.064, -0.94, 0.128, 0.14);
      c.fillStyle = "#fff5bf";
      c.fillRect(-0.044, -0.919, 0.088, 0.093);
      path(
        [
          [-0.096, -0.94],
          [0, -1.025],
          [0.096, -0.94],
        ],
        colors[7],
      );
      c.restore();
      for (let i = 0; i < 7; i++) {
        let pts = ridge(H * (0.94 + i * 0.019), H * 0.04, 0.6, 1);
        path([...pts, [W, H], [0, H]], i % 2 ? colors[6] : colors[7]);
      }
    } else if (meadow) {
      for (let j = 0; j < 5; j++) {
        const points = [];
        for (let x = 0; x <= W; x += 2) {
          const t = x / W;
          points.push([
            x,
            H *
              ((share ? 0.72 : 0.53) +
                j * 0.072 +
                0.07 * Math.sin(t * 4 + j * 1.81) +
                0.02 * Math.sin(t * 8.4 + j)) +
              rnd() * 2,
          ]);
        }
        path([...points, [W, H], [0, H]], colors[j + 3]);
      }
      for (let i = 0; i < 115; i++) {
        const x = rnd() * W,
          y = H * range(0.88, 1.18),
          h = H * range(0.03, share ? 0.22 : 0.32),
          bend = range(-1, 1) * h * 0.36;
        const col = i % 3 === 0 ? colors[5] : colors[7];
        c.save();
        c.translate(x, y);
        c.rotate(bend / h);
        line(0, 0, 0, -h, Math.max(1, h * 0.012), col);
        for (let j = 0; j < 5; j++) {
          let sign = j % 2 ? 1 : -1;
          c.beginPath();
          c.ellipse(
            sign * h * 0.052,
            -h * (0.26 + j * 0.13),
            h * 0.022,
            h * 0.12,
            sign * 0.55,
            0,
            2 * pi,
          );
          c.fillStyle = col;
          c.fill();
        }
        if (i % 3 === 1) {
          c.translate(0, -h);
          for (let j = 0; j < 7; j++) {
            c.rotate((pi * 2) / 7);
            c.beginPath();
            c.ellipse(0, -h * 0.045, h * 0.024, h * 0.056, 0, 0, 2 * pi);
            c.fillStyle = i % 2 ? "#ffdf9c" : "#ed7847";
            c.fill();
          }
          disk(0, 0, h * 0.025, colors[7]);
        }
        c.restore();
      }
    } else {
      for (let i = 0; i < 4; i++) {
        let pts = ridge(
          horizon - H * (0.095 - i * 0.031),
          H * (0.104 + i * 0.013),
          wide ? 1.5 : 1.12,
          H * 0.00135,
        );
        const col = colors[i + 3];
        path([...pts, [W, horizon], [0, horizon]], col);
        if (i > 1)
          for (let j = 0; j < pts.length; j += 2) {
            let [x, y] = pts[j];
            tree(x, y + 4, range(0.004, 0.024) * H, col);
          }
      }
      c.fillStyle = wash(horizon, H, colors[1], colors[5]);
      c.fillRect(0, horizon, W, H - horizon);
      for (let i = 0; i < 1300; i++) {
        const x = rnd() * W,
          t = rnd(),
          y = horizon + t * (H - horizon),
          len = range(3, 0.057 * W);
        const glow = Math.abs(x - sunX) < radius * range(0.1, 1.35);
        line(
          x - len * 0.5,
          y,
          x + len * 0.5,
          y,
          range(0.6, 2.6),
          glow ? "#fff3c989" : rnd() > 0.6 ? "#ffedca47" : colors[6] + "35",
        );
      }
      for (let i = 0; i < 3; i++) {
        for (const side of [0, 1]) {
          c.save();
          if (side) {
            c.translate(W, 0);
            c.scale(-1, 1);
          }
          const y = horizon + i * H * 0.088,
            extent = W * range(0.29, 0.48) * (1 - i * 0.14),
            col = colors[Math.min(7, i + 5)];
          let pts = [[0, y]];
          for (let x = 0; x < extent; x += 3) {
            let q = 1 - x / extent,
              base =
                y -
                q * (0.075 + i * 0.03) * H * (1 + 0.18 * Math.sin(x * 0.022));
            pts.push([x, base]);
            if (rnd() > 0.34)
              tree(x, base + 6, H * (0.007 + q * range(0.014, 0.083)), col);
          }
          path([...pts, [extent + W * 0.014, y + 3], [0, y + H * 0.012]], col);
          c.restore();
        }
      }
      for (let j = 0; j < 2; j++) {
        const edge = j ? W : 0;
        for (let i = 0; i < 28; i++) {
          let x = edge + (j ? -1 : 1) * rnd() * W * 0.21;
          tree(
            x,
            H * 1.03,
            H * range(0.14, 0.54) * (1 - Math.abs(x - edge) / (0.26 * W)),
            colors[7],
          );
        }
      }
      if (windows) {
        c.fillStyle = colors[7];
        for (let i = 0; i < 4; i++)
          c.fillRect(W * (i / 3 - 0.009), share ? H * 0.49 : 0, W * 0.018, H);
        for (const v of share ? [0.49, 0.73, 0.95] : [0, 0.29, 0.62, 0.94])
          c.fillRect(0, H * v, W, H * 0.022);
      }
    }
    if (chapter !== 4 && !windows) {
      const startX = W * (cover ? 0.76 : 0.18),
        startY = H * (share ? 0.48 : cover ? 0.47 : 0.2);
      for (let i = 0; i < 5; i++) {
        let x = startX + W * (i * 0.035),
          y = startY + Math.sin(i * 1.2) * H * 0.025,
          r = Math.min(W, H) * range(0.009, 0.021);
        c.beginPath();
        c.moveTo(x - r, y - r * 0.38);
        c.quadraticCurveTo(x - r * 0.25, y - r * 0.32, x, y + r * 0.15);
        c.quadraticCurveTo(x + r * 0.32, y - r * 0.52, x + r, y - r * 0.52);
        c.quadraticCurveTo(x + r * 0.21, y - r * 0.23, x, y + r * 0.38);
        c.fillStyle = colors[7];
        c.fill();
      }
    }
  }
  const img = c.getImageData(0, 0, W, H),
    pixels = img.data;
  for (let i = 0; i < pixels.length; i += 4) {
    let n = (rnd() + rnd() - 1) * 25;
    for (let k = 0; k < 3; k++) pixels[i + k] += n;
  }
  c.putImageData(img, 0, 0);
}
