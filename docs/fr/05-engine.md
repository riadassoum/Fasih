# Le moteur, et comment les voix parlent

## RHVoice et les modifications de Fasih

Fasih est bâti sur RHVoice (d'Olga Yakovleva et de ses contributeurs, LGPL) au commit indiqué dans `engine/RHVOICE_BASE_COMMIT`, avec ces modifications :

- **Le vocodeur WORLD** (de Masanori Morise, BSD), dans `engine/rhvoice-world-vocoder.patch` avec ses sources dans `engine/world`. Il sert aux voix dont le format d'étiquettes contient `WORLD`. Il génère le bruit du souffle impulsion par impulsion, comme dans une vraie voix.
- **Le post-filtre du spectre de modulation** : quand une voix a un fichier `ms_gain.txt` à côté de son `voice.data`, les trajectoires des coefficients du spectre sont filtrées dans le domaine des fréquences de modulation avec ces gains ; la voix retrouve ainsi une partie de son mouvement naturel. `tools/ms_estimate.py` les mesure à partir des enregistrements de la voix.
- **Caractéristiques des langues** (`rhvoice-language-features.patch`) : toute propriété phonétique d'une langue faite uniquement de données peut être interrogée dans les étiquettes.
- **Passer les mots imprononçables** (`engine/rhvoice-skip-bad-words.patch`, depuis la version 2.0) : un mot que les règles ne savent ni découper ni prononcer est omis, au lieu de rendre muette toute la phrase.
- **Voix bilingues** (`rhvoice-bilingual.patch`) : une langue qui a un dossier `en/` lit les mots latins avec son dictionnaire anglais.
- **Intonation des questions et des exclamations** (`rhvoice-question-intonation.patch` et les règles de `lang/pitch-mod-ar.tree`) : les questions montent à la fin dans toutes les voix compactes, les exclamations ont leur propre mélodie depuis la version 3.1, et les voix compactes en anglais américain font de même.
- **Mots composés** (`rhvoice-compounds.patch`) : l'allemand et le norvégien lisent un mot absent du lexique à partir de ses parties.
- **Vitesse** (`rhvoice-fast-vocoder.patch` et `rhvoice-fast-labels.patch`) : le même résultat en moins de temps.
- **Portabilité** (`rhvoice-portability.patch`) : pour les compilateurs récents.
- **Le moteur de sélection d'unités des voix premium** (`unit/src`), avec les bibliothèques sonic (pour changer le débit et la hauteur) et Opus (pour compresser les enregistrements) dans le cœur.

`unit/build_engine.sh` applique tout cela à une copie de RHVoice et la compile (voir [Construire](07-building.md)).

## Voix compactes : HTS et WORLD

Une voix compacte est un ensemble d'arbres de décision statistiques. Pour chaque état de chaque son dans son contexte, les arbres donnent la durée, la hauteur, 40 coefficients du spectre de la voix (mel-cepstre) et la quantité de souffle dans sept bandes de fréquences. Au moment de parler :

1. La langue transforme le texte en étiquettes à contexte complet.
2. Les arbres choisissent pour chaque état une distribution statistique, d'où sont générées des trajectoires lisses du spectre, de la hauteur et du souffle.
3. La « mise à l'échelle de la variance » éloigne le spectre de la moyenne d'une quantité mesurée pour chaque coefficient, contre le son étouffé dont souffrent les voix HMM. Le volume lui-même est laissé tel quel.
4. Le vocodeur WORLD fabrique l'onde à partir de ces trajectoires.

Le fichier de voix `voice.data` est écrit par `scripts/train.py write` à partir des résultats de l'entraînement, et des variables d'environnement règlent la vitesse, le volume, le filtre de timbre, le lam emphatique du nom d'Allah et d'autres corrections (les valeurs utilisées pour chaque voix sont dans `tools/VOICE-SETTINGS.md`). Les voix fournies et téléchargées ont des variantes stockées comme de petits correctifs du fichier de base (`addon_src/mkpatch.py`) :

- `b6`, `b12` et `b20` : un souffle plus bas de 6, 12 et 20 dB (le paramètre Souffle).
- `repair` : la correction des consonnes.
- `sharp` : l'accentuation, seulement avec `FASIH_SHARP=1`.

## Voix premium : la sélection d'unités

Une voix premium parle avec des morceaux d'enregistrements réels, dans la même famille que Vocalizer et Acapela. Chaque son du corpus est coupé en deux moitiés (demi-phones), et pour chaque phrase une recherche de Viterbi choisit la suite de moitiés qui convient le mieux au contexte (le coût cible) et s'assemble le plus en douceur (le coût de raccord). Les morceaux qui étaient voisins dans un enregistrement s'assemblent gratuitement ; des syllabes et des mots entiers viennent donc souvent d'un seul enregistrement.

### Comment une phrase est dite

1. RHVoice transforme le texte en étiquettes à contexte complet, exactement comme pour les voix compactes.
2. `select_units` (dans `unit/src/us_core.cpp`) trouve des candidats pour chaque demi-phone : des unités du même son avec un voisin identique, notées selon leur contexte (les voisins à deux sons de distance, l'accent, la position dans la syllabe, le mot et le groupe, la question et l'exclamation). La recherche est hybride : des arbres de régression entraînés sur les unités de la voix elle-même prédisent la durée, la hauteur et le spectre de chaque demi-phone, et les candidats sont notés selon leur proximité avec ces prédictions. Chaque unité a aussi un coût de qualité (sa distance à ce que prédit son contexte, et une vérification acoustique que la voyelle ressemble vraiment à son étiquette) ; les allongements théâtraux, les erreurs de lecture et les erreurs d'alignement sont donc évités. Quand le voisin d'une unité dans l'enregistrement diffère du voisin de la cible, le coût dépend de la différence de couleur qu'ils donnent au son (`phonesim.txt`), avec le plus grand poids sur la propagation de l'emphase de ص ض ط ظ.
3. `concatenate` assemble les morceaux choisis. Pour un raccord à l'intérieur d'un son, il essaie d'abord les deux côtés jusqu'à 12 millièmes de seconde dans chaque sens et prend le point où les spectres sont les plus proches ; il cherche ensuite dans ±5 millièmes la meilleure correspondance de l'onde, et fond les deux côtés sur 20 millièmes à l'intérieur d'un son et 8 entre deux sons. Quand la hauteur diffère des deux côtés, ils sont infléchis l'un vers l'autre sur 45 millièmes par TD-PSOLA, à l'aide des marques de hauteur stockées avec la voix. Les raccords à l'intérieur d'un son sont adoucis par un glissement progressif de l'enveloppe du spectre.
4. Les pauses coupent la recherche, et un groupe long est aussi coupé là où commence l'occlusion d'une consonne occlusive : un premier morceau court, puis de plus longs, chacun choisi en regardant ce qui le suit et en continuant depuis la dernière unité prononcée. C'est pourquoi la parole commence vite. À l'intérieur d'une occlusive (l'occlusion, puis l'explosion), le moteur n'assemble pas deux enregistrements ; la lettre n'est donc jamais doublée ni perdue.
5. Le débit et la hauteur sont changés par la bibliothèque sonic, et le débit accéléré fonctionne comme dans le reste de Fasih. Chaque voix a son propre facteur de vitesse dans `weights.txt`, qui lui donne la vitesse des voix compactes, et un filtre de timbre dans `eq.txt` qui rapproche son timbre général du leur.
6. Depuis la version 3.1, la hauteur est mesurée de nouveau à partir des enregistrements au chargement de la voix, car ce que stockaient les paquets n'était pas assez précis. Un groupe se termine là où finit son dernier son ; on n'entend donc après lui ni la respiration de l'enregistrement ni un grésillement, et une lettre lue seule n'est pas précipitée.
7. Si le réseau de la voix est activé dans Réseaux des voix, deux petits réseaux qui ont appris à partir des enregistrements de la voix jugent le naturel de chaque raccord, et ce jugement s'ajoute au coût de raccord.

### Les fichiers d'une voix premium

| Fichier | Contenu |
|---|---|
| `voice.info` | Le nom, la langue et le genre (`format=3`) |
| `units.bin` | Les unités : son, enregistrement, position, contexte et caractéristiques de raccord |
| `audio.opa` | Les enregistrements compressés avec Opus à 48 kbit/s (mode CELT), chaque enregistrement étant un flux indépendant avec une table de trames pour l'accès direct |
| `marks.bin` | Les marques de hauteur de chaque enregistrement |
| `layout.txt`, `context.txt`, `phones.txt` | Comment lire les étiquettes de RHVoice, et le vocabulaire du contexte |
| `models.bin` | Les arbres de durée, de hauteur et de spectre pour le coût hybride |
| `phonesim.txt` | Les coûts de substitution phonétique entre les sons du contexte |
| `weights.txt` | Poids de coût facultatifs (`max_cands`, `rate`, `level_db`...) |
| `eq.txt` | Le filtre de timbre (les filtres biquadratiques de RHVoice) |
| `join.fasihnet` | Le réseau de raccord, une fois que la voix l'a appris sur l'ordinateur de l'utilisateur (absent du paquet) |

### La taille, sans perte audible

- `unit/compact_voice.py`, la dernière étape de l'entraînement, stocke une seule fois chaque limite entre deux unités voisines (99 % des limites d'unités sont partagées), et la table des trames audio avec des tailles sur 16 bits, sans aucun changement du son obtenu.
- `unit/prune_voice.sh` marque comme supprimées les unités que la voix ne choisit jamais (et qui ne sont pas voisines d'une unité choisie), et `unit/prune_audio.py` retire l'audio qu'aucune unité restante n'atteint. L'audio restant est identique au bit près. Les voix publiées sont ainsi devenues plus petites d'un quart à un tiers.
- Dans les paquets de téléchargement, la table des unités est stockée colonne par colonne, avec les caractéristiques de raccord en quantification vectorielle (4 octets par limite), et l'extension reconstruit `units.bin` à l'installation. Cela économise environ 30 Mo par paquet, et les raccords sont restés doux aux mesures.

### La vitesse

Une voix premium commence à parler avec un premier morceau court de la phrase pendant que le reste est choisi, et génère la parole bien plus vite que le temps réel (voir les mesures dans [Les voix](02-voices.md)). La variable d'environnement `FASIH_PROFILE` affiche le temps de chaque étape lors d'un test hors de NVDA.
