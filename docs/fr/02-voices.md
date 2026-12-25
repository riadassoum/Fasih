# Les voix

## Deux sortes de voix

**Les voix compactes** sont des modèles statistiques (HTS) qui prédisent, pour chaque fraction de seconde, le spectre, la hauteur et le souffle de la voix ; le vocodeur WORLD fabrique ensuite l'onde sonore à partir de ces valeurs, impulsion par impulsion. Le téléchargement fait de 2,5 à 28 Mo, la parole commence en moins de 10 millièmes de seconde sur un ordinateur ordinaire, et la prononciation est très claire. Leur faiblesse est une intonation plus plate que celle d'une personne, car le modèle apprend la moyenne.

**Les voix premium** sont faites des enregistrements réels eux-mêmes : chaque son du corpus est coupé en deux moitiés, et pour chaque phrase le moteur cherche la suite de morceaux qui convient le mieux au contexte et s'assemble le plus en douceur, puis les assemble directement, sans vocodeur neuronal. La voix et l'intonation de la personne restent donc telles qu'elles ont été enregistrées. Le prix à payer est une taille plus grande (de 72 à 278 Mo), un démarrage légèrement plus lent, et un peu plus d'erreurs de prononciation quand le corpus n'a pas de morceau adapté. Leur fonctionnement est expliqué dans [Le moteur](05-engine.md). « Réseaux des voix » peut encore améliorer le choix des morceaux (voir [Utilisation](03-using.md)). Depuis la version 3.1, Fasih mesure de nouveau la hauteur d'une voix premium à son chargement ; il y a donc moins de raccords et la mélodie est plus régulière, sans rien télécharger de nouveau.

Toutes les voix arabes ont la même vitesse et le même volume, et j'ai rapproché les voix de même genre dans les graves et le timbre ; vous pouvez donc passer de l'une à l'autre sans régler NVDA. Les voix premium sont alignées sur la vitesse, le volume et le timbre général des voix compactes. Les deux sortes fonctionnent dans le même moteur ; l'une ou l'autre peut donc être la voix principale, avec une voix secondaire anglaise ou française.

## Voix premium

Dix-huit voix arabes : Ahmed, Amani, Aseel, Bassam, Haytham, Jamal, Jameel, Jameela, Jana, Khaled, Leen, Murad, Rawan, Riad, Saleh, Samar, Tameem et Zayd. Trois d'entre elles sont bilingues et lisent elles-mêmes l'arabe et l'anglais : Ahmed, Bassam et Riad. Deux voix anglaises : Arthur (britannique) et Amy (américaine). Trois voix françaises : Elise, Nadine et Gilles. Toutes se téléchargent depuis Télécharger des voix.

Chacune est construite à partir des mêmes enregistrements que la voix compacte de même nom, sauf celles-ci :

- **Riad Premium** : bilingue, à partir de 7 681 enregistrements (environ 10,5 heures) du script bilingue de Fasih, que j'ai générés à partir de ma propre voix avec SILMA TTS.
- **Nadine Premium** : environ 12 heures de lectures de Nadine Eckert-Boulet ; la voix compacte en utilise environ 8.
- **Gilles Premium** : n'a pas de voix compacte ; à partir de 8 649 enregistrements (19,15 heures) de Gilles G. Le Blanc lisant Les Misérables de Victor Hugo et Arsène Lupin contre Herlock Sholmès de Maurice Leblanc, des livres audio LibriVox (domaine public) du jeu de données français CSS10.

Jamal Premium (version 2.0.1) convient le mieux aux textes classiques et religieux ; pour la lecture courante, la voix compacte Jamal est plus claire.

## Voix compactes

