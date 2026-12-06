# Backlog d'améliorations — Dispatch

> Améliorations proposées mais **non réalisées**. Lire d'abord [HANDOFF.md](HANDOFF.md), notamment les règles de la section 2 : c'est un tutoriel, le défaut de tri INT-1071 est volontaire, et les valeurs de `mode`, `profile` et `decision` sont des contrats.
>
> Chaque item suit le même format : **Constat** (dans le code actuel), **Proposition**, **Gain pédagogique**, **Critère d'acceptation**.
> Priorité : **P1** = défaut réel du code actuel ; **P2** = amélioration structurante ; **P3** = bonus pour enrichir le tutoriel.

## Sommaire

| # | Catégorie | Item | Priorité |
|---|---|---|---|
| A1 | Architecture & conception | Provider OpenFeature initialisé une fois (service factory) | P1 |
| A2 | Architecture & conception | `FlagDecision` : séparer les responsabilités (SRP) | P2 |
| A3 | Architecture & conception | Les modes Legacy deviennent des providers OpenFeature | P2 |
| A4 | Architecture & conception | Contexte d'évaluation construit à un seul endroit | P2 |
| A5 | Architecture & conception | Value objects et enums à la place des tableaux et chaînes | P3 |
| R1 | Résilience & observabilité | Journaliser le fallback (PSR-3 / hook OpenFeature) | P1 |
| R2 | Résilience & observabilité | Timeouts et valeur par défaut configurables et centralisés | P3 |
| R3 | Résilience & observabilité | Healthcheck du relay proxy | P3 |
| Q1 | Qualité & fiabilité | Suite de tests (PHPUnit) avec test doubles | P2 |
| Q2 | Qualité & fiabilité | Référentiel de flags typé + détection de drift | P2 |
| Q3 | Qualité & fiabilité | Validation de la config compilée au build (fail-fast) | P3 |
| Q4 | Qualité & fiabilité | Validation des paramètres `mode` / `profile` par API Platform | P3 |
| F1 | Flexibilité & stratégies de release | Rollout progressif par pourcentage | P3 |
| F2 | Flexibilité & stratégies de release | Ciblage par attributs métier (site, astreinte) | P3 |
| X1 | DX & outillage | Commande console de diagnostic | P3 |
| D1 | Documentation & gouvernance | Conventions de nommage et cycle de vie des flags | P3 |

---

## A. Architecture & conception

### A1 — Initialiser le provider OpenFeature une seule fois · P1

**Constat.** Dans `api/src/Dispatch/FlagDecision.php`, chaque requête en mode `targeted` :
- crée un client Guzzle ;
- crée un `GoFeatureFlagProvider` ;
- appelle `OpenFeatureAPI::getInstance()->setProvider()`.

On **mute un singleton global à chaque requête**. C'est un effet de bord caché, et un coût d'instanciation inutile. MODOP §10 le reconnaît déjà comme une limite.

**Proposition.** Déplacer cette construction dans le container Symfony :
- une **service factory** (`App\FeatureFlag\OpenFeatureClientFactory`, déclarée avec `factory:` dans `services.yaml`) qui configure le provider avec `%env(GOFF_ENDPOINT)%` et l'enregistre une seule fois ;
- elle expose un service `OpenFeature\interfaces\flags\Client`, que `FlagDecision` reçoit par **constructor injection** ;
- le composition root reste le container : la classe métier ne connaît plus ni Guzzle, ni le provider.

**Gain pédagogique.** Montre la bonne intégration d'un SDK tiers dans Symfony : configuré au démarrage, injecté ensuite.

**Critère d'acceptation.**
- Plus aucun `new GoFeatureFlagProvider` ni `setProvider()` dans `FlagDecision`.
- Le mode `targeted` renvoie les mêmes résultats.
- `docker compose stop flags` donne toujours `decision: fallback`.
- La ligne correspondante est retirée de MODOP §10.

### A2 — Séparer les responsabilités de `FlagDecision` (SRP) · P2

**Constat.** `FlagDecision::resolve(string $mode, string $profile)` fait trois choses :
1. **sélectionner la source** selon le mode de démo ;
2. **lire chacune des trois sources** (paramètre compilé, fichier YAML, SDK) ;
3. **connaître le flag** (constante privée `FLAG`).

Ajouter une source ou un flag oblige à modifier la classe, ce qui viole l'Open/Closed principle.

