#!/usr/bin/env node
// Render PCB layers to PNG: kicad-cli SVG export + headless Chromium screenshot.
// usage: node render_pcb.js board.kicad_pcb out.png "F.Cu,F.Fab,Edge.Cuts" [width_px]
const { execFileSync } = require('child_process');
const fs = require('fs'); const os = require('os'); const path = require('path');
const { chromium } = require('playwright');
const [pcb, out, layers, w] = process.argv.slice(2);
const width = parseInt(w || '1600');
const td = fs.mkdtempSync(path.join(os.tmpdir(), 'pcb'));
const svg = path.join(td, 'b.svg');
execFileSync('kicad-cli', ['pcb', 'export', 'svg', '--layers', layers, '--page-size-mode', '2',
  '--exclude-drawing-sheet', '-o', svg, pcb]);
fs.writeFileSync(path.join(td, 'b.html'),
  `<html><body style="margin:0;background:#fff"><img src="b.svg" style="width:${width}px"></body></html>`);
(async () => {
  const b = await chromium.launch();
  const pg = await b.newPage({ viewport: { width, height: width } });
  await pg.goto('file://' + path.join(td, 'b.html'));
  await pg.waitForTimeout(500);
  await pg.screenshot({ path: out, fullPage: true });
  await b.close();
  console.log('wrote', out);
})();