- **Jamal** : une voix d'homme en arabe classique, entraînée sur le corpus ClArTTS (Mohamed bin Zayed University of Artificial Intelligence, MBZUAI), environ 11 heures.
- **Nour** : une voix de femme, entraînée sur la partie féminine de NeoBoy/arabic-tts-wav-24k (licence MIT), environ 5,5 heures, elle-même une parole synthétique.
- **Sami** : une voix d'homme en arabe standard moderne à la couleur damascène, entraînée sur l'Arabic Speech Corpus de Nawar Halabi (CC BY 4.0), environ 4 heures.
- **Faris**, **Huda**, **Karim** et **Rima** : des voix en arabe standard moderne entraînées sur la partie synthétique d'ArVoice (CC BY 4.0), environ 4,7 à 4,8 heures chacune.
- **Lamees** : une voix de jeune femme, entraînée sur environ 4,7 heures que j'ai générées avec Nabra-82M (Apache-2.0).
- **Zayd** : la voix de PlanetBlindTech, que j'ai réentraînée avec la recette de Fasih sur leur corpus (10 023 extraits, 12,5 heures), à leur demande.
- **Riad** : ma propre voix. J'en ai généré environ 3,5 heures avec SILMA TTS à partir d'un extrait de ma voix, et j'ai laissé son timbre et son étendue tels quels.
- **Reem** : une voix de femme entraînée par l'équipe de PlanetBlindTech avec la recette de Fasih.
- **Amjad** : une voix d'homme en arabe standard moderne, entraînée sur environ 6,4 heures d'Arabic MSA 25K Saudi Male (CC BY 4.0).
- **Nabil** : une voix d'homme très claire, entraînée sur environ 7,7 heures lues par la voix Piper Kareem. Usage non commercial uniquement, car les enregistrements d'origine de Kareem n'ont pas de licence déclarée.
- **Aisha** : une voix de femme entraînée par l'équipe de PlanetBlindTech avec la recette de Fasih.
- **Hadi** : une voix d'homme, la plus petite des voix de Fasih (2,5 Mo), entraînée sur de la parole clonée à partir du jeu de données de voix professionnelle de Yahya Alnwsany (CC0).
- **Bassel** et **Rana** : une voix d'homme et une voix de femme de la même famille que Sami et Nour, environ 6 à 7 heures chacune.
- **Haytham** : une voix d'homme entraînée sur environ 7,5 heures que j'ai générées avec la synthèse vocale de Gemini ; la plus naturelle et la plus expressive des voix compactes, avec ses respirations et sa large étendue.
- **Shahrazad** : une voix de conteuse, entraînée sur environ 2,4 heures de la lecture LibriVox des Mille et Une Nuits par Aïda Boumaza (domaine public). Une vraie lectrice, mais enregistrée à la maison ; elle est donc plus douce et moins nette que les voix de studio.
- **Aseel** : une voix d'homme entraînée par l'équipe de PlanetBlindTech avec la recette de Fasih, sur environ 12 heures faites à partir de la voix de M. Aseel Bashir, avec son accord.
- **Leen** : une voix de femme tirée du jeu de données Leen (10 000 phrases) que PlanetBlindTech a publié pour BayanTTS, avec l'autorisation de Shamseddin. Elle a aussi une voix premium.
- **Rawan** : une voix de jeune femme professionnelle, entraînée sur environ 7,2 heures que j'ai générées pour Fasih avec la synthèse vocale Gemini de Google. Elle a aussi une voix premium.
- **Murad** : une voix d'homme, entraînée sur environ 7,2 heures que j'ai générées pour Fasih avec la synthèse vocale Gemini de Google. Elle a aussi une voix premium.
- **Jameel** : une voix d'homme chaleureuse, entraînée sur environ 5,5 heures de parole que j'ai générées et préparées pour Fasih. Elle a aussi une voix premium.
- **Jameela** : une voix de femme claire, entraînée sur environ 6,9 heures de parole que j'ai générées et préparées pour Fasih. Elle a aussi une voix premium.
- **Jana** : une voix de jeune femme, entraînée sur environ 11,7 heures du corpus MSA Duplex Assistant Turns d'oddadmix (Apache-2.0). Son texte est arrivé sans harakat ; il a donc été diacritisé automatiquement, et seul ce sur quoi Barq et Rawi s'accordaient pour chaque mot a été gardé. Elle a aussi une voix premium.
- **Samar** : une voix de femme, entraînée sur environ 7,7 heures du script d'enregistrement numéroté de Fasih, générées par Abdulmajeed Almarzoqi avec une voix entraînée sur le modèle Drama3 de Fish Audio. Elle a aussi une voix premium.
- **Khaled** : une voix d'homme, entraînée sur environ 7,6 heures du script d'enregistrement numéroté de Fasih, générées par Abdulmajeed Almarzoqi avec une voix entraînée sur le modèle Drama3 de Fish Audio. Elle a aussi une voix premium.
- **Amani** : une voix de femme, entraînée sur environ 4,3 heures de parole arabe générées avec la synthèse vocale de Google Traduction (1 045 phrases entièrement diacritisées), préparées par Ali Mohamed. Elle a aussi une voix premium.
- **Bassam** : la première voix bilingue de Fasih, une voix d'homme qui lit elle-même l'arabe et l'anglais avec la même voix, en passant de l'un à l'autre dans une même phrase sans seconde voix, entraînée sur environ 13,7 heures de parole arabe et anglaise générées pour Fasih par Gemini de Google lisant le script bilingue de Fasih. Elle a aussi une voix premium.
- **Ahmed** : une voix d'homme bilingue comme Bassam, synthétisée avec SILMA TTS à partir d'un enregistrement de référence de M. Ahmed Al-Sharif, qui a autorisé l'utilisation de sa voix dans Fasih, et entraînée sur environ 14,5 heures du script bilingue de Fasih. Elle a aussi une voix premium. Usage personnel et non commercial.
- **Saleh** : une voix d'homme, entraînée sur environ 3,8 heures d'arabe standard moderne lues par Hayder dans l'Iraqi Dialect TTS Corpus (Hayder Kharrufa, Adam Taha et Mohammed Baraq, CC BY 4.0). Elle a aussi une voix premium.
- **Tameem** : une voix d'homme calme, celle d'un narrateur, entraînée sur environ 10,4 heures d'arabe standard moderne tirées du jeu de données tiny-voca-ar-v2-r3 d'abdullah (Apache-2.0), dites par une voix conçue avec VoxCPM2. Elle a aussi une voix premium.

