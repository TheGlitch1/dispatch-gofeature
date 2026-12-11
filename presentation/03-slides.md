---
marp: true
# Thème : orange-dark (thème du projet, déclaré dans .vscode/settings.json)
# Thèmes intégrés à Marp, sans configuration : default · gaia · uncover
theme: orange-dark
paginate: true
lang: fr
title: Activer une fonctionnalité sans redéployer
description: Feature flags, du test ciblé au retour arrière — démo Dispatch
footer: Feature flags · Yassine
---

<!-- _class: lead -->
<!-- _paginate: false -->
<!-- _footer: '' -->

# Le nouveau tri est prêt. Qui doit le voir ?

La QA doit l’essayer sur la file d’interventions. Les opérateurs gardent leur tri habituel.

**Comment faire avec le même déploiement ?**

<!--
J’ai une seule API à livrer. La QA me demande le nouveau tri pour pouvoir l’essayer ; les opérateurs, eux, veulent retrouver leur file dans le même ordre demain matin. Comment faire avec le même déploiement ? Je vous laisse quelques secondes pour y réfléchir.
-->

---

<!-- _class: lead -->
<!-- _paginate: false -->
<!-- _footer: '' -->

# Activer une fonctionnalité sans redéployer

Feature flags, du test ciblé au retour arrière

*Démo Dispatch · Symfony · API Platform · OpenFeature · GO Feature Flag*

<!--
Je vais garder les deux tris dans la même version de Dispatch. Ce que je veux pouvoir changer, c’est qui utilise lequel, et à quel moment je reviens à l’ancien. Voyons d’abord ce qui se passe quand je n’ai pas ce choix.
-->

---

<!-- header: 'Partie 1 · Le problème' -->

# Une situation que tout le monde a vécue

![w:1100](diagrams/01-bug-cycle.svg)

- Pendant tout ce temps, **les utilisateurs subissent le bug**
- Revenir en arrière demande **un nouveau déploiement**

> Et si on pouvait simplement **l'éteindre** ?

<!--
Je livre un changement, puis un utilisateur me signale que quelque chose ne va pas. Même si j’ai déjà le correctif, il faut encore le tester et le déployer. Pendant ce temps, l’utilisateur subit le problème. Et si je pouvais d’abord éteindre la nouveauté, puis chercher la cause ?
-->

---

# L'idée en une phrase

Un **feature flag** est un interrupteur dans le code, piloté **de l'extérieur du code**.

![w:860](diagrams/02-switch.svg)

Les deux versions sont livrées. **La configuration choisit** laquelle s'exécute.

<!--
Je pense à un aiguillage : les deux voies sont déjà posées. Pour le prochain train, je déplace le levier, je ne reconstruis pas la voie. Ici, les voies sont mes deux fonctions de tri ; le levier, c’est la valeur du flag au moment où l’API traite la demande.
-->

---

<!-- header: 'Partie 2 · Les notions de base' -->

# Déployer ≠ Activer

- **Déployer** — mettre une nouvelle version du **code** en production
- **Activer** (release) — rendre la **fonctionnalité visible** aux utilisateurs

![w:1000](diagrams/03-deploy-release.svg)

<!--
Je déploie le nouveau code quand il est prêt. Je peux attendre le créneau de la QA pour l’activer : pas besoin d’une deuxième livraison ce matin-là. Voilà deux décisions que je peux prendre séparément. Qu’est-ce que ça me permet en pratique ?
-->

---

# À quoi ça sert concrètement

| Usage | En pratique |
|---|---|
| **Kill switch** | Couper **en urgence** une fonctionnalité qui pose problème, en quelques secondes |
| **Release progressive** | Une équipe pilote d'abord, puis 10 %, 50 %, 100 % des utilisateurs |
| **Test en production** | Seule la **QA** voit la nouveauté, sur les vraies données |
| **Expérimentation (A/B)** | Deux versions pour deux groupes, on **compare** les résultats |

