// Run after npm ci in tests/. The scene is served directly from a local file.
const assert = require("node:assert/strict");
const path = require("node:path");
const { pathToFileURL } = require("node:url");
const { chromium } = require("playwright");

async function test() {
  const browser = await chromium.launch(process.env.CI ? {} : { channel: "chrome" });
  try {
    const page = await browser.newPage({ hasTouch: true, reducedMotion: "reduce" });
    const errors = [];
    page.on("pageerror", error => errors.push(error.message));
    const url = pathToFileURL(path.resolve(__dirname, "../books/hot100/05-可视化/单调栈实验室.html"));
    await page.goto(url.href);
    const slider = page.getByRole("slider", { name: "演示进度" });
    const index = () => page.evaluate(() => window.__dk.idx);
    const count = await page.evaluate(() => window.__dk.steps.length);
    assert(count > 3);
    for (const width of [1024, 730, 390, 320]) {
      await page.emulateMedia({ colorScheme: width < 400 ? "dark" : "light" });
      await page.setViewportSize({ width, height: 900 });
      await page.evaluate(() => new Promise(resolve =>
        requestAnimationFrame(() => requestAnimationFrame(() => resolve()))));
      await slider.press("Home");
      const bounds = await page.evaluate(() => {
        const bar = document.querySelector(".dk-controls");
        const seek = bar.querySelector(".dk-seek");
        const tops = [];
        for (let step = 1; step <= Number(seek.max); step++) {
          seek.value = String(step);
          seek.dispatchEvent(new Event("input"));
          tops.push(bar.offsetTop);
        }
        return {
          drift: Math.max(...tops) - Math.min(...tops),
          overflow: bar.scrollWidth - bar.clientWidth,
          pageWidth: document.documentElement.scrollWidth,
          track: getComputedStyle(seek).backgroundImage
        };
      });
      assert(bounds.drift <= 1 && bounds.overflow <= 1 && bounds.pageWidth <= width,
        JSON.stringify({ width, bounds }));
      assert.match(bounds.track, /gradient/);
      assert.equal(await index(), count - 1);
      assert.equal(await page.locator(".dk-progress").innerText(), count + " / " + count);
      assert(await page.getByRole("button", { name: /下一步/ }).isDisabled());
    }
    await slider.press("Home");
    await slider.press("ArrowRight");
    assert.equal(await index(), 1);
    await page.locator(".dk-controls .primary").tap();
    await slider.scrollIntoViewIfNeeded();
    const box = await slider.boundingBox();
    const y = box.y + box.height / 2;
    await page.mouse.move(box.x + 8, y);
    await page.mouse.down();
    await page.mouse.move(box.x + box.width / 2, y, { steps: 5 });
    await page.mouse.up();
    assert(Math.abs(await index() - (count - 1) / 2) <= 1);
    assert.equal(await page.locator(".dk-controls .primary").getAttribute("aria-pressed"), "false");
    await page.touchscreen.tap(box.x + box.width - 6, y);
    assert.equal(await index(), count - 1);
    await page.getByRole("button", { name: /上一步/ }).tap();
    assert.equal(await index(), count - 2);
    assert.equal(await page.locator(".dk-enter,.dk-flip,.dk-exit-layer").count(), 0);
    await page.getByRole("button", { name: /重置/ }).tap();
    assert.equal(await slider.inputValue(), "1");
    assert.equal(await page.locator("#hot100-theme-sync").count(), 1);
    for (const file of ["books/hot100/05-可视化/assets/checked-example.html",
                        "library/hot200-extra/demos/186.html"]) {
      await page.goto(pathToFileURL(path.resolve(__dirname, "..", file)).href);
      assert.equal(await page.locator("#hot100-theme-sync").count(), 0);
      const result = await page.evaluate(async () => {
        const root = document.documentElement;
        const brand = () => getComputedStyle(root).getPropertyValue("--dk-brand").trim();
        const system = brand();
        window.dispatchEvent(new StorageEvent("storage", { key: "forge-theme", newValue: "light" }));
        const light = brand();
        function send(theme) {
          return new Promise(resolve => {
            window.addEventListener("message", () => resolve(brand()), { once: true });
            window.postMessage({ type: "forge-theme", theme }, "*");
          });
        }
        const dark = await send("dark");
        const restored = await send("system");
        return { system, light, dark, restored, manual: root.hasAttribute("data-theme") };
      });
      assert.equal(result.light, "#4f46e5");
      assert.notEqual(result.dark, result.light);
      assert.equal(result.system, result.restored);
      assert.equal(result.manual, false);
    }
    assert.deepEqual(errors, []);
    console.log("DemoKit progress OK");
  } finally {
    await browser.close();
  }
}

test().catch(error => { console.error(error); process.exitCode = 1; });
