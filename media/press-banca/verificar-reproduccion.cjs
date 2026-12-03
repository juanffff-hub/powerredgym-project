const assert = require('node:assert/strict');
const path = require('node:path');
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');

const baseUrl = process.argv[2] || 'http://127.0.0.1:3000';
const out = path.join(__dirname, 'capturas');

async function check(browser, name, config) {
  const context = await browser.newContext(config);
  try {
    const page = await context.newPage();
    const posterRequest = page.waitForResponse(response =>
      response.url().endsWith('/videos/press-banca-portada.jpg'));
    await page.goto(new URL('/ejercicio/press-banca/', baseUrl).href);
    assert.equal((await posterRequest).status(), 200);

    const video = page.locator('video');
    await page.waitForFunction(() => document.querySelector('video')?.readyState >= 1);
    const metadata = await video.evaluate(element => ({
      controls: element.controls,
      inline: element.playsInline,
      autoplay: element.autoplay,
      duration: element.duration,
      width: element.videoWidth,
      height: element.videoHeight,
      paused: element.paused,
    }));
    assert.deepEqual(metadata, {
      controls: true, inline: true, autoplay: false,
      duration: 16, width: 720, height: 1280, paused: true,
    });

    const intro = await page.locator('.detail-intro').boundingBox();
    const player = await page.locator('.video-column').boundingBox();
    const steps = await page.locator('.steps').boundingBox();
    if (name === 'movil') {
      assert.ok(player.y >= intro.y + intro.height && steps.y >= player.y + player.height);
      assert.ok(player.x >= 0 && player.x + player.width <= config.viewport.width);
      await page.waitForFunction(() => document.querySelector('video')?.readyState >= 2);
      await page.screenshot({ path: path.join(out, 'movil-ficha.jpg'), fullPage: true });
    } else {
      assert.ok(player.x >= intro.x + intro.width);
    }

    await video.evaluate(element => element.scrollIntoView({ block: 'center' }));
    await video.focus();
    await video.press('Space');
    await page.waitForFunction(() => {
      const video = document.querySelector('video');
      return !video.paused && video.currentTime >= .4 && video.getVideoPlaybackQuality().totalVideoFrames > 4;
    });
    const playback = await video.evaluate(async element => {
      const sample = () => new Promise(resolve => {
        element.requestVideoFrameCallback((_, frame) => resolve(frame.mediaTime));
      });
      const first = await sample();
      const second = await sample();
      return { first, second, error: element.error?.code ?? null };
    });
    assert.ok(playback.second > playback.first);
    assert.equal(playback.error, null);

    if (name === 'movil') {
      await page.waitForFunction(() => document.querySelector('video').currentTime >= 4.7);
      await page.screenshot({ path: path.join(out, 'movil-reproduccion.jpg') });
      await page.waitForFunction(() => document.querySelector('video').currentTime >= 14);
      await page.screenshot({ path: path.join(out, 'movil-ritmo-normal.jpg') });
    }
    await page.waitForFunction(() => document.querySelector('video').ended, {}, { timeout: 20_000 });
    console.log(name, JSON.stringify({ ...metadata, ...playback, reachedEnd: true }));
  } finally {
    await context.close();
  }
}

async function main() {
  const browser = await chromium.launch({
    headless: true,
    executablePath: process.env.EDGE_EXECUTABLE,
  });
  try {
    await Promise.allSettled([
      check(browser, 'movil', {
        viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true, reducedMotion: 'reduce',
      }),
      check(browser, 'escritorio', { viewport: { width: 1440, height: 1000 }, reducedMotion: 'reduce' }),
    ]).then(results => {
      const errors = results.filter(result => result.status === 'rejected').map(result => result.reason);
      if (errors.length) throw new AggregateError(errors, 'Falló la verificación del reproductor');
    });
  } finally {
    await browser.close();
  }
}

main().catch(error => {
  console.error(error);
  process.exitCode = 1;
});
