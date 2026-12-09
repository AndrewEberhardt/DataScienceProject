# Plan du notebook 6 après les remarques du professeur (09.12.2026)

Fil rouge demandé : d'abord l'histoire de la déforestation, puis pourquoi les prix (un moteur parmi d'autres),
ce qu'on trouve, et ce qui explique le reste. Graphiques choisis pour raconter l'histoire ; robustesse en annexe.
Limite : 3 000 mots hors annexe. Budget indicatif entre crochets. Le texte est à écrire par Andrew.

Figures dans le texte principal : 7 au maximum (marquées FIG). Tout le reste passe en annexe.

---

## 0. Titre, sous-titre, accroche [150 mots]
- Titre actuel gardé : "When crop prices rise, do tropical forests fall?"
- Accroche : 286 Mha de couvert arboré perdus en 25 ans dans 62 pays tropicaux (11,4 Mha par an, environ
  la surface du Honduras chaque année). Une étude de référence (Berman et al. 2023) attribue 35 % de cette perte
  aux prix agricoles mondiaux. Nous refaisons l'étude plus finement : le chiffre tombe à 16 % au plus.
- Réponse en une phrase dès le début (style Medium).

## 1. Les forêts tropicales disparaissent [350 mots] (NOUVELLE section, ouvre l'histoire)
- Combien : 286 Mha 2001-2025 dans l'échantillon, tendance par région (Amérique latine 46 %, Asie-Pacifique 29 %,
  Afrique 26 % de la perte ; pic récent en Afrique ?, à vérifier sur la figure).
- Où : quelques fronts (Amazonie, Cerrado, Bornéo/Sumatra, bassin du Congo).
- FIG 1 : `regional_loss_trends.png` (perte par région et par an), ou `sample_map.png` si la carte raconte mieux.
- Pourquoi c'est grave : carbone, biodiversité (2 phrases, une référence).
- Source des chiffres : notebook 1 et `grid_cells.csv.gz`.

