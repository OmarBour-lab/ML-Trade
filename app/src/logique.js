// Règles du jeu, sans React : testées avec `node --test` (tests/logique.test.js).
// Les frais, le capital et l'horizon viennent de params.yaml, transmis par l'API (/actions).

const ACHETER = 'acheter';
const VENDRE = 'vendre';

// Nouvelle partie à partir de la réponse de /actions.
function nouvellePartie(depart, graine) {
  const { capital, frais } = depart.jeu;
  const actions = depart.actions;
  const part = capital / actions.length;
  const dernier = (t) => depart.prix[t][depart.prix[t].length - 1];
  const zeros = Object.fromEntries(actions.map((t) => [t, 0]));
  const nReels = depart.jeu.jours_reels_graphique;
  return {
    graine,
    jour: 0, // nombre de jours simulés ; c'est aussi le `jour` envoyé à /simuler
    dateDepart: depart.dates[depart.dates.length - 1],
    actions,
    indice: depart.indice,
    noms: depart.jeu.noms,
    jeu: depart.jeu,
    bilan: depart.bilan_conseiller,
    versionModeles: depart.version_modeles,
    alerteVersion: false,
    prix: depart.prix, // fenêtre glissante des derniers cours (actions + indice)
    // cours montrés par le graphique : derniers cours réels puis toute la partie
    historique: Object.fromEntries(Object.entries(depart.prix).map(([t, s]) => [t, s.slice(-nReels)])),
    debutGraphique: Math.min(nReels, depart.dates.length) - 1, // indice du jour 0 dans l'historique
    selection: [...actions], // actions affichées (graphique et liste)
    joueur: { liquide: capital, quantites: { ...zeros }, fraisPayes: 0 },
    // conseiller : comme le backtest, une poche par action, investie ou en liquide
    conseiller: Object.fromEntries(actions.map((t) => [t, { liquide: part, quantite: 0 }])),
    // acheter et garder : tout est acheté au départ, frais d'entrée payés
    acheterGarder: Object.fromEntries(actions.map((t) => [t, (part * (1 - frais)) / dernier(t)])),
    operations: [],
    conseils: {},
    finie: false,
  };
}

function dernierPrix(partie, t) {
  const s = partie.prix[t];
  return s[s.length - 1];
}

function variationDuJour(partie, t) {
  const s = partie.prix[t];
  return s[s.length - 1] / s[s.length - 2] - 1;
}

// Quantité saisie (« 0,5 » ou « 0.5 ») -> nombre (NaN si invalide).
function lireQuantite(texte) {
  const t = String(texte).trim().replace(',', '.');
  return t === '' ? NaN : Number(t);
}

// Arrondi au nombre de décimales autorisé (fractions d'action).
function arrondir(partie, x) {
  const f = 10 ** partie.jeu.decimales_quantite;
  return Math.round(x * f) / f;
}

// Achat ou vente d'une quantité (fractions d'action permises) par le joueur, frais inclus.
// Renvoie { partie } ou { erreur } (message en français).
function operer(partie, t, sens, quantite) {
  if (partie.finie) return { erreur: 'La partie est terminée.' };
  const d = partie.jeu.decimales_quantite;
  if (!Number.isFinite(quantite) || quantite <= 0) {
    return { erreur: 'La quantité doit être un nombre positif (ex. 2 ou 0,5).' };
  }
  if (Math.abs(arrondir(partie, quantite) - quantite) > 1e-9) {
    return { erreur: `La quantité a au plus ${d} chiffres après la virgule.` };
  }
  const prix = dernierPrix(partie, t);
  const montant = quantite * prix;
  const frais = montant * partie.jeu.frais;
  const j = partie.joueur;
  let liquide;
  let detenues;
  if (sens === ACHETER) {
    if (montant + frais > j.liquide + 1e-9) return { erreur: 'Liquidités insuffisantes (frais compris).' };
    liquide = j.liquide - montant - frais;
    detenues = arrondir(partie, j.quantites[t] + quantite);
  } else {
    if (quantite > j.quantites[t] + 1e-9) return { erreur: "Vous ne détenez pas assez d'actions." };
    liquide = j.liquide + montant - frais;
    detenues = arrondir(partie, j.quantites[t] - quantite);
  }
  return {
    partie: {
      ...partie,
      joueur: {
        liquide,
        quantites: { ...j.quantites, [t]: detenues },
        fraisPayes: j.fraisPayes + frais,
      },
      operations: [...partie.operations, { jour: partie.jour, action: t, sens, quantite, prix, frais }],
    },
  };
}

// Somme dépensée (frais d'achat compris) pour les actions `t` encore détenues : prix de revient moyen,
// recalculé à partir des opérations ; une vente retire sa part du coût, au prorata des actions vendues.
function coutDetenu(partie, t) {
  let quantite = 0;
  let cout = 0;
  for (const o of partie.operations) {
    if (o.action !== t) continue;
    if (o.sens === ACHETER) {
      cout += o.quantite * o.prix + o.frais;
      quantite += o.quantite;
    } else {
      cout = quantite - o.quantite > 1e-9 ? (cout * (quantite - o.quantite)) / quantite : 0;
      quantite -= o.quantite;
    }
  }
  return cout;
}

