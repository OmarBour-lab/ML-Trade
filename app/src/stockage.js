// Sauvegarde de la partie en cours sur l'appareil (AsyncStorage ; localStorage sur le web).
import AsyncStorage from '@react-native-async-storage/async-storage';

const CLE = 'partie';

export async function chargerPartie() {
  const texte = await AsyncStorage.getItem(CLE);
  return texte ? JSON.parse(texte) : null;
}

export const sauverPartie = (partie) => AsyncStorage.setItem(CLE, JSON.stringify(partie));

export const effacerPartie = () => AsyncStorage.removeItem(CLE);
