# Documentation de Fasih

[العربية](../ar/README.md) | [English](../en/README.md)

Voici la documentation complète de Fasih : ce que c'est, comment l'installer et l'utiliser, comment sont faits ses voix et son moteur, et comment entraîner vos propres voix et construire vous-même l'extension à partir de ce dépôt. Elle s'adresse à l'utilisateur de NVDA qui veut savoir ce que fait chaque paramètre, et au développeur qui veut entraîner une nouvelle voix ou modifier le code. Elle décrit la version 3.1.

Fasih est développé par Riad Assoum ([github.com/riadassoum](https://github.com/riadassoum)). Tout son code est ouvert ; certains paquets de voix ont leurs propres conditions (voir [Remerciements et licences](09-credits.md)).

## Sommaire

1. [Ce qu'est Fasih, installation et mise à jour](01-install.md) : ce que c'est, ce qu'il lui faut, l'installer, télécharger des voix, le mettre à jour et le supprimer.
2. [Les voix](02-voices.md) : voix compactes et voix premium, la liste des voix et leur provenance, et des mesures qui comparent les deux sortes.
3. [Utilisation et paramètres](03-using.md) : chaque paramètre dans NVDA, le texte mixte, la diacritisation, le dictionnaire de prononciation, diacritiser un texte, convertir un texte en audio, les réseaux des voix, les voix facultatives (neuronales, Cadence Pulse et Phonon), et Fasih dans d'autres programmes (SAPI5).
4. [Le dépôt et le code](04-code.md) : où se trouve chaque chose, et comment le texte passe de NVDA au son.
5. [Le moteur, et comment les voix parlent](05-engine.md) : RHVoice et les modifications de Fasih, les voix compactes (HTS et WORLD), les voix premium (sélection d'unités).
6. [Entraîner des voix](06-training.md) : l'outil d'entraînement dans NVDA, et des enregistrements à une voix compacte ou premium terminée avec les scripts, étape par étape.
7. [Construire l'extension et le moteur, et publier](07-building.md) : construire le fichier de l'extension et les bibliothèques Windows, les tests, publier des voix, traduire.
8. [Questions et problèmes](08-faq.md).
9. [Remerciements et licences](09-credits.md).

## En bref

- Fasih est une synthèse vocale arabe pour le lecteur d'écran NVDA et pour d'autres programmes Windows, bâtie sur le moteur RHVoice, avec des voix arabes, bilingues, anglaises et françaises.
- Deux sortes de voix : **compactes** (modèles statistiques, de 2,5 à 28 Mo chacune, très rapides et claires) et **premium** (morceaux d'enregistrements réels, choisis et assemblés, de 72 à 278 Mo, plus proches d'un lecteur humain).
- Aucun réseau de neurones ne génère la parole des voix de Fasih. Il en utilise deux : Rawi, le diacritiseur qui ajoute les harakat au texte et travaille par défaut avec Barq, et un petit réseau facultatif qui aide une voix premium à choisir ses morceaux enregistrés. Ceux qui veulent de vraies voix neuronales les téléchargent à part, et elles ne fonctionnent jamais dans NVDA.
- Tout est dans ce dépôt : les voix fournies, les règles des langues pour RHVoice, les scripts d'entraînement, les modifications du moteur et l'extension elle-même.
