// Appels à l'API FastAPI (sans état). L'adresse est déduite du serveur Expo :
// localhost sur le web, IP du PC sur le téléphone (Expo Go), port lu dans app.json.
import Constants from 'expo-constants';
import { Platform } from 'react-native';

function adresseApi() {
  const port = Constants.expoConfig?.extra?.portApi;
  const hote =
    Platform.OS === 'web'
      ? window.location.hostname
      : (Constants.expoConfig?.hostUri ?? 'localhost').split(':')[0];
  return `http://${hote}:${port}`;
}

async function appeler(chemin, corps) {
  let reponse;
  try {
    reponse = await fetch(adresseApi() + chemin, corps === undefined ? {} : {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(corps),
    });
  } catch {
    throw new Error(`API injoignable (${adresseApi()}). Est-elle lancée ?`);
  }
  const donnees = await reponse.json();
  if (!reponse.ok) {
    // messages de l'API déjà en français (validation, limitation de débit)
    const details = (donnees.erreurs ?? []).map((e) => `${e.champ} : ${e.message}`).join(' ; ');
    throw new Error(details ? `${donnees.detail} (${details})` : donnees.detail);
  }
  return donnees;
}

export const lireActions = () => appeler('/actions');
export const demanderConseil = (prix) => appeler('/conseil', prix);
export const simuler = (prix, graine, jour, nbJours) =>
  appeler('/simuler', { ...prix, graine, jour, nb_jours: nbJours });
