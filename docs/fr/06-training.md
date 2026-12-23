# Entraîner des voix

Le plus simple est l'outil d'entraînement dans NVDA : dans le menu Outils, choisissez Fasih, puis Entraîner une voix. Quelques étapes expliquées demandent la langue (arabe, anglais, français, arabe et anglais en une seule voix bilingue, ou allemand, norvégien et turc une fois leur langue installée depuis Télécharger des voix), la qualité, le genre du locuteur et les enregistrements. Il trouve seul quel texte va avec quel enregistrement, fonctionne sur Windows même, sans WSL ni droits d'administrateur, et télécharge la première fois sa propre copie de Python et des bibliothèques (environ 120 Mo). Il affiche l'étape, la progression et le temps restant, peut être arrêté et repris même des jours plus tard, et continue si vous fermez NVDA ; vous écoutez ensuite la voix, vous l'installez, ou vous l'envoyez pour qu'elle devienne une voix officielle. Il exécute les mêmes étapes que celles expliquées dans ce chapitre.

Chacun peut aussi entraîner une voix compacte ou premium à partir des mêmes enregistrements avec les scripts, en une seule commande pour chaque sorte. Les scripts fonctionnent à partir d'une copie neuve du dépôt seul.

| | Compacte | Premium |
|---|---|---|
| Sa façon de parler | modèles statistiques (HTS) et vocodeur WORLD | parole réelle enregistrée, choisie et assemblée |
| Taille | quelques mégaoctets (de 2,5 à 28) | environ 20 Mo par heure d'enregistrements |
| Enregistrements nécessaires | deux heures ou plus | cinq heures ou plus, dix de préférence |
| Parties neuronales | aucune | aucune |
| Script | `train_compact_voice.sh` | `train_premium_voice.sh` |

## 1. Le corpus

Les deux scripts prennent le même dossier :

- `metadata.csv` : une ligne par enregistrement, sous la forme `id|texte`.
- `wavs/id.wav` : les enregistrements, en mono, à n'importe quelle fréquence d'échantillonnage.

Un exemple de `metadata.csv` :

```
0001|بِسْمِ اللَّهِ الرَّحْمَنِ الرَّحِيمِ.
0002|كَانَتِ الشَّمْسُ تَمِيلُ نَحْوَ الْغُرُوبِ.
```

Conditions importantes :

- Un seul locuteur, enregistré de façon constante : le même microphone, la même pièce, le même niveau.
- Le texte arabe doit être **entièrement diacritisé**, et correspondre à ce qui a réellement été dit. Le script d'enregistrement numéroté de Fasih est déjà diacritisé, et ses enregistrements conviennent tels quels. Pour diacritiser un texte qui ne l'est pas, utilisez Diacritiser un texte dans Fasih puis vérifiez le résultat, car chaque erreur de diacritisation devient une erreur dans la voix.
- Évitez les chiffres, les symboles et les guillemets inhabituels dans le texte : écrivez les nombres en toutes lettres.
- Chaque enregistrement contient une ou deux phrases, entre deux et quinze secondes environ, sans long silence au début ni à la fin.

## 2. La préparation (une seule fois)

Sous Linux (Ubuntu ou semblable), avec git, cmake, un compilateur C++ et Python 3, installez les bibliothèques Python :

```
pip install numpy scipy scikit-learn numba pyworld pysptk soundfile soxr
```

Puis, depuis la racine de votre copie du dépôt :

```
git clone https://github.com/riadassoum/Fasih
cd Fasih
bash unit/build_engine.sh
```

Cette commande récupère RHVoice au commit sur lequel Fasih est bâti, avec les parties nécessaires, et la bibliothèque Opus 1.5.2, dans le dossier `build` du dépôt, et y compile le moteur, l'outil d'étiquetage et les outils des voix premium. Les scripts d'entraînement trouvent tout dans ce dossier par eux-mêmes ; il n'y a donc aucun chemin à régler.

Les scripts sont faits pour Linux. Sous Windows, utilisez l'outil d'entraînement dans NVDA, qui exécute les mêmes étapes sans WSL.

