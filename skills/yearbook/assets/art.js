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
  // Each subject gets its own print motif.
  const topic = cards[id][1];
  const sea = [
    "Monthly rhythm",
    "Through the year",
    "Rabbit holes",
    "Comebacks",
    "Delegation",
  ].includes(topic);
  const meadow = [
    "Recurring themes",
    "Milestones",
    "Open questions",
    "Stop, start, continue",
    "Active days",
  ].includes(topic);
  const windows = [
    "Learning",
    "In your words",
    "A recurring pattern",
    "A small distinction",
  ].includes(topic);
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
    const flip = topic === "Comebacks" || topic === "Delegation";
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
              y - q * (0.075 + i * 0.03) * H * (1 + 0.18 * Math.sin(x * 0.022));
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
  const img = c.getImageData(0, 0, W, H),
    pixels = img.data;
  for (let i = 0; i < pixels.length; i += 4) {
    let n = (rnd() + rnd() - 1) * 25;
    for (let k = 0; k < 3; k++) pixels[i + k] += n;
  }
  c.putImageData(img, 0, 0);
}