<!--
Si je veux limiter l’exposition, je commence par la QA ou par un petit pourcentage des utilisateurs. Si je veux comparer deux versions, je définis aussi ce que je vais mesurer. Et si je dois arrêter l’essai, je coupe le flag. Dans Dispatch, je vais surtout vous montrer le test réservé à la QA et cet arrêt volontaire.
-->

---

# Ce que les feature flags coûtent

| Risque | Comment le limiter |
|---|---|
| Plus de code et de scénarios à tester | Tester le comportement avec le flag activé et désactivé. |
| Des flags oubliés deviennent une dette | Donner un responsable et une date de retrait à chaque flag temporaire. |
| Une dépendance supplémentaire peut tomber | Choisir une valeur de repli adaptée et rendre son utilisation visible. |

<!--
Dès mon premier flag, j’ai deux chemins à vérifier au lieu d’un. Si je laisse les flags s’accumuler, leurs combinaisons se multiplient et je finis par ne plus savoir lesquels je peux retirer. Et si je dépends d’un moteur, je dois prévoir son absence. Pendant la démo, je l’arrêterai : vous verrez non seulement quel tri prend le relais, mais aussi comment je sais que je suis en mode dégradé.
-->

---

# Le vocabulaire minimal

| Terme | Signification | Dans Dispatch |
|---|---|---|
| **Flag** | Le nom de l'interrupteur | `smart_dispatch` |
| **Variation** | Une valeur possible | `priority` (true) · `arrival` (false) |
| **Valeur de repli** | Si on ne peut pas décider | `false` |
| **Contexte** | *Qui* demande | profil `standard` ou `qa` |
| **Ciblage** | Telle variation pour tel contexte | QA → `priority` |

<!--
Dans Dispatch, je pose toujours la même question : est-ce que j’active smart_dispatch ? La variation me donne la réponse. Si je ne peux pas l’obtenir, j’utilise la valeur de repli. À la troisième étape, j’ajoute une information, le profil : c’est le contexte. La règle qui utilise ce profil pour choisir la variation, c’est le ciblage.
-->

---

<!-- header: 'Partie 3 · Le cas d’étude' -->

# L'application Dispatch

- Une file d'**interventions terrain** — coupures, équipements en alerte…
- Chaque intervention a une **criticité** et parfois une **échéance**
- **Symfony + API Platform**, front **Vue**, le tout sous **Docker Compose**

![w:1100](diagrams/04-architecture.svg)

> Le navigateur ne lit jamais le flag : **c'est l'API qui décide**.

<!--
Je pars d’une file d’interventions fictives. Quand j’actualise la page, Vue demande la file à l’API. C’est PHP qui choisit le tri et renvoie les interventions déjà classées, avec la source de sa décision. Je n’ai donc pas deux implémentations du tri à synchroniser entre le navigateur et le serveur.
-->

---

# La fonctionnalité pilotée par le flag

| `smart_dispatch` | Règle de tri | Statut |
|---|---|---|
| `false` | **Ordre d'arrivée** — la plus ancienne demande d'abord | Comportement actuel |
| `true` | **Criticité, puis échéance** — les urgences d'abord | Nouvelle règle |

> Le flag change **l’ordre de la file**, pas les interventions qu’elle contient.

<!--
Aujourd’hui, si je suis opérateur, je prends les demandes dans leur ordre d’arrivée. La QA veut essayer une autre consigne : traiter d’abord les plus critiques et, à criticité égale, commencer par l’échéance la plus proche. Je vais garder les mêmes données et ne faire varier que la décision de tri.
-->

---

<!-- header: 'Partie 4 · Trois façons de piloter un flag' -->

# La progression

![w:1000](diagrams/05-stairs.svg)

<!--
Je vais déplacer la décision en trois étapes : d’abord dans l’image de l’API, ensuite dans un fichier que je peux modifier à chaud, enfin dans une règle qui tient compte du profil. À chaque marche, je garde le même flag et les mêmes fonctions de tri.
-->

---

# Étape 1 — Legacy : le flag compilé

