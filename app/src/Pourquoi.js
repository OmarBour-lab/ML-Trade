// Fenêtre « Pourquoi ? » : probabilités, fréquences de base et raisons SHAP du voyant.
import { Modal, Pressable, ScrollView, StyleSheet, Text, View } from 'react-native';

import { pourcent, proba, VOYANTS } from './format';

const CLASSES = ['vendre', 'conserver', 'acheter'];

export default function Pourquoi({ conseil, nom, bilan, fermer }) {
  if (!conseil) return null;
  const v = VOYANTS[conseil.voyant];
  return (
    <Modal transparent animationType="fade" onRequestClose={fermer}>
      <View style={styles.fond}>
        <View style={styles.boite}>
          <ScrollView>
            <Text style={styles.titre}>
              {nom} : {v.pastille} {v.texte}
            </Text>

            <Text style={styles.section}>Probabilités du modèle (à 5 jours)</Text>
            {CLASSES.map((k) => (
              <Text key={k} style={styles.ligne}>
                {VOYANTS[k].pastille} {VOYANTS[k].texte} : {proba(conseil.probabilites[k])}
                <Text style={styles.discret}>
                  {'  '}(habituellement {proba(conseil.frequences_de_base[k])})
                </Text>
              </Text>
            ))}
            <Text style={styles.discret}>
              Le voyant montre la classe qui dépasse le plus sa fréquence habituelle ; si l'écart
              est trop faible, il n'y a pas d'avis.
            </Text>

            <Text style={styles.section}>Raisons principales</Text>
            {conseil.raisons.map((r, i) => (
              <Text key={i} style={styles.ligne}>• {r}</Text>
            ))}

            <View style={styles.encadre}>
              <Text style={styles.encadreTexte}>
                Ce conseiller est un modèle d'IA à part : il a été entraîné sur l'historique réel
                des cours et ne connaît pas le générateur de prix du jeu. Comme un vrai conseiller
                financier, il peut se tromper.
              </Text>
              {bilan && (
                <Text style={styles.encadreTexte}>
                  Résultats modestes sur des données jamais vues ({bilan.periode.debut} →{' '}
                  {bilan.periode.fin}, frais inclus) : {pourcent(bilan.rendement_conseiller)} en
                  suivant ses avis, contre {pourcent(bilan.rendement_acheter_et_garder)} en achetant
                  et gardant les 12 actions.
                </Text>
              )}
              <Text style={styles.encadreTexte}>Simulation pédagogique : ce n'est pas un conseil financier.</Text>
            </View>
          </ScrollView>
          <Pressable style={styles.bouton} onPress={fermer}>
            <Text style={styles.boutonTexte}>Fermer</Text>
          </Pressable>
        </View>
      </View>
    </Modal>
  );
}

const styles = StyleSheet.create({
  fond: { flex: 1, backgroundColor: 'rgba(0,0,0,0.4)', justifyContent: 'center', padding: 16 },
  boite: { backgroundColor: '#fff', borderRadius: 12, padding: 16, maxHeight: '90%', maxWidth: 560, width: '100%', alignSelf: 'center' },
  titre: { fontSize: 18, fontWeight: 'bold', marginBottom: 8 },
  section: { fontWeight: 'bold', marginTop: 12, marginBottom: 4 },
  ligne: { marginVertical: 2 },
  discret: { color: '#666', fontSize: 12 },
  encadre: { backgroundColor: '#fff4e5', borderRadius: 8, padding: 10, marginTop: 14 },
  encadreTexte: { color: '#7a4a00', fontSize: 13, marginVertical: 2 },
  bouton: { backgroundColor: '#1f4e79', borderRadius: 8, padding: 10, marginTop: 12, alignItems: 'center' },
  boutonTexte: { color: '#fff', fontWeight: 'bold' },
});
