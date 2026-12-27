---
title: "Schematik.io"
date: "2026-12-27T16:32:29"
lastmod: "2026-12-27T16:33:42"
author: "Franic"
featureimage: "images/featured.png"
categories: ["Microclub"]
tags: ["Arduino", "hardware", "programmation"]
url: "/2026/12/27/schematik-io/"
wordpress_id: 6047
comment_count: 1
---

J’ai trouvé ce logiciel particulièrement ludique. Si je regrette qu’il rende l’électronique encore un peu plus virtuelle, il pourrait néanmoins susciter l’envie de passer de la simulation à la réalisation concrète d’un projet.

Une fois le logiciel en ligne ouvert, j’ai demandé ceci :

*je désire faire une horloge avec un esp32 et un afficheur SSD1306. Je désire mettre à jour l’heure à l’aide du terminal sériel et afficheur l’heure sous forme analogique et numérique.*

Voici ce que j’ai reçu en retour après 40 secondes :

[![](images/2026-12-27_16h06_45-1.png)](images/2026-12-27_16h06_45-1.png)

[![](images/2026-12-27_16h07_07-1.png)](images/2026-12-27_16h07_07-1.png)

Sur la partie droite de l’écran, le schéma de raccordement est apparu :

[![](images/2026-12-27_16h09_37.png)](images/2026-12-27_16h09_37.png)

En cliquant sur le bouton Simulate tout en haut de la fenêtre, le simulateur apparait :

[![](images/2026-12-27_16h10_23.png)](images/2026-12-27_16h10_23.png)

En appuyant sur le bouton orange Run, le logiciel est compilé, et l’esp se met en route …

Sur l’affichage nous pouvons lire : Reglage par USB, Envoyer HH :MM :SS

[![](images/2026-12-27_16h13_35.png)](images/2026-12-27_16h13_35.png)

Dans la fenêtre du terminal, nous pouvons écrire l’heure : par exemple 16 :05 :00

[![](images/2026-12-27_16h14_55.png)](images/2026-12-27_16h14_55.png)

Et comme par magie, l’heure s’affiche et la trotteuse avance chaque seconde !

[![](images/2026-12-27_16h16_29.png)](images/2026-12-27_16h16_29.png)

Vous désirez voir le code ? alors il suffit de cliquer sur le bouton \<\>Code tout en haut :

[![](images/2026-12-27_16h18_20.png)](images/2026-12-27_16h18_20.png)

Le code apparaitra et vous pourrez le modifier, le recompiler à votre guise.

[![](images/2026-12-27_16h18_48.png)](images/2026-12-27_16h18_48.png)

Amusez-vous bien !

## Commentaires

### Nicolas Jeanmonod — 27 décembre 2026 à 22:35

Joli, merci Laurent !

J’ai essayé de faire refaire ma plateforme de Stewart à [https://www.schematik.io/](https://www.schematik.io/), mais je crois que ça demandera un peu de patience  …