**Proposition.**
- Définir un **contrat** `FeatureFlagEvaluator::evaluate(Flag $flag, EvaluationContext $context): FlagEvaluation`.
- Une implémentation par source (**Strategy pattern**) : `CompiledParameterEvaluator`, `YamlFileEvaluator`, `OpenFeatureEvaluator`.
- Sélection par `mode` via un **service locator** (`#[AutowireLocator]` ou `!tagged_locator`, indexé par mode). C'est le seul endroit qui connaît la notion de « mode de démo ».
- `QueueProvider` ne dépend plus que du contrat.

**Gain pédagogique.** Le code métier (le tri de la file) ne sait pas d'où vient la décision. C'est la condition pour changer de moteur sans régression.

**Critère d'acceptation.**
- `QueueProvider` n'importe aucune classe liée à une source précise.
- Ajouter une 4ᵉ source se fait sans modifier les classes existantes : on ajoute un service tagué.

> A2 et A3 sont deux réponses au même problème. **Choisir l'une ou l'autre.** A3 est recommandée pour le tutoriel.

### A3 — Les modes Legacy deviennent des providers OpenFeature · P2 (recommandé)

**Constat.** Aujourd'hui, seul le mode `targeted` passe par OpenFeature. Les deux modes Legacy sont du code ad hoc, si bien que l'API du code appelant change selon la source.

**Proposition.**
- Implémenter deux **providers OpenFeature custom** :
  - `CompiledParameterProvider` lit `%feature.smart_dispatch%` et renvoie la reason `STATIC` ;
  - `YamlFileProvider` lit `flags/features.yaml` et renvoie une `ErrorCode` en cas de YAML invalide.
- Le code appelant fait **toujours** `getBooleanDetails('smart_dispatch', false, $context)`. Seul le provider change selon le mode.
- Le SDK n'a qu'un provider par défaut : passer par des **clients nommés** (`getClient('legacy')`, `getClient('legacy-plus')`, `getClient('targeted')`), ou par un mécanisme de *domain* s'il existe dans le SDK.
- Points à vérifier dans `vendor/open-feature/sdk` (v2.4.0) :
  - le binding provider ↔ client nommé ;
  - l'existence d'une classe abstraite de provider à étendre.

**Gain pédagogique.** C'est la promesse d'OpenFeature rendue visible : **un seul appel côté application, trois moteurs interchangeables**. La migration Legacy → GOFF devient un changement de provider, pas un refactoring du code métier.

**Critère d'acceptation.**
- Un seul point d'appel au SDK dans le code applicatif.
- Les valeurs exposées dans `decision` restent `config`, `yaml`, `goff` et `fallback`, grâce à un mapping depuis le nom du provider et la reason du SDK.
- MODOP §2 à §4 sont mis à jour.

### A4 — Construire le contexte d'évaluation à un seul endroit · P2

**Constat.** La `targetingKey` est fabriquée dans `FlagDecision` (`'dispatch-' . $profile`), à partir d'un paramètre d'URL. La logique d'identité est donc mélangée à la logique de décision.

**Proposition.**
- Créer un `EvaluationContextFactory` qui construit le contexte à partir de la `Request` : aujourd'hui `profile`, demain l'utilisateur authentifié via le composant **Security** (identifiant du dispatcher, équipe, région).
- Deux implémentations possibles :
  - un service injecté là où l'on évalue ;
  - un listener `kernel.request` qui pose un **contexte de transaction** OpenFeature (`OpenFeatureAPI::setEvaluationContext()`) valable pour toute la requête.
- Documenter dans le MODOP que c'est **l'unique point** à modifier pour brancher l'authentification.

**Gain pédagogique.** On distingue clairement « qui demande » (le contexte) et « quelle règle s'applique » (la config du moteur).

**Critère d'acceptation.** `FlagDecision`, ou ce qui le remplace, ne lit plus `profile` et ne connaît plus le préfixe `dispatch-`.

### A5 — Value objects et enums à la place des tableaux et chaînes · P3

**Constat.**
- `resolve()` renvoie un tableau `array{enabled: bool, reason: string}`.
- Le mode, le profil et la source de décision sont des chaînes « magiques », dupliquées dans `QueueProvider`, `QueueSnapshot` et `App.vue`.

