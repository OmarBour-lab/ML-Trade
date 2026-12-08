// Tests des règles du jeu : `npm test` (node --test, sans dépendance).
const test = require('node:test');
const assert = require('node:assert/strict');
const L = require('../src/logique');

const FRAIS = 0.001;

// Réponse de /actions réduite à 2 actions et 3 jours de cours.
function depart() {
  return {
    actions: ['A.PA', 'B.PA'],
    indice: '^FCHI',
    dates: ['2026-12-03', '2026-12-04', '2026-12-07'],
    prix: { 'A.PA': [9, 9.5, 10], 'B.PA': [50, 49, 50], '^FCHI': [100, 101, 100] },
    jeu: {
      capital: 10000, frais: FRAIS, horizon: 5, noms: {},
      avance_max: 60, decimales_quantite: 4, jours_reels_graphique: 2,
    },
    bilan_conseiller: {},
    version_modeles: { conseiller: '1', generateur: '1' },
  };
}

const proche = (a, b) => assert.ok(Math.abs(a - b) < 1e-9, `${a} ≠ ${b}`);

test('nouvelle partie : capital en liquide, « acheter et garder » paie les frais d’entrée', () => {
  const p = L.nouvellePartie(depart(), 42);
  const v = L.valeurs(p);
  proche(v.joueur, 10000);
  proche(v.conseiller, 10000);
  proche(v.acheterGarder, 10000 * (1 - FRAIS));
  assert.equal(p.jour, 0);
  assert.equal(p.dateDepart, '2026-12-07');
});

test('achat et vente : frais de 0,1 % sur chaque opération', () => {
  let p = L.nouvellePartie(depart(), 42);
  p = L.operer(p, 'A.PA', L.ACHETER, 100).partie; // 1 000 € + 1 € de frais
  proche(p.joueur.liquide, 10000 - 1000 - 1);
  assert.equal(p.joueur.quantites['A.PA'], 100);
  p = L.operer(p, 'A.PA', L.VENDRE, 40).partie; // 400 € - 0,40 € de frais
  proche(p.joueur.liquide, 8999 + 400 - 0.4);
  proche(p.joueur.fraisPayes, 1.4);
  assert.equal(p.joueur.quantites['A.PA'], 60);
  assert.equal(p.operations.length, 2);
  // la valeur ne baisse que des frais payés (prix inchangés)
  proche(L.valeurs(p).joueur, 10000 - 1.4);
});

test('opérations refusées avec un message en français', () => {
  const p = L.nouvellePartie(depart(), 42);
  assert.match(L.operer(p, 'A.PA', L.VENDRE, 1).erreur, /pas assez/);
  assert.match(L.operer(p, 'A.PA', L.ACHETER, 0).erreur, /positif/);
  assert.match(L.operer(p, 'A.PA', L.ACHETER, L.lireQuantite('abc')).erreur, /positif/);
  assert.match(L.operer(p, 'A.PA', L.ACHETER, L.lireQuantite('')).erreur, /positif/);
  assert.match(L.operer(p, 'A.PA', L.ACHETER, 0.12345).erreur, /4 chiffres/);
  const max = L.quantiteMaxAchat(p, 'A.PA'); // 10 000 / (10 × 1,001) = 999,000999 → 999,0009
  assert.equal(max, 999.0009);
  assert.ok(L.operer(p, 'A.PA', L.ACHETER, max).partie);
  assert.match(L.operer(p, 'A.PA', L.ACHETER, max + 0.0001).erreur, /insuffisantes/);
  assert.match(L.operer({ ...p, finie: true }, 'A.PA', L.ACHETER, 1).erreur, /terminée/);
});