### Les voix qui ne sont pas arabes

- **Bdl** (anglais) : la voix anglaise bien connue de RHVoice ; elle est fournie avec l'extension.
- **Evan** (anglais) : une voix d'homme entraînée sur la parole d'OpenEVV (le moteur Embedded ViaVoice d'IBM, connu sous le nom d'Eloquence). Ses données vocales appartiennent à IBM et ne sont pas couvertes par la licence de Fasih ; c'est donc un téléchargement séparé, pour un usage personnel et non commercial.
- **Amy** (anglais américain) : une voix de femme, compacte et premium, entraînée par PlanetBlindTech avec la recette de Fasih sur la parole de la voix Piper du même nom.
- **Arthur** (anglais britannique) : une voix d'homme en Received Pronunciation (RP), compacte et premium, entraînée sur environ 8,1 heures de parole en anglais britannique générées pour Fasih par Gemini de Google, lisant des textes britanniques du domaine public (Projet Gutenberg). Elle peut être choisie comme voix anglaise de Fasih, et utilise la langue anglaise britannique de Fasih, bâtie sur le dictionnaire britannique d'espeak-ng.
- **Elise** (français) : la première voix française pour RHVoice, entraînée sur la base de données française SIWIS (CC BY 4.0), environ 9,2 heures d'enregistrements de studio. Elle est fournie avec l'extension, et a une voix premium faite des mêmes enregistrements.
- **Nadine** (français) : une voix de femme, compacte et premium, tirée des lectures LibriVox de Nadine Eckert-Boulet (domaine public), dans les données françaises du Blizzard Challenge 2023 préparées par le GIPSA-lab (CC BY 4.0).

