"""world.html: an interactive, self-contained map with toggleable layers.

Every per-cell layer is quantised to one byte and embedded as base64:
elevation, temperature, moisture, biome id, water (rivers 1..254 by flow
strength, 255 = lake), plate id and Koppen class.  A 256x128 world is about 310 KB.
"""

import base64
import json
import math

from .climate import BIOMES
from .koppen import KOPPEN
from .settlements import place_settlements

__all__ = ["encode_layers", "build_html", "write_html", "T_MIN", "T_MAX"]

T_MIN, T_MAX = -40.0, 40.0


def _b64(values):
    return base64.b64encode(bytes(bytearray(values))).decode("ascii")


def encode_layers(world):
    n = world.size
    elev = [max(0, min(255, int(round(e * 255)))) for e in world.elevation]
    temp = [max(0, min(255, int(round((t - T_MIN) / (T_MAX - T_MIN) * 255)))) for t in world.temperature]
    moist = [max(0, min(255, int(round(m * 255)))) for m in world.moisture]
    thr = world.river_threshold or 1.0
    top = math.log(max(world.accumulation) / thr + 1.0) or 1.0
    water = []
    for k in range(n):
        if world.lake[k]:
            water.append(255)
        elif world.river[k]:
            s = math.log(world.accumulation[k] / thr + 1.0) / top
            water.append(1 + min(253, int(s * 253)))
        else:
            water.append(0)
    return {
        "elevation": _b64(elev),
        "temperature": _b64(temp),
        "moisture": _b64(moist),
        "biome": _b64(world.biome),
        "water": _b64(water),
        "plate": _b64(world.plate_id),
        "koppen": _b64(world.koppen),
    }


def build_html(world, title=None, settlements=12):
    counts = world.biome_counts()
    areas = world.biome_areas()
    summary = world.summary()
    meta = {
        "seed": world.seed, "w": world.width, "h": world.height,
        "sea": int(round(world.sea_level * 255)), "seaLevel": world.sea_level,
        "tMin": T_MIN, "tMax": T_MAX,
        "biomes": [[name, colour, counts[k], round(areas[k], 5)] for k, (name, colour) in enumerate(BIOMES)],
        "plates": [{"continental": p.continental} for p in world.plates.plates],
        "koppen": [[code, colour, round(a, 5)] for (code, colour), a in zip(KOPPEN, world.koppen_areas())],
        "tilt": world.tilt,
        "towns": [[t.x, t.y, t.rank, round(t.score, 3)] for t in place_settlements(world, settlements)],
        "summary": summary,
    }
    payload = {"meta": meta, "layers": encode_layers(world)}
    title = title or "terraforge world (seed %d)" % world.seed
    return (_HTML.replace("__TITLE__", title)
            .replace("__DATA__", json.dumps(payload, separators=(",", ":"))))


def write_html(path, world, title=None, settlements=12):
    html = build_html(world, title, settlements)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(html)
    return len(html.encode("utf-8"))


