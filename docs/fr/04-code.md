# Le dépôt et le code

## Plan du dépôt

| Dossier ou fichier | Contenu |
|---|---|
| `addon_src/` | Les sources de l'extension NVDA : le pilote de synthétiseur, les fenêtres des outils, la chaîne du texte arabe, les programmes auxiliaires, l'outil d'entraînement de voix, les traductions et le script qui construit l'extension |
| `voices/` | Les voix fournies avec l'extension (Aseel, Riad et Elise), chacune avec son fichier de base et ses correctifs |
| `samples_online/` | Les exemples de voix qui sont déposés sur la page des versions |
| `lang/` | La langue arabe pour RHVoice et la langue arabe-anglais des voix bilingues, leurs générateurs, et les ajouts à l'anglais |
| `lang_fr/` | La langue française pour RHVoice et ses générateurs |
| `lang_en_gb/` | L'anglais britannique (pour Arthur) |
| `lang_more/` | L'allemand, le norvégien et le turc |
| `engine/` | Les modifications de Fasih sur RHVoice (correctifs et sources de WORLD) et le commit sur lequel elles s'appliquent |
| `unit/` | Le moteur des voix premium (sélection d'unités), les outils qui les entraînent et les réduisent, et le script qui compile le moteur |
| `scripts/` | Les étapes de l'entraînement des voix compactes : extraction des caractéristiques, alignement, étiquettes et entraînement ; ainsi que la préparation du texte de chaque langue (`ar_prep.py`, `fr_prep.py`, `en_prep.py` et d'autres) et `quran_prep.py` |
| `tools/` | Outils auxiliaires : les étapes d'entraînement complètes, l'étalonnage, la création des paquets de voix, le réglage des voix, les mesures |
| `third_party/` | Ce qui est empaqueté d'autres projets : les bibliothèques Windows de RHVoice, Bdl, le modèle de Rawi, Barq, l'encodeur MP3 et Opus, et les outils Windows de l'entraînement |
| `tests/` | Tous les tests, listés dans `tests/README.md` |
| `docs/` | Cette documentation en anglais, en arabe et en français, et `BILINGUAL.md` sur les voix bilingues |
| `train_compact_voice.sh` | Entraîne une voix compacte en une seule commande |
| `train_premium_voice.sh` | Entraîne une voix premium en une seule commande |
| `TRAINING.md`, `BUILD-NOTES.md`, `unit/README.md`, `tools/VOICE-SETTINGS.md` | Notes techniques détaillées, en anglais |
| `CHANGELOG.md` | Ce qui a changé dans chaque version |

## L'extension (`addon_src/`)

- `synthDrivers/fasih/__init__.py` : le pilote de synthétiseur. Il charge les bibliothèques de RHVoice (`RHVoice.dll` et `libRHVoice_core.dll`) par ctypes, définit les paramètres de la voix, découpe le texte selon l'écriture, envoie chaque partie à la bonne voix, et joue le son par le lecteur de NVDA. Il écrit aussi les fichiers des voix compactes au démarrage de NVDA : chaque voix est fournie avec un fichier de base `base.data` et de petits correctifs, à partir desquels le pilote écrit le `voice.data` correspondant aux paramètres Souffle et Correction des consonnes que vous avez choisis (`_apply_quality` et `_write_voice`).
- `synthDrivers/fasih/` contient aussi : `convert.py` et `book_text.py` (conversion de livres et de textes en audio), `neural.py`, `phonon.py` et `cadence.py` (les voix facultatives), `symbol_names.py` (les noms des symboles dans la langue de la voix) et `audio_out.py`.
- `arabic_pipeline.py` : la chaîne du texte arabe : nombres, dates et monnaies, dictionnaire de prononciation, diacritisation, marques de hamzat al-wasl, formes pausales, et fusion des harakat de l'utilisateur.
- `arabic/ar_tashkeel.py` et `arabic/ar_g2p.py` : modules arabes de ClaritySynth (diacritisation, et conversion des lettres en sons).
- `pbt/` : ce que j'ai repris du projet rhvoice-arabic de PlanetBlindTech avec leur bénédiction : le dictionnaire de prononciation par défaut, le dictionnaire utilisateur, les noms des émojis, la normalisation du texte et le filtre audio.
- `loudness.py` : l'équilibrage du volume et le limiteur à anticipation.
- `rawi_host/` : le moteur natif de Rawi, que j'ai écrit en C, sans onnxruntime (`rawi_native.c`) : la bibliothèque que NVDA charge (`rawi.dll`) et, quand elle ne peut pas l'être, le même moteur comme programme auxiliaire (`rawi_host.exe`).
- `neural_host/`, `phonon_host/` et `tiny_host/` : les programmes auxiliaires des voix neuronales, Phonon et Tiny-voca. Les moteurs et les modèles eux-mêmes sont des téléchargements facultatifs.
- `sapi/` : les voix de Fasih dans les autres programmes : les bibliothèques SAPI5 (64 et 32 bits) et le programme qui fait fonctionner le synthétiseur pour elles.
- `trainer/` : l'outil d'entraînement de voix sous Windows.
- `audio/` et `sonic/` : l'encodeur MP3 et Opus de Convertir un texte en audio, et la bibliothèque sonic.
- `globalPlugins/fasihVoices.py` : le menu Fasih dans les Outils de NVDA : téléchargement et installation des voix (avec la reconstruction de la table d'unités des voix premium à l'installation), réseaux des voix, dictionnaire de prononciation, diacritisation d'un texte, conversion d'un texte en audio, fenêtres des voix facultatives, et recherche de mises à jour.
- `installTasks.py` : ce qui se passe à l'installation et à la suppression.
- `eq/` et `ms/` : les filtres de timbre et les filtres de modulation de chaque voix.
- `samples/` : les exemples des voix les plus anciennes. Ils ne sont plus fournis avec l'extension : Écouter joue l'exemple depuis la page des versions (`sampleUrl` dans `voices.json`).
- `locale/` : les traductions de l'interface (arabe et français).
- `doc/ar/readme.md` et `doc/fr/readme.md` : les pages d'aide arabe et française de l'extension ; la page anglaise est faite à partir du `README.md` à la racine du dépôt.
- `build_release.sh` : construit le fichier de l'extension à partir du dépôt seul (voir [Construire](07-building.md)).