La fenêtre de téléchargement propose aussi l'allemand, le norvégien et le turc. Ce ne sont pas des voix mais des langues (un lexique de prononciation et des règles de lecture), nécessaires aux voix de la communauté dans ces langues et à ceux qui veulent en entraîner une.

## Mesures : voix premium et voix compactes

J'ai fait ces mesures sur les voix de la version 2.0, les cinq qui existaient alors dans les deux sortes, sur 20 phrases qu'aucune n'avait enregistrées, avec les paramètres par défaut et sur le même moteur.

**Clarté** : chaque voix a lu les phrases après leur passage par toutes les règles de Fasih, comme dans l'extension ; le modèle de reconnaissance vocale Whisper (small) a ensuite transformé la parole en texte, et l'écart avec le texte d'origine a été mesuré sans les harakat. Le nombre est le pourcentage de lettres fausses ; plus il est bas, mieux c'est.

**Naturel** : le modèle UTMOS (du VoiceMOS Challenge 2022) a estimé le naturel de la parole de 1 à 5 ; plus la note est haute, mieux c'est. À titre de comparaison, de vrais enregistrements d'une voix de synthèse moderne obtiennent environ 3,9, et UTMOS note l'arabe plus bas que l'anglais parce qu'il a été entraîné sur de la parole anglaise ; c'est la comparaison entre les voix qui compte, et non la note seule.

| Voix | Clarté, compacte | Clarté, premium | Naturel, compacte | Naturel, premium |
|---|---|---|---|---|
| Jamal | 3,6 % | 14,2 % | 2,40 | 2,01 |
| Haytham | 2,9 % | 4,1 % | 2,37 | 2,48 |
| Zayd | 2,4 % | 2,6 % | 2,46 | 2,30 |
| Aseel | 2,5 % | 3,1 % | 2,61 | 2,40 |
| Leen | 4,7 % | 4,7 % | 1,93 | 2,13 |

**Vivacité de l'intonation** : à quel point la hauteur bouge à l'intérieur d'une phrase (écart type en demi-tons). Une parole plate et monotone a un nombre bas. Les vrais enregistrements de Leen obtiennent 2,53.

| Voix | Compacte | Premium |
|---|---|---|
| Jamal | 1,33 | 2,06 |
| Haytham | 2,54 | 3,89 |
| Zayd | 2,83 | 3,11 |
| Aseel | 2,77 | 3,70 |
| Leen | 1,89 | 2,58 |

**En résumé** : les voix premium gagnent une intonation naturelle (Leen Premium égale presque les vrais enregistrements de Leen, et la voix compacte est bien plus plate) et perdent un peu de clarté. UTMOS ne voit pas de différence constante de naturel entre les deux sortes : la voix premium est au-dessus pour Haytham et Leen, la compacte pour Jamal, Zayd et Aseel. Jamal Premium est un cas particulier : elle perd parfois les lettres emphatiques (ص devient س, ط devient ت, ض devient د), très probablement à cause des enregistrements de son corpus. Si la clarté compte le plus pour vous, les voix compactes sont les plus claires. Si vous voulez une voix proche d'une personne, choisissez les voix premium.

**Vitesse et taille** : dans la même mesure, une voix compacte commençait à parler en 5 à 8 millièmes de seconde et une voix premium en 13 à 18, et les deux généraient la parole trente à quarante fois plus vite que le temps réel. Le téléchargement d'une voix compacte fait entre 2,5 Mo (Hadi) et 28 Mo (Bassam), et celui d'une voix premium entre 72 Mo (Saleh) et 278 Mo (Gilles).

## Limites connues

- Jamal lit dans un style classique, et les voix entraînées sur de la parole synthétique héritent de son caractère.
- Rawi peut se tromper de voyelle pour un mot lu seul (comme le passif حُبِسَتِ). Ajoutez vos propres harakat, ou une entrée dans le dictionnaire de prononciation, pour corriger un mot.
- Reem et Aseel me sont parvenues déjà construites ; la correction du lam emphatique dans le nom d'Allah ne les a donc pas atteintes.