## 3. L'entraînement

```
./train_compact_voice.sh Name /path/to/corpus ~/work/name-compact Arabic male
./train_premium_voice.sh Name /path/to/corpus ~/work/name-premium Arabic male
```

- `Name` : le nom de la voix en lettres latines, tel qu'il apparaîtra dans NVDA.
- Le deuxième argument : le dossier du corpus.
- Le troisième argument : un dossier de travail, où tout est écrit.
- La langue : `Arabic` (par défaut), `English` ou `French`, et avec le script des voix compactes aussi `EnglishGB` (britannique) et `ArabicEnglish` (une voix bilingue). L'allemand, le norvégien et le turc s'entraînent avec l'outil de NVDA.
- Le genre : `male` (homme, par défaut) ou `female` (femme).

Variables utiles :

- `RHV_F0_MIN` et `RHV_F0_MAX` : l'étendue de hauteur du locuteur en hertz (de 60 à 400 par défaut). Pour une voix d'homme grave, utilisez 60 à 300, et pour une voix de femme 100 à 500, par exemple.

Chaque étape peut être reprise : si l'entraînement est interrompu, relancez la même commande et il continue là où il s'est arrêté. Une voix compacte demande de nombreuses heures de calcul pour un corpus complet, et une voix premium de dix heures demande une à deux heures sur deux cœurs.

### Ce qui se passe dans l'entraînement compact

1. Les enregistrements sont convertis en 24 kHz, et `text.tsv` est écrit.
2. Les étiquettes sont faites avec la langue arabe de Fasih, et les caractéristiques sont extraites (la hauteur, le spectre et le souffle de WORLD, avec 40 coefficients pour le spectre).
3. Alignement à cinq états avec pauses, étiquettes à contexte complet, statistiques et arbres de décision selon le critère MDL, puis nouvel alignement avec des modèles dépendant du contexte, et des arbres plus grands.
4. Un plafond pour les durées, un arbre séparé pour les pauses, des statistiques de hauteur nettoyées, des arbres de hauteur, et l'étalonnage du détail du spectre sur des enregistrements mis de côté.
5. La voix est écrite comme sont fournies les voix de Fasih : `variants/base.data` avec les correctifs du souffle et des consonnes, `gain.txt`, et le filtre de modulation `ms_gain.txt` mesuré sur les enregistrements. Ce filtre ne touche pas au volume, et l'entraînement s'arrête avec une erreur si la voix mesurée ne parle pas.

La voix sort dans `~/work/name-compact/voice/Name`. Pendant son écriture, vous pouvez régler `RHV_LEVEL_DB` (le volume en dB), `RHV_DUR_SCALE` (la vitesse, plus rapide en dessous de 1) et `RHV_EQ_MC` (un filtre de timbre venant de `tools/eq_match.py`). Après l'entraînement, `tools/adjust_voice.py` change le volume et la vitesse sans réentraîner.

### Ce qui se passe dans l'entraînement premium

1. Conversion en 24 kHz, étiquettes et caractéristiques.
2. Alignement avec l'aligneur propre à Fasih (`scripts/align.py`), et étiquettes à contexte complet.
3. La base d'unités (`unit/build_units.py`), les marques de hauteur, et les modèles de durée, de hauteur et de spectre avec le coût de qualité (`unit/build_models.py`).
4. Les enregistrements sont compressés avec Opus à 48 kbit/s (`fasih-us-encode`), puis réduits sans perte (`unit/compact_voice.py`).

La voix sort dans `~/work/name-premium/voice/Name`. Les fichiers `audio.pcm` et `unit_labels.txt` ne servent qu'à la reconstruire, et n'entrent pas dans les paquets.

## 4. Deux étapes facultatives pour une voix premium

```
bash unit/prune_voice.sh ~/work/name-premium Name
python3 unit/match_voice.py premium.wav compact.wav ~/work/name-premium/voice/Name
```

