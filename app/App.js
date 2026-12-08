// Simulateur de bourse : écran unique (actions et voyants, portefeuille, fin de partie).
import { StatusBar } from 'expo-status-bar';
import { useEffect, useRef, useState } from 'react';
import { ActivityIndicator, Platform, Pressable, ScrollView, StyleSheet, Text, TextInput, View } from 'react-native';

import { demanderConseil, lireActions, simuler } from './src/api';
import { euros, nombre, pourcent, quantite, VOYANTS } from './src/format';
import Graphique from './src/Graphique';
import * as L from './src/logique';
import Pourquoi from './src/Pourquoi';
import { chargerPartie, effacerPartie, sauverPartie } from './src/stockage';

// Avis du conseiller sur les cours de la partie, `retrait` jours avant le dernier.
// Un jour multiple de l'horizon, le conseiller virtuel suit ses avis (règles du backtest).
async function conseiller(partie, retrait, jour) {
  const prix = L.prixPourConseil(partie, retrait);
  const reponse = await demanderConseil(prix);
  let p = partie;
  if (!L.memesVersions(p.versionModeles, reponse.version_modeles)) p = { ...p, alerteVersion: true };
  if (jour % p.jeu.horizon === 0) {
    const prixDuJour = Object.fromEntries(p.actions.map((t) => [t, prix.actions[t][prix.actions[t].length - 1]]));
    p = L.deciderConseiller(p, reponse.conseils, prixDuJour);
  }
  return { partie: p, conseils: Object.fromEntries(reponse.conseils.map((c) => [c.action, c])) };
}

async function demarrer() {
  const depart = await lireActions();
  const p = L.nouvellePartie(depart, Math.floor(Math.random() * 2 ** 31));
  const r = await conseiller(p, 0, 0);
  return { ...r.partie, conseils: r.conseils };
}

// Avance de `nbJours` jours : appels à /simuler de 5 puis 1 jour (mêmes prix que jour par jour).
async function avancer(partie, nbJours) {
  const arrivee = partie.jour + nbJours;
  let p = partie;
  for (const pas of L.decouperAvance(nbJours)) {
    const avant = p.jour;
    const sim = await simuler(L.prixPourConseil(p), p.graine, p.jour, pas);
    p = L.ajouterPrix(p, sim);
    if (!L.memesVersions(p.versionModeles, sim.version_modeles)) p = { ...p, alerteVersion: true };
    // jours de décision du conseiller franchis (le dernier jour est traité après la boucle)
    for (const d of L.joursDeDecision(avant, p.jour, p.jeu.horizon)) {
      if (d < arrivee) p = (await conseiller(p, p.jour - d, d)).partie;
    }
  }
  const r = await conseiller(p, 0, p.jour);
  return { ...r.partie, conseils: r.conseils };
}