_HTML = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>__TITLE__</title>
<style>
:root { --bg:#0d1117; --panel:#161b22; --line:#30363d; --text:#e6edf3; --muted:#8b949e; }
* { box-sizing:border-box; }
body { margin:0; background:var(--bg); color:var(--text); font:14px/1.45 -apple-system, "Segoe UI", Helvetica, Arial, sans-serif; }
header { padding:14px 22px; border-bottom:1px solid var(--line); display:flex; flex-wrap:wrap; gap:16px; align-items:baseline; }
header h1 { margin:0; font-size:19px; }
header span { color:var(--muted); }
.wrap { display:grid; grid-template-columns:minmax(0,1fr) 300px; gap:18px; padding:18px 22px; }
@media (max-width: 1000px) { .wrap { grid-template-columns:1fr; } }
.panel { background:var(--panel); border:1px solid var(--line); border-radius:8px; padding:12px 14px; }
.mapbox { position:relative; }
canvas#globe { display:block; margin:0 auto; cursor:grab; touch-action:none; }
canvas#map { width:100%; height:auto; display:block; border-radius:4px; image-rendering:pixelated; cursor:crosshair; background:#000; }
.bar { display:flex; flex-wrap:wrap; gap:6px; margin-bottom:10px; align-items:center; }
.bar button { background:#21262d; color:var(--text); border:1px solid var(--line); border-radius:6px; padding:6px 11px; font:inherit; cursor:pointer; }
.bar button.on { background:#1f6feb; border-color:#388bfd; }
.bar label { margin-left:8px; color:var(--muted); user-select:none; }
h2 { font-size:13px; text-transform:uppercase; letter-spacing:.06em; color:var(--muted); margin:0 0 8px; }
.legend div.row { display:flex; align-items:center; gap:8px; padding:2px 0; font-size:13px; }
.legend .sw { width:14px; height:14px; border-radius:3px; border:1px solid rgba(255,255,255,.15); flex:none; }
.legend .pct { margin-left:auto; color:var(--muted); font-variant-numeric:tabular-nums; }
.ramp { height:12px; border-radius:3px; margin:6px 0 2px; }
.ends { display:flex; justify-content:space-between; color:var(--muted); font-size:12px; }
#info { font-variant-numeric:tabular-nums; min-height:7.5em; }
#info div { display:flex; justify-content:space-between; }
#info span:first-child { color:var(--muted); }
#stats div { display:flex; justify-content:space-between; padding:1px 0; }
#stats span:first-child { color:var(--muted); }
</style>
</head>
<body>
<header><h1>__TITLE__</h1><span id="sub"></span></header>
<div class="wrap">
  <div class="panel">
    <div class="bar" id="layers">
      <button data-layer="biome" class="on">Biomes</button>
      <button data-layer="elevation">Elevation</button>
      <button data-layer="temperature">Temperature</button>
      <button data-layer="moisture">Moisture</button>
      <button data-layer="koppen">Koppen</button>
      <button data-layer="plate">Plates</button>
      <label><input type="checkbox" id="rivers" checked> rivers &amp; lakes</label>
      <label><input type="checkbox" id="shade" checked> hillshade</label>
      <label><input type="checkbox" id="grid"> graticule</label>
      <label><input type="checkbox" id="towns" checked> settlements</label>
    </div>
    <div class="mapbox"><canvas id="map"></canvas></div>
  </div>
  <div>
    <div class="panel" style="margin-bottom:14px"><h2>Globe <span style="text-transform:none;letter-spacing:0">(drag to rotate)</span></h2><canvas id="globe" width="272" height="272"></canvas></div>
    <div class="panel" style="margin-bottom:14px"><h2>Cursor</h2><div id="info"><div><span>hover the map</span><span></span></div></div></div>
    <div class="panel legend" style="margin-bottom:14px"><h2 id="legendTitle">Legend</h2><div id="legend"></div></div>
    <div class="panel stats"><h2>World</h2><div id="stats"></div></div>
  </div>
</div>
<script>
const DATA = __DATA__;
(function () {
  const M = DATA.meta, W = M.w, H = M.h, N = W * H, SEA = M.sea;
  const $ = (id) => document.getElementById(id);
  function unb64(s) { const b = atob(s), u = new Uint8Array(b.length); for (let i = 0; i < b.length; i++) u[i] = b.charCodeAt(i); return u; }
  const L = {}; for (const k in DATA.layers) L[k] = unb64(DATA.layers[k]);
  const SCALE = Math.max(2, Math.min(5, Math.floor(1100 / W)));
  const cv = $("map"), ctx = cv.getContext("2d");
  cv.width = W * SCALE; cv.height = H * SCALE;
  const off = document.createElement("canvas"); off.width = W; off.height = H;
  const octx = off.getContext("2d"), img = octx.createImageData(W, H);
  let layer = "biome";

  const hex = (c) => [parseInt(c.slice(1,3),16), parseInt(c.slice(3,5),16), parseInt(c.slice(5,7),16)];
  const BCOL = M.biomes.map(b => hex(b[1]));
  const KCOL = M.koppen.map(c => hex(c[1]));
  function lerp(stops, t) {
    t = Math.min(1, Math.max(0, t));
    const x = t * (stops.length - 1), i = Math.min(stops.length - 2, Math.floor(x)), f = x - i, a = stops[i], b = stops[i + 1];
    return [a[0] + (b[0]-a[0])*f, a[1] + (b[1]-a[1])*f, a[2] + (b[2]-a[2])*f];
  }
  const OCEAN = [[8,24,58],[22,66,128],[66,135,196]];
  const LAND = [[64,128,72],[140,170,90],[205,190,120],[150,115,80],[120,110,105],[245,245,245]];
  const TEMP = [[49,54,149],[69,117,180],[171,217,233],[254,224,144],[244,109,67],[165,0,38]];
  const MOIST = [[140,81,10],[216,179,101],[246,232,195],[128,205,193],[1,133,113],[1,70,54]];
  const PLATE = M.plates.map((p, i) => { const h = (i * 137.5) % 360, s = p.continental ? 55 : 35, l = p.continental ? 55 : 35; return hsl(h, s, l); });
  function hsl(h, s, l) { s /= 100; l /= 100; const k = n => (n + h / 30) % 12, a = s * Math.min(l, 1 - l); const f = n => l - a * Math.max(-1, Math.min(k(n) - 3, Math.min(9 - k(n), 1))); return [255*f(0), 255*f(8), 255*f(4)]; }

  // ocean is decided by the biome id (0-2), not the quantised elevation byte:
  // low coastal land can round down to the sea-level byte
  const isOcean = (k) => L.biome[k] <= 2;
  function elevColour(e, ocean) {
    return ocean ? lerp(OCEAN, e / Math.max(1, SEA)) : lerp(LAND, (e - SEA) / Math.max(1, 255 - SEA));
  }
  function colour(k) {
    const e = L.elevation[k], ocean = isOcean(k);
    switch (layer) {
      case "biome": return (ocean && L.biome[k] !== 2) ? elevColour(e, true) : BCOL[L.biome[k]];
      case "elevation": return elevColour(e, ocean);
      case "temperature": return lerp(TEMP, L.temperature[k] / 255);
      case "moisture": return ocean ? [30, 60, 110] : lerp(MOIST, L.moisture[k] / 255);
      case "koppen": return ocean ? elevColour(e, true) : KCOL[L.koppen[k]];
      case "plate": return PLATE[L.plate[k]];
    }
  }
  function shadeAt(k) {
    const x = k % W, y = (k / W) | 0;
    const a = L.elevation[Math.max(0, y - 1) * W + (x - 1 + W) % W];
    const b = L.elevation[Math.min(H - 1, y + 1) * W + (x + 1) % W];
    return Math.min(1.35, Math.max(0.6, 1 + (a - b) * 0.035));
  }
  function render() {
    const d = img.data, rivers = $("rivers").checked, shade = $("shade").checked;
    for (let k = 0, j = 0; k < N; k++, j += 4) {
      let c = colour(k);
      const land = !isOcean(k);
      if (shade && land && layer !== "plate") { const s = shadeAt(k); c = [c[0]*s, c[1]*s, c[2]*s]; }
      if (rivers && L.water[k]) {
        if (L.water[k] === 255) c = [52, 120, 196];
        else { const t = 0.55 + 0.45 * L.water[k] / 254; c = [c[0]*(1-t) + 40*t, c[1]*(1-t) + 110*t, c[2]*(1-t) + 210*t]; }
      }
      d[j] = c[0]; d[j+1] = c[1]; d[j+2] = c[2]; d[j+3] = 255;
    }
    octx.putImageData(img, 0, 0);
    drawGlobe();
    ctx.imageSmoothingEnabled = false;
    ctx.drawImage(off, 0, 0, cv.width, cv.height);
    if ($("grid").checked) {
      ctx.strokeStyle = "rgba(255,255,255,.22)"; ctx.lineWidth = 1; ctx.beginPath();
      for (let lon = -180; lon <= 180; lon += 30) { const x = (lon + 180) / 360 * cv.width; ctx.moveTo(x, 0); ctx.lineTo(x, cv.height); }
      for (let lat = -60; lat <= 60; lat += 30) { const y = (90 - lat) / 180 * cv.height; ctx.moveTo(0, y); ctx.lineTo(cv.width, y); }
      ctx.stroke();
      ctx.strokeStyle = "rgba(255,210,120,.45)"; ctx.beginPath(); ctx.moveTo(0, cv.height / 2); ctx.lineTo(cv.width, cv.height / 2); ctx.stroke();
    }
    if ($("towns").checked && M.towns.length) {
      const r = Math.max(3, SCALE * 1.6);
      ctx.font = "bold " + Math.max(9, SCALE * 3) + "px sans-serif"; ctx.textBaseline = "middle";
      for (const t of M.towns) {
        const x = (t[0] + 0.5) * SCALE, y = (t[1] + 0.5) * SCALE;
        ctx.beginPath(); ctx.arc(x, y, r, 0, 2 * Math.PI);
        ctx.fillStyle = "#fff"; ctx.fill(); ctx.lineWidth = 2; ctx.strokeStyle = "#111"; ctx.stroke();
        ctx.fillStyle = "#fff"; ctx.strokeStyle = "rgba(0,0,0,.8)"; ctx.lineWidth = 3;
        ctx.strokeText(String(t[2]), x + r + 2, y); ctx.fillText(String(t[2]), x + r + 2, y);
      }
    }
    legend();
  }
  // orthographic globe sampled from the rendered layer (img.data)
  const gl = $("globe"), gctx = gl.getContext("2d"), GS = gl.width, gimg = gctx.createImageData(GS, GS);
  let rotLon = 0, rotLat = 0.35;
  function drawGlobe() {
    const src = img.data, d = gimg.data, R = GS / 2 - 2, c = GS / 2;
    const sl = Math.sin(rotLat), cl = Math.cos(rotLat);
    for (let py = 0, j = 0; py < GS; py++) {
      for (let px = 0; px < GS; px++, j += 4) {
        const x = (px + 0.5 - c) / R, y = (c - py - 0.5) / R, rr = x * x + y * y;
        if (rr > 1) { d[j + 3] = 0; continue; }
        const z = Math.sqrt(1 - rr);
        // rotate the view point back to geographic coordinates
        const lat = Math.asin(y * cl + z * sl);
        const lon = rotLon + Math.atan2(x, z * cl - y * sl);
        let gx = Math.floor(((lon / (2 * Math.PI) + 0.5) % 1 + 1) % 1 * W);
        let gy = Math.min(H - 1, Math.max(0, Math.floor((0.5 - lat / Math.PI) * H)));
        const k = (gy * W + Math.min(W - 1, gx)) * 4, light = 0.55 + 0.45 * z;
        d[j] = src[k] * light; d[j + 1] = src[k + 1] * light; d[j + 2] = src[k + 2] * light; d[j + 3] = 255;
      }
    }
    gctx.putImageData(gimg, 0, 0);
  }
  let drag = null;
  gl.addEventListener("pointerdown", (e) => { drag = [e.clientX, e.clientY, rotLon, rotLat]; gl.setPointerCapture(e.pointerId); });
  gl.addEventListener("pointermove", (e) => {
    if (!drag) return;
    rotLon = drag[2] - (e.clientX - drag[0]) / GS * Math.PI;
    rotLat = Math.max(-1.5, Math.min(1.5, drag[3] + (e.clientY - drag[1]) / GS * Math.PI));
    drawGlobe();
  });
  gl.addEventListener("pointerup", () => { drag = null; });
  function rampCss(stops) { return "linear-gradient(90deg," + stops.map(s => "rgb(" + s.map(Math.round).join(",") + ")").join(",") + ")"; }
  function legend() {
    const el = $("legend"); let html = "";
    if (layer === "biome") {
      $("legendTitle").textContent = "Biomes (share of surface area)";
      const order = M.biomes.map((b, i) => i).filter(i => M.biomes[i][2] > 0);
      html = order.map(i => '<div class="row"><span class="sw" style="background:' + M.biomes[i][1] + '"></span>' + M.biomes[i][0] +
        '<span class="pct">' + (100 * M.biomes[i][3]).toFixed(1) + '%</span></div>').join("");
    } else if (layer === "elevation") {
      $("legendTitle").textContent = "Elevation";
      html = '<div>ocean depth</div><div class="ramp" style="background:' + rampCss(OCEAN) + '"></div><div class="ends"><span>abyss</span><span>sea level</span></div>' +
             '<div style="margin-top:8px">land height</div><div class="ramp" style="background:' + rampCss(LAND) + '"></div><div class="ends"><span>coast</span><span>summit</span></div>';
    } else if (layer === "temperature") {
      $("legendTitle").textContent = "Mean annual temperature";
      html = '<div class="ramp" style="background:' + rampCss(TEMP) + '"></div><div class="ends"><span>' + M.tMin + ' &deg;C</span><span>0</span><span>' + M.tMax + ' &deg;C</span></div>';
    } else if (layer === "moisture") {
      $("legendTitle").textContent = "Moisture index";
      html = '<div class="ramp" style="background:' + rampCss(MOIST) + '"></div><div class="ends"><span>arid 0</span><span>wet 1</span></div>';
    } else if (layer === "koppen") {
      $("legendTitle").textContent = "Koppen climates (share of land, tilt " + M.tilt.toFixed(1) + "\u00b0)";
      const land = 1 - M.koppen[0][2];
      const order = M.koppen.map((c, i) => i).filter(i => i > 0 && M.koppen[i][2] > 0).sort((a, b) => M.koppen[b][2] - M.koppen[a][2]);
      html = order.map(i => '<div class="row"><span class="sw" style="background:' + M.koppen[i][1] + '"></span>' + M.koppen[i][0] +
        '<span class="pct">' + (100 * M.koppen[i][2] / land).toFixed(1) + '%</span></div>').join("");
    } else {
      $("legendTitle").textContent = "Tectonic plates";
      html = M.plates.map((p, i) => '<div class="row"><span class="sw" style="background:rgb(' + PLATE[i].map(Math.round).join(",") + ')"></span>plate ' + i +
        '<span class="pct">' + (p.continental ? "continental" : "oceanic") + '</span></div>').join("");
    }
    if ($("towns").checked && M.towns.length) html += '<div class="row" style="margin-top:8px"><span class="sw" style="background:#fff;border-radius:50%"></span>settlements, ranked by habitability</div>';
    if ($("rivers").checked) html += '<div class="row" style="margin-top:8px"><span class="sw" style="background:#2870d2"></span>rivers (width ~ flow) &amp; lakes</div>';
    el.innerHTML = html;
  }
  cv.addEventListener("mousemove", (e) => {
    const r = cv.getBoundingClientRect();
    const x = Math.floor((e.clientX - r.left) / r.width * W), y = Math.floor((e.clientY - r.top) / r.height * H);
    if (x < 0 || y < 0 || x >= W || y >= H) return;
    const k = y * W + x, lat = 90 - (y + 0.5) / H * 180, lon = (x + 0.5) / W * 360 - 180, e8 = L.elevation[k];
    const t = M.tMin + L.temperature[k] / 255 * (M.tMax - M.tMin);
    const ocean = isOcean(k);
    const height = !ocean ? Math.max(0, Math.round((e8 - SEA) / Math.max(1, 255 - SEA) * 8000)) + " m" : "-" + Math.round((SEA - e8) / Math.max(1, SEA) * 6000) + " m";
    const water = L.water[k] === 255 ? "lake" : L.water[k] ? "river" : "-";
    const rows = [["lat / lon", Math.abs(lat).toFixed(1) + (lat >= 0 ? "N " : "S ") + Math.abs(lon).toFixed(1) + (lon >= 0 ? "E" : "W")],
      ["elevation", height], ["temperature", t.toFixed(1) + " \u00b0C"], ["moisture", !ocean ? (L.moisture[k] / 255).toFixed(2) : "-"],
      ["biome", M.biomes[L.biome[k]][0]], ["koppen", ocean ? "-" : M.koppen[L.koppen[k]][0]], ["water", water], ["plate", L.plate[k] + (M.plates[L.plate[k]].continental ? " (continental)" : " (oceanic)")]];
    $("info").innerHTML = rows.map(r => "<div><span>" + r[0] + "</span><span>" + r[1] + "</span></div>").join("");
  });
  document.querySelectorAll("#layers button").forEach(b => b.addEventListener("click", () => {
    document.querySelectorAll("#layers button").forEach(o => o.classList.toggle("on", o === b));
    layer = b.dataset.layer; render();
  }));
  ["rivers", "shade", "grid", "towns"].forEach(id => $(id).addEventListener("change", render));
  const S = M.summary;
  $("sub").textContent = "seed " + M.seed + " \u00b7 " + W + "\u00d7" + H + " equirectangular \u00b7 " + (100 * S.ocean_fraction).toFixed(0) + "% ocean";
  $("stats").innerHTML = [["Grid", W + " x " + H], ["Ocean", (100 * S.ocean_fraction).toFixed(1) + "%"], ["Sea level (0-1)", S.sea_level.toFixed(3)],
    ["Plates", S.plates + " (" + S.continental_plates + " continental)"], ["River cells", S.river_cells], ["Lake cells", S.lake_cells],
    ["Land temperature", S.land_temp_min.toFixed(0) + " to " + S.land_temp_max.toFixed(0) + " \u00b0C"]]
    .map(r => "<div><span>" + r[0] + "</span><span>" + r[1] + "</span></div>").join("");
  render();
})();
</script>
</body>
</html>
"""
