// Render an artifact headless and report page errors, SVG overflow/overlap, sideways scroll.
// Usage: node audit-artifact.mjs <file.html> [outDir]
import { execFileSync } from 'node:child_process';
import { existsSync, mkdirSync } from 'node:fs';
import path from 'node:path';

const file = process.argv[2];
const outDir = process.argv[3];
if (!file || !existsSync(file)) {
  console.error('usage: node audit-artifact.mjs <file.html> [outDir]');
  process.exit(2);
}

const SESSION = 'artifact-audit';
const ab = (...args) => execFileSync('agent-browser', ['--session', SESSION, ...args], {
  encoding: 'utf8',
  input: '',
}).trim();

const probe = `
const problems = [];
document.querySelectorAll('svg').forEach((svg, i) => {
  const vb = svg.viewBox.baseVal;
  if (!vb || !vb.width) return;
  const rects = [...svg.querySelectorAll('rect')].map((r) => r.getBBox());
  svg.querySelectorAll('text').forEach((t) => {
    const b = t.getBBox();
    if (b.x < 0 || b.x + b.width > vb.width) {
      problems.push(\`svg\${i}: "\${t.textContent}" outside the viewBox\`);
    }
    for (const r of rects) {
      const hit =
        b.x < r.x + r.width && b.x + b.width > r.x &&
        b.y < r.y + r.height && b.y + b.height > r.y;
      // a label inside its own box is fine; only connector labels may not overlap
      if (hit && t.classList.contains('e-label')) {
        problems.push(\`svg\${i}: "\${t.textContent}" overlaps a box\`);
        break;
      }
    }
  });
  [...svg.querySelectorAll('rect')].forEach((r) => {
    const b = r.getBBox();
    if (b.x + b.width > vb.width) problems.push(\`svg\${i}: a box is past the right edge\`);
  });
});
JSON.stringify({
  problems: [...new Set(problems)],
  sidewaysScroll: document.body.scrollWidth > window.innerWidth,
  counts: {
    svg: document.querySelectorAll('svg').length,
    steps: document.querySelectorAll('li.step, .step').length,
    links: document.querySelectorAll('a[href^="http"]').length,
  },
});
`;

ab('open', 'file://' + path.resolve(file));
ab('set', 'viewport', '1240', '1000', '2');
ab('wait', '--load', 'networkidle');
const report = JSON.parse(JSON.parse(ab('eval', '-b', Buffer.from(probe).toString('base64'))));
const errors = ab('errors').split('\n').filter(Boolean);

console.log('page errors      :', errors.length ? errors : 'none');
console.log('layout problems  :', report.problems.length ? report.problems : 'none');
console.log('sideways scroll  :', report.sidewaysScroll);
console.log('counts           :', JSON.stringify(report.counts));

if (outDir) {
  mkdirSync(outDir, { recursive: true });
  for (const sel of ['header', 'li.step', '.pair', 'svg']) {
    const name = sel.replace(/[^a-z]/gi, '') || 'el';
    const out = path.join(outDir, `${name}.png`);
    try {
      ab('screenshot', sel, out);
      console.log('screenshot       :', out);
    } catch {
      // selector absent in this artifact
    }
  }
}

ab('close');
process.exit(errors.length || report.problems.length || report.sidewaysScroll ? 1 : 0);
