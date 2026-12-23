# Construire l'extension et le moteur, et publier

## Construire le fichier de l'extension

```
bash addon_src/build_release.sh 3.1 Fasih-3.1.nvda-addon
```

Cette commande construit l'extension à partir du dépôt seul, sans rien d'autre d'installé que bash, python3 et zip : les voix fournies de `voices/`, les langues de `lang/Arabic`, `lang/ArabicEnglish`, `lang_fr/French` et `lang_en_gb/EnglishGB`, les bibliothèques du moteur de `third_party/rhvoice-win-x64`, Rawi et Barq, le pilote, l'outil d'entraînement, les traductions, et les pages d'aide (faites à partir de `README.md` pour l'anglais et de `addon_src/doc/ar/readme.md` et `addon_src/doc/fr/readme.md`). Mettez `FASIH_SHARP=1` pour garder les correctifs d'accentuation quand les voix en ont.

Le numéro de version est le premier argument, et il est écrit dans `manifest.ini`.

## Compiler le moteur

### Pour Linux (entraînement et tests)

```
bash unit/build_engine.sh
```

Le script récupère RHVoice à `engine/RHVOICE_BASE_COMMIT` avec les sous-modules nécessaires (Boost, Sonic et les outils CMake), et Opus 1.5.2, dans `build/`, applique les modifications de Fasih, et compile :

- `build/rhvoice/b/src/lib/libRHVoice.so` et la bibliothèque du cœur : le moteur que chargent les outils d'entraînement et de mesure.
- `build/rhvoice/b/src/utils/RHVoice-make-hts-labels` : l'outil d'étiquetage.
- `unit/bin/` : les outils des voix premium : `fasih-us-cli` (un client de test), `fasih-us-encode` et `fasih-us-decode` (compression avec Opus et décompression), `fasih-us-usage` (pour réduire une voix) et `fasih-us-learn` (pour apprendre le réseau de raccord).

Une autre copie de RHVoice peut être utilisée en donnant son chemin : `bash unit/build_engine.sh /path/to/rhvoice linux`.

### Pour Windows (les bibliothèques de l'extension)

```
pip install ziglang==0.13.0
bash unit/build_engine.sh "" windows
cp build/rhvoice/bw/src/lib/libRHVoice.dll third_party/rhvoice-win-x64/RHVoice.dll
cp build/rhvoice/bw/src/core/libRHVoice_core.dll third_party/rhvoice-win-x64/
```

Les bibliothèques Windows sont compilées en compilation croisée depuis Linux avec le compilateur zig (clang pour x86_64-windows-gnu). Comme l'éditeur de liens de zig ignore l'export de tous les symboles, le script écrit un fichier `core.def` avec tous les symboles du cœur : les fonctions comme fonctions, et les données (tables de fonctions virtuelles et variables statiques) marquées DATA. Cette distinction est nécessaire : quand les données étaient exportées comme des fonctions, toute parole échouait sous Windows dans la première construction de la version 2.0, avant sa publication ; ne la changez donc pas.

### Tester les bibliothèques Windows sans Windows

Les bibliothèques peuvent fonctionner sous Wine 11 (du dépôt de WineHQ ; Wine 9 d'Ubuntu 24.04 ne fonctionne pas dans certains environnements) : compilez un petit programme C qui appelle `RHVoice_new_tts_engine`, puis `RHVoice_new_message`, puis `RHVoice_speak`, avec le compilateur zig (`python3 -m ziglang cc -target x86_64-windows-gnu`), et lancez-le avec `wine`. Passez le texte arabe dans un fichier, et non sur la ligne de commande, car les arguments de ligne de commande sous Windows ne sont pas en UTF-8. C'est ainsi que j'ai vérifié que le son de Windows correspond à celui de Linux échantillon par échantillon.

### Les programmes auxiliaires

Chaque programme natif fourni avec l'extension a sa recette dans le dépôt, toutes avec zig 0.13 : `tools/build_trainer_tools.sh` (les outils de l'entraînement ; il faut la compilation du moteur Windows et Opus), `addon_src/sapi/src/build.sh` (les bibliothèques SAPI5), `addon_src/rawi_host/build.sh`, `addon_src/neural_host/build.sh` et `addon_src/phonon_host/build.sh`, `addon_src/audio/src/build.sh` (MP3 et Opus), et `third_party/tashkeel_engine/scripts/build_windows_zig.sh` (Barq). `tools/release_manifest.py` écrit les sommes de contrôle de tous les fichiers natifs dans `manifest-native.json`, dans l'extension. Les détails sont dans `BUILD-NOTES.md` (en anglais).

## Les langues

- L'arabe : `lang/build_lang.sh` régénère la langue à partir de ses générateurs. Il faut foma, les outils `att2bin` et `dtree2bin` de RHVoice, et une copie de RHVoice (par défaut `build/rhvoice`, que récupère `build_engine.sh`).
- Le français : `lang_fr/build_lang.sh` de la même façon ; il récupère les sources de son lexique quand elles manquent.
- Les voix bilingues : `lang/build_bilingual.sh`.
- L'allemand, le norvégien et le turc : `lang_more/build_lang.sh de|nb|tr OUT`, puis `tools/make_lang_packs.py OUT` pour leurs paquets.
- Le lexique anglais, le lexique français et le modèle des mots à deux lectures : `tools/lexicons`.

## Les tests

```
python3 tests/test_arabic.py
```

Ce n'est qu'un des fichiers de test ; `tests/README.md` les liste tous, et chacun se lance avec `python3 tests/NOM.py`. La plupart n'ont besoin de rien de compilé ; ceux qui ont besoin du moteur demandent `FASIH_TEST_RHVOICE_LIB` et `FASIH_TEST_ADDON`, et les tests complets de Rawi demandent `RAWI_ORT_LIB` et `FASIH_ADDON_DIR`.

## Traduire l'extension

L'interface est disponible en anglais, en arabe et en français. Pour ajouter une langue : copiez `addon_src/locale/fr/LC_MESSAGES/nvda.po` dans le dossier de votre langue et traduisez-le, créez-en `nvda.mo` (avec msgfmt ou Babel), traduisez le `manifest.ini` qui l'accompagne, traduisez la page d'aide dans `addon_src/doc/<langue>/readme.md`, et ajoutez sa ligne à `build_release.sh`. `tests/test_translations.py` vérifie que chaque texte est traduit, que les variables entre accolades sont toujours là, et que les raccourcis clavier sont conservés. Les descriptions des voix dans chaque langue sont dans `tools/voice_descriptions_<langue>.json`.

## Publier une version

1. Mettez à jour `CHANGELOG.md` : seulement les changements que remarque l'utilisateur, depuis la dernière version publique.
2. Construisez l'extension avec `build_release.sh` et le nouveau numéro.
3. Créez une version sur GitHub avec l'étiquette `v` suivie du numéro (comme `v3.1`) et déposez-y le fichier `.nvda-addon`. Rechercher des mises à jour, dans Fasih, lit la dernière version à cet endroit, et vérifie la taille et la somme de contrôle.
4. Pour les voix : déposez les paquets et les exemples dans la version « voices », puis `voices.json` en dernier, pour qu'aucune voix ne soit proposée avant d'y être. `make_packs.py` part du catalogue publié (`tools/voices_catalogue.json`) et garde toute voix qu'il n'a pas construite ; il s'arrête si une voix allait disparaître du catalogue ou si une entrée n'a pas de SHA-256. Le numéro de version d'une voix ne change que quand ses fichiers changent ; aucune mise à jour n'est donc proposée pour une voix qui n'a pas changé. Validez `tools/voices_catalogue.json` et `tools/voice_versions.json` dans le dépôt à chaque dépôt de voix.

## Autres fichiers auxiliaires dans `tools/`

| Outil | Ce qu'il fait |
|---|---|
| `new_voice.sh`, `pipeline.sh` | Les étapes complètes de l'entraînement d'une voix compacte (appelées par `train_compact_voice.sh`) |
| `calib.sh` | Étalonne le détail du spectre sur des enregistrements mis de côté |
| `ms_estimate.py` | Mesure le filtre de modulation d'une voix |
| `eq_match.py` | Un filtre de timbre qui rapproche une voix de voix de référence |
| `adjust_voice.py` | Change le volume et la vitesse d'une voix compacte après l'entraînement |
| `eval_voice.py`, `latency.py` | Génèrent le même passage avec chaque voix, et mesurent le temps avant le début de la parole |
| `make_packs.py` | Crée les paquets de voix et `voices.json` |
| `freeze_stats.py` | Ne garde que les statistiques nécessaires pour réécrire une voix |
| `hts_edit.py`, `prebuilt.py` | Alignent une voix terminée (vitesse, volume, timbre) sans ses données d'entraînement |
| `rawi_ft/` | Adapte Rawi aux textes de Fasih (`RAWI_FT_DIR` fixe le dossier de travail) |
| `lexicons/` | Construit les lexiques anglais et français et le modèle des mots à deux lectures |
| `build_trainer_tools.sh` | Les outils Windows de l'entraînement |
| `make_lang_packs.py` | Les paquets de langue (allemand, norvégien et turc) |
| `bi_corpus.py`, `bilingual_script/` | Le script d'enregistrement bilingue et ses outils |
| `release_manifest.py` | Les sommes de contrôle des fichiers natifs de l'extension |
