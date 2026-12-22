// Fabrique les badges monochromes pour le site des entreprises (assets/badge/<modele>-<couleur>.png, 3x, fond transparent).
// Usage : NODE_PATH=<node_modules avec playwright> node tools/badges.js   (police Inter installée)
const path = require("path"), { chromium } = require("playwright");
const COULEURS = { gris: "#6e6e6e", noir: "#111111", blanc: "#ffffff" };
// Symbole du logo en une seule couleur : l'épingle et la barre du milieu sont évidées, les barres de côté le sont en partie.
const symbole = (c, t) => `<svg width="${t}" height="${t}" viewBox="0 0 132 132"><mask id="m"><rect width="132" height="132" rx="31" fill="#fff"/>
<g fill="#4a4a4a"><rect x="26" y="70" width="22" height="38" rx="4"/><rect x="84" y="79" width="22" height="29" rx="4"/></g>
<rect x="55" y="62" width="22" height="46" rx="4" fill="#000"/>
<path d="M66 55C60 47 50.5 39 50.5 30a15.5 15.5 0 0 1 31 0C81.5 39 72 47 66 55z" fill="#000"/><circle cx="66" cy="30" r="6" fill="#fff"/></mask>
<rect width="132" height="132" fill="${c}" mask="url(#m)"/></svg>`;
const MODELES = {
  complet: [254, 44, 44, 12, '<span><small>Retrouvez-nous sur</small><b>Annuaire Pro Luxembourg</b></span>'],
  discret: [202, 24, 24, 8, '<b style="font:600 13.5px/18px Inter">Annuaire Pro Luxembourg</b>'],
  "discret-plus": [94, 36, 36, 9, '<b style="font:700 25px/36px Inter Display,Inter;letter-spacing:.01em">APL</b>'],
};
const css = `body{margin:0;font-family:Inter,sans-serif}div{display:flex;align-items:center;white-space:nowrap}svg{flex:none}
small{display:block;font-size:12px;font-weight:500;line-height:16px}b{display:block;font:700 16.5px/21px "Inter Display",Inter;letter-spacing:-.005em}`;
(async () => {
  const b = await chromium.launch(), p = await b.newPage({ deviceScaleFactor: 3 });
  for (const [m, [l, h, s, g, texte]] of Object.entries(MODELES))
    for (const [n, c] of Object.entries(COULEURS)) {
      await p.setContent(`<style>${css}</style><div style="width:${l}px;height:${h}px;gap:${g}px;color:${c}">${symbole(c, s)}${texte}</div>`);
      await p.evaluate(() => document.fonts.ready);
      const e = await p.$("div"), droite = await e.evaluate(x => x.lastElementChild.getBoundingClientRect().right);
      if (droite > l) throw new Error(`${m} : texte coupé (${droite} > ${l})`);
      await e.screenshot({ path: path.join(__dirname, "../assets/badge", `${m}-${n}.png`), omitBackground: true });
    }
  await b.close();
})();
