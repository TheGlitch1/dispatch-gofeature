---
marp: true
# Thème : orange-dark (thème du projet, déclaré dans .vscode/settings.json)
# Thèmes intégrés à Marp, sans configuration : default · gaia · uncover
theme: orange-dark
paginate: true
lang: fr
title: Activer une fonctionnalité sans redéployer
description: Les feature flags, du fichier de config à OpenFeature — démo Dispatch
footer: Feature flags · Démo Dispatch
---

<!-- _class: lead -->
<!-- _paginate: false -->
<!-- _footer: '' -->

# Activer une fonctionnalité sans redéployer

Les feature flags, du fichier de config à OpenFeature

*Démo Dispatch · Symfony · API Platform · OpenFeature · GO Feature Flag*

<!--
Présenter le sujet en une phrase. Aujourd'hui on va voir comment allumer ou éteindre une fonctionnalité en production sans redéployer, avec une démo sur une petite application.
-->

---

<!-- header: 'Partie 1 · Le problème' -->

# Une situation que tout le monde a vécue

![w:1100](diagrams/01-bug-cycle.svg)

- Pendant tout ce temps, **les utilisateurs subissent le bug**
- Revenir en arrière demande **un nouveau déploiement**

> Et si on pouvait simplement **l'éteindre** ?

<!--
Poser la question au public avant de passer au slide suivant. Laisser quelques secondes. Insister sur le fait que le retour arrière coûte autant qu'une livraison.
-->

---

# L'idée en une phrase

Un **feature flag** est un interrupteur dans le code, piloté **de l'extérieur du code**.

![w:860](diagrams/02-switch.svg)

Les deux versions sont livrées. **La configuration choisit** laquelle s'exécute.

<!--
Analogie de l'aiguillage de train. Les deux voies existent, le levier choisit. Le code des deux comportements est déjà en production, c'est la configuration qui décide lequel est utilisé.
-->

---

<!-- header: 'Partie 2 · Les notions de base' -->

# Déployer ≠ Activer

- **Déployer** — mettre une nouvelle version du **code** en production
- **Activer** (release) — rendre la **fonctionnalité visible** aux utilisateurs

![w:1000](diagrams/03-deploy-release.svg)

<!--
C'est l'idée la plus importante de la présentation. Le flag sépare deux décisions qui étaient collées, la livraison technique et la mise à disposition métier.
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
Dans la démo on verra concrètement le kill switch et le test en production réservé à la QA. La release progressive et l'A/B sont possibles avec le même outil.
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
Ces cinq mots suffisent pour suivre toute la suite. Le contexte et le ciblage n'apparaîtront qu'à la troisième étape.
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
Le front ne fait qu'afficher. L'ordre de la file est calculé côté API, c'est donc l'API qui lit le flag.
-->

---

# La fonctionnalité pilotée par le flag

| `smart_dispatch` | Règle de tri | Statut |
|---|---|---|
| `false` | **Ordre d'arrivée** — la plus ancienne demande d'abord | Comportement actuel |
| `true` | **Criticité, puis échéance** — les urgences d'abord | Nouvelle règle |

> La nouvelle règle contient **un défaut volontaire**. On le découvrira pendant la démo.

<!--
Ne pas révéler le défaut ici. Il concerne INT-1071, une intervention critique sans échéance, qui sera mal classée par la nouvelle règle.
-->

---

<!-- header: 'Partie 4 · Trois façons de piloter un flag' -->

# La progression

![w:1000](diagrams/05-stairs.svg)

<!--
Chaque étape règle le problème de la précédente et révèle sa propre limite. Le même flag et le même code métier sont utilisés dans les trois cas.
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
C'est la manière la plus courante de démarrer avec des flags. Le fichier est copié dans l'image par le Dockerfile, pas monté en volume. Tant qu'on ne reconstruit pas, la valeur ne change pas.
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
Le Kernel charge tous les fichiers de config/packages. La syntaxe pourcent injecte la valeur du paramètre dans le constructeur de FlagDecision. En production la config est compilée une seule fois, ici pendant le build de l'image.
-->

---

# Étape 2 — Legacy ++ : le fichier relu à chaud

![w:1100](diagrams/07-legacy-plus.svg)

| | |
|---|---|
| **S'améliore** | Bascule **immédiate**, sans build ni redéploiement |
| **Reste** | Toujours **pour tout le monde** · pas de ciblage · pas d'historique |
| **Risque** | Un YAML cassé = **repli silencieux** pour tous |