export default function App() {
  const [partie, setPartie] = useState(null);
  const [occupe, setOccupe] = useState(true);
  const [erreur, setErreur] = useState(null);
  const [quantites, setQuantites] = useState({});
  const [pourquoi, setPourquoi] = useState(null);
  const [joursX, setJoursX] = useState('');
  const defilement = useRef(null);

  function maj(p) {
    setPartie(p);
    sauverPartie(p);
  }

  async function executer(action) {
    setOccupe(true);
    setErreur(null);
    try {
      maj(await action());
    } catch (e) {
      setErreur(e.message);
    } finally {
      setOccupe(false);
    }
  }

  useEffect(() => {
    executer(async () => {
      const sauvee = await chargerPartie();
      // une partie sauvegardée avant l'ajout du graphique n'a pas d'historique : on en recommence une
      return sauvee?.historique ? sauvee : demarrer();
    });
  }, []);

  function avancerDeX() {
    const x = Number(joursX);
    const message = L.verifierAvance(partie, x);
    if (message) return setErreur(message);
    avancerPuisRemonter(x);
  }

  // après une avance, retour en haut de la page pour voir le portefeuille et le graphique mis à jour
  function avancerPuisRemonter(nbJours) {
    executer(() => avancer(partie, nbJours)).then(() => defilement.current?.scrollTo({ y: 0, animated: true }));
  }

  function operer(t, sens, quantite = L.lireQuantite(quantites[t] ?? '')) {
    const r = L.operer(partie, t, sens, quantite);
    if (r.erreur) return setErreur(r.erreur);
    setErreur(null);
    setQuantites({ ...quantites, [t]: '' });
    maj(r.partie);
  }

  async function nouvellePartie() {
    await effacerPartie();
    setPartie(null);
    executer(demarrer);
  }

  if (!partie) {
    return (
      <View style={[styles.ecran, styles.centre]}>
        {occupe ? <ActivityIndicator size="large" /> : <Text style={styles.erreur}>{erreur}</Text>}
        {!occupe && <Bouton texte="Réessayer" onPress={() => executer(demarrer)} />}
      </View>
    );
  }

  const v = L.valeurs(partie);
  const capital = partie.jeu.capital;
  const indice = partie.indice;

  return (
    <View style={styles.ecran}>
      <StatusBar style="dark" />
      <ScrollView ref={defilement} contentContainerStyle={styles.contenu}>
        <Text style={styles.titre}>Simulateur de bourse</Text>
        <Text style={styles.avertissement}>⚠ Simulation pédagogique : ce n'est pas un conseil financier.</Text>
        <Text style={styles.discret}>
          Jour {partie.jour} · départ sur les cours réels du {partie.dateDepart}, les jours suivants
          sont inventés par un modèle d'IA (graine {partie.graine})
        </Text>
        {partie.alerteVersion && (
          <Text style={styles.erreur}>
            Les modèles de l'API ont changé depuis le début de la partie : les résultats mélangent deux versions.
          </Text>
        )}

        <View style={[styles.carte, styles.rangee]}>
          <View style={styles.flex}>
            <Text style={styles.gras}>
              {partie.noms[indice]} : {nombre(L.dernierPrix(partie, indice))}{' '}
              <Variation x={L.variationDuJour(partie, indice)} />
            </Text>
            <Text style={styles.gras}>
              Valeur du portefeuille : {euros(v.joueur)} ({pourcent(v.joueur / capital - 1)})
            </Text>
            <Text style={styles.discret}>Frais : {nombre(partie.jeu.frais * 100, 1)} % par opération</Text>
          </View>
          <View style={styles.liquidites}>
            <Text style={styles.liquiditesTitre}>Liquidités</Text>
            <Text style={styles.liquiditesMontant}>{euros(partie.joueur.liquide)}</Text>
          </View>
        </View>

        {!partie.finie && (
          <Graphique partie={partie} changerSelection={(selection) => maj({ ...partie, selection })} />
        )}

        <Text style={styles.note}>
          Voyants du conseiller IA (avis à {partie.jeu.horizon} jours) : 🟢 acheter · ⚪ conserver · 🔴
          vendre · ⚫ pas d'avis. C'est un modèle à part, entraîné sur l'historique réel : comme un vrai
          conseiller, il peut se tromper.
        </Text>

        {erreur && <Text style={styles.erreur}>{erreur}</Text>}

        {partie.finie ? (
          <Fin partie={partie} nouvellePartie={nouvellePartie} occupe={occupe} />
        ) : (
          <>
            {partie.selection.map((t) => {
              const c = partie.conseils[t];
              const voyant = c ? VOYANTS[c.voyant] : null;
              const revente = L.resultatRevente(partie, t);
              return (
                <View key={t} style={styles.carte}>
                  <View style={styles.rangee}>
                    <Text style={[styles.gras, styles.flex]}>
                      {partie.noms[t]} <Text style={styles.discret}>{t}</Text>
                    </Text>
                    <Text style={styles.gras}>{euros(L.dernierPrix(partie, t))} </Text>
                    <Variation x={L.variationDuJour(partie, t)} />
                  </View>
                  <View style={styles.rangee}>
                    <Text style={styles.flex}>
                      {voyant ? `${voyant.pastille} ${voyant.texte}` : '…'}
                    </Text>
                    {c && <Bouton petit texte="Pourquoi ?" onPress={() => setPourquoi(t)} />}
                  </View>
                  {revente && (
                    <View style={[styles.revente, revente.gain >= 0 ? styles.reventeGain : styles.reventePerte]}>
                      <Text style={styles.discret}>Dépensé pour ces actions : {euros(revente.cout)}</Text>
                      <Text style={[styles.gras, { color: revente.gain >= 0 ? '#1a7f37' : '#c62828' }]}>
                        Si vous revendez maintenant : {revente.gain >= 0 ? 'gain' : 'perte'} de{' '}
                        {euros(Math.abs(revente.gain))} ({pourcent(revente.taux, 2)}), frais compris
                      </Text>
                    </View>
                  )}
                  <View style={styles.rangee}>
                    <Text style={styles.flex}>
                      Détenues : {quantite(partie.joueur.quantites[t], partie.jeu.decimales_quantite)}
                    </Text>
                    <TextInput
                      style={styles.saisie}
                      keyboardType="decimal-pad"
                      placeholder="ex. 0,5"
                      value={quantites[t] ?? ''}
                      onChangeText={(x) => setQuantites({ ...quantites, [t]: x })}
                      accessibilityLabel={`Quantité ${partie.noms[t]}`}
                    />
                    <Bouton
                      petit
                      clair
                      texte="Max"
                      onPress={() => setQuantites({
                        ...quantites,
                        [t]: quantite(L.quantiteMaxAchat(partie, t), partie.jeu.decimales_quantite),
                      })}
                      desactive={occupe}
                    />
                    <Bouton petit texte="Acheter" onPress={() => operer(t, L.ACHETER)} desactive={occupe} />
                    <Bouton petit texte="Vendre" onPress={() => operer(t, L.VENDRE)} desactive={occupe} />
                    {partie.joueur.quantites[t] > 0 && (
                      <Bouton
                        petit
                        clair
                        texte="Tout vendre"
                        onPress={() => operer(t, L.VENDRE, partie.joueur.quantites[t])}
                        desactive={occupe}
                      />
                    )}
                  </View>
                </View>
              );
            })}
            <View style={styles.rangee}>
              <Bouton texte="Avancer d'1 jour" onPress={() => avancerPuisRemonter(1)} desactive={occupe} />
              <Bouton texte="Avancer de 5 jours" onPress={() => avancerPuisRemonter(5)} desactive={occupe} />
            </View>
            <View style={styles.rangee}>
              <TextInput
                style={styles.saisie}
                keyboardType="number-pad"
                placeholder={`1 à ${partie.jeu.avance_max}`}
                value={joursX}
                onChangeText={setJoursX}
                accessibilityLabel="Nombre de jours"
              />
              <Bouton texte="Avancer de X jours" onPress={avancerDeX} desactive={occupe} />
            </View>
            <Bouton
              texte="Terminer la partie"
              onPress={() => {
                setErreur(null);
                maj({ ...partie, finie: true });
              }}
              desactive={occupe}
            />
            {occupe && <ActivityIndicator style={{ marginTop: 8 }} />}
          </>
        )}
      </ScrollView>
      <Pourquoi
        conseil={pourquoi ? partie.conseils[pourquoi] : null}
        nom={pourquoi ? partie.noms[pourquoi] : ''}
        bilan={partie.bilan}
        fermer={() => setPourquoi(null)}
      />
    </View>
  );
}

