# Utilisation et paramètres

## Les paramètres de la voix

Ils se trouvent dans les paramètres Parole de NVDA (NVDA+Contrôle+V) une fois Fasih choisi. La voix secondaire et sa vitesse, les désinences casuelles complètes, la relecture, le texte mixte, les voix pour les nombres et les symboles et le diacritiseur sont aussi dans la boucle des paramètres du synthétiseur (NVDA+Contrôle avec les flèches). Les paramètres de qualité sonore (Clarté, Souffle, Accentuation, Correction des consonnes et le post-filtre de modulation) réécrivent les fichiers des voix ; ils ne sont donc que dans la fenêtre.

- **Voix** : la voix arabe principale.
- **Voix secondaire (pour le texte non arabe)** : la voix qui lit le texte qui n'est pas arabe. Automatique choisit une voix dans la langue de l'interface de NVDA s'il y en a une (Elise quand NVDA est en français), sinon une voix anglaise (Bdl, fournie), sinon la première voix RHVoice qui n'est pas arabe. Elle ne peut pas être désactivée : s'il n'y a aucune autre voix, la voix arabe lit le texte latin dans une translittération arabe approximative au lieu de rester muette.
- **Vitesse de la voix secondaire** : 50, la valeur par défaut, est la vitesse de la voix principale. Baissez-la si la voix secondaire paraît plus rapide que la voix arabe, montez-la si elle paraît plus lente : 0 est la moitié de la vitesse de la voix principale et 100 le double. Elle suit la vitesse principale quand vous la changez, et la conversion de texte en audio l'utilise aussi.
- **Clarté** : l'intensité avec laquelle le post-filtre rend la voix plus nette. Une valeur plus haute est plus claire et plus incisive, une valeur plus basse plus douce.
- **Souffle dans la voix** : de « Naturelle (recommandé) » à « Très faible ». Réduit le bruit de souffle d'une voix compacte.
- **Accentuation (son plus net)** : un spectre plus détaillé. N'apparaît que si les voix sont réécrites à partir de leurs données d'entraînement avec `FASIH_SHARP=1` ; ce réglage n'est donc pas dans les versions publiées, pour qu'elles restent petites.
- **Son plus vivant (post-filtre de modulation)** : activé par défaut. Il rend une partie du mouvement naturel de la voix d'un instant à l'autre, tel que mesuré sur les enregistrements de chaque voix ; les voix sont donc plus vivantes et moins étouffées. Désactivez-le pour entendre les voix telles qu'elles ont été entraînées.
- **Correction des consonnes (ق ط ش plus nettes, son parfois étouffé)** : supprime la toux soufflée que certaines voix font sur ق, ط et ش, au prix d'un son un peu plus étouffé. Désactivé par défaut.
- **Diacritiseur** : « Rawi + Barq (le plus précis) », par défaut, « Rawi », ou « Barq (le plus rapide) ». Voir Diacritisation ci-dessous.
- **Lire les émojis et les symboles par leur nom**.
- **Forme pausale (waqf) à la fin des phrases** : le dernier mot d'une phrase est lu sous sa forme pausale.
- **Relecture : lire les harakat exactement comme elles sont écrites** : pour vérifier un texte vocalisé (une leçon, un poème, le Coran en écriture othmanienne) : Fasih ne change aucune des harakat de l'auteur, ne supprime pas la terminaison du dernier mot, traite les signes d'arrêt du mushaf comme des pauses et lit à part le numéro du verset. Fasih ne prétend pas réciter. Désactivé par défaut.
- **Désinences casuelles complètes (lecture classique)** : désactivé par défaut ; les désinences sont donc omises au milieu d'un groupe, comme lisent la plupart des gens (une virgule est aussi une pause). Activez-le pour un i'rab complet, dernier mot de la phrase compris (la forme pausale n'est alors pas appliquée).
- **Texte mêlant arabe et latin** : Automatique (le texte latin va à la voix secondaire tel qu'il est écrit, avec un nombre placé juste avant un mot latin, comme dans 5 PM), Arabe d'abord (nombres, symboles et chiffres romains en arabe), ou Voix secondaire d'abord (les nombres aussi).
- **Nombres lus par** et **Noms de la ponctuation et des symboles lus par** : Automatique (chacun suit le texte qui l'entoure), Voix principale ou Voix secondaire. Le nom d'un symbole est dit dans la langue de la voix que vous choisissez (فاصلة ou virgule), d'après la liste de NVDA pour cette langue. Un nombre à l'intérieur d'un mot, d'un numéro de version ou d'une adresse web (mp3, v2.5) reste avec lui.
- **Commencer à parler sans silence initial** : activé par défaut. Les voix placent de 40 à 50 millièmes de seconde de silence avant leur premier son ; Fasih les réduit à 5, et la parole commence donc plus tôt après une touche.
- **Longueur maximale d'un morceau de phrase** : combien de caractères d'une phrase longue sont donnés à la voix en une fois (400 par défaut ; une phrase n'est coupée qu'à sa fin, à une virgule ou à un espace). 0 lui donne chaque phrase entière, quelle que soit sa longueur, mais la parole peut alors mettre plus de temps à commencer. Ce réglage s'applique à toutes les voix de Fasih, voix facultatives comprises, et dans Convertir un texte en audio.

### La lecture des nombres et des signes en arabe

Chacun de ces réglages a sa propre case à cocher dans les paramètres Parole, et tous sont activés par défaut sauf la date hégirienne :

- **Accorder les nombres avec le nom compté** : « 2 رسالة » se lit رسالتان.
- **Lire les dates en toutes lettres**, y compris les dates hégiriennes écrites en chiffres (15/3/1446هـ).
- **Ajouter la date hégirienne après une date** (désactivé par défaut).
- **Lire les heures en toutes lettres** (14:30 comme heure du jour).
- **Lire les prix avec leur monnaie en toutes lettres**.
- **Lire les abréviations en entier** (د. lu دكتور, ص 45 lu صفحة).
- **Lire en entier les formules de respect** (ﷺ, (ص), (رض)).
- **Lire les codes et les numéros de téléphone chiffre par chiffre**.

Le débit, la hauteur, le volume et le débit accéléré sont les paramètres habituels de NVDA, et fonctionnent avec toutes les voix. Le débit 50 est la vitesse propre de la voix.

## L'arabe avec l'anglais ou le français

Chaque texte est découpé selon l'écriture : l'arabe va à la voix arabe que vous avez choisie, et tout le reste à la voix secondaire. Quand une page web ou un document indique la langue d'un passage, et que le changement automatique de langue est activé dans NVDA, ce passage est lu par une voix installée de cette langue, même avec une voix bilingue, et d'abord par une voix de la même région s'il y en a une (en-GB trouve une voix britannique avant une voix américaine). Le texte anglais qui n'est pas signalé reste à la voix bilingue elle-même. Choisissez Elise comme voix secondaire pour que le texte latin soit lu en français ; Fasih ajoute alors les liaisons françaises (les‿amis) et développe les abréviations courantes. Un texte dans une écriture qu'aucune voix ne lit (cyrillique ou chinois, par exemple) est annoncé par «نص بلغة أخرى» (texte dans une autre langue) au lieu d'être passé sous silence. Les voix arabes et anglaises ont un volume équilibré ; le son ne saute donc pas en passant de l'une à l'autre, et un limiteur à anticipation abaisse les crêtes fortes au lieu de les écrêter.

## Diacritisation

Le texte est diacritisé avant d'être prononcé, et les harakat que vous avez écrites vous-même restent telles quelles ; un mot que vous avez entièrement vocalisé est lu exactement comme vous l'avez écrit. Le diacritiseur par défaut depuis la version 2.1 est Rawi + Barq : Rawi lit le texte, et là où il hésite sur un mot, le mot entier est pris chez Barq, car leurs erreurs sont différentes ; ensemble, ils en font moins que chacun seul : dans un test sur l'actualité et des articles en arabe standard moderne, environ une erreur sur sept de moins que Rawi. Ceux qui utilisaient Rawi dans la version 2.0 sont passés une fois à Rawi + Barq, et Fasih respecte leur choix s'ils reviennent à Rawi.

- **Rawi** (Rawi v3, Apache-2.0) est un petit modèle neuronal entraîné sur des textes variés, que j'ai ensuite adapté à Fasih. Il fonctionne dans NVDA comme une petite bibliothèque écrite en C (`rawi.dll`), comme Barq, sans numpy ni onnxruntime, car charger deux copies de ces bibliothèques venant d'extensions différentes peut bloquer NVDA. Si la bibliothèque ne peut pas être chargée, le même moteur fonctionne comme petit programme auxiliaire (`rawi_host.exe`).
- **Barq** (GPL-3.0 ; Fasih contient sa version du 20 décembre 2026) est le diacritiseur de PlanetBlindTech, écrit par Shamseddin. Il fonctionne dans NVDA comme une petite bibliothèque, sans numpy ni onnxruntime, et il est bien plus rapide que Rawi. Dans mes tests, il fait moins d'erreurs que Rawi sur les phrases modernes, l'actualité et les textes classiques, tandis que Rawi reste meilleur sur son propre genre de textes ; c'est pourquoi le réglage par défaut les combine.

La parole commence avec la première partie prête d'un énoncé pendant que le reste se prépare, et appuyer sur Contrôle arrête la préparation en même temps que le son.

## Le dictionnaire de prononciation

Dans le menu Outils, choisissez Fasih, puis Dictionnaire de prononciation. Il liste les mots que vous voulez que Fasih dise autrement. Ajoutez le mot tel qu'il est écrit et la façon dont il se prononce (diacritisez-le autant que nécessaire), appuyez sur Écouter pour l'entendre, et OK l'applique aussitôt. Un mot est reconnu quels que soient ses diacritiques, et avec les lettres و ف ب ل ك attachées (une entrée pour جبران corrige aussi لجبران), mais jamais à l'intérieur d'un mot plus long. Les entrées sont conservées dans `%APPDATA%\nvda\Fasih-config\user-dic.json`.

## Diacritiser un texte

Dans le menu Outils, choisissez Fasih, puis Diacritiser un texte. Cet outil ajoute les harakat à un texte arabe de n'importe quelle longueur, quel que soit le synthétiseur utilisé par NVDA. Tapez ou collez le texte, ou ouvrez un fichier texte ou un fichier Word (.docx), choisissez Rawi ou Barq, et appuyez sur Diacritiser. Vous pouvez garder les harakat déjà présentes dans le texte ou le faire diacritiser de nouveau. Les longs textes sont traités paragraphe par paragraphe avec une barre de progression, Arrêter conserve ce qui est fait, et le résultat peut être copié ou enregistré dans un fichier texte. La fenêtre se souvient de son choix de diacritiseur, indépendamment de celui avec lequel Fasih parle.

### Le Coran

Fasih lit le texte du mushaf en écriture othmanienne (les textes de Tanzil et du Complexe du roi Fahd), dans l'écriture des mushafs de l'Inde et du Pakistan, dans la lecture de Warsh, et dans l'orthographe ordinaire : les lettres d'ouverture par leur nom, les signes et les lettres spéciales comme il se doit, un mot avant un signe d'arrêt comme on s'y arrête, et ce que le texte marque comme assimilé ou changé est lu ainsi (مِّن رَّبِّهِمْ, مِنۢ بَعْدِ). J'ai parcouru pour cela tous les versets du mushaf, soit 6 236. Pour une vérification minutieuse, activez « Relecture : lire les harakat exactement comme elles sont écrites ».

## Convertir un texte en audio

Dans le menu Outils, choisissez Fasih, puis Convertir un texte en audio. Cet outil crée un fichier audio à partir d'un livre, d'un document ou d'un texte que vous collez, quel que soit le synthétiseur utilisé par NVDA : NVDA continue de parler pendant la conversion, et vos paramètres Fasih ne changent pas. Le texte brut, Word (.docx), OpenDocument (.odt), RTF, EPUB, FictionBook (.fb2), les pages web et Markdown sont lus directement ; les anciens fichiers Word (.doc), les PDF et les autres formats que Word sait ouvrir sont lus par Microsoft Word s'il est installé.

Choisissez la voix, la voix pour les autres langues, le débit (avec le débit accéléré), la hauteur et le volume, le format (MP3, Opus ou WAV) et sa qualité, et l'emplacement du fichier, puis appuyez sur Convertir. Plusieurs voix parlent à la fois, une par cœur du processeur (jusqu'à 32, selon la mémoire), avec une priorité inférieure à la normale pour que NVDA reste en premier ; une minute de parole prend environ une ou deux secondes sur un ordinateur à quatre cœurs ou plus. Deux réglages donnent la durée du silence entre les phrases et entre les paragraphes : comme les pauses de la voix quand elle parle, ou un nombre de millièmes de seconde (de 100 à 3000) ; par défaut, les pauses propres de la voix entre les phrases et 600 entre les paragraphes. Si vous arrêtez une conversion puis convertissez le même texte avec les mêmes réglages, elle propose de reprendre là où elle s'est arrêtée.

## Télécharger et enregistrer des voix

La fenêtre Télécharger des voix est expliquée dans [Installation](01-install.md). Espace coche ou décoche une voix, et Installer, Supprimer et Enregistrer dans un dossier agissent alors sur toutes les voix cochées, ou sur la voix courante si aucune n'est cochée. « Enregistrer dans un dossier » garde les voix comme paquets de voix (zip) ou comme extensions prêtes à l'emploi (nvda-addon) qui s'installent en les ouvrant, et une voix installée est exportée depuis votre ordinateur au lieu d'être téléchargée de nouveau. « Installer une voix depuis un fichier », dans le menu Fasih, installe un paquet de voix venant de l'outil d'entraînement ou de n'importe qui, officiel ou non, ainsi que les extensions de voix RHVoice et les dossiers de voix compressés. « Exporter des voix » enregistre n'importe quelle voix Fasih de votre ordinateur, même entraînée par vous, comme paquet ou comme extension là où vous le choisissez.

## Réseaux des voix (voix premium)

Dans le menu Outils, choisissez Fasih, puis Réseaux des voix, qui liste les voix premium installées. Cochez une voix pour lui donner un petit réseau de neurones qui a appris, à partir de ses enregistrements, comment ses sons se suivent réellement ; Fasih s'en sert pour choisir les morceaux enregistrés à assembler, et les enregistrements eux-mêmes restent tels quels. Une voix apprend une seule fois, quand vous la cochez pour la première fois (une à trois minutes, pendant lesquelles vous pouvez continuer à utiliser NVDA), et garde ce qu'elle a appris dans son dossier (`join.fasihnet`, environ 25 Mo pour une grande voix). La décocher arrête le réseau en moins de deux secondes et conserve ce qui a été appris ; la cocher de nouveau est donc immédiat. Mettre à jour un paquet de voix remplace son dossier ; cochez de nouveau la voix pour qu'elle réapprenne. Une voix n'apprend jamais d'elle-même : seulement quand vous la cochez ou appuyez sur Réapprendre.

## Les voix facultatives

Aucune de ces voix n'est fournie avec Fasih, et les voix neuronales, Phonon et Tiny-voca ne fonctionnent pas dans NVDA mais dans un programme séparé. Chaque sorte a sa fenêtre dans le menu Fasih : cochez ce que vous voulez avec Espace et appuyez sur Télécharger les éléments cochés, et la fenêtre ajoute ce qui manque ; Supprimer les éléments cochés efface ce que vous ne voulez plus. Elles sont conservées dans `Fasih-config` ; mettre Fasih à jour n'y touche donc pas. Les voix arabes parmi elles lisent le texte préparé par Fasih : diacritisé par son diacritiseur, avec ses nombres, ses dates et votre dictionnaire de prononciation, et la voix secondaire de Fasih lit le texte latin dans leur parole.

- **Voix neuronales** : les modèles MixerTTS (complet et Lite) et FastPitch de nipponjo, avec quatre locuteurs chacun, et Khaled Neural, que j'ai fait, avec le vocodeur Vocos à 22 ou 44 kHz. Une voix demande trois téléchargements : le moteur neuronal, un modèle et un vocodeur (environ 90 Mo pour MixerTTS avec Vocos 22). Il y a aussi des voix MixerTTS anglaises, à choisir comme voix secondaire. Leurs paramètres : le vocodeur, la réduction du bruit, la vitesse maximale à laquelle le modèle parle lui-même, et l'attente avant de parler pour que la parole ne s'interrompe jamais.
- **Voix Cadence Pulse** : un très petit moteur hors ligne de Zakaria Belhadi (Notex29), avec deux voix arabes (Tariq et Layla) et deux voix anglaises (Daniel et Claire). Le moteur fait environ 0,4 Mo, l'arabe 0,15 et l'anglais 2,8. Gratuit, mais son code n'est pas ouvert.
- **Voix Phonon** : le modèle Phonon de Gradium, avec le moteur d'exécution Windows et les paquets de langue que publie OnjLouis. Six voix arabes (Bilal, Ammar, Suhaib, Asma, Zainab et Tala) qui lisent chaque haraka qu'elles reçoivent, et des voix dans de nombreuses langues à choisir comme voix secondaires. Le moteur fait environ 126 Mo et chaque paquet de langue environ 100. Il faut un processeur doté d'AVX2, et l'usage est uniquement non commercial (CC BY-NC 4.0). Ses paramètres comprennent l'utilisation des diacritiques propres à Phonon, la prononciation de la haraka finale, la variation, l'attente avant de parler, la préparation de la phrase suivante pendant que celle-ci est lue, et la carte graphique.
- **Voix Tiny-voca** : de très petites voix neuronales (environ 21 Mo pour la plupart des modèles) que de nombreux auteurs ont publiées sur Hugging Face : 39 modèles et 139 voix, en arabe et dans 19 autres langues, et ceux publiés plus tard à mesure qu'ils paraissent. Les voix arabes, persanes et ourdoues sont des voix principales, chacune lue selon les règles de sa langue, les autres des voix secondaires. Les voix égyptiennes, levantines et saoudiennes parlent leur dialecte, et les voix bilingues lisent elles-mêmes l'anglais ; les deux se règlent dans les Paramètres de la fenêtre. Elles utilisent le moteur neuronal, et chaque modèle a la licence de son auteur, indiquée dans la fenêtre.

Chaque paramètre est expliqué dans la page d'aide de l'extension (Outils, Fasih, Aide de Fasih).

## Fasih dans d'autres programmes (SAPI5)

Dans le menu Outils, choisissez Fasih, puis activez « Voix Fasih dans d'autres programmes (SAPI5) », et les voix de Fasih apparaissent parmi les voix de Windows dans JAWS, les lecteurs de livres et tout programme qui utilise les voix de Windows, en 64 bits et en 32 bits. Il n'y a pas de second Fasih : une petite bibliothèque (`fasih_sapi_x64.dll`, et `fasih_sapi_x86.dll` pour les programmes 32 bits) remet le texte à un programme auxiliaire qui fait fonctionner le synthétiseur de Fasih depuis le dossier même de l'extension, avec vos paramètres NVDA et votre dictionnaire de prononciation, puis renvoie le son au programme, avec les limites des phrases et les marques pour les programmes qui suivent la lecture. Chaque mise à jour de l'extension, et chaque voix que vous installez ou supprimez, parvient donc aux autres programmes au démarrage suivant de NVDA. Windows demande une seule fois l'autorisation d'un administrateur pour les enregistrer ; ensuite, les désactiver et les réactiver est immédiat, et quand vous les désactivez, Fasih propose de les retirer complètement de Windows. La première fois, il télécharge le petit Python de python.org (11 Mo, vérifié), sauf si l'outil d'entraînement l'a déjà téléchargé. Les programmes ouverts doivent être redémarrés pour voir les voix, et la première phrase dans chaque programme prend quelques secondes, le temps que Fasih démarre. Si une voix ne parle pas dans un programme, `%LOCALAPPDATA%\Fasih\sapi\host.log` contient des détails qui aident à en trouver la raison.

## Où sont conservés les paramètres

- Les paramètres de la voix : dans les paramètres ordinaires de NVDA (nvda.ini).
- Le dictionnaire de prononciation, les voix facultatives et les fichiers propres à Fasih : `%APPDATA%\nvda\Fasih-config`.
- Les voix téléchargées : des extensions NVDA nommées `RHVoice-voice-fasih-<id>` dans `%APPDATA%\nvda\addons`.