- Le flag est un **paramètre Symfony**, figé **dans l'image Docker** au build
- Pour le changer — modifier, **reconstruire**, redéployer

```yaml
# api/config/packages/feature_flags.yaml
parameters:
  feature.smart_dispatch: false
```

> **+** simple, versionné avec le code · **−** basculer = déployer (`docker compose up -d --build api`)

<!--
Je commence avec un booléen dans la configuration Symfony. Docker copie ce fichier dans l’image ; ce n’est pas un volume partagé. Si je mets la valeur à true sur mon poste, l’API en cours d’exécution garde donc l’ancienne. Pour appliquer ma modification, je dois reconstruire et redéployer l’API.
-->

---

# Comment Symfony « reconnaît » le flag

![w:1100](diagrams/06-legacy-chain.svg)

```yaml
# api/config/services.yaml
App\Dispatch\FlagDecision:
  arguments:
    $compiledFlag: '%feature.smart_dispatch%'
```

> **Le code ne lit jamais le fichier** — c'est Symfony qui lui donne la valeur.

<!--
Quand j’écris le nom du paramètre entre deux signes pour cent, je demande à Symfony d’en injecter la valeur dans le constructeur de FlagDecision. Mon code métier reçoit un booléen ; il ne rouvre pas le YAML à chaque demande. Pour pouvoir basculer sans rebuild, je vais changer la façon dont je lis cette valeur.
-->

---

# Étape 2 — Legacy ++ : le fichier relu à chaud

![w:1100](diagrams/07-legacy-plus.svg)

| | |
|---|---|
| **S'améliore** | Bascule **immédiate**, sans build ni redéploiement |
| **Reste** | Toujours **pour tout le monde** · pas de ciblage · pas d'historique |
| **Risque** | Un YAML invalide ramène **tout le monde** au tri habituel |

<!--
Cette fois, je monte un fichier et PHP le relit à chaque requête. Je gagne du temps, mais je n’ai écrit qu’un seul booléen : la QA et les opérateurs basculent ensemble. Si la valeur est illisible ou invalide, l’API renvoie false et l’écran indique « Valeur de repli ». Ce qui me manque ici, c’est une règle par profil.
-->

---

# Étape 3 — OpenFeature + GO Feature Flag

![w:1100](diagrams/08-openfeature.svg)

| Brique | Rôle |
|---|---|
| **OpenFeature** | Un **standard** (CNCF) pour demander la valeur d'un flag, même API dans tous les langages |
| **GO Feature Flag** | Le **moteur** qui décide, à partir de règles relues chaque seconde |
| **Provider** | L'**adaptateur** entre les deux — changer de moteur = changer de provider |

<!--
Avec OpenFeature, j’utilise en PHP une API standard pour demander la valeur du flag. Le provider adapte cet appel à GO Feature Flag. C’est ce moteur, et non le standard, qui évalue mes règles. Regardons celle que j’ai choisie pour la QA.
-->

---

# Le ciblage en pratique

![bg right:42% 88%](diagrams/09-targeting.svg)

```yaml
# flags/flags.goff.yaml
smart_dispatch:
  variations:
    priority: true
    arrival: false
  targeting:
    - query: 'targetingKey eq "dispatch-qa"'
      variation: priority
  defaultRule:
    variation: arrival
```

> La règle vit dans la **config**, jamais dans le code.

<!--
Je pourrais aussi cibler la QA avec un YAML et un if en PHP. La différence ici, c’est que PHP transmet une clé de profil via OpenFeature : dispatch-qa ou dispatch-standard. GO Feature Flag évalue la règle : la première clé reçoit priority ; la seconde passe par la règle par défaut et reçoit arrival. Si je change de groupe pilote, je modifie cette règle à chaud, sans redéployer l’API. Dans cette démo, je choisis le profil dans l’URL ; en production, je le déduirais de l’utilisateur authentifié.
-->

---

# Le repli (fallback)

![w:1000](diagrams/10-fallback.svg)

> **Le moteur de flags ne doit jamais casser l'application** — et on **voit** qu'on est en mode dégradé.

