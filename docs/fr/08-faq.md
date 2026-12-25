# Questions et problèmes

## Que choisir, une voix compacte ou une voix premium ?

Une voix compacte est plus claire, plus rapide et plus petite, et convient le mieux à une lecture longue et rapide avec un lecteur d'écran. Une voix premium est plus proche de la voix et de l'intonation d'une personne, et convient à une écoute confortable et à une lecture posée. Essayez les deux avec le bouton Écouter de la fenêtre de téléchargement, et voyez les mesures dans [Les voix](02-voices.md).

## J'ai installé une voix et je ne la trouve pas dans les paramètres.

Les voix sont disponibles après le redémarrage de NVDA.

## Une voix se trompe dans les voyelles d'un mot.

Ajoutez vos propres harakat dans le texte, ou ajoutez le mot au dictionnaire de prononciation avec les bons diacritiques, ou essayez l'autre diacritiseur (Rawi ou Barq) dans les paramètres de la voix.

## Le texte anglais est lu avec une étrange prononciation arabe.

Aucune voix secondaire n'est installée. Fasih est fourni avec Bdl ; vérifiez donc que Voix secondaire est réglée sur Automatique ou sur une voix anglaise.

## La voix paraît étouffée.

Vérifiez que « Son plus vivant (post-filtre de modulation) » est activé, augmentez la clarté, et désactivez la correction des consonnes si elle est activée.

## J'entends un souffle ou une toux sur ق, ط et ش.

Avec une voix compacte : diminuez « Souffle dans la voix », ou activez la correction des consonnes.

## Comment faire lire toujours les nombres ou les noms des symboles en arabe, ou en anglais ?

Avec « Nombres lus par » et « Noms de la ponctuation et des symboles lus par » dans les paramètres Parole : la voix principale ou la voix secondaire. Automatique suit le texte lui-même.

## NVDA est lent ou se bloque quand il parle.

Rawi fonctionne dans un programme séparé pour ne pas entrer en conflit avec d'autres extensions, et NVDA l'attend au plus une seconde après la première fois. Si les retards se répètent, essayez Barq seul, bien plus rapide. Avec les voix Phonon ou neuronales sur un ordinateur lent, activez « Attendre avant de parler pour que la parole ne s'interrompe jamais » dans leurs paramètres.

## Je n'entends rien après avoir choisi Fasih.

Redémarrez NVDA. S'il revient avec une autre voix, c'est que Fasih n'a pas pu démarrer ; Fasih vous le dit au démarrage suivant et nomme la voix que NVDA utilise à la place, et le journal de NVDA en donne la raison. Réinstaller Fasih règle généralement le problème.

## NVDA parle de nouveau avec une autre voix.

Soit Fasih n'a pas démarré (voir la question précédente), soit la voix que vous aviez choisie n'est plus installée ; Fasih vous dit alors une seule fois quelle voix il utilise à la place. Téléchargez de nouveau la voix depuis Outils, Fasih, Télécharger des voix.

## Le téléchargement d'une voix a échoué.

Fasih donne la raison en une phrase : Internet est inaccessible, il n'y a pas assez d'espace sur le disque, le fichier est arrivé endommagé, ou le serveur ne l'a pas envoyé. Réessayez une fois la cause réglée.

## Comment supprimer Fasih ?

Dans l'Add-on Store de NVDA, parmi les extensions installées. Les voix que vous avez téléchargées, vos paramètres et votre dictionnaire restent en place, pour que vous les retrouviez si vous le réinstallez. Pour tout supprimer, supprimez d'abord les voix dans Fasih > Télécharger des voix, et désactivez les voix de Fasih dans d'autres programmes si elles sont activées, en laissant Fasih les retirer de Windows ; supprimez ensuite Fasih, puis le dossier `Fasih-config` du dossier de configuration de NVDA.

## Comment signaler un problème ?

Outils, Fasih, Signaler un problème copie une courte description de votre configuration (les versions, la voix et les voix installées, sans aucun texte que vous avez lu) et ouvre la page Issues sur GitHub. Collez-y la description, dites ce que vous avez fait et ce qui s'est passé, et joignez si possible le journal de NVDA (menu NVDA, Outils, Voir le journal).

## Puis-je utiliser les voix dans un projet commercial ?

Cela dépend de la voix : la licence de Fasih est la GPL-3.0, mais certaines voix ont les conditions de leurs sources (Nabil, Evan et Ahmed sont réservées à un usage non commercial, tout comme les voix Phonon facultatives). Voir [Remerciements et licences](09-credits.md) et le dossier `licenses/`.

## Puis-je entraîner ma propre voix ?

Oui : dans le menu Outils, choisissez Fasih, Entraîner une voix, ou utilisez une seule commande depuis le dépôt. Voir [Entraîner des voix](06-training.md).

## Puis-je utiliser les voix de Fasih dans JAWS ou dans un lecteur de livres ?

Oui : activez « Voix Fasih dans d'autres programmes (SAPI5) » dans le menu Fasih. Voir [Utilisation et paramètres](03-using.md).

## Comment faire un livre audio ?

Dans le menu Outils, choisissez Fasih, Convertir un texte en audio, et ouvrez le livre. Voir [Utilisation et paramètres](03-using.md).

## Fasih fonctionne-t-il sur iPhone ou Android ?

Oui, dans deux versions faites par d'autres avec ma bénédiction. Voir [Installation](01-install.md).

## Dans quelle langue apparaissent les menus de Fasih ?

Dans la langue de NVDA quand c'est l'arabe ou le français, sinon en anglais.