function Fin({ partie, nouvellePartie, occupe }) {
  const lignes = L.comparaison(partie);
  return (
    <View style={styles.carte}>
      <Text style={styles.titre}>Fin de partie (jour {partie.jour})</Text>
      {lignes.map((l) => (
        <View key={l.nom} style={styles.rangee}>
          <Text style={[styles.gras, styles.flex]}>{l.nom}</Text>
          <Text>{euros(l.valeur)} </Text>
          <Variation x={l.rendement} />
        </View>
      ))}
      <Text style={styles.discret}>
        Frais inclus : vous avez payé {euros(partie.joueur.fraisPayes)} sur {partie.operations.length}{' '}
        opération(s). Le conseiller suit ses avis tous les {partie.jeu.horizon} jours sur 12 parts
        égales ; « acheter et garder » achète les 12 actions au départ. Les positions sont évaluées au
        dernier cours.
      </Text>
      <Text style={styles.discret}>
        Les prix de la partie sont inventés par un modèle : sur ces prix, le conseiller a peu ou pas
        d'avantage, et le résultat dépend en partie du hasard du générateur.
      </Text>
      <Bouton texte="Nouvelle partie" onPress={nouvellePartie} desactive={occupe} />
    </View>
  );
}

function Variation({ x }) {
  return <Text style={{ color: x > 0 ? '#1a7f37' : x < 0 ? '#c62828' : '#555' }}>{pourcent(x, 2)}</Text>;
}

