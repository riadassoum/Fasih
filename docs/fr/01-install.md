# Ce qu'est Fasih, installation et mise à jour

## Ce qu'est Fasih

Fasih est une synthèse vocale arabe pour le lecteur d'écran NVDA, et pour les autres programmes Windows qui utilisent les voix de Windows, accompagnée de voix anglaises et françaises et bâtie sur le moteur RHVoice. Je l'ai créée parce que je voulais une parole arabe claire, réactive et légère pour l'ordinateur, sans modèle neuronal qui génère chaque son et sans dépendre de Festival.

Fasih est fait de quatre parties qui travaillent ensemble :

- **Le moteur RHVoice**, compilé à partir de ses sources avec les modifications de Fasih : le vocodeur WORLD pour les voix compactes, le moteur de sélection d'unités pour les voix premium, et d'autres améliorations (voir [Le moteur](05-engine.md)).
- **Des langues pour RHVoice** que j'ai écrites pour Fasih : l'arabe à partir de zéro (prononciation, shadda, lettres solaires et lunaires, hamzat al-wasl, tanween, etc.), l'arabe et l'anglais ensemble pour les voix bilingues, le français, l'anglais britannique, ainsi que l'allemand, le norvégien et le turc pour les voix de la communauté.
- **Le traitement du texte** : nombres, dates, monnaies et symboles, diacritisation avec Rawi et Barq, dictionnaire de prononciation, et répartition du texte entre les voix selon l'écriture.
- **L'extension NVDA** : le pilote de synthétiseur, et le menu Fasih dans les Outils de NVDA avec ses fenêtres.

## Ce qu'il lui faut

- NVDA 2026.1 ou ultérieur, en 64 bits. Fasih ne contient que des bibliothèques 64 bits.
- Environ 230 Mo pour l'extension installée (le téléchargement fait environ 65 Mo), et davantage pour chaque voix téléchargée : de 2,5 à 28 Mo pour une voix compacte, de 72 à 278 Mo pour une voix premium.

## Installation

1. Téléchargez `Fasih-<version>.nvda-addon` depuis la page des versions (Releases) du dépôt GitHub.
2. Ouvrez-le pendant que NVDA fonctionne, et répondez Oui quand NVDA demande s'il faut l'installer.
3. Laissez NVDA redémarrer quand il le demande.
4. Après le redémarrage, Fasih demande une seule fois s'il faut l'utiliser comme voix de NVDA. Vous pouvez aussi le choisir vous-même : appuyez sur NVDA+Contrôle+S, choisissez Fasih dans la liste des synthétiseurs, puis OK.

L'extension est fournie avec deux voix arabes, Riad et Aseel, la voix anglaise Bdl et la voix française Elise. Les autres voix se téléchargent depuis NVDA.

## Télécharger d'autres voix

Dans le menu Outils de NVDA, choisissez Fasih, puis Télécharger des voix. Choisissez la langue, puis la voix, puis Installer. Les voix de Fasih viennent en premier : « Arabe : voix Fasih » (avec les voix bilingues), puis les voix anglaises et françaises. Viennent ensuite les voix RHVoice de toutes les langues publiées pour le RHVoice Voice Manager d'Alexander Linkov (kvark128) ; vous pouvez donc télécharger une voix dans une autre langue pour en faire la voix secondaire de Fasih.

Pour chaque voix de Fasih, la liste indique son genre, sa sorte (compacte ou premium), son état (non installée, installée, mise à jour disponible), la taille de son téléchargement et le nombre de fois où elle a été téléchargée, avec sa description en dessous. Le groupe « Filtrer par » affiche les voix par genre, par qualité et par état, et la liste « Trier par » les classe par nom, par nombre de téléchargements, par nouveauté ou par taille. Écouter joue un court exemple de la voix avant de la télécharger. La fenêtre de progression affiche la taille, la vitesse, le temps écoulé et le temps restant, et Annuler arrête aussitôt le téléchargement. La voix est disponible après le redémarrage de NVDA.

Chaque voix s'installe comme une extension de voix RHVoice ordinaire (nommée `RHVoice-voice-fasih-...`) ; elle apparaît donc aussi parmi les extensions installées de NVDA et peut être supprimée de là ou avec le bouton Supprimer de la fenêtre de téléchargement. Pour cocher plusieurs voix à la fois ou les enregistrer dans un dossier, voir [Utilisation et paramètres](03-using.md).

## Mise à jour

Dans le menu Outils, choisissez Fasih, puis Rechercher des mises à jour. Fasih cherche une version plus récente sur GitHub et montre les nouveautés ; vous pouvez la télécharger et l'installer, ignorer cette version, ou demander un rappel plus tard. Avant que NVDA n'installe le fichier téléchargé, Fasih vérifie sa taille et sa somme de contrôle SHA-256 par rapport à ce que donne GitHub. La même recherche porte sur des versions plus récentes des voix que vous avez téléchargées, et ne propose que les voix dont les fichiers ont réellement changé.

Fasih cherche de lui-même une fois par jour au démarrage de NVDA. Vous pouvez désactiver cela avec « Rechercher les mises à jour automatiquement » dans le même menu. « Inclure les versions bêta » vous propose aussi les versions de test.

## Supprimer Fasih

Dans l'Add-on Store de NVDA, parmi les extensions installées, choisissez Fasih, puis Supprimer. Fasih demande une seule fois s'il faut supprimer aussi les voix que vous avez téléchargées ainsi que ses paramètres et son dictionnaire ; Non les conserve, pour que vous les retrouviez si vous le réinstallez. Si les voix de Fasih étaient activées dans d'autres programmes, Windows demande l'autorisation d'un administrateur pour les retirer de ses voix. Les paramètres de Fasih et son dictionnaire de prononciation sont conservés dans `%APPDATA%\nvda\Fasih-config`.

## Fasih sur d'autres systèmes

D'autres personnes ont porté Fasih sur d'autres systèmes, avec ma bénédiction. Je ne participe ni à la création ni à la maintenance de ces versions ; les questions les concernant s'adressent donc à leurs auteurs.

- **iPhone, iPad et Mac** : la version d'Abdulmajeed Almarzoqi, une voix du système gratuite et au code ouvert : [sur l'App Store](https://apps.apple.com/app/id6839130639), code source sur [github.com/AbdulmajeedAlmarzoqi/fasih-apple](https://github.com/AbdulmajeedAlmarzoqi/fasih-apple).
- **Android** : la version de PlanetBlindTech, sur [github.com/PlanetBlindTech/fasih-Android](https://github.com/PlanetBlindTech/fasih-Android).
