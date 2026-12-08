// Render a 1280x720 PNG thumbnail from an HTML file: node thumb.mjs in.html out.png
import { createRequire } from 'module';
import path from 'path';
import { fileURLToPath } from 'url';
const here = path.dirname(fileURLToPath(import.meta.url));
const require = createRequire(path.join(here, '../../.claude/skills/adu-motion-video/package.json'));
const { chromium } = require('playwright-core');
const [, , input, output] = process.argv;
const browser = await chromium.launch({ executablePath: process.env.CHROME || '/usr/bin/google-chrome', args: ['--no-sandbox'] });
const page = await browser.newPage({ viewport: { width: 1280, height: 720 } });
await page.goto('file://' + path.resolve(input));
await page.evaluate(async () => { await document.fonts.ready; await Promise.all([...document.images].map(i => i.complete ? 0 : new Promise(r => { i.onload = i.onerror = r; }))); });
await page.screenshot({ path: output });
await browser.close();
