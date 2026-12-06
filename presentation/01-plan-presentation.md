# Plan de présentation — Les feature flags, du fichier de config à OpenFeature

> **Public** : développeurs qui découvrent les feature flags, avec un niveau débutant en Symfony.
> **Durée totale** : environ 40 minutes, dont 8 minutes de démo et 10 minutes de questions.
> **Support** : un slide par section ci-dessous. Les puces sont les idées à afficher, pas un texte à lire.
> **Document d'accompagnement** : [02-guide-complet.md](02-guide-complet.md), à partager après la présentation.

---

## Partie 1 — Le problème (5 min)

### Slide 1 — Titre
- **Activer une fonctionnalité sans redéployer**
- Sous-titre : les feature flags, du fichier de config à OpenFeature
- Visuel : un interrupteur on/off

### Slide 2 — Une situation que tout le monde a vécue
- Une nouvelle fonctionnalité est prête… mais pas tout à fait sûre
- On la livre en production : un bug apparaît
- Pour revenir en arrière : correctif, revue, CI, déploiement → **des heures**
- Question au public : « Et si on pouvait juste l'éteindre ? »

### Slide 3 — L'idée en une phrase
- Un **feature flag** est un interrupteur dans le code, piloté **de l'extérieur du code**
- `if (flag activé) { nouveau comportement } else { ancien comportement }`
- Les deux versions sont livrées, **la config choisit** laquelle s'exécute
- Visuel : un aiguillage de train (deux voies, un levier)

---

## Partie 2 — Les notions de base (7 min)

### Slide 4 — Déployer ≠ Activer
- **Déployer** = mettre le code en production
- **Activer** (release) = rendre la fonctionnalité visible aux utilisateurs
- Le flag **sépare les deux** : on déploie un code « éteint », on l'allume plus tard
- Visuel : deux frises chronologiques, avant / après

### Slide 5 — À quoi ça sert concrètement
- **Kill switch** : couper en urgence une fonctionnalité qui pose problème
- **Release progressive** : d'abord une équipe pilote, puis tout le monde
- **Tester en production** sur un petit groupe (la QA par exemple)
- **Expérimentation (A/B)** : comparer deux versions

### Slide 6 — Le vocabulaire minimal
- **Flag** : le nom de l'interrupteur (`smart_dispatch`)
- **Variation** : une valeur possible (`true` / `false`)
- **Valeur par défaut / de repli** : ce qu'on utilise si on ne sait pas décider
- **Contexte** : *qui* demande (un utilisateur, un profil, une équipe)
- **Ciblage** : la règle « telle variation pour tel contexte »

---

## Partie 3 — Le cas d'étude : Dispatch (3 min)

### Slide 7 — L'application
- Une file d'**interventions terrain** (coupures, équipements en alerte…)
- Chaque intervention a une **criticité** et parfois une **échéance**
- Stack : API **Symfony + API Platform**, front **Vue**, le tout sous **Docker Compose**
- Visuel : capture de l'écran Dispatch

### Slide 8 — La fonctionnalité pilotée par le flag
- Flag `smart_dispatch`
- `false` → tri par **ordre d'arrivée** (comportement actuel)
- `true` → tri par **criticité puis échéance** (nouvelle règle)
- La nouvelle règle contient **un défaut volontaire** : on le découvrira en démo

---

## Partie 4 — Trois façons de piloter un flag (12 min)

### Slide 9 — La progression
- **Legacy** → **Legacy ++** → **OpenFeature + GO Feature Flag**
- Chaque étape règle un problème de la précédente… et révèle sa limite
- Visuel : un escalier à trois marches

### Slide 10 — Étape 1 : Legacy (le flag compilé avec l'application)
- Le flag est un **paramètre Symfony** dans `config/packages/feature_flags.yaml`
- Il est **figé dans l'image Docker** au moment du build
- Pour le changer : modifier → reconstruire → redéployer
- ✅ simple, versionné avec le code · ❌ basculer = déployer

