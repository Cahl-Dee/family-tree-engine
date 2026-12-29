import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const ENGINE_DIR = path.resolve(__dirname, '..');

const storiesPath = path.join(ENGINE_DIR, 'web', 'js', '06_stories.js');
const explorerPy = fs.readFileSync(fs.existsSync(storiesPath) ? storiesPath : path.join(ENGINE_DIR, 'explorer.py'), 'utf8');
const match = explorerPy.match(/function _storyMapSvg\(blk\)\{[\s\S]*?\n\}/);
assert.ok(match, '_storyMapSvg function not found in explorer.py');

const _storyMapSvg = new Function(`
  const D = { R: [] };
  const esc = s => String(s || '').replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
  const locTxt = o => typeof o === 'string' ? o : (o && o.en) || '';
  ${match[0]}
  return _storyMapSvg;
`)();

function approxLabelWidth(s) {
  let w = 8;
  for (const ch of String(s || '')) {
    if (/[ilI1.,:;'|!\s]/.test(ch)) w += 3.8;
    else if (/[MWmw@]/.test(ch)) w += 9.8;
    else if (/[A-Z]/.test(ch)) w += 8.0;
    else w += 6.8;
  }
  return w;
}

function parseSvg(svg) {
  const texts = [...svg.matchAll(/<text x="([^"]+)" y="([^"]+)"[^>]*>([^<]+)<\/text>/g)].map(m => {
    const tx = Number(m[1]);
    const ty = Number(m[2]);
    const label = m[3];
    const w = approxLabelWidth(label);
    const h = 15;
    return { label, tx, ty, x0: tx - w / 2, y0: ty - 11.5, x1: tx + w / 2, y1: ty - 11.5 + h };
  });
  const circles = [...svg.matchAll(/<circle cx="([^"]+)" cy="([^"]+)" r="([^"]+)"/g)].map(m => ({
    cx: Number(m[1]),
    cy: Number(m[2]),
    r: Number(m[3]),
  }));
  const leaders = [...svg.matchAll(/<line x1="([^"]+)" y1="([^"]+)" x2="([^"]+)" y2="([^"]+)"/g)].map(m => ({
    x1: Number(m[1]),
    y1: Number(m[2]),
    x2: Number(m[3]),
    y2: Number(m[4]),
  }));
  return { texts, circles, leaders };
}

function assertCleanMap(name, blk) {
  const svg = _storyMapSvg(blk);
  assert.ok(svg.includes('<figure class="st-map">'), `${name}: missing figure wrapper`);
  const { texts, circles, leaders } = parseSvg(svg);
  assert.equal(texts.length, blk.points.length, `${name}: expected ${blk.points.length} labels`);
  assert.equal(circles.length, blk.points.length, `${name}: expected ${blk.points.length} circles`);

  for (const t of texts) {
    assert.ok(t.x0 >= 0 && t.x1 <= 640, `${name}: label "${t.label}" clipped horizontally (${t.x0}..${t.x1})`);
    assert.ok(t.y0 >= 0 && t.y1 <= 260, `${name}: label "${t.label}" clipped vertically (${t.y0}..${t.y1})`);
  }

  for (let i = 0; i < texts.length; i++) {
    for (let j = i + 1; j < texts.length; j++) {
      const a = texts[i];
      const b = texts[j];
      const ox = Math.min(a.x1, b.x1) - Math.max(a.x0, b.x0);
      const oy = Math.min(a.y1, b.y1) - Math.max(a.y0, b.y0);
      assert.ok(!(ox > 0 && oy > 0), `${name}: labels "${a.label}" and "${b.label}" overlap (${ox.toFixed(1)}x${oy.toFixed(1)})`);
    }
    for (const c of circles) {
      const a = texts[i];
      const hitDot = c.cx >= a.x0 - 4 && c.cx <= a.x1 + 4 && c.cy >= a.y0 - 4 && c.cy <= a.y1 + 4;
      assert.ok(!hitDot, `${name}: label "${a.label}" overlaps dot at (${c.cx}, ${c.cy})`);
    }
  }
  return { texts, circles, leaders };
}

// 1. Demo stories.json maps
const demoStories = JSON.parse(fs.readFileSync(path.join(ENGINE_DIR, 'demo', 'stories.json'), 'utf8'));
for (const ch of demoStories.chapters || []) {
  for (const blk of ch.blocks || []) {
    if (blk.type === 'map') assertCleanMap(`demo:${blk.title.en}`, blk);
  }
}

// 2. Two-point tight transatlantic destination cluster
assertCleanMap('two-point-cluster', {
  title: { en: 'Origin -> Harbor & Suburb' },
  points: [
    { label: 'Old Port, Europe', lat: 41.2, lon: 13.6 },
    { label: 'Harbor City, US', lat: 40.7, lon: -74.0 },
    { label: 'East Suburb, US', lat: 40.75, lon: -73.4 },
  ],
});

// 3. Three-point tight transatlantic cluster
assertCleanMap('three-point-cluster', {
  title: { en: 'Island -> Metro Trio' },
  points: [
    { label: 'Hill Town, South', lat: 37.3, lon: 13.8 },
    { label: 'Downtown, NY', lat: 40.72, lon: -74.0 },
    { label: 'North Port, CT', lat: 41.19, lon: -73.2 },
    { label: 'East Borough, NY', lat: 40.74, lon: -73.86 },
  ],
});

// 4. Five-point dense cluster (must fan out cleanly with leader lines)
const stress = assertCleanMap('five-point-cluster', {
  title: { en: 'Dense Metro Cluster' },
  points: [
    { label: 'Origin Village', lat: 40.5, lon: 14.5 },
    { label: 'Stop Alpha', lat: 40.72, lon: -74.0 },
    { label: 'Stop Beta', lat: 40.69, lon: -73.97 },
    { label: 'Stop Gamma', lat: 40.75, lon: -73.86 },
    { label: 'Stop Delta', lat: 41.18, lon: -73.2 },
    { label: 'Stop Epsilon', lat: 40.75, lon: -73.4 },
  ],
});
assert.ok(stress.leaders.length >= 1, 'five-point-cluster: expected leader lines for displaced labels');

// 5. Very long labels near map boundaries
assertCleanMap('long-edge-labels', {
  title: { en: 'Boundary Clamping' },
  points: [
    { label: 'Very Long Western Settlement Name', lat: 38.0, lon: -122.0 },
    { label: 'Very Long Eastern Settlement Name', lat: 38.0, lon: 18.0 },
  ],
});

console.log('story_map.test.mjs passed');
