// Render once at display scale. Only the light breathes, on the compositor.
(() => {
  function surface(id, size) {
    const canvas = document.getElementById(id);
    const ratio = Math.min(2, window.devicePixelRatio || 1);
    canvas.width = Math.round(canvas.offsetWidth * ratio);
    canvas.height = Math.round(canvas.offsetHeight * ratio);
    const c = canvas.getContext("2d");
    const scale = size ? canvas.width / size : ratio;
    c.scale(scale, scale);
    return c;
  }
  function glow(c, x, y, w, h, stops) {
    c.save();
    c.translate(x, y);
    c.scale(w, h);
    const light = c.createRadialGradient(0, 0, 0, 0, 0, 1);
    stops.forEach(([at, color]) => light.addColorStop(at, color));
    c.fillStyle = light;
    c.fillRect(-1, -1, 2, 2);
    c.restore();
  }
  function pearl() {
    const c = surface("orb", 600);
    c.translate(300, 300);
    glow(c, 0, 0, 291, 291, [
      [0, "#ffcfad7a"],
      [0.53, "#fc9e7e33"],
      [1, "#e68c6200"],
    ]);
    glow(c, 0, 0, 151, 151, [
      [0, "#613f40"],
      [0.72, "#955e52"],
      [0.94, "#e49878"],
      [0.985, "#fff1c7"],
      [1, "#fdb98d00"],
    ]);
    c.save();
    c.beginPath();
    c.arc(0, 0, 149, 0, Math.PI * 2);
    c.clip();
    glow(c, -60, -96, 251, 226, [
      [0, "#fff5db"],
      [0.42, "#ffcfac"],
      [0.72, "#e6988180"],
      [1, "#d5745800"],
    ]);
    glow(c, 53, 81, 171, 134, [
      [0, "#461f2e"],
      [0.62, "#8d484960"],
      [1, "#94505b00"],
    ]);
    c.restore();
    c.globalCompositeOperation = "screen";
    // Luminous silk strands wind around a tilted axis and fold behind the rim.
    for (let n = 0; n < 3; n++) {
      for (let i = 0; i < 148; i++) {
        const f = i / 147,
          phase = f * 2.35 + n * 2.1;
        const hue = c.createLinearGradient(-151, 75, 151, -75);
        const alpha =
          0.012 + 0.084 * Math.pow(1 - f, 4) + 0.036 * Math.pow(f, 14);
        hue.addColorStop(0, `rgba(255,182,139,${alpha})`);
        hue.addColorStop(0.52, `rgba(255,219,192,${alpha * 0.56})`);
        hue.addColorStop(1, `rgba(255,237,196,${alpha * 1.35})`);
        c.strokeStyle = hue;
        c.lineWidth = i % 13 === 0 ? 1.25 : 0.72;
        c.beginPath();
        for (let j = 0; j <= 240; j++) {
          const a = (j * Math.PI) / 120;
          const r =
            146 + 11 * Math.sin(3 * a + phase) + 6 * Math.cos(2 * a - phase);
          const x = r * Math.cos(a),
            y =
              r * Math.sin(a) * (0.65 + 0.26 * Math.cos(phase)) +
              (35 + 25 * f) * Math.sin(2 * a + phase);
          const tilt = -0.6 + 0.24 * Math.cos(phase);
          c.lineTo(
            x * Math.cos(tilt) - y * Math.sin(tilt),
            x * Math.sin(tilt) + y * Math.cos(tilt),
          );
        }
        c.stroke();
      }
    }
    glow(c, -106, -102, 72, 56, [
      [0, "#fffadddd"],
      [0.29, "#ffdda779"],
      [1, "#ff945500"],
    ]);
    glow(c, 108, 90, 90, 75, [
      [0, "#ffeab49c"],
      [1, "#fa7f4600"],
    ]);
  }
  function horizon() {
    const c = surface("water");
    const { offsetWidth: w, offsetHeight: h } = c.canvas;
    let seed = 73;
    const rand = () =>
      (seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0) / 4294967296;
    c.translate(w / 2, h * 0.71);
    glow(c, 0, 0, w * 0.68, 1.7, [
      [0, "#ffdfbada"],
      [0.36, "#fcac7659"],
      [1, "#ff966700"],
    ]);
    glow(c, 0, 0, w * 0.43, h * 0.083, [
      [0, "#ffc59780"],
      [0.38, "#db806430"],
      [1, "#b3675600"],
    ]);
    for (let i = 0; i < 5300; i++) {
      const d = rand() ** 2,
        x = (rand() - 0.5) * w,
        y = d * 0.29 * h;
      const light = Math.exp(-Math.abs(x) / (h * (0.07 + d * 0.14)));
      const a = (1 - d) ** 2 * (0.025 + light * 0.37) * rand();
      c.fillStyle = `rgba(255,194,152,${a})`;
      c.fillRect(
        x,
        y,
        (2 + rand() * 22) * (0.27 + d * 1.8),
        0.32 + rand() * 0.78,
      );
    }
    for (let i = 0; i < 330; i++) {
      const x = (rand() - 0.5) * w,
        y = -rand() * 0.68 * h;
      c.fillStyle = `rgba(255,224,190,${rand() * 0.38})`;
      c.beginPath();
      c.arc(x, y, 0.2 + rand() ** 4 * 0.88, 0, Math.PI * 2);
      c.fill();
    }
  }
  pearl();
  new ResizeObserver(horizon).observe(document.getElementById("sky"));
})();