**Proposition.**
- Créer `final readonly class FlagEvaluation` (`bool $enabled`, `DecisionSource $source`, `?string $variant`, `?string $errorCode`).
- Créer les **backed enums** `DemoMode` (`legacy`, `legacy-plus`, `targeted`), `DemoProfile` et `DecisionSource` (`config`, `yaml`, `goff`, `fallback`).
- `QueueSnapshot` expose les enums. Le serializer les sérialise en chaîne, donc le contrat JSON reste identique.

**Critère d'acceptation.**
- Plus aucune chaîne `'legacy'`, `'targeted'` ou `'fallback'` en dur hors des enums.
- La réponse JSON de `/api/interventions` est inchangée.

---

## R. Résilience & observabilité

### R1 — Journaliser le fallback · P1

**Constat.** Quand le relay proxy est injoignable, ou quand `flags/features.yaml` est invalide, l'API renvoie `decision: fallback`, mais **aucune trace n'est émise**. La dégradation se fait de façon silencieuse et indétectable en production.

**Proposition.** Émettre un log **PSR-3** de niveau `warning`, avec un contexte structuré : `flag`, `mode`, `targetingKey`, `errorCode`, `errorMessage`. Idéalement, sur un **canal Monolog dédié** (`feature_flags`). Deux implémentations :
1. **Directe** : injecter `LoggerInterface` dans l'évaluateur et logger dès que la source est `fallback`.
2. **Idiomatique OpenFeature** : un **hook global** (`OpenFeatureAPI::addHooks()`) qui implémente `OpenFeature\interfaces\hooks\Hook`.

**Piège vérifié dans `open-feature/sdk` 2.4.0.** Une erreur **renvoyée** par le provider dans ses `ResolutionDetails` (cas du proxy injoignable) **ne déclenche pas** le hook `error()`. Seul `after()` est appelé. Il faut donc :
- inspecter `$details->getError()` dans `after()` ;
- **et** implémenter `error()` pour les exceptions levées.

`ErrorCode` est une classe `MyCLabs\Enum\Enum`, pas une enum native : utiliser `->getValue()`.

**Gain pédagogique.** Un fallback **fail-safe**, sans casser la requête, mais **observable**. Ce sont deux propriétés distinctes, souvent confondues.

**Critère d'acceptation.** Après `docker compose stop flags`, une requête en mode `targeted` produit une ligne de log structurée dans `docker compose logs api`.

### R2 — Timeouts et valeur par défaut configurables et centralisés · P3

**Constat.**
- Les timeouts HTTP (1,5 s / 0,5 s) sont en dur dans `FlagDecision`.
- La valeur par défaut `false` est répétée dans chaque branche.

**Proposition.**
- Exposer les timeouts en paramètres du container (`%env(float:GOFF_TIMEOUT)%`, avec une valeur par défaut).
- Déclarer la valeur par défaut d'un flag **une seule fois**, dans le référentiel de flags (voir Q2).

**Gain pédagogique.** La valeur par défaut fait partie de la définition du flag : c'est le comportement de repli contractuel.

### R3 — Healthcheck du relay proxy · P3

**Constat.** `compose.yaml` ne déclare aucun `healthcheck` pour `flags`. Pendant les premières secondes de `docker compose up`, une requête en mode `targeted` tombe en fallback sans qu'on sache pourquoi.

**Proposition.**
- Ajouter un `healthcheck` sur l'endpoint de santé du relay proxy : vérifier le chemin exact dans la documentation GOFF (`/health` attendu) et la présence de `wget` ou `curl` dans l'image.
- **Ne pas** ajouter `depends_on: condition: service_healthy` sur `api`. L'API doit démarrer et fonctionner sans le moteur de flags, et c'est précisément ce que montre la démo du fallback.

**Critère d'acceptation.** `docker compose ps` affiche `healthy` pour `flags`, et le scénario `stop flags` fonctionne toujours.

---

## Q. Qualité & fiabilité

### Q1 — Suite de tests (PHPUnit) avec test doubles · P2

**Constat.** Le projet n'a **aucun test**. Le tri (`compareArrival`, `compareCandidate`) et la résolution des flags ne sont vérifiés qu'à la main dans l'UI.