- `prune_voice.sh` : la voix dit chaque phrase de son corpus sans l'enregistrement de cette phrase, puis les unités qu'elle ne choisit jamais et l'audio qu'aucune unité restante n'atteint sont supprimés, sans différence audible. Les voix publiées sont ainsi devenues plus petites d'un quart à un tiers. Il garde une copie de l'original sous les noms `units.bin.unpruned` et `audio.opa.unpruned`.
- `match_voice.py` : donne à la voix premium la vitesse, le volume et le timbre d'une voix compacte, à partir de deux enregistrements des deux voix lisant le même texte avec les paramètres par défaut. Il écrit `rate` et `level_db` dans `weights.txt`, et le filtre de timbre `eq.txt`.

## 5. Essayer la voix dans NVDA

Créez un paquet (section suivante), puis, dans le menu Outils, choisissez Fasih, Installer une voix depuis un fichier, redémarrez NVDA, et choisissez la voix dans les paramètres Parole.

Pour mettre une voix compacte dans l'extension elle-même, copiez son dossier dans `voices/Name` et construisez l'extension (voir [Construire](07-building.md)).

## 6. Créer un paquet de voix et le publier

- Une voix compacte : `FASIH_ONLY=Name python3 tools/make_packs.py VERSION OUTDIR` (la voix étant dans `voices/Name`).
- Une voix premium : `FASIH_ONLY="Name," FASIH_PREMIUM="$HOME/work/name-premium/voice/Name" python3 tools/make_packs.py VERSION OUTDIR`. Pour plusieurs voix, séparez leurs dossiers par un deux-points `:`.

`make_packs.py` écrit les paquets et leur liste, `voices.json`. Déposez tout ce qui est dans OUTDIR dans la version « voices » du dépôt, et la voix apparaît dans Télécharger des voix. Le dossier d'une voix premium peut contenir un fichier `about.txt` (`name_ar=` et `description=` pour la liste) et un fichier `NOTICE.md` pour son paquet. Les descriptions des voix en arabe et en français sont dans `tools/voice_descriptions_ar.json` et `tools/voice_descriptions_fr.json`. Mettez l'exemple dans `samples_online/Name.wav` avant de créer le paquet, pour qu'Écouter fonctionne.

## 7. Autres langues

Les deux scripts fonctionnent avec `English` (la langue anglaise de RHVoice, comme pour Evan et Bdl) et `French` (la langue française de Fasih). Pour une voix bilingue, voir [BILINGUAL.md](../BILINGUAL.md) (en anglais) ; le script d'enregistrement bilingue est dans `tools/bilingual_script/`. L'allemand, le norvégien et le turc se construisent avec `lang_more/build_lang.sh`. Les caractéristiques de contexte sont lues dans le `labelling.xml` de chaque langue ; rien d'autre ne change donc. Avec une voix premium arabe et une voix premium anglaise, RHVoice passe de l'une à l'autre selon l'écriture, comme le fait Fasih.

## Résoudre les problèmes d'entraînement

- **« run unit/build_engine.sh first »** : le moteur n'a pas encore été compilé dans `build/`. Lancez `bash unit/build_engine.sh`.
- **Des erreurs dans les étiquettes, ou l'outil d'étiquetage s'arrête** : le plus souvent des symboles inhabituels dans le texte (chiffres, guillemets « », lettres latines). Nettoyez le texte.
- **Une voix qui parle mal ou bégaie** : vérifiez que le texte correspond à l'enregistrement et que ses diacritiques sont justes ; c'est ce qui compte le plus pour la qualité.
- **Une hauteur hachée ou des sauts d'octave** : réglez `RHV_F0_MIN` et `RHV_F0_MAX` sur l'étendue du locuteur.
- **« was measured on a silent voice: delete it and calibrate again »** : un dossier d'entraînement compact commencé avec une version plus ancienne du script. Supprimez `train/work/train2v2/vratio.npy` du dossier de travail et relancez la même commande.
- **Le disque se remplit** : les caractéristiques prennent beaucoup de place pendant l'entraînement, et sont supprimées à la fin de l'entraînement compact.
