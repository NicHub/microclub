---
title: "CABLE Input/Ouput Routing"
date: "2026-11-26T13:24:13"
lastmod: "2026-11-26T13:24:14"
author: "Jean-Marc Paratte"
featureimage: "images/featured-audio-routing.webp"
categories: ["Microclub"]
tags: []
url: "/2026/11/26/cable-input-ouput-routing/"
wordpress_id: 5966
comment_count: 0
---

### CABLE Input copie l’entrée audio vers le HP et vers CABLE Output, exact?

<mark>**Non, par défaut, CABLE Input envoie le son uniquement vers CABLE Output et ne le diffuse pas sur vos haut-parleurs (HP).**</mark> Ce pilote fonctionne comme un câble virtuel reliant directement une sortie à une entrée sans redirection automatique vers votre carte son physique.

Fonctionnement par défaut de VB-Cable

-   **CABLE Input (Lecture)** : Il apparaît dans vos périphériques de lecture Windows. Tout son envoyé vers ce périphérique est capturé par le câble virtuel et devient inaudible sur vos enceintes.
-   **CABLE Output (Enregistrement)** : Il apparaît dans vos périphériques d’enregistrement. Il reçoit exactement le flux audio envoyé dans CABLE Input pour le transmettre à un autre logiciel (comme OBS, Discord ou Audacity).

Comment entendre le son sur vos HP en même temps

Pour écouter le flux audio sur vos haut-parleurs tout en l’envoyant vers CABLE Output, vous devez activer l’écoute dans Windows :

-   **Ouvrir les paramètres son** : Faites un clic droit sur l’icône du haut-parleur dans la barre des tâches et sélectionnez **Sons** (ou *Autres paramètres audio* sous Windows 11).
-   **Accéder à l’onglet Enregistrement** : Repérez **CABLE Output**, faites un clic droit dessus et choisissez **Propriétés**.
-   **Activer l’écoute** : Allez dans l’onglet **Écouter**, cochez la case **Écouter ce périphérique**, puis sélectionnez vos haut-parleurs ou votre casque dans le menu déroulant avant de valider.

Souhaitez-vous configurer **VB-Cable** avec un logiciel précis (comme OBS, Discord ou Voicemeeter) pour que je vous indique le routage exact à appliquer ?

### et pour W11, où est le réglage  » Activer l’écoute « ?

<mark>**Sous Windows 11, l’option « Écouter ce périphérique » se trouve toujours dans le panneau de configuration audio classique, accessible via le menu « Autres paramètres audio ».**</mark> Microsoft n’a pas encore déplacé ce réglage précis dans la nouvelle interface des paramètres modernes.

Étapes pour accéder au réglage sous Windows 11

-   **Ouvrir les paramètres son** : Faites un clic droit sur l’icône du **haut-parleur** tout en bas à droite (dans la barre des tâches) et cliquez sur **Paramètres audio**.
-   **Lancer l’ancien panneau** : Faites défiler la page tout en bas jusqu’à la section *Avancé* et cliquez sur **Autres paramètres audio**.
-   **Sélectionner le câble virtuel** : Dans la petite fenêtre qui s’ouvre, allez dans l’onglet **Enregistrement**, faites un clic droit sur **CABLE Output** et cliquez sur **Propriétés**.
-   **Activer l’écoute** : Ouvrez l’onglet **Écouter**, cochez la case **Écouter ce périphérique**, choisissez vos haut-parleurs ou votre casque dans le menu déroulant *Lire sur ce périphérique*, puis cliquez sur **Appliquer** et **OK**.

Si l’option **Autres paramètres audio** n’apparaît pas ou si vous constatez un **décalage audio (latence)** entre le son et l’image après cette manipulation, dites-le-moi pour que je vous montre comment le corriger.
