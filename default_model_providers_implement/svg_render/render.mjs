import { spawn, execFileSync } from 'node:child_process';
import { once } from 'node:events';
import { readFile, rename, writeFile } from 'node:fs/promises';
import { chromium } from 'playwright-core';

const fps = 30;
const exportPath = '/output/video.mp4';
const imageOrigin = 'https://slatehand-materials.invalid';

async function preparePage(page, source, images) {
  const materials = new Map();
  for (const [index, mime] of images.entries()) {
    materials.set(`${imageOrigin}/image-${index + 1}`, {
      contentType: mime,
      body: await readFile(`/input/image-${index + 1}`),
    });
  }
  await page.route('**/*', async (route) => {
    const material = materials.get(route.request().url());
    if (material) await route.fulfill(material);
    else await route.abort();
  });
  await page.setContent(`<!doctype html><meta charset="utf-8">
    <meta http-equiv="Content-Security-Policy"
      content="default-src 'none'; style-src 'unsafe-inline'; img-src ${imageOrigin} data:; base-uri 'none'">
    <style>html,body{margin:0;background:#000;overflow:hidden}body>svg{display:block;width:100vw;height:100vh}</style>`);
  return page.evaluate((markup) => {
    const parsed = new DOMParser().parseFromString(markup, 'image/svg+xml');
    const svg = parsed.documentElement;
    if (parsed.querySelector('parsererror') || svg.localName !== 'svg' ||
        svg.namespaceURI !== 'http://www.w3.org/2000/svg' ||
        svg.querySelector('script,foreignObject')) return false;

    document.body.append(document.importNode(svg, true));
    const root = document.querySelector('body > svg');
    root.pauseAnimations();
    root.setCurrentTime(0);
    for (const animation of root.getAnimations({ subtree: true })) animation.pause();
    return true;
  }, source);
}

async function render() {
  const { width, height, frames, images } = JSON.parse(await readFile('/input/job.json', 'utf8'));
  const source = await readFile('/input/animation.svg', 'utf8');
  const browser = await chromium.launch({
    executablePath: '/usr/bin/chromium',
    args: ['--disable-dev-shm-usage'],
  });
  try {
    const page = await browser.newPage({ viewport: { width, height } });
    if (!await preparePage(page, source, images)) {
      await writeFile('/output/error', 'invalid_svg');
      process.exitCode = 2;
      return;
    }
    await page.evaluate(async () => {
      await document.fonts.ready;
      const images = [...document.querySelectorAll('svg image')];
      await Promise.all(images.map((image) => {
        const loader = new Image();
        loader.src = image.href.baseVal;
        return loader.decode();
      }));
    }).catch(async () => {
      await writeFile('/output/error', 'invalid_material');
      throw new Error('Unable to load image');
    });

    const ffmpeg = spawn('ffmpeg', [
      '-v', 'error', '-f', 'image2pipe', '-framerate', String(fps), '-c:v', 'png', '-i', 'pipe:0',
      '-an', '-c:v', 'libx264', '-threads', '2', '-preset', 'fast', '-crf', '19',
      '-pix_fmt', 'yuv420p', '-movflags', '+faststart', exportPath,
    ], { stdio: ['pipe', 'ignore', 'inherit'] });
    const finished = once(ffmpeg, 'exit');
    ffmpeg.stdin.on('error', () => {});
    try {
      for (let frame = 0; frame < frames; frame++) {
        await page.evaluate((time) => {
          const root = document.querySelector('body > svg');
          root.setCurrentTime(time);
          for (const animation of root.getAnimations({ subtree: true })) {
            animation.currentTime = time * 1000;
          }
        }, frame / fps);
        const png = await page.screenshot();
        await new Promise((resolve, reject) => {
          ffmpeg.stdin.write(png, (error) => error ? reject(error) : resolve());
        });
      }
      ffmpeg.stdin.end();
      const [code] = await finished;
      if (code !== 0) throw new Error('Encoding failed');
    } finally {
      if (ffmpeg.exitCode === null) ffmpeg.kill();
      await finished;
    }

    const duration = execFileSync('ffprobe', [
      '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', exportPath,
    ], { encoding: 'utf8' }).trim();
    await writeFile('/output/duration.tmp', duration);
    await rename('/output/duration.tmp', '/output/duration');
  } finally {
    await browser.close();
  }
}

try {
  await render();
} catch {
  process.exitCode = 1;
}