test('fractions d’action : saisie avec virgule, tout revendre ne laisse rien', () => {
  assert.equal(L.lireQuantite('0,5'), 0.5);
  assert.equal(L.lireQuantite(' 2.25 '), 2.25);
  let p = L.nouvellePartie(depart(), 42);
  p = L.operer(p, 'B.PA', L.ACHETER, L.lireQuantite('0,1')).partie;
  p = L.operer(p, 'B.PA', L.ACHETER, L.lireQuantite('0,2')).partie; // 0,1 + 0,2 sans 0,30000000000000004
  assert.equal(p.joueur.quantites['B.PA'], 0.3);
  proche(p.joueur.liquide, 10000 - 15 * (1 + FRAIS));
  p = L.operer(p, 'B.PA', L.VENDRE, 0.3).partie;
  assert.equal(p.joueur.quantites['B.PA'], 0);
  assert.match(L.operer(p, 'B.PA', L.VENDRE, 0.0001).erreur, /pas assez/);
});

test('gain ou perte à la revente : prix de revient moyen, frais d’achat et de vente compris', () => {
  const prix = (p, v) => L.ajouterPrix(p, { jour_suivant: p.jour + 1, indice: [100], actions: { 'A.PA': [v], 'B.PA': [50] } });
  let p = L.nouvellePartie(depart(), 42);
  assert.equal(L.resultatRevente(p, 'A.PA'), null); // rien de détenu
  p = L.operer(p, 'A.PA', L.ACHETER, 10).partie; // 10 × 10 € + 0,10 € de frais
  // revente immédiate : on perd les frais d'achat et de vente
  proche(L.resultatRevente(p, 'A.PA').gain, 10 * 10 * (1 - FRAIS) - 100.1);
  p = prix(p, 20);
  p = L.operer(p, 'A.PA', L.ACHETER, 10).partie; // 10 × 20 € + 0,20 € de frais
  proche(L.coutDetenu(p, 'A.PA'), 300.3);
  p = L.operer(p, 'A.PA', L.VENDRE, 5).partie; // il reste 15 actions sur 20 : 3/4 du coût
  proche(L.coutDetenu(p, 'A.PA'), 300.3 * 0.75);
  p = prix(p, 30);
  const r = L.resultatRevente(p, 'A.PA');
  proche(r.gain, 15 * 30 * (1 - FRAIS) - 225.225);
  proche(r.taux, r.gain / 225.225);
  p = prix(p, 5);
  assert.ok(L.resultatRevente(p, 'A.PA').gain < 0); // en perte
  p = L.operer(p, 'A.PA', L.VENDRE, 15).partie; // tout revendu : plus rien à évaluer
  assert.equal(L.resultatRevente(p, 'A.PA'), null);
  assert.equal(L.coutDetenu(p, 'A.PA'), 0);
});

test('avance de X jours : bornes et découpage en appels de 5 et 1 jour', () => {
  const p = L.nouvellePartie(depart(), 42);
  assert.equal(L.verifierAvance(p, 1), null);
  assert.equal(L.verifierAvance(p, 60), null);
  assert.match(L.verifierAvance(p, 0), /1 à 60/);
  assert.match(L.verifierAvance(p, 61), /1 à 60/);
  assert.match(L.verifierAvance(p, 2.5), /entier/);
  assert.deepEqual(L.decouperAvance(12), [5, 5, 1, 1]);
  assert.deepEqual(L.decouperAvance(3), [1, 1, 1]);
  assert.equal(L.decouperAvance(60).length, 12);
});

test('graphique : derniers cours réels puis toute la partie, base 100 au jour 0', () => {
  let p = L.nouvellePartie(depart(), 42);
  assert.deepEqual(p.historique['A.PA'], [9.5, 10]); // 2 cours réels gardés
  assert.equal(p.debutGraphique, 1);
  assert.deepEqual(p.selection, ['A.PA', 'B.PA']);
  for (let j = 0; j < 3; j += 1) {
    p = L.ajouterPrix(p, { jour_suivant: j + 1, indice: [100], actions: { 'A.PA': [11 + j], 'B.PA': [50] } });
  }
  assert.equal(p.prix['A.PA'].length, 3); // la fenêtre envoyée à l'API garde sa longueur
  assert.deepEqual(p.historique['A.PA'], [9.5, 10, 11, 12, 13]); // l'historique s'allonge
  const c = L.courbes(p, ['A.PA']);
  assert.deepEqual(Object.keys(c), ['A.PA']);
  proche(c['A.PA'][1], 100);
  proche(c['A.PA'][4], 130);
});

