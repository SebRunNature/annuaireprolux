/* Box « Aimer notre page Facebook » : apparaît après 8 s ou un peu de défilement, se ferme (mémorisé 30 jours dans localStorage, aucun cookie, aucun script Facebook). */
(function () {
  var CLE = 'apl_box_fb_ferme';
  var DUREE = 30 * 24 * 3600 * 1000;
  var URL_FB = 'https://www.facebook.com/AnnuaireProLuxembourg/';
  try {
    var t = parseInt(localStorage.getItem(CLE), 10);
    if (t && Date.now() - t < DUREE) return;
  } catch (e) {}

  var css = document.createElement('style');
  css.textContent =
    '.box-fb{position:fixed;right:16px;bottom:16px;z-index:35;width:290px;box-sizing:border-box;background:#fff;border:1px solid #dbe6df;border-radius:12px;padding:14px;box-shadow:0 6px 22px rgba(15,23,42,.14);font-size:14px;line-height:1.45;color:#1f2937;opacity:0;transform:translateY(24px);transition:opacity .45s ease,transform .45s ease}' +
    '.box-fb.on{opacity:1;transform:none}' +
    '.box-fb[hidden]{display:none}' +
    '.box-fb-x{position:absolute;top:6px;right:6px;width:28px;height:28px;padding:0;border:0;background:transparent;color:#5b6770;border-radius:6px;cursor:pointer;display:flex;align-items:center;justify-content:center}' +
    '.box-fb-x:hover{background:#f1f5f3}' +
    '.box-fb-tete{display:flex;align-items:center;gap:10px;margin:0 22px 8px 0}' +
    '.box-fb-logo{flex:none;width:40px;height:40px;border-radius:50%;background:#1877f2;color:#fff;display:flex;align-items:center;justify-content:center}' +
    '.box-fb-nom{font-weight:600;font-size:14px}' +
    '.box-fb-sous{font-size:12px;color:#5b6770}' +
    '.box-fb-titre{font-weight:600;margin:0 0 2px}' +
    '.box-fb-texte{margin:0 0 10px;font-size:13px;color:#4b5563}' +
    '.box-fb-btn{display:flex;align-items:center;justify-content:center;gap:6px;background:#1877f2;color:#fff;border-radius:8px;padding:8px 10px;font-weight:600;text-decoration:none}' +
    '.box-fb-btn:hover{background:#1568d3}' +
    '.box-fb-non{display:block;width:100%;margin-top:8px;padding:2px;border:0;background:transparent;font:inherit;font-size:12px;color:#5b6770;cursor:pointer;text-align:center}' +
    '.box-fb-non:hover{text-decoration:underline}' +
    '.box-fb-court{display:none}' +
    '@media (max-width:760px){.box-fb{left:10px;right:10px;width:auto;bottom:10px;padding:10px 12px}' +
    'body.a-actions-mobile .box-fb{bottom:76px}' +
    '.box-fb-tete,.box-fb-titre,.box-fb-texte,.box-fb-non{display:none}.box-fb-court{display:flex;align-items:center;gap:10px;margin-right:26px}' +
    '.box-fb-court .box-fb-logo{width:34px;height:34px}.box-fb-court span.t{font-size:13px;line-height:1.35}' +
    '.box-fb-btn{margin-top:8px;padding:7px 10px;font-size:13px}}' +
    '@media (prefers-reduced-motion:reduce){.box-fb{transition:none;transform:none}}';
  document.head.appendChild(css);

  var ico = '<svg aria-hidden="true" width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M18 2h-3a5 5 0 0 0-5 5v3H7v4h3v8h4v-8h3l1-4h-4V7a1 1 0 0 1 1-1h3z"/></svg>';
  var pouce = '<svg aria-hidden="true" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M7 11v9H4a1 1 0 0 1-1-1v-7a1 1 0 0 1 1-1h3zm0 0 4-8a2 2 0 0 1 2 2v4h5.5a2 2 0 0 1 2 2.3l-1.2 7a2 2 0 0 1-2 1.7H7"/></svg>';
  var croix = '<svg aria-hidden="true" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M6 6l12 12M18 6L6 18"/></svg>';

  var box = document.createElement('aside');
  box.className = 'box-fb';
  box.hidden = true;
  box.setAttribute('aria-label', 'Suivre l’annuaire sur Facebook');
  box.innerHTML =
    '<button type="button" class="box-fb-x" aria-label="Fermer">' + croix + '</button>' +
    '<div class="box-fb-tete"><div class="box-fb-logo">' + ico + '</div><div><div class="box-fb-nom">Annuaire Pro Luxembourg</div><div class="box-fb-sous">Page Facebook</div></div></div>' +
    '<div class="box-fb-court"><div class="box-fb-logo">' + ico + '</div><span class="t">Suivez l’annuaire sur Facebook</span></div>' +
    '<p class="box-fb-titre">Restez au courant des nouveautés</p>' +
    '<p class="box-fb-texte">Nouvelles entreprises, articles et bons plans du Luxembourg, directement dans votre fil.</p>' +
    '<a class="box-fb-btn" href="' + URL_FB + '" target="_blank" rel="noopener">' + pouce + 'Aimer la page</a>' +
    '<button type="button" class="box-fb-non">Non merci</button>';

  function memoriser() { try { localStorage.setItem(CLE, String(Date.now())); } catch (e) {} }
  function fermer() {
    memoriser();
    box.classList.remove('on');
    setTimeout(function () { box.hidden = true; }, 450);
  }

  var affichee = false;
  function afficher() {
    if (affichee) return;
    affichee = true;
    window.removeEventListener('scroll', surScroll);
    document.body.appendChild(box);
    box.hidden = false;
    void box.offsetWidth;
    box.classList.add('on');
  }
  function surScroll() {
    var h = document.documentElement.scrollHeight - window.innerHeight;
    if (h > 0 && window.scrollY / h > 0.3) afficher();
  }

  box.querySelector('.box-fb-x').addEventListener('click', fermer);
  box.querySelector('.box-fb-non').addEventListener('click', fermer);
  box.querySelector('.box-fb-btn').addEventListener('click', memoriser);
  document.addEventListener('keydown', function (ev) { if (ev.key === 'Escape' && affichee && !box.hidden) fermer(); });

  if (document.querySelector('.actions-mobile')) document.body.classList.add('a-actions-mobile');
  setTimeout(afficher, 8000);
  window.addEventListener('scroll', surScroll, { passive: true });
})();