function Bouton({ texte, onPress, desactive, petit, clair }) {
  return (
    <Pressable
      onPress={onPress}
      disabled={desactive}
      accessibilityRole="button"
      style={[styles.bouton, petit && styles.boutonPetit, clair && styles.boutonClair, desactive && styles.desactive]}
    >
      <Text style={[styles.boutonTexte, clair && styles.boutonClairTexte]}>{texte}</Text>
    </Pressable>
  );
}

const styles = StyleSheet.create({
  ecran: { flex: 1, backgroundColor: '#f4f6f8', paddingTop: Platform.OS === 'web' ? 0 : 40 },
  centre: { justifyContent: 'center', alignItems: 'center', padding: 16 },
  contenu: { padding: 12, maxWidth: 720, width: '100%', alignSelf: 'center' },
  titre: { fontSize: 22, fontWeight: 'bold', marginBottom: 4 },
  avertissement: { backgroundColor: '#fff4e5', color: '#7a4a00', padding: 8, borderRadius: 6, marginVertical: 4 },
  note: { color: '#444', fontSize: 13, marginVertical: 6 },
  discret: { color: '#666', fontSize: 12 },
  erreur: { backgroundColor: '#fdecea', color: '#c62828', padding: 8, borderRadius: 6, marginVertical: 4 },
  carte: { backgroundColor: '#fff', borderRadius: 10, padding: 10, marginVertical: 5, gap: 4 },
  rangee: { flexDirection: 'row', alignItems: 'center', gap: 6, flexWrap: 'wrap' },
  flex: { flex: 1 },
  gras: { fontWeight: 'bold' },
  saisie: { borderWidth: 1, borderColor: '#bbb', borderRadius: 6, paddingHorizontal: 6, paddingVertical: 4, width: 80, backgroundColor: '#fff' },
  bouton: { backgroundColor: '#1f4e79', borderRadius: 8, paddingVertical: 10, paddingHorizontal: 14, marginVertical: 4, alignItems: 'center' },
  boutonPetit: { paddingVertical: 5, paddingHorizontal: 9, marginVertical: 0 },
  desactive: { opacity: 0.4 },
  boutonTexte: { color: '#fff', fontWeight: 'bold' },
  boutonClair: { backgroundColor: '#e8f0f8' },
  revente: { borderRadius: 6, padding: 6 },
  reventeGain: { backgroundColor: '#e8f5e9' },
  reventePerte: { backgroundColor: '#fdecea' },
  boutonClairTexte: { color: '#1f4e79' },
  liquidites: { alignItems: 'flex-end', backgroundColor: '#e8f5e9', borderRadius: 8, padding: 8 },
  liquiditesTitre: { color: '#1a5e20', fontSize: 12, fontWeight: 'bold' },
  liquiditesMontant: { color: '#1a5e20', fontSize: 20, fontWeight: 'bold' },
});