## 2. Qu'est-ce qui pousse la déforestation, et pourquoi regarder les prix ? [350 mots]
(fusionne l'actuelle section 2 "What we already know" et la motivation)
- Les grands moteurs connus : expansion agricole (cultures, élevage), agriculture itinérante, exploitation
  forestière, feux, routes, politiques publiques et gouvernance (Curtis et al. 2018 ; Pendrill et al. 2019, 2022 ;
  Busch et Ferretti-Gallon 2017, 2023). A lire et vérifier avant de citer.
- Pourquoi les prix parmi tous ces moteurs : (1) ils se mesurent partout chaque année ; (2) le prix mondial
  n'est pas fixé par un agriculteur local, donc il est plus proche d'un choc extérieur ; (3) chaque cellule y est
  exposée différemment selon les cultures qu'elle peut porter (GAEZ), ce qui permet de comparer des cellules du
  même pays ; (4) il existe une étude de référence à répliquer (Berman et al. 2023 : 35 %).
- Question : les prix expliquent-ils vraiment un tiers de la déforestation tropicale ?

## 3. Quinze ans de chocs de prix [200 mots] (actuelle section 1, raccourcie)
- FIG 2 : prix des 4 cultures à risque (déjà dans le notebook, cellule "World prices of four forest-risk crops").
- Points : flambées 2008, 2011, 2021-2022, cacao 2024 (+121 % réel).

## 4. Données et méthode, en mots simples [350 mots] (actuelle section 3 + "Where the data can mislead")
- Hansen (satellite), GAEZ (sols et climat), Pink Sheet (prix). Cellules de 9 km, 2001-2025.
- L'indice de prix d'une cellule (exemple 50 % cacao, 30 % palmier, 20 % maïs).
- FIG 3 (optionnelle) : carte des poids des 4 cultures. A garder seulement si la place le permet, sinon annexe.
- Biais des données en 3 phrases (Hansen = couvert arboré pas forêt naturelle, plantations ; GAEZ = potentiel
  pas cultures réelles). Détails en annexe A.1.

## 5. Des prix plus élevés, plus de déforestation, mais moins que prévu [450 mots]
(cœur des résultats ; actuelle section 5 + l'échelle des contrôles de la section 4)
- L'échelle : design de Berman 0,99 → + contrôles de 2000 → province x année 0,37 (modèle principal).
  FIG 4 : `controls_ladder.png` (ou la version tableau si plus claire). Message : comparer des cellules de la
  même province divise l'effet par 3.
- Taille en mots : +10 % de prix ≈ +3,7 % de déforestation ≈ +0,4 Mha par an ; 16 % de la perte 2001-2025
  (46 Mha) au plus, contre 35 % chez Berman.
- FIG 5 : part de la perte due aux prix. ATTENTION remarque du professeur ("difference too wide") : à clarifier
  avec lui. Proposition en attendant : un seul chiffre principal (16 %) avec son intervalle, Berman en
  référence, la borne basse 5 % dans le texte ou en annexe.
- DML (le professeur l'a aimé, à garder dans le texte) : même quand des arbres de décision utilisent les
  contrôles librement, l'effet reste entre 0,24 et 0,36. Une phrase + le petit tableau, ou `dml.png` en annexe.

## 6. Où les prix comptent-ils ? Terres agricoles disponibles ou non [300 mots] (NOUVELLE, demande du professeur)
- Variable : part des terres cultivées de la province (GAEZ v4 / GLC-SHARE), coupée à la médiane (19,2 %) :
  LA1 = beaucoup de terres agricoles, LA0 = peu.
- FIG 6 : deux coefficients côte à côte (LA0, LA1) avec IC 95 %, différence et p-value sur la figure.
- Résultat asinh (PPML en cours) : LA0 0,27, LA1 0,62 ; différence 0,41 (SE 0,08 par bloc, p < 0,001 ; SE 0,18
  par pays, p = 0,02). L'inverse de l'hypothèse "terres disponibles = moins de pression sur la forêt".
- Lecture possible : là où l'agriculture est installée (routes, marchés, acheteurs), le prix mondial arrive
  jusqu'à l'agriculteur, et la forêt restante est fragmentée et facile à défricher ; dans les grandes forêts
  isolées le prix ne se transmet pas.
- Prudence : le lead t+2 est aussi plus fort en LA1 (0,79 contre 0,33 en LA0), donc la différence peut aussi
  refléter des tendances régionales plus fortes dans les zones agricoles. Le dire en une phrase.
- Région (Afrique plus faible, 0,23) en une phrase. Écarts-types complets : annexe A.5.

## 7. Peut-on parler de causalité ? [350 mots] (actuelle section 4, raccourcie)
- Ce qui tient : permutation (p = 0,004), tendances par cellule (signe positif), DML.
- Ce qui ne tient pas : le prix de t+2 "prédit" la déforestation autant que celui de t.
- FIG 7 : `leads_main.png`.
- Conclusion de la section : association robuste, pas un effet causal établi ; 16 % est un plafond.
- Cinelli-Hazlett et Oster en 2 phrases, détails en annexe.

## 8. Si ce n'est pas surtout les prix, qu'est-ce qui pousse la déforestation ? [350 mots] (NOUVELLE, demande du professeur)
- Nos propres indices : (1) les effets fixes province x année absorbent la moitié de l'effet de Berman : les
  chocs et politiques régionaux comptent plus que les prix ; (2) l'élevage : premier moteur dans DeDuCE (le
  Brésil fait 68 % de la déforestation liée au bétail), mais le prix mondial du bœuf n'arrive pas aux marchés
  locaux (ancienne section 7 sur le bœuf, condensée ici en 3-4 phrases) ; (3) le lead fort après 2013 laisse
  penser à des dynamiques de front, pas aux prix.
- Littérature (à lire et citer) : politiques au Brésil (PPCDAm, surveillance DETER, liste noire des
  municipalités, Assunção et al. 2015) et Soy Moratorium (Gibbs et al. 2015) : la déforestation amazonienne a
  baissé de 2004 à 2012 alors que les prix montaient ; gouvernance, droits fonciers, routes, feux, demande
  intérieure et population.
- Message : les prix sont un moteur réel mais secondaire ; les politiques publiques et la gouvernance locale
  pèsent davantage.

## 9. Limites et conclusion [300 mots] (actuelles sections 8 et 9 fusionnées)
- Limites en liste courte : leads, GAEZ = potentiel, Hansen = couvert arboré, carte des cultures vers 2010
  pour l'hétérogénéité, prix mondiaux pas locaux.
- Conclusion : ce qu'on a appris en 3 phrases ; ce que ça implique pour la politique (agir sur la gouvernance
  et les fronts plutôt que compter sur les prix).

Total indicatif : environ 3 000 mots.

---

## Annexe
- A.1 Données (actuel) + nouvelle source GLC-SHARE.
- A.2 Modèle (actuel) : équation, PPML vs asinh, pourquoi pas log(y + c) (tableau).
- A.3 Réplication de Berman (actuelle section 6 déplacée ici, avec sa figure).
- A.4 Toutes les estimations et l'inférence (actuel A.3 + A.4) : échelle complète asinh et PPML, permutation
  (`permutation_main.png`), Cinelli-Hazlett, Oster, DML (`dml.png`), forme de l'effet.
- A.5 Hétérogénéité, NOUVEAU : tableau LA0 / LA1 / différence avec SE (bloc et pays), asinh et PPML, leads par
  groupe ; région, période, couverture forestière.
- A.6 Bœuf : toutes les estimations (actuel A.5), la figure bœuf déplacée ici.
- A.7 Usage de l'IA (actuel A.6) : mentionner aussi le plan de ce document et les scripts d'hétérogénéité.
- A.8 Reproductibilité (actuel A.7) : ajouter `build_cropland.py`, `heterogeneity_land.py`,
  `province_cropland.csv`, `heterogeneity_land_9km.csv`.
- A.9 Tout le code (actuel A.8, régénéré par `scripts/build_appendix.py`).

## Ce qui change par rapport au notebook actuel
| Actuel | Nouveau |
|---|---|
| 1. Chocs de prix | 3 (raccourci) |
| 2. Ce qu'on sait | 2 (réorienté : moteurs de la déforestation, puis pourquoi les prix) |
| 3. Données | 4 |
| 4. Causalité | échelle → 5 ; leads et checks → 7 |
| 5. Taille | 5 |
| 6. Réplication | annexe A.3 |
| 7. Bœuf | 8 (3-4 phrases) + annexe A.6 |
| 8. Limites, 9. Conclusion | 9 |
| (rien) | 1. Déforestation, 6. Hétérogénéité LA, 8. Autres moteurs |

## Ce que je fais (code), toi le texte
1. Figure LA0 / LA1 et tableau A.5 (après le PPML).
2. Réorganiser les cellules du notebook 6 selon ce plan, avec des placeholders "To write (Andrew)" mis à jour.
3. Figure de la section 5 resserrée, selon la réponse du professeur.
4. Vérifier la figure de la section 1 (perte par région) et la refaire au même style si besoin.

## A NE PAS OUBLIER avant de rendre (ajouté le 09.12.2026)
- [ ] Section 4, deuxième figure (part de la perte due aux prix) : le professeur a dit "the difference ... was too wide".
      Lui demander s'il parle de l'intervalle 8-24 % ou de l'écart 5 % / 16 % / un tiers (Berman). Selon la réponse :
      montrer l'intervalle autrement, ou simplifier la figure à 3 barres (Berman 36 %, principal 16 %, plancher 5 %).
- [ ] Section 4, échelle des contrôles : l'étape 3 remonte (0,64 -> 0,72). Pas de commentaire dans le texte principal ;
      une phrase en annexe A.4 si besoin.
- [ ] A.7 : dire que Claude a proposé des exemples de texte (sous-titre, accroche, sections) que l'équipe a reformulés.
- [ ] Partout : "one third" pour Berman et al. (article publié), 35 % seulement en citant le working paper.
- [ ] EN DERNIER, quand le texte est fini : pousser, ouvrir le notebook 6 dans Jupyter, "Restart & Run All", enregistrer,
      vérifier que les 8 figures et le tableau 1 sont là (les sorties des cellules modifiées sont vides dans la version
      commitée), commiter, pousser, puis rendre CE fichier sur Moodle (18 décembre, 16:00).
- [ ] Légendes des figures 1 à 8 et du tableau 1 : écrites par Claude (descriptives), à relire ou reformuler.