**Proposition.**
- Ajouter `phpunit/phpunit` et `symfony/phpunit-bridge` en `require-dev`, et mettre à jour `composer.lock`.
- Le `Dockerfile` installe en `--no-dev` : prévoir un stage de test séparé, ou lancer les tests hors image.
- Tests unitaires :
  - **tri** : ordre d'arrivée, ordre criticité + échéance, et un test qui **documente** le défaut volontaire INT-1071 (critique sans échéance relégué) ;
  - **résolution** : chaque source avec un **test double**, que ce soit un provider OpenFeature en mémoire, un fichier YAML temporaire, ou un YAML invalide pour obtenir `fallback`.
- Un test fonctionnel avec `ApiTestCase` d'API Platform sur `GET /api/interventions` pour chaque mode.

**Gain pédagogique.** Montre qu'un code piloté par flags se teste **dans les deux états du flag**, et que le moteur se remplace par un double.

**Critère d'acceptation.** Les tests passent pour les 3 modes, ainsi que pour le cas de fallback.

### Q2 — Référentiel de flags typé et détection de drift · P2

**Constat.** Le nom `smart_dispatch` est une chaîne dupliquée à quatre endroits :
- la constante dans `FlagDecision` ;
- `api/config/packages/feature_flags.yaml` ;
- `flags/features.yaml` ;
- `flags/flags.goff.yaml`.

Avec OpenFeature, une faute de frappe **ne lève pas d'erreur** : on reçoit la valeur par défaut. Le bug est silencieux.

**Proposition.**
- Créer une backed enum `App\FeatureFlag\Flag` (`case SmartDispatch = 'smart_dispatch';`), éventuellement enrichie d'une méthode `defaultValue()`. C'est la **single source of truth** côté code.
- Ajouter une vérification de **drift** : chaque `case` doit exister dans les trois fichiers de config, et inversement, pour détecter les flags orphelins. Elle peut prendre la forme d'un test PHPUnit (Q1) ou de l'option `--strict` de la commande X1.

**Critère d'acceptation.** Renommer le flag dans `flags.goff.yaml` fait échouer la vérification.

### Q3 — Valider la config compilée au build (fail-fast) · P3

**Constat.** Si l'on écrit `feature.smart_dispatch: "yes"`, l'erreur n'apparaît qu'**au runtime**, à l'instanciation de `FlagDecision` (argument `bool`). Le `docker build` passe sans erreur.

**Proposition.**
- Déclarer un **arbre de configuration** Symfony (`ConfigurationInterface`, `TreeBuilder`, `booleanNode()`) dans une petite extension ou un bundle applicatif. La compilation du container, déjà déclenchée au build par `assets:install`, échoue alors.
- Variante plus légère : un **compiler pass** qui vérifie le type du paramètre.

**Gain pédagogique.** Donne au mode Legacy son **vrai avantage**, une config validée avant la mise en production. La comparaison avec Legacy ++ (YAML invalide = fallback silencieux au runtime) devient honnête et équilibrée.

**Critère d'acceptation.** Une valeur non booléenne fait échouer `docker compose build api`.

### Q4 — Valider `mode` / `profile` au niveau d'API Platform · P3

**Constat.** `QueueProvider` valide les paramètres à la main (`in_array`, puis `BadRequestHttpException`). Le schéma OpenAPI de `QueueSnapshot` duplique ces valeurs.

**Proposition.**
- Utiliser les **paramètres d'opération** d'API Platform (`QueryParameter`, avec un schéma `enum` et des contraintes `Choice`, ou les enums de A5). Validation et documentation OpenAPI proviennent alors d'une seule déclaration.
- Vérifier la disponibilité de cette API dans `api-platform/symfony` 5.0.9.

**Critère d'acceptation.** Une valeur invalide renvoie toujours une erreur 4xx (`application/problem+json`), sans `in_array` dans le provider.

---

## F. Flexibilité & stratégies de release

### F1 — Rollout progressif par pourcentage · P3

**Constat.** La démo montre le ciblage par profil, mais pas le **déploiement progressif**, qui est l'autre usage majeur des feature flags.

**Proposition.**
- Ajouter un preset `flags/presets/rollout.yaml` avec une règle de **progressive rollout** par pourcentage (par exemple 30 % `priority`, 70 % `arrival`). Vérifier la syntaxe exacte (`percentage`) dans la documentation GOFF.
- Avec seulement deux profils, la répartition n'est pas observable. Il faut une population de `targetingKey`, par exemple :
  - un paramètre `dispatcher=<id>` ;
  - ou un endpoint de démo qui évalue le flag pour 100 identifiants et affiche la répartition.