### Slide 11 — Comment Symfony « reconnaît » le flag
- Schéma de la chaîne : `feature_flags.yaml` → paramètre `%feature.smart_dispatch%` → injecté dans le service `FlagDecision` → utilisé par `QueueProvider` → renvoyé dans le JSON (`decision: config`) → affiché par Vue
- Message clé : **le code ne lit jamais le fichier lui-même**, c'est Symfony qui lui donne la valeur

### Slide 12 — Étape 2 : Legacy ++ (le fichier relu à chaud)
- Le flag sort de l'image : `flags/features.yaml`, **monté** dans le conteneur
- Le fichier est **relu à chaque requête**
- ✅ bascule immédiate, sans build
- ❌ toujours **pour tout le monde**, pas de ciblage, pas d'historique, un YAML cassé = repli silencieux

### Slide 13 — Étape 3 : OpenFeature + GO Feature Flag
- **OpenFeature** : un **standard** (CNCF) pour demander la valeur d'un flag, avec la même API dans tous les langages
- **GO Feature Flag** : le **moteur** qui décide, à partir de règles dans un fichier
- **Provider** : l'adaptateur qui relie les deux
- Visuel : prise électrique standard (OpenFeature) branchée sur une centrale (GO Feature Flag)

### Slide 14 — Le ciblage en pratique
- Règle : `targetingKey eq "dispatch-qa"` → variation `priority`
- Tout le monde d'autre → `defaultRule` → variation `arrival`
- Le code demande seulement : « quelle valeur pour **ce** contexte ? »
- La règle de ciblage vit dans la **config**, jamais dans le code

### Slide 15 — Le repli (fallback)
- Le moteur tombe ? L'application **continue** avec la valeur par défaut (`false`)
- La réponse indique `decision: fallback` : on **sait** qu'on est en mode dégradé
- Principe : **le moteur de flags ne doit jamais casser l'application**

---

## Partie 5 — Démo (8 min)

### Slide 16 — Démo live
- Suivre le scénario minuté du `README.md` (« Présentation en huit minutes »)
- 1. **Legacy** : changer la valeur, constater qu'il faut **reconstruire**
- 2. **Legacy ++** : bascule immédiate… mais pour **tout le monde**
- 3. **OpenFeature** : la QA voit la nouvelle règle, le profil Standard non
- 4. Découvrir le **défaut** de la nouvelle règle (INT-1071) → la QA l'a trouvé **avant** tout le monde
- 5. **Couper** le flag en une seconde, puis montrer le **repli** en arrêtant le moteur

---

## Partie 6 — Bilan (3 min)

### Slide 17 — Comparatif

| | Legacy | Legacy ++ | OpenFeature + GOFF |
|---|---|---|---|
| Changer la valeur | Rebuild + redéploiement | Modifier un fichier | Modifier une règle |
| Délai | Minutes ou heures | Immédiat | ~1 seconde |
| Ciblage | ❌ | ❌ | ✅ |
| Repli visible | — | ❌ silencieux | ✅ `fallback` |
| Standard multi-langage | ❌ | ❌ | ✅ |

### Slide 18 — Les bonnes pratiques à retenir
- Un **nom clair et positif** : `sort_queue_by_criticality` plutôt que `smart` ou `disable_x`
- Une **valeur par défaut sûre** : `false` = ancien comportement
- **Un seul point d'entrée** dans le code pour lire les flags
- **Supprimer** le flag une fois la fonctionnalité stabilisée (sinon : dette technique)
- **Jamais** de ciblage codé en dur (`if ($profile === 'qa')`)

### Slide 19 — Pour aller plus loin
- Guide complet pour **refaire le projet soi-même** : `presentation/02-guide-complet.md`
- Pistes d'amélioration : `state/IMPROVEMENTS.md`
- Documentation : openfeature.dev · gofeatureflag.org

### Slide 20 — Questions
- Questions à anticiper :
  - « Et si le fichier GOFF a une erreur ? » → le proxy garde la dernière config valide, et l'appli a son repli
  - « Ça ralentit chaque requête ? » → un appel HTTP court sur le réseau interne, avec un timeout de 1,5 s
  - « On peut tout mettre en flag ? » → non : chaque flag est une branche de code à maintenir puis à supprimer
  - « Quelle différence avec une permission ? » → une permission dit *qui a le droit*, un flag dit *quelle version du code s'exécute*