// Gain ou perte si l'on revendait maintenant toutes les actions `t` détenues (frais de vente déduits),
// face à la somme dépensée pour les acheter. null si l'on n'en détient pas.
function resultatRevente(partie, t) {
  const q = partie.joueur.quantites[t];
  if (q <= 0) return null;
  const cout = coutDetenu(partie, t);
  const gain = q * dernierPrix(partie, t) * (1 - partie.jeu.frais) - cout;
  return { cout, gain, taux: gain / cout };
}

// Quantité maximale achetable, frais compris, arrondie vers le bas aux décimales autorisées.
function quantiteMaxAchat(partie, t) {
  const f = 10 ** partie.jeu.decimales_quantite;
  const max = partie.joueur.liquide / (dernierPrix(partie, t) * (1 + partie.jeu.frais));
  return Math.floor(max * f + 1e-9) / f;
}

// Ajoute les cours renvoyés par /simuler : la fenêtre envoyée à l'API garde sa longueur,
// l'historique du graphique s'allonge.
function ajouterPrix(partie, simulation) {
  const n = simulation.indice.length;
  const prix = {};
  const historique = {};
  for (const t of [partie.indice, ...partie.actions]) {
    const nouveaux = t === partie.indice ? simulation.indice : simulation.actions[t];
    prix[t] = [...partie.prix[t], ...nouveaux].slice(n);
    historique[t] = [...partie.historique[t], ...nouveaux];
  }
  return { ...partie, prix, historique, jour: simulation.jour_suivant };
}

// « Avancer de X jours » : X entier entre 1 et avance_max. Renvoie un message d'erreur ou null.
function verifierAvance(partie, x) {
  const max = partie.jeu.avance_max;
  return Number.isInteger(x) && x >= 1 && x <= max ? null : `Le nombre de jours doit être un entier de 1 à ${max}.`;
}

// Découpe une avance en appels à /simuler de 5 jours puis de 1 jour (5 jours = 5 × 1 jour).
function decouperAvance(x) {
  return [...Array(Math.floor(x / 5)).fill(5), ...Array(x % 5).fill(1)];
}

// Courbes du graphique : cours en base 100 au début de la partie.
function courbes(partie, tickers) {
  const i0 = partie.debutGraphique;
  return Object.fromEntries(tickers.map((t) => {
    const s = partie.historique[t];
    return [t, s.map((v) => (100 * v) / s[i0])];
  }));
}

// Cours tronqués aux `retrait` derniers jours en moins (pour un jour de décision passé).
function prixPourConseil(partie, retrait = 0) {
  const fin = (s) => s.slice(0, s.length - retrait);
  return {
    indice: fin(partie.prix[partie.indice]),
    actions: Object.fromEntries(partie.actions.map((t) => [t, fin(partie.prix[t])])),
  };
}

// Jours de décision du conseiller (multiples de l'horizon) dans ]avant, apres].
function joursDeDecision(avant, apres, horizon) {
  const jours = [];
  for (let d = avant + 1; d <= apres; d += 1) if (d % horizon === 0) jours.push(d);
  return jours;
}

// Décision du conseiller au cours de clôture (règles du backtest) :
// « acheter » ouvre la position, « vendre » repasse en liquide, le reste ne change rien.
function deciderConseiller(partie, conseils, prixDuJour) {
  const frais = partie.jeu.frais;
  const poches = { ...partie.conseiller };
  for (const c of conseils) {
    const p = poches[c.action];
    const prix = prixDuJour[c.action];
    if (c.voyant === ACHETER && p.quantite === 0) {
      poches[c.action] = { liquide: 0, quantite: (p.liquide * (1 - frais)) / prix };
    } else if (c.voyant === VENDRE && p.quantite > 0) {
      poches[c.action] = { liquide: p.quantite * prix * (1 - frais), quantite: 0 };
    }
  }
  return { ...partie, conseiller: poches };
}

function valeurs(partie) {
  const prix = (t) => dernierPrix(partie, t);
  const somme = (f) => partie.actions.reduce((s, t) => s + f(t), 0);
  return {
    joueur: partie.joueur.liquide + somme((t) => partie.joueur.quantites[t] * prix(t)),
    conseiller: somme((t) => partie.conseiller[t].liquide + partie.conseiller[t].quantite * prix(t)),
    acheterGarder: somme((t) => partie.acheterGarder[t] * prix(t)),
  };
}

// Comparaison de fin de partie : rendements frais inclus (positions évaluées au dernier cours).
function comparaison(partie) {
  const v = valeurs(partie);
  const capital = partie.jeu.capital;
  return [
    { nom: 'Vous', valeur: v.joueur, rendement: v.joueur / capital - 1 },
    { nom: 'Conseiller IA', valeur: v.conseiller, rendement: v.conseiller / capital - 1 },
    { nom: 'Acheter et garder', valeur: v.acheterGarder, rendement: v.acheterGarder / capital - 1 },
  ];
}

// Les modèles ont-ils changé depuis le début de la partie ?
function memesVersions(a, b) {
  const cles = new Set([...Object.keys(a), ...Object.keys(b)]);
  return [...cles].every((k) => a[k] === b[k]);
}

module.exports = {
  ACHETER,
  VENDRE,
  nouvellePartie,
  dernierPrix,
  variationDuJour,
  lireQuantite,
  operer,
  coutDetenu,
  resultatRevente,
  quantiteMaxAchat,
  ajouterPrix,
  verifierAvance,
  decouperAvance,
  courbes,
  prixPourConseil,
  joursDeDecision,
  deciderConseiller,
  valeurs,
  comparaison,
  memesVersions,
};
