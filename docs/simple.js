/* Accueil, inscription et tarifs : menu, téléphone de l'accueil, formulaire d'inscription. */
{
const $=i=>document.getElementById(i),nav=document.querySelector('header.nav'),mn=$('menu');
const ouvre=o=>{nav.classList.toggle('o',o);mn.setAttribute('aria-expanded',o);mn.setAttribute('aria-label',o?'Fermer le menu':'Ouvrir le menu')};
mn.addEventListener('click',()=>ouvre(!nav.classList.contains('o')));
nav.querySelector('nav').addEventListener('click',()=>ouvre(false));
addEventListener('keydown',e=>{if(e.key==='Escape')ouvre(false)});

// Téléphone : la barre de recherche se replie quand on descend, le bouton « Chercher » la rouvre
const loupe=$('loupe'),champ=$('q');
if(loupe){
 const plie=()=>{if(document.activeElement!==champ&&$('res').hidden)nav.classList.toggle('plie',scrollY>90)};
 addEventListener('scroll',plie,{passive:true});plie();
 loupe.addEventListener('click',()=>{ouvre(false);nav.classList.remove('plie');champ.focus()});
}
const calme=matchMedia('(prefers-reduced-motion:reduce)').matches;

// Téléphone de l'accueil : un métier s'écrit, la rue glisse jusqu'à la bonne vitrine
const frappe=$('frappe');
if(frappe){
 const M=[['fleuriste mersch','Votre fleuriste','Fleuriste à Mersch'],['garage pétange','Votre garage','Garage à Pétange'],['coiffeur esch','Votre coiffeur','Coiffeur à Esch-sur-Alzette']];
 let i=0;
 const montre=()=>{$('rue').style.translate=`${-i*100/3}% 0`;$('fnom').textContent=M[i][1];$('fou').textContent=M[i][2]};
 const ecrit=n=>{frappe.textContent=M[i][0].slice(0,n);if(n<M[i][0].length)setTimeout(ecrit,70,n+1);else{setTimeout(montre,250);setTimeout(()=>{i=(i+1)%3;ecrit(1)},4200)}};
 if(!calme)setTimeout(()=>{i=1;ecrit(1)},3000);
}

// Inscription : la fiche se remplit en même temps que le formulaire
const f=$('ins');
if(f){
 const p=new URLSearchParams(location.search),slug=p.get('fiche'),c=f.elements;
 const maj=()=>{const n=c.nom.value.trim(),o=c.categorie.selectedOptions[0],m=c.categorie.value?o.textContent:'',
   v=c.adresse.value.includes(',')?c.adresse.value.split(',').pop().replace(/(L\s*-?\s*)?\d{4}/i,'').trim():'';
  $('fnom').textContent=n||'Votre entreprise';$('ens').textContent=n?(n.length>16?n.slice(0,15)+'…':n):'Votre enseigne';
  $('fou').textContent=[m||'Votre métier',v].filter(Boolean).join(', ');$('champ').textContent=(m||'votre métier').toLowerCase().slice(0,20);$('fph').textContent=c.description.value.slice(0,110)};
 // /ajouter/?formule=premium : demande de fiche Premium
 if(/^premium$/i.test(p.get('formule')||'')){c.formule.value='Premium';$('sous').textContent=f.dataset.premium;$('plus').hidden=true;$('suite').textContent='Nous vérifions votre demande, puis nous vous écrivons pour le règlement, le logo et les images.'}
 // /ajouter/?fiche=… : mise à jour d'une fiche existante, champs déjà connus préremplis
 if(slug){
  let d=null;try{d=JSON.parse(sessionStorage.getItem('apl_fiche'))}catch(e){}
  const cache=(nom,valeur)=>{const i=document.createElement('input');i.type='hidden';i.name=nom;i.value=valeur;f.append(i)};
  cache('fiche_a_completer',slug);cache('_subject','Mise à jour de fiche : '+((d&&d.nom)||slug));
  document.querySelector('h1').textContent='Complétez votre fiche.';$('sous').textContent="C'est gratuit. Corrigez ou ajoutez ce qui manque, nous mettons la fiche à jour.";$('heures').open=true;c.description.required=false;
  $('suite').textContent='Nous relisons vos changements avant de mettre la fiche à jour.';
  if(d){if(d.nom)c.nom.value=d.nom;if(d.categorie)c.categorie.value=d.categorie;c.adresse.value=[d.adresse,d.ville].filter(Boolean).join(', ')}
 }
 f.addEventListener('input',maj);maj();
 f.addEventListener('submit',async e=>{e.preventDefault();const b=f.querySelector('[type=submit]');if(b.disabled)return;b.disabled=true;b.textContent='Envoi en cours';
  let r;try{r=await fetch(f.action,{method:'POST',body:new FormData(f),headers:{Accept:'application/json'}})}catch(x){}
  if(r&&r.ok){f.hidden=true;$('merci').hidden=false;scrollTo(0,0);$('merci').querySelector('h2').focus({preventScroll:true});return}
  b.disabled=false;b.textContent='Envoyer ma fiche';
  if(r){f.submit();return} // refus de l'envoi direct (contrôle anti-robot, par exemple) : envoi classique
  $('erreur').hidden=false});
}
}