<!--
Je passe false comme valeur de repli à getBooleanDetails. Si le moteur ne répond pas, l’API sert la file dans l’ordre habituel et signale le repli. Ce n’est pas la même chose qu’une réponse false du moteur : dans ce cas, le moteur fonctionne et me dit de ne pas activer le tri. Passons aux deux fenêtres pour voir la différence.
-->

---

<!-- header: 'Partie 5 · Démo' -->
<!-- _class: dense -->

# Démo live

| Temps | Ce qu'on montre |
|---|---|
| Avant | Démarrer Dispatch et ouvrir les fenêtres Standard et QA |
| 0:00 | **Legacy** — comparer les deux files |
| 1:00 | Modifier la config, puis reconstruire l’API |
| 2:30 | **Legacy ++** — changer le fichier à chaud |
| 3:30 | **OpenFeature** — comparer les profils sur le même déploiement |
| 5:30 | Examiner une intervention et sa réponse API |
| 6:30–8:00 | Couper le flag, arrêter le moteur, puis le relancer |

[Ouvrir Dispatch](http://localhost:8088/?mode=legacy&profile=standard) · [Swagger](http://localhost:8088/api/docs) · Tâches — Ctrl+Shift+P → *Tasks: Run Task*

<!--
Avant le chrono — Je pars des valeurs initiales : les deux booléens Legacy sont à false et la règle du moteur cible la QA. Je lance « Dispatch: Préparation — Cmd 1/1 ». Une fois les services démarrés, j’ouvre Dispatch en Legacy, puis « Ouvrir le profil QA ». Je garde Standard à gauche et QA à droite.

0:00 — Je clique sur « Actualiser la file » dans les deux fenêtres. Je lis « Ordre d’arrivée » et « Config compilée » de chaque côté. Les profils sont différents, mais pour l’instant ils reçoivent exactement la même file.

1:00 — Je lance « Dispatch: Scénario 1 Legacy — Cmd 1/2 ». Le terminal affiche true. J’actualise : Standard et QA affichent encore « Ordre d’arrivée ». J’ai changé le fichier sur mon poste, pas l’image qui répond. Je lance « Dispatch: Scénario 1 Legacy — Cmd 2/2 ». Après le redémarrage, j’actualise : cette fois, les deux fenêtres indiquent « Criticité et échéance », toujours de source « Config compilée ». J’ai activé le tri, mais pour tout le monde.

2:30 — Je sélectionne « Legacy ++ » des deux côtés. Je retrouve « Ordre d’arrivée », de source « Fichier YAML ». Je lance « Dispatch: Scénario 2 Legacy ++ — Cmd 1/1 », puis j’actualise. Standard et QA affichent aussitôt « Criticité et échéance », de la même source. Pas de rebuild cette fois, mais je ne peux toujours pas isoler mon essai avec ce booléen.

3:30 — Je sélectionne « OpenFeature » dans chaque fenêtre, sans lancer de tâche. Standard retrouve « Ordre d’arrivée » ; la QA garde « Criticité et échéance ». La source est « GO Feature Flag » des deux côtés. Voilà la réponse à ma question de départ : c’est la même API, avec la même règle de ciblage, mais je lui ai transmis deux profils différents.

5:30 — Je compare maintenant INT-1071. Elle est première chez Standard et dernière chez la QA. Pourtant, elle est critique ! Côté QA, je clique sur « Voir la réponse API ». Son échéance est nulle : le nouveau tri place les interventions sans échéance après toutes les autres, avant même de comparer leur criticité. Le défaut est donc dans le tri de l’API, pas dans l’affichage. Je reviens à la file QA pour couper l’essai.

6:30 — Je lance « Dispatch: Scénario 3 OpenFeature — Cmd 1/3 ». J’attends une seconde et j’actualise les deux files. La QA revient à « Ordre d’arrivée », Standard y reste. Je lis encore « GO Feature Flag » des deux côtés : le moteur répond, et sa réponse est volontairement non. C’est le kill switch.

7:00 — Je lance « Dispatch: Scénario 3 OpenFeature — Cmd 2/3 » pour arrêter le moteur. J’actualise Standard et QA : même ordre d’arrivée, mais cette fois je lis « Valeur de repli » dans les deux fenêtres. Personne n’a répondu non : c’est l’API qui a choisi le comportement sûr faute de réponse.

7:30–8:00 — Je lance « Dispatch: Scénario 3 OpenFeature — Cmd 3/3 ». Après quelques secondes, j’actualise : Standard et QA restent en ordre d’arrivée, mais la source redevient « GO Feature Flag ». J’ai rétabli le moteur, pas réactivé l’expérience. Revenons au bilan.

Après la démo, hors chrono — Pour rejouer, je lance dans l’ordre « Dispatch: Remise à zéro — Cmd 1/4 », « Dispatch: Remise à zéro — Cmd 2/4 », « Dispatch: Remise à zéro — Cmd 3/4 » et « Dispatch: Remise à zéro — Cmd 4/4 ». Je retrouve l’ordre d’arrivée pour Standard et QA dans les deux modes Legacy ; en OpenFeature, seule la QA retrouve le tri expérimental.
-->

---

<!-- header: 'Partie 6 · Bilan' -->

# Comparatif

| | Legacy | Legacy ++ | OpenFeature + GOFF |
|---|---|---|---|
| Changer la valeur | Rebuild + redéploiement | Modifier un fichier | Modifier une règle |
| Délai | Minutes ou heures | Immédiat | ~1 seconde |
| Ciblage dans Dispatch | Non | Non | **Oui** |
| Repli visible | — | Oui (`fallback`) | **Oui** (`fallback`) |
| Standard multi-langage | Non | Non | **Oui** |

<!--
Avec Legacy, je choisis pour tout le monde au prochain déploiement. Avec Legacy ++, je choisis pour tout le monde dès la prochaine requête. Avec GO Feature Flag, je peux choisir pour qui, sans modifier PHP. Et grâce à la source affichée, je peux distinguer une décision volontaire d’un repli même quand les files sont identiques.
-->

---

# Les bonnes pratiques à retenir

- **Nommer clairement** — `sort_queue_by_criticality` plutôt que `smart` ou `disable_x`
- **Vérifier le repli** — arrêter le moteur et lire la source affichée
- **Un seul point d'entrée** dans le code pour lire les flags
- **Supprimer le flag** une fois la fonctionnalité stable — sinon dette technique
- **Jamais de ciblage en dur** — pas de `if ($profile === 'qa')`

<!--
Je choisis un nom qui me dit ce qui se passe quand la valeur est vraie. Je centralise la lecture du flag pour ne pas recopier le ciblage ou le traitement des erreurs dans chaque écran. Et pour un flag de livraison, je ne considère pas le travail terminé tant que je n’ai pas retiré l’ancien chemin et la règle devenue inutile.
-->

---

# Pour aller plus loin

- **Refaire le projet pas à pas** — [presentation/02-guide-complet.md](02-guide-complet.md)
- **Pistes d'amélioration** — [state/IMPROVEMENTS.md](../state/IMPROVEMENTS.md)
- **Documentation** — [openfeature.dev](https://openfeature.dev) · [gofeatureflag.org](https://gofeatureflag.org)

<!--
Si vous voulez refaire la manip, je vous conseille le guide pas à pas. Pour prolonger l’exercice, je commencerais par le repli : aujourd’hui, je le vois dans la fenêtre que j’ai ouverte. Comment en être averti si personne ne regarde cet écran ? C’est une bonne question à emporter dans un vrai projet.
-->

---

<!-- _class: lead -->
<!-- _header: '' -->

# Questions

Merci.

<!--
Je termine sur une distinction : un flag me permet de choisir quelle version du tri s’exécute ; il ne dit pas qui a le droit de consulter la file. Et quand je coupe le flag, je change la prochaine réponse, je n’annule pas une action passée. Merci ! Quelles questions vous reste-t-il sur le ciblage ou le retour arrière ?
-->