<!--
Le flag sort de l'image. Symfony ne connaît plus la valeur, seulement le chemin du fichier. C'est une amélioration réelle, mais pas suffisante dès qu'on veut cibler.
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
Analogie. OpenFeature est une prise électrique standard, GO Feature Flag est une centrale parmi d'autres, le provider est le câble. On peut changer de centrale sans toucher aux appareils.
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
Le code envoie la targeting key, dispatch-qa ou dispatch-standard, et reçoit une valeur. Aucun if sur le profil dans le code. Pour changer la cible, on modifie le fichier de règles.
-->

---

# Le repli (fallback)

![w:1000](diagrams/10-fallback.svg)

> **Le moteur de flags ne doit jamais casser l'application** — et on **voit** qu'on est en mode dégradé.

<!--
La valeur de repli est un paramètre de l'appel getBooleanDetails. On le montrera en arrêtant le conteneur du moteur pendant la démo.
-->

---

<!-- header: 'Partie 5 · Démo' -->
<!-- _class: dense -->

# Démo live

| Temps | Ce qu'on montre | Tâche VS Code |
|---|---|---|
| Avant | Tout démarré, deux fenêtres Standard / QA | `Préparation — Cmd 1/1` |
| 0:00 | **Legacy** — ordre d'arrivée pour les deux profils | — |
| 1:00 | Passer à true — **rien ne change**, puis rebuild | `Scénario 1 : Legacy — Cmd 1/2` puis `2/2` |
| 2:30 | **Legacy ++** — bascule immédiate, mais pour tous | `Scénario 2 : Legacy ++ — Cmd 1/1` |
| 3:30 | **OpenFeature** — seule la QA voit la nouvelle règle | — |
| 5:30 | Le défaut **INT-1071** — « Voir la réponse API » | — |
| 6:30 | Couper le flag, puis montrer le repli | `Scénario 3 : OpenFeature — Cmd 1/3` à `3/3` |

[Ouvrir Dispatch](http://localhost:8088/?mode=legacy&profile=standard) · [Swagger](http://localhost:8088/api/docs) · Tâches — Ctrl+Shift+P → *Tasks: Run Task*

<!--
Suivre le scénario minuté du README. Après la démo, lancer les tâches Remise à zéro de 1 à 4 pour pouvoir rejouer. Le message clé du moment INT-1071 — la QA a trouvé le défaut avant tout le monde, et on coupe en une seconde.
-->

---

<!-- header: 'Partie 6 · Bilan' -->

# Comparatif

| | Legacy | Legacy ++ | OpenFeature + GOFF |
|---|---|---|---|
| Changer la valeur | Rebuild + redéploiement | Modifier un fichier | Modifier une règle |
| Délai | Minutes ou heures | Immédiat | ~1 seconde |
| Ciblage | Non | Non | **Oui** |
| Repli visible | — | Non, silencieux | **Oui** (`fallback`) |
| Standard multi-langage | Non | Non | **Oui** |

<!--
Legacy répond à coupé ou activé pour tout le monde au prochain déploiement. Legacy plus plus répond à pour tout le monde maintenant. OpenFeature répond à pour qui, quand, et que se passe-t-il s'il tombe.
-->

---

# Les bonnes pratiques à retenir

- **Nommer clairement** — `sort_queue_by_criticality` plutôt que `smart` ou `disable_x`
- **Valeur par défaut sûre** — `false` = ancien comportement
- **Un seul point d'entrée** dans le code pour lire les flags
- **Supprimer le flag** une fois la fonctionnalité stable — sinon dette technique
- **Jamais de ciblage en dur** — pas de `if ($profile === 'qa')`

<!--
Un flag est temporaire. Chaque flag oublié est un if de plus à maintenir. Le ciblage appartient à la configuration du moteur, pas au code.
-->

---

# Pour aller plus loin

- **Refaire le projet pas à pas** — [presentation/02-guide-complet.md](02-guide-complet.md)
- **Pistes d'amélioration** — [state/IMPROVEMENTS.md](../state/IMPROVEMENTS.md)
- **Documentation** — [openfeature.dev](https://openfeature.dev) · [gofeatureflag.org](https://gofeatureflag.org)

<!--
Le guide permet de reconstruire Dispatch de zéro, étape par étape. Le backlog liste les améliorations, par exemple journaliser le repli ou faire un déploiement progressif par pourcentage.
-->

---

<!-- _class: lead -->
<!-- _header: '' -->

# Questions

Merci.

<!--
Questions à anticiper.
Et si le fichier GOFF contient une erreur — le proxy garde la dernière configuration valide, et l'application a son repli.
Est-ce que ça ralentit chaque requête — un appel HTTP court sur le réseau interne, borné par un timeout de 1,5 seconde.
Peut-on tout mettre en flag — non, chaque flag est une branche de code à maintenir puis à supprimer.
Quelle différence avec une permission — une permission dit qui a le droit, un flag dit quelle version du code s'exécute.
-->