## Le trajet d'un texte, de NVDA au son

1. NVDA envoie au pilote une séquence de parole : des textes, des marques, et des changements de langue et de hauteur.
2. Le pilote découpe le texte en phrases et en groupes, puis selon l'écriture : l'arabe d'un côté, tout le reste de l'autre.
3. La partie arabe passe par la chaîne du texte arabe : la normalisation, puis le dictionnaire de prononciation, puis la diacritisation avec le diacritiseur choisi (Rawi dans son programme auxiliaire, Barq dans NVDA, ou les deux), en conservant les harakat de l'utilisateur, puis les règles des pauses et des désinences.
4. Le pilote envoie chaque partie à RHVoice avec le nom de la voix (arabe ou secondaire) et le débit, la hauteur et le volume.
5. Dans RHVoice, les règles de la langue transforment le texte en sons avec leur contexte complet (étiquettes HTS), puis la voix compacte ou premium génère l'onde (voir [Le moteur](05-engine.md)).
6. L'onde revient au pilote morceau par morceau ; il réduit le premier silence, équilibre le volume et la joue aussitôt, si bien que la parole commence avant que l'énoncé soit complet.

## La langue arabe pour RHVoice (`lang/`)

C'est une langue faite uniquement de données : aucun code, seulement des règles foma et des tables que lit RHVoice. `gen_foma.py` et `gen_rest.py` écrivent les sources foma, et `build_lang.sh` les compile avec foma et les outils `att2bin` et `dtree2bin` de RHVoice. Les règles couvrent la shadda, les lettres solaires et lunaires, la hamzat al-wasl dans la parole liée, le tanween, la ta marbuta, les voyelles longues y compris celles qui ne s'écrivent pas, l'accent classique et les classes de mots. `labelling.xml` définit les caractéristiques de contexte que voient les modèles.

La langue des voix bilingues (ArabicEnglish) est ce même arabe auquel s'ajoutent les sons et le dictionnaire de l'anglais ; la voix lit donc une phrase mixte dans le même souffle. Elle est décrite dans [BILINGUAL.md](../BILINGUAL.md) (en anglais).

La langue française (`lang_fr/`) est bâtie de la même façon autour d'un lexique de prononciation d'environ 369 000 mots, avec des règles d'orthographe pour les mots qui y manquent, l'élision, les nombres, les syllabes et l'accent. `scripts/ar_prep.py` et `scripts/fr_prep.py` préparent le texte de la même façon à l'entraînement et dans l'extension.

## Les tests

`tests/test_arabic.py` teste les formes pausales, la hamzat al-wasl, les voyelles de liaison, la fusion des harakat de l'utilisateur, le découpage du texte selon l'écriture, et la chaîne complète quand Rawi est disponible. Pour le lancer :

```
python3 tests/test_arabic.py
```

Les tests complets de Rawi demandent aussi `RAWI_ORT_LIB` (une bibliothèque ONNX Runtime, uniquement pour comparer dans le test) et `FASIH_ADDON_DIR` (un dossier de pilote construit). Ce n'est qu'un des fichiers de test ; `tests/README.md` les liste tous avec ce qu'il faut à chacun.
