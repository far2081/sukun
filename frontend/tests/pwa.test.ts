import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";
import { fileURLToPath } from "node:url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const frontendDir = path.resolve(__dirname, "..");
const publicDir = path.join(frontendDir, "public");

function readPngDimensions(filePath: string): { width: number; height: number } {
  const buf = fs.readFileSync(filePath);
  const pngSignature = "89504e470d0a1a0a";
  assert.equal(buf.subarray(0, 8).toString("hex"), pngSignature, `${path.basename(filePath)} must be a valid PNG`);
  const width = buf.readUInt32BE(16);
  const height = buf.readUInt32BE(20);
  return { width, height };
}

test("manifest.webmanifest has required PWA metadata and valid icon files", () => {
  const manifestPath = path.join(publicDir, "manifest.webmanifest");
  const manifest = JSON.parse(fs.readFileSync(manifestPath, "utf8")) as {
    id: string;
    name: string;
    short_name: string;
    start_url: string;
    scope: string;
    display: string;
    background_color: string;
    theme_color: string;
    icons: Array<{ src: string; sizes: string; type: string; purpose?: string }>;
  };

  assert.equal(manifest.id, "/");
  assert.equal(manifest.name, "Sukun \u2014 AI Emotional Support");
  assert.equal(manifest.short_name, "Sukun");
  assert.equal(manifest.start_url, "/");
  assert.equal(manifest.scope, "/");
  assert.equal(manifest.display, "standalone");
  assert.equal(manifest.background_color, "#FAF7F2");
  assert.equal(manifest.theme_color, "#1E352B");
  assert.ok(Array.isArray(manifest.icons) && manifest.icons.length >= 4);

  const icon192 = manifest.icons.find((i) => i.src === "/icon-192.png");
  const icon512 = manifest.icons.find((i) => i.src === "/icon-512.png");
  const maskable512 = manifest.icons.find(
    (i) => i.src === "/icon-maskable-512.png" && i.purpose?.includes("maskable")
  );
  assert.ok(icon192, "192x192 icon must be declared");
  assert.ok(icon512, "512x512 icon must be declared");
  assert.ok(maskable512, "512x512 maskable icon must be declared");

  for (const icon of manifest.icons) {
    const filePath = path.join(publicDir, icon.src.replace(/^\//, ""));
    assert.ok(fs.existsSync(filePath), `Icon file missing: ${icon.src}`);
  }

  assert.deepEqual(readPngDimensions(path.join(publicDir, "icon-192.png")), {
    width: 192,
    height: 192,
  });
  assert.deepEqual(readPngDimensions(path.join(publicDir, "icon-512.png")), {
    width: 512,
    height: 512,
  });
  assert.deepEqual(readPngDimensions(path.join(publicDir, "icon-maskable-512.png")), {
    width: 512,
    height: 512,
  });
  assert.deepEqual(readPngDimensions(path.join(publicDir, "apple-touch-icon.png")), {
    width: 180,
    height: 180,
  });
});

test("index.html includes manifest, theme-color, and Apple touch icon metadata", () => {
  const indexHtml = fs.readFileSync(path.join(frontendDir, "index.html"), "utf8");
  assert.match(indexHtml, /rel="manifest"\s+href="\/manifest\.webmanifest"/);
  assert.match(indexHtml, /name="theme-color"\s+content="#1E352B"/);
  assert.match(indexHtml, /rel="apple-touch-icon"[^>]*href="\/apple-touch-icon\.png"/);
  assert.match(indexHtml, /name="apple-mobile-web-app-title"\s+content="Sukun"/);
});

test("sw.js safely caches static assets, supports offline fallback, and skips API/MCP/auth routes", () => {
  const sw = fs.readFileSync(path.join(publicDir, "sw.js"), "utf8");
  assert.match(sw, /sukun-static-v2/);
  assert.match(sw, /\/offline\.html/);
  assert.match(sw, /SKIP_WAITING/);
  assert.match(sw, /req\.method\s*!==\s*"GET"/);
  assert.match(sw, /url\.origin\s*!==\s*self\.location\.origin/);
  assert.match(sw, /\/api\//);
  assert.match(sw, /\/mcp/);
  assert.match(sw, /\/sw\.js/);
});

test("offline.html exists with retry action and privacy notice", () => {
  const offlineHtml = fs.readFileSync(path.join(publicDir, "offline.html"), "utf8");
  assert.match(offlineHtml, /Retry/i);
  assert.match(offlineHtml, /private conversations/i);
});
