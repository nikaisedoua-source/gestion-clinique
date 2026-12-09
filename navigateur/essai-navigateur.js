// Version d'essai dans le navigateur (site statique, par exemple Vercel).
// Pyodide fait tourner le serveur Python de l'application dans cet onglet ; les appels /api/… et les
// pages /print/… lui sont passés au lieu de partir sur le réseau. Rien n'est envoyé à un serveur :
// chaque testeur a ses propres patients fictifs, effacés au rechargement de la page.
(() => {
  'use strict';
  const PYODIDE = 'https://cdn.jsdelivr.net/pyodide/v0.27.2/full/';
  const FICHIERS = ['app.py', 'referentiel.py', 'impression.py', 'sauvegarde.py', 'demo.py', 'essai_navigateur.py'];
  const HOST = 'essai.local', ORIGIN = 'http://' + HOST;

  const ecran = document.createElement('div');
  ecran.className = 'essai-chargement';
  ecran.setAttribute('role', 'status');
  ecran.innerHTML = '<div class="essai-carte"><img src="/logo.jpg" alt=""><b>Préparation de la version d’essai…</b>' +
    '<span class="essai-etape">Chargement du moteur (la première fois : jusqu’à une minute)</span>' +
    '<span class="essai-barre"><i></i></span><small>Tout se passe dans ce navigateur : patients fictifs, rien n’est envoyé à un serveur.</small></div>';
  const etape = t => { const e = ecran.querySelector('.essai-etape'); if (e) e.textContent = t; };
  document.addEventListener('DOMContentLoaded', () => document.body.append(ecran));

  let py, cookie = '';

  // Une requête passée au serveur Python de l'onglet → { statut, entetes, corps (octets) }
  function serveur(methode, chemin, entetes, corps) {
    const h = { Origin: ORIGIN, ...entetes };
    if (cookie) h.Cookie = cookie;
    const r = py.globals.get('requete_js')(methode, chemin, py.toPy(h), corps || '');
    const [statut, liste, octets] = r.toJs({ create_proxies: false }); r.destroy();
    const out = new Headers();
    for (const [k, v] of liste) {
      if (k.toLowerCase() === 'set-cookie') {
        const c = v.split(';')[0];
        cookie = /Max-Age=0/i.test(v) || c.endsWith('=') ? '' : c;
      } else out.append(k, v);
    }
    return { statut, entetes: out, corps: octets };
  }

  // fetch : /api/… va au serveur de l'onglet, le reste (styles, images, Pyodide) part normalement
  const fetchReseau = window.fetch.bind(window);
  window.fetch = async (entree, init = {}) => {
    const url = new URL(typeof entree === 'string' || entree instanceof URL ? String(entree) : entree.url, location.href);
    if (url.origin !== location.origin || !url.pathname.startsWith('/api/')) return fetchReseau(entree, init);
    const entetes = {};
    new Headers(init.headers || {}).forEach((v, k) => { entetes[k] = v; });
    const r = serveur((init.method || 'GET').toUpperCase(), url.pathname + url.search, entetes, typeof init.body === 'string' ? init.body : '');
    return new Response(r.statut === 204 ? null : r.corps, { status: r.statut, headers: r.entetes });
  };

  // Documents imprimables : produits par le serveur de l'onglet puis écrits dans une nouvelle fenêtre
  const ouvrir = window.open.bind(window);
  window.open = (url, cible, options) => {
    const u = new URL(String(url || ''), location.href);
    if (u.origin !== location.origin || !u.pathname.startsWith('/print/')) return ouvrir(url, cible, options);
    const r = serveur('GET', u.pathname + u.search, {}, '');
    const html = new TextDecoder().decode(r.corps).replace('<head>', `<head><base href="${location.origin}/">`);
    const w = ouvrir('', '_blank');
    if (!w) { alert('Autorisez les fenêtres surgissantes pour ce site afin d’afficher le document.'); return null; }
    w.document.open(); w.document.write(html); w.document.close();
    return null;
  };

  // Temps réel : un seul poste ici, la connexion est simulée
  const WebSocketReseau = window.WebSocket;
  window.WebSocket = function (url, protocoles) {
    if (!String(url).endsWith('/ws')) return new WebSocketReseau(url, protocoles);
    const ws = { readyState: 1, send() {}, close() { this.readyState = 3; } };
    setTimeout(() => {
      ws.onopen && ws.onopen();
      const badge = document.getElementById('live');
      if (badge) { badge.textContent = 'Dans ce navigateur'; badge.title = 'Version d’essai : les données restent dans cet onglet et repartent de zéro au rechargement.'; }
    }, 0);
    return ws;
  };

  async function demarrer() {
    py = await loadPyodide({ indexURL: PYODIDE });
    etape('Chargement de la base de données…');
    await py.loadPackage(['sqlite3', 'ssl', 'hashlib']);
    etape('Chargement de l’application…');
    py.FS.mkdirTree('/clinique');
    await Promise.all(FICHIERS.map(async f => {
      const r = await fetchReseau('/py/' + f, { cache: 'no-cache' });
      if (!r.ok) throw Error(`Fichier ${f} introuvable (${r.status})`);
      py.FS.writeFile('/clinique/' + f, await r.text());
    }));
    etape('Création des patients fictifs…');
    await new Promise(ok => setTimeout(ok, 30));  // laisser l'écran se mettre à jour
    py.runPython(`
import sys
sys.path.insert(0, '/clinique')
import essai_navigateur
essai_navigateur.demarrer()
def requete_js(methode, chemin, entetes, corps):
    return essai_navigateur.requete(methode, chemin, entetes, corps)
`);
    const s = document.createElement('script');
    s.src = '/app.js';
    s.onload = () => ecran.remove();
    document.body.append(s);
  }

  window.addEventListener('load', () => demarrer().catch(e => {
    console.error(e);
    etape('Impossible de démarrer la version d’essai : ' + (e.message || e) + '. Vérifiez la connexion Internet puis rechargez la page.');
    ecran.classList.add('erreur');
  }));
})();
