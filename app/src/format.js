// Nombres au format français, sans dépendre d'Intl (absent de certains moteurs JS mobiles).

function groupes(entier) {
  return entier.replace(/\B(?=(\d{3})+(?!\d))/g, ' ');
}

export function nombre(x, decimales = 2) {
  const [e, d] = Math.abs(x).toFixed(decimales).split('.');
  return (x < 0 ? '-' : '') + groupes(e) + (d ? ',' + d : '');
}

export const euros = (x) => `${nombre(x)} €`;

// Quantité d'actions (fractions permises), sans zéros inutiles : 2 ; 0,5 ; 1,2345
export const quantite = (x, decimales) => nombre(x, decimales).replace(/,?0+$/, '');

export const pourcent = (x, decimales = 1) => `${x > 0 ? '+' : ''}${nombre(x * 100, decimales)} %`;

// Probabilité, sans signe
export const proba = (x) => `${nombre(x * 100, 0)} %`;

export const VOYANTS = {
  acheter: { pastille: '🟢', texte: 'Acheter' },
  conserver: { pastille: '⚪', texte: 'Conserver' },
  vendre: { pastille: '🔴', texte: 'Vendre' },
  pas_d_avis: { pastille: '⚫', texte: "Pas d'avis" },
};
