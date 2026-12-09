/* Affiche le téléphone ou l'e-mail d'une fiche au clic (valeur inversée puis encodée en base64 dans la page). */
document.addEventListener('click', function (ev) {
  var b = ev.target.closest && ev.target.closest('.reveal');
  if (!b) return;
  var bin = atob(b.getAttribute('data-v'));
  var bytes = Uint8Array.from(bin, function (c) { return c.charCodeAt(0); });
  var v = Array.from(new TextDecoder().decode(bytes)).reverse().join('');
  var a = document.createElement('a');
  if (b.getAttribute('data-k') === 'm') {
    a.href = 'mailto:' + v;
  } else {
    a.href = 'tel:' + v.replace(/[^+0-9]/g, '');
  }
  a.textContent = v;
  b.replaceWith(a);
  a.focus();
});

/* Bouton « Appeler » (barre d'actions mobile) : compose le numéro au clic, sans l'écrire en clair dans la page. */
document.addEventListener('click', function (ev) {
  var b = ev.target.closest && ev.target.closest('.reveal-appel');
  if (!b) return;
  var bin = atob(b.getAttribute('data-v'));
  var bytes = Uint8Array.from(bin, function (c) { return c.charCodeAt(0); });
  var v = Array.from(new TextDecoder().decode(bytes)).reverse().join('');
  window.location.href = 'tel:' + v.replace(/[^+0-9]/g, '');
});
