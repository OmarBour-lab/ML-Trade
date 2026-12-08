// Graphique de l'évolution des cours (base 100 au jour 0) et choix des actions affichées.
// La sélection filtre aussi la liste d'achat et de vente (App.js).
import { useState } from 'react';
import { Pressable, StyleSheet, Text, View } from 'react-native';
import Svg, { Line, Polyline, Text as TexteSvg } from 'react-native-svg';

import * as L from './logique';
import { nombre } from './format';

const COULEURS = ['#1f77b4', '#ff7f0e', '#2ca02c', '#d62728', '#9467bd', '#8c564b',
  '#e377c2', '#17becf', '#bcbd22', '#393b79', '#ad494a', '#637939'];
const HAUTEUR = 220;
const MARGE = { gauche: 34, droite: 8, haut: 10, bas: 6 };

export default function Graphique({ partie, changerSelection }) {
  const [largeur, setLargeur] = useState(0);
  const couleur = (t) => COULEURS[partie.actions.indexOf(t) % COULEURS.length];
  const choisies = partie.selection;

  // Toutes affichées : toucher une action ne garde qu'elle ; ensuite, chaque touche l'ajoute ou la retire.
  function basculer(t) {
    const toutes = choisies.length === partie.actions.length;
    const nouvelle = toutes ? [t] : choisies.includes(t) ? choisies.filter((x) => x !== t) : [...choisies, t];
    if (nouvelle.length > 0) changerSelection(partie.actions.filter((x) => nouvelle.includes(x)));
  }

  const series = L.courbes(partie, [partie.indice, ...choisies]);
  const n = series[partie.indice].length;
  const valeurs = Object.values(series).flat();
  const bas = Math.min(...valeurs);
  const haut = Math.max(...valeurs);
  const marge = (haut - bas) * 0.05 || 1;
  const [ymin, ymax] = [bas - marge, haut + marge];
  const w = Math.max(largeur - MARGE.gauche - MARGE.droite, 1);
  const h = HAUTEUR - MARGE.haut - MARGE.bas;
  const x = (i) => MARGE.gauche + (n > 1 ? (i / (n - 1)) * w : 0);
  const y = (v) => MARGE.haut + ((ymax - v) / (ymax - ymin)) * h;
  const points = (s) => s.map((v, i) => `${x(i).toFixed(1)},${y(v).toFixed(1)}`).join(' ');
  const x0 = x(partie.debutGraphique);

  return (
    <View style={styles.carte}>
      <Text style={styles.titre}>Évolution des cours (base 100 au jour 0)</Text>
      <View onLayout={(e) => setLargeur(e.nativeEvent.layout.width)}>
        {largeur > 0 && (
          <Svg width={largeur} height={HAUTEUR}>
            {[ymin, 100, ymax].filter((v) => v >= ymin && v <= ymax).map((v) => (
              <TexteSvg key={v} x={MARGE.gauche - 4} y={y(v) + 4} fontSize="10" fill="#666" textAnchor="end">
                {nombre(v, 0)}
              </TexteSvg>
            ))}
            <Line x1={MARGE.gauche} x2={MARGE.gauche + w} y1={y(100)} y2={y(100)} stroke="#ccc" strokeWidth="1" />
            <Line x1={x0} x2={x0} y1={MARGE.haut} y2={MARGE.haut + h} stroke="#999" strokeDasharray="4,3" />
            <Polyline points={points(series[partie.indice])} fill="none" stroke="#888" strokeWidth="1.5" strokeDasharray="5,3" />
            {choisies.map((t) => (
              <Polyline key={t} points={points(series[t])} fill="none" stroke={couleur(t)} strokeWidth="2" />
            ))}
          </Svg>
        )}
      </View>
      <Text style={styles.discret}>
        Trait vertical : début de la partie. À gauche, les {partie.debutGraphique + 1} derniers cours réels
        (jusqu'au jour 0) ; à droite, les prix simulés jusqu'au jour {partie.jour}. Pointillés gris :{' '}
        {partie.noms[partie.indice]}. Touchez une action pour ne garder qu'elle, puis d'autres pour les ajouter ou les retirer (graphique et
        liste) ; « Toutes » les réaffiche.
      </Text>
      <View style={styles.puces}>
        <Pressable
          style={[styles.puce, choisies.length === partie.actions.length && styles.puceActive]}
          onPress={() => changerSelection([...partie.actions])}
          accessibilityRole="button"
        >
          <Text style={styles.puceTexte}>Toutes</Text>
        </Pressable>
        {partie.actions.map((t) => {
          const active = choisies.includes(t);
          return (
            <Pressable
              key={t}
              style={[styles.puce, active ? { borderColor: couleur(t), backgroundColor: '#fff' } : styles.puceInactive]}
              onPress={() => basculer(t)}
              accessibilityRole="checkbox"
              accessibilityState={{ checked: active }}
              accessibilityLabel={partie.noms[t]}
            >
              <View style={[styles.pastille, { backgroundColor: active ? couleur(t) : '#ccc' }]} />
              <Text style={[styles.puceTexte, !active && styles.texteInactif]}>{partie.noms[t]}</Text>
            </Pressable>
          );
        })}
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  carte: { backgroundColor: '#fff', borderRadius: 10, padding: 10, marginVertical: 5, gap: 4 },
  titre: { fontWeight: 'bold' },
  discret: { color: '#666', fontSize: 12 },
  puces: { flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginTop: 4 },
  puce: { flexDirection: 'row', alignItems: 'center', gap: 4, borderWidth: 2, borderColor: '#1f4e79', borderRadius: 14, paddingHorizontal: 8, paddingVertical: 3 },
  puceActive: { backgroundColor: '#e8f0f8' },
  puceInactive: { borderColor: '#ddd', backgroundColor: '#f4f4f4' },
  pastille: { width: 10, height: 10, borderRadius: 5 },
  puceTexte: { fontSize: 12 },
  texteInactif: { color: '#999' },
});
