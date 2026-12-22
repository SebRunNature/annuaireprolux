// Fabrique les badges « Retrouvez-nous sur Annuaire Pro Luxembourg » (assets/badge/*.png, 3x).
// Usage : NODE_PATH=<node_modules avec playwright> node tools/badges.js   (police Inter installée)
const fs = require("fs"), path = require("path"), { chromium } = require("playwright");
const R = path.join(__dirname, "..");
const logo = "data:image/png;base64," + fs.readFileSync(path.join(R, "assets/logo-annuaire-pro-luxembourg.png")).toString("base64");
const grand = "<i></i><span><small>Retrouvez-nous sur</small><b>Annuaire Pro Luxembourg</b></span>";
const html = `<style>
body{margin:0;background:transparent;font-family:Inter,sans-serif}
div{display:inline-flex;align-items:center;box-sizing:border-box;white-space:nowrap;margin:20px}
i{flex:none;background:url(${logo}) 0 0/auto 100% no-repeat}
.g{width:280px;height:68px;gap:12px;padding:0 0 0 12px;border-radius:14px}
.g i{width:44px;height:44px}
.g small{display:block;font-size:12px;font-weight:500;line-height:16px}
.g b{display:block;font:700 16.5px/21px "Inter Display",Inter;letter-spacing:-.005em}
#clair{background:#fff;border:1px solid #cfe3d9;color:#12372a}#clair small{color:#4a6357}
#fonce{background:#12372a;border:1px solid #2c5a47;color:#fff}#fonce small{color:#cfe3d9}
#discret{width:218px;height:36px;gap:8px;padding:0 0 0 7px;border-radius:9px;background:#fff;border:1px solid #cfe3d9;color:#12372a}
#discret i{width:22px;height:22px}#discret b{font:600 13.5px/18px Inter}
#discret-plus{width:98px;height:36px;gap:9px;color:#111}
#discret-plus i{width:36px;height:36px}#discret-plus b{font:700 25px/36px "Inter Display",Inter;letter-spacing:.01em}
</style><div class="g" id="clair">${grand}</div><div class="g" id="fonce">${grand}</div>
<div id="discret"><i></i><b>Annuaire Pro Luxembourg</b></div><div id="discret-plus"><i></i><b>APL</b></div>`;
(async () => {
  const b = await chromium.launch(), p = await b.newPage({ deviceScaleFactor: 3 });
  await p.setContent(html); await p.evaluate(() => document.fonts.ready);
  for (const n of ["clair", "fonce", "discret", "discret-plus"]) {
    const e = await p.$("#" + n);
    console.log(n, await e.evaluate(x => [x.offsetWidth, x.offsetHeight, x.scrollWidth, x.lastElementChild.getBoundingClientRect().right - x.getBoundingClientRect().left]));
    await e.screenshot({ path: path.join(R, "assets/badge", n + ".png"), omitBackground: true });
  }
  await b.close();
})();