- Rappeler que l'affectation est **déterministe** (hash de la `targetingKey`) : un même dispatcher garde la même variante d'une requête à l'autre.

**Gain pédagogique.** Montre le **canary release** et la notion de *sticky bucketing*.

### F2 — Ciblage par attributs métier · P3

**Constat.** Le ciblage actuel repose uniquement sur la `targetingKey` (`dispatch-qa`). Dans la réalité, on cible plutôt par attribut.

**Proposition.**
- Enrichir le contexte d'évaluation (voir A4) avec des attributs du domaine Dispatch : la **ville** (`city`, à extraire de `site`, par exemple `Rabat`), l'**équipe** du dispatcher, ou un booléen `onCall` (astreinte).
- Ajouter un preset GOFF du type `query: 'city eq "Rabat"'` : la nouvelle règle de tri est activée uniquement pour les sites d'une ville pilote.

**Gain pédagogique.** Montre un pilote géographique, et le fait que la règle de ciblage vit dans la config, jamais dans le code.

---

## X. DX & outillage

### X1 — Commande console de diagnostic · P3

**Proposition.** Ajouter une commande `dispatch:flags:check [--profile=qa] [--strict]` (`#[AsCommand]`) qui affiche dans une `Table` Symfony Console, pour chaque flag de l'enum `Flag` (Q2) et pour chaque mode :
- la valeur obtenue ;
- la source de décision ;
- l'erreur éventuelle.

Avec `--strict`, elle renvoie un exit code non nul en cas de drift ou de fallback. Elle est alors utilisable en CI.

**Gain pédagogique.** Diagnostiquer une décision sans passer par l'UI, en démo comme en exploitation :
`docker compose exec api php bin/console dispatch:flags:check --profile=qa`

---

## D. Documentation & gouvernance

### D1 — Conventions de nommage et cycle de vie des flags · P3

**Proposition.** Ajouter au MODOP (§9, check-list) une section courte.

**Nommage.**
- Le nom décrit le **changement de comportement**, à l'affirmative : `sort_queue_by_criticality`, `notify_technician_on_assignment`, `show_sla_countdown`.
- Bannir les verbes vides (`enable_…`, `disable_…`) : un flag sert déjà à activer ou désactiver.
- Éviter les noms négatifs (`skip_deadline_check: false`), qui imposent une double négation à la lecture.
- Côté code, nommer la méthode d'évaluation `isEnabled()` plutôt que `can()`. `can()` évoque l'autorisation (`isGranted`, les voters), alors qu'un flag n'est pas une permission.
- Point de discussion pour la démo : `smart_dispatch` est un nom **vague** (« smart » ne dit pas ce qui change). `sort_queue_by_criticality` serait plus explicite. Ne pas le renommer sans mettre à jour tous les fichiers et docs, car c'est un contrat de la démo.

**Valeurs par défaut.** Un nouveau flag vaut `false` par défaut. Le code livré est **inerte** tant qu'on n'active pas le flag, ce qui permet de découpler le déploiement de la mise en service (*deploy ≠ release*).

**Cycle de vie et dette de flags.** Un flag de release est **temporaire**. Une fois la fonctionnalité à 100 % et stabilisée, on supprime :
- le flag ;
- la branche morte dans le code ;
- les règles dans la config.

Distinguer les types de flags : release toggle (temporaire), ops toggle / kill switch (durable), experiment toggle (A/B). Chaque flag devrait avoir un responsable et une date de retrait prévue.

**Gain pédagogique.** Sans gouvernance, les flags deviennent de la dette technique. C'est la question qu'une équipe pose en premier après la démo.

---

## Hors périmètre — à ne pas faire

- **Lever une exception** quand un flag est inconnu ou que le moteur est indisponible. La démo défend le principe inverse : l'évaluation est fail-safe, renvoie la valeur par défaut, journalise (R1) et expose la source de décision.
- **Coder le ciblage dans l'application** (`if ($profile === 'qa')`). C'est exactement ce que le moteur de flags remplace.
- **Évaluer les flags dans le navigateur** ou y exposer les règles de ciblage. `App.vue` reçoit une décision déjà calculée par l'API ; le tri reste côté serveur.
- **Rendre `api` dépendant de `flags` au démarrage** (`depends_on` + `service_healthy`). Cela casserait la démonstration du fallback.
- **Corriger `compareCandidate()`** : le défaut INT-1071 est un support de la démo.
