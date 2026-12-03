const assert = require('node:assert/strict');
const path = require('node:path');
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');

const base = process.argv[2] || 'http://127.0.0.1:3000';
const captures = path.join(__dirname, 'capturas');
const checkPath = slug => new URL('/ejercicio/' + slug + '/', base).href;

async function catalogSlugs(browser) {
  const page = await browser.newPage();
  try {
    const response = await page.goto(new URL('/ejercicios/', base).href);
    assert.equal(response.status(), 200);
    const links = page.locator('a[href^="/ejercicio/"]');
    await links.first().waitFor({ state: 'attached' });
    const slugs = await links.evaluateAll(elements =>
      [...new Set(elements.map(link => new URL(link.href).pathname.split('/')[2]))]);
    assert.equal(slugs.length, 15, 'El catálogo debe contener los 15 ejercicios');
    return slugs;
  } finally {
    await page.close();
  }
}

async function verifyVideo(page, slug, mobile) {
  const posterRequest = page.waitForResponse(r => r.url().endsWith('/videos/' + slug + '-portada.jpg'));
  const response = await page.goto(checkPath(slug));
  assert.equal(response.status(), 200);
  assert.equal((await posterRequest).status(), 200);
  await page.waitForFunction(() => document.querySelector('video')?.readyState >= 1);
  const video = page.locator('video');
  const initial = await video.evaluate(element => ({
    paused: element.paused, controls: element.controls, inline: element.playsInline,
    autoplay: element.autoplay, duration: element.duration,
    width: element.videoWidth, height: element.videoHeight,
  }));
  assert.deepEqual(initial, {
    paused: true, controls: true, inline: true, autoplay: false, duration: 16,
    width: 720, height: 1280,
  });

  const intro = await page.locator('.detail-intro').boundingBox();
  const column = await page.locator('.video-column').boundingBox();
  const steps = await page.locator('.steps').boundingBox();
  if (mobile) {
    assert.ok(column.y >= intro.y + intro.height && steps.y >= column.y + column.height);
    assert.ok(column.x >= 0 && column.x + column.width <= page.viewportSize().width);
  } else {
    assert.ok(column.x >= intro.x + intro.width);
  }

  await video.evaluate(element => element.scrollIntoView({ block: 'center' }));
  await video.focus();
  await video.press('Space');
  await page.waitForFunction(() => {
    const element = document.querySelector('video');
    return !element.paused && element.currentTime >= .18 && element.getVideoPlaybackQuality().totalVideoFrames > 2;
  });
  const decoded = await video.evaluate(async element => {
    element.pause();
    const canvas = document.createElement('canvas');
    canvas.width = 90;
    canvas.height = 160;
    const context = canvas.getContext('2d', { willReadFrequently: true });
    const stamps = [];
    const signatures = [];
    for (const time of [2.1, 5.2, 10.4, 11.2, 14.0, 15.65]) {
      const frame = await new Promise((resolve, reject) => {
        let callback;
        const timeout = setTimeout(() => {
          element.cancelVideoFrameCallback(callback);
          reject(new Error('No se decodificó el fotograma de ' + time));
        }, 6000);
        function onFrame(_, metadata) {
          if (Math.abs(metadata.mediaTime - time) < .12) {
            clearTimeout(timeout);
            resolve(metadata.mediaTime);
          } else {
            callback = element.requestVideoFrameCallback(onFrame);
          }
        }
        callback = element.requestVideoFrameCallback(onFrame);
        element.currentTime = time;
      });
      stamps.push(frame);
      context.drawImage(element, 0, 0, canvas.width, canvas.height);
      const pixels = context.getImageData(0, 0, canvas.width, canvas.height).data;
      let signature = 2166136261;
      for (const value of pixels) signature = Math.imul(signature ^ value, 16777619);
      signatures.push(signature);
    }
    return { stamps, signatures, error: element.error?.code ?? null };
  });
  assert.equal(decoded.error, null);
  assert.ok(decoded.stamps[0] < 3 && decoded.stamps[5] > 15);
  assert.ok(decoded.stamps.every((stamp, i) => i === 0 || stamp > decoded.stamps[i - 1]));
  assert.ok(new Set(decoded.signatures).size >= 4, 'Las fases deben contener imágenes distintas');
  if (mobile && ['press-banca', 'prensa-pierna', 'plancha'].includes(slug)) {
    await page.screenshot({ path: path.join(captures, slug + '-movil.jpg') });
  }
}

async function verifyLayout(browser, slugs, mobile) {
  const context = await browser.newContext(mobile
    ? { viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true, reducedMotion: 'reduce' }
    : { viewport: { width: 1440, height: 1000 }, reducedMotion: 'reduce' });
  const failures = [];
  try {
    for (let start = 0; start < slugs.length; start += 2) {
      await Promise.all(slugs.slice(start, start + 2).map(async slug => {
        const page = await context.newPage();
        try {
          await verifyVideo(page, slug, mobile);
          console.log((mobile ? 'móvil ' : 'escritorio ') + slug + ' OK');
        } catch (error) {
          failures.push(new Error(slug, { cause: error }));
        } finally {
          await page.close();
        }
      }));
    }
    if (failures.length) throw new AggregateError(failures, 'Revisa las fichas con errores');
  } finally {
    await context.close();
  }
}

async function main() {
  const browser = await chromium.launch({ headless: true, executablePath: process.env.EDGE_EXECUTABLE });
  try {
    const slugs = await catalogSlugs(browser);
    const layouts = await Promise.allSettled([verifyLayout(browser, slugs, false), verifyLayout(browser, slugs, true)]);
    const errors = layouts.filter(result => result.status === 'rejected').map(result => result.reason);
    if (errors.length) throw new AggregateError(errors, 'Falló la verificación del catálogo');
  } finally {
    await browser.close();
  }
}

main().catch(error => {
  console.error(error);
  process.exitCode = 1;
});