test('les cours simulés prolongent une fenêtre de même longueur', () => {
  const p = L.ajouterPrix(L.nouvellePartie(depart(), 42), {
    jour_suivant: 2,
    indice: [102, 103],
    actions: { 'A.PA': [11, 12], 'B.PA': [51, 52] },
  });
  assert.deepEqual(p.prix['A.PA'], [10, 11, 12]);
  assert.deepEqual(p.prix['^FCHI'], [100, 102, 103]);
  assert.equal(p.jour, 2);
  proche(L.variationDuJour(p, 'A.PA'), 12 / 11 - 1);
  // cours d'un jour de décision passé : on retire les derniers jours
  assert.deepEqual(L.prixPourConseil(p, 1).actions['A.PA'], [10, 11]);
  assert.deepEqual(L.prixPourConseil(p).indice, [100, 102, 103]);
});

test('jours de décision du conseiller : multiples de l’horizon', () => {
  assert.deepEqual(L.joursDeDecision(0, 1, 5), []);
  assert.deepEqual(L.joursDeDecision(4, 5, 5), [5]);
  assert.deepEqual(L.joursDeDecision(3, 8, 5), [5]);
  assert.deepEqual(L.joursDeDecision(5, 10, 5), [10]);
});

test('conseiller : mêmes règles que le backtest (poches, frais à l’achat et à la vente)', () => {
  let p = L.nouvellePartie(depart(), 42);
  p = L.deciderConseiller(p, [
    { action: 'A.PA', voyant: 'acheter' },
    { action: 'B.PA', voyant: 'vendre' }, // déjà en liquide : rien
  ], { 'A.PA': 10, 'B.PA': 50 });
  proche(p.conseiller['A.PA'].quantite, (5000 * (1 - FRAIS)) / 10);
  assert.deepEqual(p.conseiller['B.PA'], { liquide: 5000, quantite: 0 });
  // « conserver » et « pas d'avis » gardent la position, même si le cours a doublé
  const garde = L.deciderConseiller(p, [
    { action: 'A.PA', voyant: 'conserver' },
    { action: 'B.PA', voyant: 'pas_d_avis' },
  ], { 'A.PA': 20, 'B.PA': 50 });
  assert.deepEqual(garde.conseiller, p.conseiller);
  // vente à 20 € : la poche vaut 5 000 × 2 × (1 - frais)², comme dans le backtest
  p = L.deciderConseiller(p, [{ action: 'A.PA', voyant: 'vendre' }], { 'A.PA': 20 });
  proche(p.conseiller['A.PA'].liquide, 5000 * 2 * (1 - FRAIS) ** 2);
  assert.equal(p.conseiller['A.PA'].quantite, 0);
});

test('comparaison de fin de partie : rendements frais inclus', () => {
  let p = L.nouvellePartie(depart(), 42);
  p = L.operer(p, 'A.PA', L.ACHETER, 100).partie;
  p = L.ajouterPrix(p, { jour_suivant: 1, indice: [100], actions: { 'A.PA': [20], 'B.PA': [50] } });
  const [joueur, conseiller, ag] = L.comparaison(p);
  proche(joueur.valeur, 8999 + 2000);
  proche(joueur.rendement, (8999 + 2000) / 10000 - 1);
  proche(conseiller.rendement, 0); // resté en liquide
  proche(ag.valeur, 5000 * (1 - FRAIS) * 2 + 5000 * (1 - FRAIS));
});

test('changement de version des modèles détecté', () => {
  assert.ok(L.memesVersions({ conseiller: '1', generateur: '1' }, { generateur: '1', conseiller: '1' }));
  assert.ok(!L.memesVersions({ conseiller: '1', generateur: '1' }, { conseiller: '2', generateur: '1' }));
});
