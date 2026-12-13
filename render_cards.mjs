#!/usr/bin/env node
/**
 * Renders transparent 1080x1920 PNG overlay cards using headless Google Chrome CDP.
 * Uses HarfBuzz shaping via Chromium so Arabic Quranic diacritics (Amiri Quran)
 * and Bangla conjuncts (Noto Serif Bengali) render with publication-grade accuracy.
 *
 * Usage: node render_cards.mjs <manifest.json>
 *
 * manifest.json:
 * {
 *   "width": 1080,
 *   "height": 1920,
 *   "cards": [
 *     { "html": "...", "output": "/abs/path/card.png", "omitBackground": true }
 *   ]
 * }
 */

import { spawn } from 'node:child_process';
import fsSync from 'node:fs';
import fs from 'node:fs/promises';
import net from 'node:net';

function findChromeBinary() {
  const candidates = [
    process.env.CHROME_BIN,
    '/usr/bin/google-chrome',
    '/usr/bin/google-chrome-stable',
    '/usr/bin/chromium',
    '/usr/bin/chromium-browser',
  ].filter(Boolean);
  for (const bin of candidates) {
    if (fsSync.existsSync(bin)) return bin;
  }
  throw new Error(`No Chrome/Chromium binary found. Checked: ${candidates.join(', ')}`);
}

function getFreePort() {
  return new Promise((resolve, reject) => {
    const srv = net.createServer();
    srv.listen(0, '127.0.0.1', () => {
      const { port } = srv.address();
      srv.close(() => resolve(port));
    });
    srv.on('error', reject);
  });
}

async function waitForDebuggerUrl(port, timeoutMs = 15000) {
  const start = Date.now();
  while (Date.now() - start < timeoutMs) {
    try {
      const res = await fetch(`http://127.0.0.1:${port}/json/list`);
      if (res.ok) {
        const targets = await res.json();
        const page = targets.find((t) => t.type === 'page' && t.webSocketDebuggerUrl);
        if (page) return page.webSocketDebuggerUrl;
      }
    } catch {
      // Chrome still starting up
    }
    await new Promise((r) => setTimeout(r, 150));
  }
  throw new Error('Timed out waiting for Chrome DevTools endpoint');
}

class CdpClient {
  constructor(wsUrl) {
    this.wsUrl = wsUrl;
    this.nextId = 1;
    this.pending = new Map();
    this.listeners = new Map();
  }

  async connect() {
    this.ws = new WebSocket(this.wsUrl);
    await new Promise((resolve, reject) => {
      this.ws.addEventListener('open', resolve, { once: true });
      this.ws.addEventListener('error', reject, { once: true });
    });
    this.ws.addEventListener('message', (evt) => {
      const msg = JSON.parse(evt.data);
      if (msg.id && this.pending.has(msg.id)) {
        const { resolve, reject } = this.pending.get(msg.id);
        this.pending.delete(msg.id);
        if (msg.error) reject(new Error(msg.error.message || JSON.stringify(msg.error)));
        else resolve(msg.result);
      } else if (msg.method && this.listeners.has(msg.method)) {
        for (const fn of this.listeners.get(msg.method)) fn(msg.params);
      }
    });
  }

  send(method, params = {}) {
    const id = this.nextId++;
    return new Promise((resolve, reject) => {
      this.pending.set(id, { resolve, reject });
      this.ws.send(JSON.stringify({ id, method, params }));
    });
  }

  close() {
    if (this.ws) this.ws.close();
  }
}

async function main() {
  const manifestPath = process.argv[2];
  if (!manifestPath) {
    console.error('Usage: node render_cards.mjs <manifest.json>');
    process.exit(1);
  }

  const manifest = JSON.parse(await fs.readFile(manifestPath, 'utf-8'));
  const width = manifest.width || 1080;
  const height = manifest.height || 1920;
  const cards = manifest.cards || [];

  const port = await getFreePort();
  const chrome = spawn(
    findChromeBinary(),
    [
      '--headless=new',
      '--no-sandbox',
      '--disable-gpu',
      '--disable-dev-shm-usage',
      '--hide-scrollbars',
      `--remote-debugging-port=${port}`,
      `--window-size=${width},${height}`,
      'about:blank',
    ],
    { stdio: ['ignore', 'ignore', 'pipe'] }
  );

  let chromeStderr = '';
  chrome.stderr.on('data', (d) => {
    chromeStderr += d.toString();
  });

  try {
    const wsUrl = await waitForDebuggerUrl(port);
    const cdp = new CdpClient(wsUrl);
    await cdp.connect();

    await cdp.send('Page.enable');
    await cdp.send('Runtime.enable');
    await cdp.send('Emulation.setDeviceMetricsOverride', {
      width,
      height,
      deviceScaleFactor: 1,
      mobile: false,
    });

    for (const card of cards) {
      const omitBg = card.omitBackground !== false;
      await cdp.send('Emulation.setDefaultBackgroundColorOverride', {
        color: omitBg ? { r: 0, g: 0, b: 0, a: 0 } : { r: 8, g: 12, b: 20, a: 1 },
      });

      const { frameTree } = await cdp.send('Page.getFrameTree');
      await cdp.send('Page.setDocumentContent', {
        frameId: frameTree.frame.id,
        html: card.html,
      });

      // Wait for fonts and layout settle
      await cdp.send('Runtime.evaluate', {
        expression: `
          (async () => {
            if (document.fonts && document.fonts.ready) {
              await document.fonts.ready;
            }
            await new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)));
            return true;
          })()
        `,
        awaitPromise: true,
      });

      const { data } = await cdp.send('Page.captureScreenshot', {
        format: 'png',
        fromSurface: true,
        captureBeyondViewport: false,
      });

      await fs.writeFile(card.output, Buffer.from(data, 'base64'));
      console.log(`Rendered: ${card.output}`);
    }

    cdp.close();
  } catch (err) {
    console.error('Render error:', err);
    if (chromeStderr) console.error('Chrome stderr:', chromeStderr.slice(-1000));
    process.exitCode = 1;
  } finally {
    chrome.kill('SIGKILL');
  }
}

main();
