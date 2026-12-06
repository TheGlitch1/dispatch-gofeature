# Guide complet — Comprendre les feature flags et reconstruire Dispatch pas à pas

> **Pour qui ?** Pour toute personne qui ne connaît pas les feature flags et qui débute en Symfony.
> **Objectif** : comprendre les notions, puis **reconstruire le projet Dispatch de zéro**, en trois étapes : Legacy, Legacy ++, puis OpenFeature + GO Feature Flag.
> **Comment le lire ?** Dans l'ordre. Chaque partie s'appuie sur la précédente. Les blocs de code sont à copier tels quels.

## Sommaire

- [Partie 0 — Prérequis](#partie-0--prérequis)
- [Partie 1 — Comprendre les feature flags](#partie-1--comprendre-les-feature-flags)
- [Partie 2 — Le cas d'étude Dispatch](#partie-2--le-cas-détude-dispatch)
- [Partie 3 — Le minimum à savoir sur Symfony, API Platform et Docker](#partie-3--le-minimum-à-savoir-sur-symfony-api-platform-et-docker)
- [Partie 4 — Construire le socle de l'application](#partie-4--construire-le-socle-de-lapplication)
- [Partie 5 — Étape 1 : Legacy, le flag compilé avec l'application](#partie-5--étape-1--legacy-le-flag-compilé-avec-lapplication)
- [Partie 6 — Étape 2 : Legacy ++, le flag relu à chaud](#partie-6--étape-2--legacy--le-flag-relu-à-chaud)
- [Partie 7 — Étape 3 : OpenFeature + GO Feature Flag](#partie-7--étape-3--openfeature--go-feature-flag)
- [Partie 8 — Comparer les trois méthodes](#partie-8--comparer-les-trois-méthodes)
- [Partie 9 — Dépannage](#partie-9--dépannage)
- [Partie 10 — Pour aller plus loin](#partie-10--pour-aller-plus-loin)
- [Glossaire](#glossaire)

---

## Partie 0 — Prérequis

### Outils à installer

| Outil | Pourquoi | Vérifier |
|---|---|---|
| **Docker** avec **Compose** (Docker Desktop ou Rancher Desktop en mode `dockerd (moby)`) | Tout tourne dans des conteneurs. **Pas besoin** d'installer PHP, Composer ou Node sur ta machine. | `docker compose version` |
| Sous Windows : **WSL2** (Ubuntu) | Les commandes de ce guide sont des commandes Linux (`sed`, `printf`, `cp`). | `wsl --status` |
| **Git** | Versionner ton projet. | `git --version` |
| Un éditeur (VS Code…) | Écrire les fichiers. | — |

> Sous Windows, crée le projet **dans le système de fichiers WSL** (par exemple `~/projets/dispatch`), pas dans `C:\`. C'est plus rapide, et ça évite les problèmes de fins de ligne.

### Ce que tu auras à la fin

- Une application web sur `http://localhost:8088` qui affiche une file d'interventions ;
- Une API documentée (Swagger) sur `http://localhost:8088/api/docs` ;
- Trois manières de piloter **le même flag**, comparables en un clic.

---

## Partie 1 — Comprendre les feature flags

### 1.1 Le problème de départ

Tu développes une nouvelle fonctionnalité. Elle passe les tests, elle est relue, elle part en production… et un bug apparaît chez les utilisateurs. Pour revenir en arrière, il faut écrire un correctif (ou annuler le commit), le faire relire, attendre la CI, puis redéployer. Cela prend **des heures**, pendant lesquelles les utilisateurs subissent le bug.

### 1.2 La solution : un interrupteur

Un **feature flag** (aussi appelé *feature toggle* ou *drapeau de fonctionnalité*) est une condition dans le code dont la valeur vient **de l'extérieur du code** :

```php
if ($flagActive) {
    // nouveau comportement
} else {
    // ancien comportement
}
```

Les deux comportements sont **livrés en même temps**. C'est la **configuration** qui décide lequel s'exécute. Pour couper la nouveauté, on change la configuration, sans toucher au code.

> **Analogie** : un aiguillage de train. Les deux voies existent ; le levier choisit celle que le train emprunte.

### 1.3 Déployer n'est pas activer

C'est **l'idée la plus importante** de ce guide :

- **Déployer** (*deploy*) = mettre une nouvelle version du code en production ;
- **Activer** (*release*) = rendre une fonctionnalité visible pour les utilisateurs.

Sans flag, les deux arrivent en même temps. Avec un flag, on peut **déployer un code éteint** (le flag vaut `false`), puis **l'allumer plus tard**, pour qui on veut, quand on veut.

### 1.4 Les usages courants

| Usage | Exemple |
|---|---|
| **Kill switch** (coupe-circuit) | Une fonctionnalité pose problème : on la coupe en quelques secondes. |
| **Release progressive** | On active d'abord pour une équipe pilote, puis pour 10 %, 50 %, 100 % des utilisateurs. |
| **Test en production** | Seule la QA voit la nouveauté, sur les vraies données. |
| **Expérimentation (A/B testing)** | Deux versions sont servies à deux groupes, et on compare les résultats. |

### 1.5 Le vocabulaire

| Terme | Signification | Dans Dispatch |
|---|---|---|
| **Flag** | Le nom de l'interrupteur. | `smart_dispatch` |
| **Variation** | Une valeur possible du flag. | `priority` (= `true`), `arrival` (= `false`) |
| **Valeur par défaut / de repli** (*fallback*) | La valeur utilisée quand on ne peut pas décider (moteur injoignable, fichier cassé…). | `false` |
| **Contexte d'évaluation** | Les informations sur *qui* demande. | le profil `standard` ou `qa` |
| **Targeting key** | L'identifiant principal du contexte. | `dispatch-qa` ou `dispatch-standard` |
| **Ciblage** (*targeting*) | Une règle « telle variation pour tel contexte ». | `targetingKey eq "dispatch-qa"` → `priority` |
| **Évaluation** | Le fait de calculer la valeur d'un flag pour un contexte donné. | un appel à `FlagDecision::resolve()` |

### 1.6 Les règles d'or

1. **Un nom clair et positif**, qui décrit ce qui change : `sort_queue_by_criticality`, plutôt que `smart`, `new_feature` ou `disable_old_sort`.
2. **Une valeur par défaut sûre** : pour une nouveauté, `false`, c'est-à-dire l'ancien comportement.
3. **Un flag est temporaire** : une fois la fonctionnalité stable à 100 %, on supprime le flag **et** l'ancienne branche de code. Sinon les `if` s'accumulent et deviennent de la **dette technique**.
4. **Jamais de ciblage dans le code** : pas de `if ($user === 'qa')`. Le ciblage appartient à la configuration du flag.
5. **Un flag n'est pas une permission** : une permission dit *qui a le droit* de faire quelque chose ; un flag dit *quelle version du code s'exécute*.

---

## Partie 2 — Le cas d'étude Dispatch

### 2.1 L'application

Dispatch affiche une **file d'interventions terrain** : coupures de lien, équipements en alerte, contrôles… Chaque intervention a :

- un **identifiant** (`INT-1071`) et un **site** (`Rabat · Agdal`) ;
- une **criticité** : `critique`, `haute` ou `standard` ;
- une **date de réception** (`receivedAt`) ;
- une **échéance** (`deadline`), qui peut être absente (`null`).

### 2.2 La fonctionnalité pilotée par le flag

Le flag `smart_dispatch` choisit **l'ordre de la file** :

| Valeur | Règle de tri | Libellé à l'écran |
|---|---|---|
| `false` | Par date de réception (le plus ancien d'abord) | Ordre d'arrivée |
| `true` | Par criticité, puis par échéance | Criticité et échéance |

> ⚠️ **Défaut volontaire.** La nouvelle règle place les interventions **sans échéance** après toutes les autres, **même si elles sont critiques**. L'intervention `INT-1071` (critique, sans échéance) se retrouve donc en bas de la file. C'est voulu : cela montre qu'une nouvelle fonctionnalité peut contenir un bug, et qu'un flag permet de le découvrir **sur un petit groupe** (la QA) avant tout le monde, puis de couper instantanément. **Ne corrige pas ce défaut**, c'est un support de la démo.

### 2.3 Architecture générale

```mermaid
flowchart LR
    U[Navigateur] -->|http://localhost:8088| W[Conteneur web<br/>nginx + Vue]
    W -->|/api/...| A[Conteneur api<br/>Symfony + API Platform]
    A -->|étape 3 uniquement| F[Conteneur flags<br/>GO Feature Flag]
```

- Le **navigateur** ne parle qu'au conteneur `web`.
- `web` sert l'interface Vue et **transmet** (proxy) les appels `/api/...` au conteneur `api`.
- `api` calcule l'ordre de la file. **C'est lui qui lit le flag**, jamais le navigateur.
- `flags` (à l'étape 3) est le moteur de décision. Il n'est joignable que par `api`.

---

## Partie 3 — Le minimum à savoir sur Symfony, API Platform et Docker

Tu n'as pas besoin d'être expert. Voici **uniquement** les notions utilisées dans ce projet.

### 3.1 Symfony

| Notion | En une phrase | Dans le projet |
|---|---|---|
| **Kernel** | Le « moteur » de l'application : il charge la config et traite chaque requête HTTP. | `src/Kernel.php` |
| **Front controller** | Le seul fichier PHP appelé par le serveur web ; il démarre le Kernel. | `public/index.php` |
| **Bundle** | Un module (plugin) qui ajoute des fonctionnalités à Symfony. | `config/bundles.php` |
| **Configuration** | Des fichiers YAML lus au démarrage, qui règlent les bundles et définissent des paramètres. | `config/packages/*.yaml` |
| **Service** | Une classe PHP gérée par Symfony (Symfony la crée pour toi). | `FlagDecision`, `QueueProvider` |
| **Conteneur de services** (*service container*) | L'objet qui sait **créer** tous les services et leur fournir ce dont ils ont besoin. | — |
| **Injection de dépendances** | Une classe reçoit ce dont elle a besoin **par son constructeur** au lieu d'aller le chercher elle-même. | `FlagDecision` reçoit la valeur du flag dans son constructeur. |
| **Autowiring** | Symfony devine tout seul quoi injecter grâce aux types des paramètres du constructeur. | `autowire: true` dans `services.yaml` |
| **Paramètre** | Une valeur nommée de la config, utilisable avec la syntaxe `%nom%`. | `%feature.smart_dispatch%` |
| **Variable d'environnement** | Une valeur fournie par le système (ou Docker), lue avec `%env(NOM)%`. | `%env(GOFF_ENDPOINT)%` |
| **Compilation du conteneur** | En production, Symfony lit **une fois** toute la config et la « fige » dans un cache PHP. Les requêtes suivantes ne relisent pas les YAML. | Point clé de l'étape 1 ! |

### 3.2 API Platform

API Platform est un bundle qui crée une API REST documentée à partir de classes PHP.

| Notion | En une phrase | Dans le projet |
|---|---|---|
| **Ressource** (`#[ApiResource]`) | Une classe qui décrit **la forme de la réponse** et les routes (opérations). | `src/Api/QueueSnapshot.php` |
| **Opération** (`new Get(...)`) | Une route HTTP : ici `GET /api/interventions`. | — |
| **State provider** | Le service qui **fabrique les données** de la réponse. | `src/Dispatch/QueueProvider.php` |
| **Swagger / OpenAPI** | La documentation interactive générée automatiquement. | `/api/docs` |

### 3.3 Docker et Docker Compose

| Notion | En une phrase |
|---|---|
| **Image** | Un modèle figé (système + code + dépendances), construit à partir d'un `Dockerfile`. |
| **Conteneur** | Une image **en cours d'exécution**. |
| **Build** | La construction d'une image. Le code copié avec `COPY` est **figé** dans l'image. |
| **Volume / montage** (*bind mount*) | Un dossier de ta machine **partagé en direct** avec un conteneur : une modification est visible immédiatement. |
| **Compose** | Un fichier `compose.yaml` qui décrit plusieurs conteneurs et les lance ensemble. |
| **Réseau Compose** | Les conteneurs se joignent **par leur nom de service** (`http://api:8080`, `http://flags:1031`). |

> **Retiens la différence entre `COPY` et volume.** Elle explique à elle seule la différence entre l'étape 1 (Legacy, flag copié dans l'image) et l'étape 2 (Legacy ++, flag dans un volume).

---

## Partie 4 — Construire le socle de l'application

On construit d'abord une application **qui fonctionne**, avec l'étape 1 (Legacy) déjà branchée, parce qu'elle est la plus simple. Les étapes 2 et 3 seront ajoutées ensuite par petites modifications.

### 4.1 L'arborescence finale

```
dispatch/
├── compose.yaml
├── .gitignore
├── flags/                       ← étapes 2 et 3
├── api/                         ← Symfony + API Platform
│   ├── Dockerfile
│   ├── .dockerignore
│   ├── composer.json
│   ├── bin/console
│   ├── public/index.php
│   ├── data/interventions.json
│   ├── config/
│   │   ├── bundles.php
│   │   ├── routes.yaml
│   │   ├── services.yaml
│   │   └── packages/
│   │       ├── framework.yaml
│   │       ├── api_platform.yaml
│   │       └── feature_flags.yaml   ← étape 1
│   └── src/
│       ├── Kernel.php
│       ├── Api/QueueSnapshot.php
│       └── Dispatch/
│           ├── QueueProvider.php
│           └── FlagDecision.php
└── web/                         ← Vue + nginx
    ├── Dockerfile
    ├── .dockerignore
    ├── nginx.conf
    ├── package.json
    ├── vite.config.js
    ├── index.html
    └── src/
        ├── main.js
        ├── style.css
        └── App.vue
```

Crée les dossiers :

```bash
mkdir -p dispatch && cd dispatch
mkdir -p flags/presets api/bin api/public api/data api/config/packages api/src/Api api/src/Dispatch web/src
git init
```

`.gitignore` :

```gitignore
api/vendor/
api/var/
web/node_modules/
web/dist/

api/public/bundles/
api/demo-flags
```

### 4.2 L'API Symfony

#### `api/composer.json` — les dépendances PHP

```json
{
  "name": "dispatch/demo-api",
  "type": "project",
  "require": {
    "php": "^8.3",
    "api-platform/symfony": "5.0.9",
    "guzzlehttp/guzzle": "^7.9",
    "open-feature/go-feature-flag-provider": "^1.2",
    "phpdocumentor/reflection-docblock": "^5.6",
    "symfony/asset": "7.4.*",
    "symfony/framework-bundle": "7.4.*",
    "symfony/property-access": "7.4.*",
    "symfony/property-info": "7.4.*",
    "symfony/serializer": "7.4.*",
    "symfony/twig-bundle": "7.4.*",
    "symfony/validator": "7.4.*",
    "symfony/yaml": "7.4.*"
  },
  "autoload": { "psr-4": { "App\\": "src/" } },
  "config": {
    "platform": { "php": "8.3.0" },
    "sort-packages": true
  }
}
```

- `api-platform/symfony` et `symfony/*` : le framework et l'API ;
- `symfony/yaml` : lire des fichiers YAML (étape 2) ;
- `open-feature/go-feature-flag-provider` (qui installe aussi le SDK OpenFeature) et `guzzlehttp/guzzle` : utilisés à l'étape 3. On les déclare dès maintenant pour ne construire l'image qu'une fois ;
- `autoload` : toute classe `App\...` est cherchée dans `src/`.

#### `api/public/index.php` — le front controller

```php
<?php

declare(strict_types=1);

use App\Kernel;
use Symfony\Component\HttpFoundation\Request;

require dirname(__DIR__).'/vendor/autoload.php';

$kernel = new Kernel(getenv('APP_ENV') ?: 'prod', false);
$request = Request::createFromGlobals();
$response = $kernel->handle($request);
$response->send();
$kernel->terminate($request, $response);
```

#### `api/bin/console` — la ligne de commande Symfony

```php
#!/usr/bin/env php
<?php

declare(strict_types=1);

use App\Kernel;
use Symfony\Bundle\FrameworkBundle\Console\Application;

require dirname(__DIR__).'/vendor/autoload.php';

$application = new Application(new Kernel(getenv('APP_ENV') ?: 'prod', false));
exit($application->run());
```

#### `api/src/Kernel.php` — le moteur

```php
<?php

declare(strict_types=1);

namespace App;

use Symfony\Bundle\FrameworkBundle\Kernel\MicroKernelTrait;
use Symfony\Component\HttpKernel\Kernel as BaseKernel;

final class Kernel extends BaseKernel
{
    use MicroKernelTrait;
}
```

Le `MicroKernelTrait` charge automatiquement `config/bundles.php`, `config/packages/*.yaml`, `config/services.yaml` et `config/routes.yaml`. **Tout fichier YAML ajouté dans `config/packages/` est donc pris en compte sans rien déclarer** : c'est ce qui permettra au fichier du flag d'être reconnu.

#### `api/config/bundles.php`

```php
<?php

return [
    Symfony\Bundle\FrameworkBundle\FrameworkBundle::class => ['all' => true],
    Symfony\Bundle\TwigBundle\TwigBundle::class => ['all' => true],
    ApiPlatform\Symfony\Bundle\ApiPlatformBundle::class => ['all' => true],
];
```

Twig sert uniquement à afficher la page Swagger.

#### `api/config/packages/framework.yaml`

```yaml
framework:
  secret: dispatch-local-demo
  serializer: { enabled: true }
  validation: { enabled: true }
  assets: { enabled: true }

twig:
  strict_variables: true
```

#### `api/config/packages/api_platform.yaml`

```yaml
api_platform:
  title: Dispatch
  version: '1.0'
  mapping:
    paths: ['%kernel.project_dir%/src/Api']
  formats:
    json: ['application/json']
  error_formats:
    jsonproblem: ['application/problem+json']
  docs_formats:
    jsonopenapi: ['application/vnd.openapi+json']
    html: ['text/html']
  defaults:
    stateless: true
```

`mapping.paths` dit à API Platform : « les ressources sont dans `src/Api` ».

#### `api/config/routes.yaml`

```yaml
api_platform:
  resource: .
  type: api_platform
  prefix: /api
```

Toutes les routes d'API Platform commencent par `/api`.

#### `api/data/interventions.json` — les données de démo

```json
[
  {"id":"INT-1071","title":"Coupure sur un lien d’accès","site":"Rabat · Agdal","criticality":"critique","receivedAt":"2026-12-02T08:12:00Z","deadline":null},
  {"id":"INT-1072","title":"Contrôle de marge optique","site":"Témara · Centre","criticality":"standard","receivedAt":"2026-12-02T08:24:00Z","deadline":"2026-12-02T16:00:00Z"},
  {"id":"INT-1073","title":"Instabilité d’un équipement","site":"Casablanca · Sidi Maarouf","criticality":"haute","receivedAt":"2026-12-02T08:32:00Z","deadline":"2026-12-02T12:00:00Z"},
  {"id":"INT-1074","title":"Perte de service sur un site","site":"Salé · Tabriquet","criticality":"critique","receivedAt":"2026-12-02T08:39:00Z","deadline":"2026-12-02T10:30:00Z"},
  {"id":"INT-1075","title":"Mise à jour de l’inventaire terrain","site":"Kénitra · Maâmora","criticality":"standard","receivedAt":"2026-12-02T08:51:00Z","deadline":"2026-12-02T17:30:00Z"},
  {"id":"INT-1076","title":"Inspection d’un équipement en alerte","site":"Rabat · Hay Riad","criticality":"haute","receivedAt":"2026-12-02T09:03:00Z","deadline":"2026-12-02T11:15:00Z"}
]
```

Pas de base de données : un fichier JSON suffit pour la démo.

#### `api/src/Api/QueueSnapshot.php` — la ressource (forme de la réponse)

```php
<?php

declare(strict_types=1);

namespace App\Api;

use ApiPlatform\Metadata\ApiResource;
use ApiPlatform\Metadata\Get;
use ApiPlatform\OpenApi\Model\Operation;
use ApiPlatform\OpenApi\Model\Parameter;
use App\Dispatch\QueueProvider;

#[ApiResource(operations: [
    new Get(
        uriTemplate: '/interventions',
        openapi: new Operation(
            summary: 'Consulter la file des interventions',
            parameters: [
                new Parameter(name: 'mode', in: 'query', schema: ['type' => 'string', 'enum' => ['legacy'], 'default' => 'legacy']),
                new Parameter(name: 'profile', in: 'query', schema: ['type' => 'string', 'enum' => ['standard', 'qa'], 'default' => 'standard']),
            ],
        ),
        provider: QueueProvider::class,
    ),
])]
final readonly class QueueSnapshot
{
    /**
     * @param list<array<string, string|null>> $interventions
     */
    public function __construct(
        public string $mode,
        public string $profile,
        public string $strategy,
        public string $decision,
        public array $interventions,
    ) {
    }
}
```

- `#[ApiResource]` + `new Get(uriTemplate: '/interventions')` crée la route `GET /api/interventions` ;
- `provider: QueueProvider::class` : c'est `QueueProvider` qui fabrique la réponse ;
- les paramètres `mode` et `profile` sont documentés dans Swagger. Pour l'instant, seul le mode `legacy` existe ;
- les propriétés publiques deviennent les champs du JSON :
  - `mode` et `profile` : ce que l'appelant a demandé ;
  - `strategy` : `priority` ou `arrival`, la règle de tri appliquée ;
  - `decision` : **d'où vient la valeur du flag**. C'est ce champ qui rend la démo lisible ;
  - `interventions` : la file triée.

#### `api/src/Dispatch/QueueProvider.php` — le code métier

```php
<?php

declare(strict_types=1);

namespace App\Dispatch;

use ApiPlatform\Metadata\Operation;
use ApiPlatform\State\ProviderInterface;
use App\Api\QueueSnapshot;
use Symfony\Component\HttpFoundation\RequestStack;
use Symfony\Component\HttpKernel\Exception\BadRequestHttpException;

/** @implements ProviderInterface<QueueSnapshot> */
final readonly class QueueProvider implements ProviderInterface
{
    private const CRITICALITY = ['critique' => 0, 'haute' => 1, 'standard' => 2];

    public function __construct(
        private RequestStack $requests,
        private FlagDecision $flags,
        private string $fixtureFile,
    ) {
    }

    public function provide(Operation $operation, array $uriVariables = [], array $context = []): QueueSnapshot
    {
        $query = $this->requests->getCurrentRequest()?->query;
        $mode = $query?->getString('mode', 'legacy') ?? 'legacy';
        $profile = $query?->getString('profile', 'standard') ?? 'standard';

        if (!in_array($mode, ['legacy'], true) || !in_array($profile, ['standard', 'qa'], true)) {
            throw new BadRequestHttpException('Mode ou profil de démonstration invalide.');
        }

        $decision = $this->flags->resolve($mode, $profile);
        $rows = json_decode(file_get_contents($this->fixtureFile), true, flags: JSON_THROW_ON_ERROR);

        // The missing deadline check wrongly wins over criticality.
        usort($rows, $decision['enabled'] ? self::compareCandidate(...) : self::compareArrival(...));

        foreach ($rows as &$row) {
            $row['reason'] = match (true) {
                !$decision['enabled'] => 'Ordre d’arrivée',
                $row['deadline'] === null => 'Échéance absente',
                default => 'Criticité, puis échéance',
            };
        }
        unset($row);

        return new QueueSnapshot(
            $mode,
            $profile,
            $decision['enabled'] ? 'priority' : 'arrival',
            $decision['reason'],
            $rows,
        );
    }

    private static function compareArrival(array $left, array $right): int
    {
        return [$left['receivedAt'], $left['id']] <=> [$right['receivedAt'], $right['id']];
    }

    private static function compareCandidate(array $left, array $right): int
    {
        return [
            $left['deadline'] === null, self::CRITICALITY[$left['criticality']], $left['deadline'], $left['receivedAt'], $left['id'],
        ] <=> [
            $right['deadline'] === null, self::CRITICALITY[$right['criticality']], $right['deadline'], $right['receivedAt'], $right['id'],
        ];
    }
}
```

Ce qu'il faut comprendre :

1. Le provider lit `mode` et `profile` dans l'URL et refuse les valeurs inconnues (erreur 400).
2. Il **demande la décision** à `FlagDecision` : `resolve($mode, $profile)` renvoie `['enabled' => true|false, 'reason' => '...']`.
3. Selon `enabled`, il trie avec `compareCandidate` (nouvelle règle) ou `compareArrival` (ancienne règle). **C'est le seul `if` lié au flag dans le code métier.**
4. Dans `compareCandidate`, le premier critère est `deadline === null`. C'est **le défaut volontaire** : l'absence d'échéance passe avant la criticité.
5. **`QueueProvider` ne sait pas d'où vient la valeur du flag.** Il ne lit aucun fichier de config. C'est le rôle de `FlagDecision`, et c'est ce qui permettra de changer de source sans toucher au tri.

#### `api/src/Dispatch/FlagDecision.php` — version 1 (Legacy seulement)

```php
<?php

declare(strict_types=1);

namespace App\Dispatch;

final readonly class FlagDecision
{
    public function __construct(
        private bool $compiledFlag,
    ) {
    }

    /** @return array{enabled: bool, reason: string} */
    public function resolve(string $mode, string $profile): array
    {
        // Legacy: value compiled into the container at build time; changing it needs a rebuild.
        return ['enabled' => $this->compiledFlag, 'reason' => 'config'];
    }
}
```

`FlagDecision` est **le point d'entrée unique** pour lire le flag. Pour l'instant, il renvoie simplement la valeur reçue dans son constructeur. D'où vient `$compiledFlag` ? Voir la partie 5.

#### `api/config/services.yaml` — la déclaration des services

```yaml
services:
  _defaults:
    autowire: true
    autoconfigure: true

  App\Dispatch\QueueProvider:
    arguments:
      $fixtureFile: '%kernel.project_dir%/data/interventions.json'

  App\Dispatch\FlagDecision:
    arguments:
      $compiledFlag: '%feature.smart_dispatch%'
```

- `autowire: true` : Symfony injecte automatiquement les objets (par exemple `RequestStack` et `FlagDecision` dans `QueueProvider`) ;
- les **valeurs simples** (chaînes, booléens) ne peuvent pas être devinées : on les donne explicitement sous `arguments`, **par nom de paramètre du constructeur** (`$fixtureFile`, `$compiledFlag`) ;
- `%kernel.project_dir%` est un paramètre fourni par Symfony (le dossier `api/` dans le conteneur, soit `/app`).

> Avec le `MicroKernelTrait`, il faut que les classes de `src/` soient déclarées pour exister comme services. Ici, `QueueProvider` et `FlagDecision` sont déclarés explicitement, et API Platform découvre `QueueSnapshot` grâce à `mapping.paths`.

#### `api/Dockerfile` — l'image de l'API

```dockerfile
FROM composer:2 AS composer_bin
FROM php:8.3-cli-alpine
RUN apk add --no-cache unzip
COPY --from=composer_bin /usr/bin/composer /usr/local/bin/composer
WORKDIR /app
COPY composer.* ./
RUN composer install --no-dev --no-interaction --prefer-dist --no-progress
COPY config ./config
COPY public ./public
COPY src ./src
COPY data ./data
COPY bin ./bin
RUN APP_ENV=prod GOFF_ENDPOINT=http://flags:1031 php bin/console assets:install public
CMD ["php", "-S", "0.0.0.0:8080", "-t", "public"]
```

Ligne par ligne :

- on récupère l'exécutable Composer depuis l'image officielle `composer:2`, et on part d'une image PHP 8.3 légère ;
- `COPY composer.* ./` puis `composer install` : on installe les dépendances **avant** de copier le code. Docker garde cette étape en cache tant que `composer.json` ne change pas, donc les rebuilds suivants sont rapides ;
- `COPY config ./config` : **la configuration, donc le flag Legacy, est copiée dans l'image**. Elle est figée ;
- `assets:install` copie les fichiers CSS/JS de Swagger dans `public/bundles`. Cette commande démarre Symfony, et donc **compile le conteneur de services avec la valeur du flag**. `GOFF_ENDPOINT` est fourni ici parce qu'il sera exigé par la config à l'étape 3 ;
- `CMD` : on sert l'application avec le serveur web intégré de PHP sur le port 8080. Il convient à une démo, pas à la production.

#### `api/.dockerignore`

```
vendor
var
public/bundles
```

### 4.3 Le front Vue

#### `web/package.json`

```json
{
  "name": "dispatch-web",
  "private": true,
  "type": "module",
  "scripts": {
    "dev": "vite",
    "build": "vite build"
  },
  "dependencies": {
    "vue": "^3.5.0"
  },
  "devDependencies": {
    "@tailwindcss/vite": "^4.0.0",
    "@vitejs/plugin-vue": "^6.0.0",
    "tailwindcss": "^4.0.0",
    "vite": "^7.0.0"
  }
}
```

#### `web/vite.config.js`

```js
import tailwindcss from '@tailwindcss/vite'
import vue from '@vitejs/plugin-vue'
import { defineConfig } from 'vite'

export default defineConfig({
  plugins: [vue(), tailwindcss()],
  server: {
    proxy: {
      '/api': process.env.DISPATCH_API_ORIGIN || 'http://127.0.0.1:8091',
      '/bundles': process.env.DISPATCH_API_ORIGIN || 'http://127.0.0.1:8091',
    },
  },
})
```

La partie `server.proxy` ne sert qu'en développement local avec `npm run dev`. Sous Docker, c'est nginx qui joue ce rôle.

#### `web/index.html`

```html
<!doctype html>
<html lang="fr">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1.0" />
    <title>Dispatch – Interventions terrain</title>
  </head>
  <body class="m-0 bg-slate-100 text-slate-950 antialiased">
    <div id="app"></div>
    <script type="module" src="/src/main.js"></script>
  </body>
</html>
```

#### `web/src/main.js`

```js
import { createApp } from 'vue'
import App from './App.vue'
import './style.css'

createApp(App).mount('#app')
```

#### `web/src/style.css`

```css
@import "tailwindcss";

@theme {
  --font-sans: "Aptos", "Segoe UI", ui-sans-serif, system-ui, sans-serif;
  --color-brand-50: #ecfdf8;
  --color-brand-100: #d8f6ec;
  --color-brand-300: #7bd7bd;
  --color-brand-600: #087c68;
  --color-brand-700: #066554;
  --color-brand-900: #054a40;
  --color-ink: #10242b;
}

@layer base {
  :focus-visible {
    outline: 2px solid var(--color-brand-600);
    outline-offset: 3px;
  }
}

@layer components {
  .choice {
    @apply rounded-md px-3 py-2 text-sm font-semibold text-slate-600 transition-colors hover:bg-white hover:text-ink;
  }

  .choice[aria-current="true"] {
    @apply bg-white text-ink shadow-sm;
  }

  .table-heading {
    @apply px-4 py-3 text-left text-xs font-semibold tracking-wide text-slate-600;
  }

  .data-cell {
    @apply px-4 py-4 align-middle text-sm;
  }
}
```

#### `web/src/App.vue` — l'écran

L'écran contient déjà les **trois boutons de mode**. Tant que les étapes 2 et 3 ne sont pas faites, cliquer sur « Legacy ++ » ou « OpenFeature » affiche une erreur 400 : c'est normal.

```vue
<script setup>
import { computed, onMounted, ref } from 'vue'

const query = new URLSearchParams(window.location.search)
const modes = [
  { key: 'legacy', label: 'Legacy', hint: 'Compilé avec l’app' },
  { key: 'legacy-plus', label: 'Legacy ++', hint: 'Fichier relu à chaud' },
  { key: 'targeted', label: 'OpenFeature', hint: 'Ciblage par contexte' },
]
const mode = modes.some(item => item.key === query.get('mode')) ? query.get('mode') : 'legacy'
const profile = query.get('profile') === 'qa' ? 'qa' : 'standard'
const oppositeProfile = profile === 'qa' ? 'standard' : 'qa'

const profiles = [
  { key: 'standard', label: 'Standard' },
  { key: 'qa', label: 'QA' },
]
const badge = {
  critique: ['Critique', 'bg-rose-50 text-rose-800 ring-rose-200'],
  haute: ['Haute', 'bg-amber-50 text-amber-900 ring-amber-200'],
  standard: ['Standard', 'bg-slate-100 text-slate-700 ring-slate-200'],
}

const snapshot = ref(null)
const pending = ref(false)
const error = ref('')
const priority = computed(() => snapshot.value?.strategy === 'priority')
const criticalCount = computed(() => snapshot.value?.interventions.filter(row => row.criticality === 'critique').length)
const source = computed(() => ({
  config: 'Config compilée',
  yaml: 'Fichier YAML',
  goff: 'GO Feature Flag',
  fallback: 'Valeur de repli',
})[snapshot.value?.decision] ?? '—')
const dateFormatter = new Intl.DateTimeFormat('fr-FR', {
  hour: '2-digit',
  minute: '2-digit',
  timeZone: 'UTC',
})

function link(nextMode, nextProfile) {
  return '?' + new URLSearchParams({ mode: nextMode, profile: nextProfile })
}

const apiUrl = '/api/interventions' + link(mode, profile)

function hour(value) {
  return dateFormatter.format(new Date(value))
}

async function refresh() {
  pending.value = true
  error.value = ''

  try {
    const response = await fetch(apiUrl, { cache: 'no-store', headers: { Accept: 'application/json' } })
    if (!response.ok) throw new Error('HTTP ' + response.status)
    snapshot.value = await response.json()
  } catch (failure) {
    snapshot.value = null
    error.value = 'Impossible de lire la file des interventions (' + failure.message + ').'
  } finally {
    pending.value = false
  }
}

onMounted(refresh)
</script>

<template>
  <header class="bg-ink text-white">
    <div class="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-4 px-5 py-5 sm:px-8">
      <div class="flex items-center gap-3">
        <span aria-hidden="true" class="grid size-9 place-items-center rounded-lg bg-brand-300 text-lg font-bold text-ink">D</span>
        <span class="text-lg font-semibold tracking-tight">Dispatch</span>
      </div>
      <a class="rounded-md border border-white/25 px-3 py-2 text-sm font-semibold hover:bg-white/10" href="/api/docs" target="_blank" rel="noopener">Documentation API</a>
    </div>
  </header>

  <main class="mx-auto max-w-7xl px-5 py-8 sm:px-8">
    <div class="mb-6 flex flex-wrap items-end justify-between gap-4">
      <div>
        <h1 class="text-3xl font-bold tracking-tight text-ink sm:text-4xl">Interventions terrain</h1>
        <p class="mt-2 text-sm text-slate-600">File de traitement des demandes</p>
      </div>
      <a :href="link(mode, oppositeProfile)" target="_blank" rel="noopener" class="rounded-md border border-slate-300 bg-white px-3 py-2 text-sm font-semibold text-ink hover:bg-slate-50">
        Ouvrir le profil {{ oppositeProfile === 'qa' ? 'QA' : 'standard' }}
      </a>
    </div>

    <div class="mb-6 grid gap-4 rounded-xl border border-slate-200 bg-white p-4 sm:flex sm:flex-wrap sm:items-end sm:gap-6">
      <div>
        <p class="mb-1.5 text-sm font-medium text-ink">Mode de démo</p>
        <nav aria-label="Mode de démonstration" class="inline-flex gap-1 rounded-lg bg-slate-100 p-1">
          <a v-for="item in modes" :key="item.key" class="choice" :href="link(item.key, profile)" :aria-current="item.key === mode ? 'true' : undefined">
            {{ item.label }}
            <span class="block text-xs font-normal text-slate-500">{{ item.hint }}</span>
          </a>
        </nav>
      </div>
      <div>
        <p class="mb-1.5 text-sm font-medium text-ink">Profil</p>
        <nav aria-label="Profil de démonstration" class="inline-flex gap-1 rounded-lg bg-slate-100 p-1">
          <a v-for="item in profiles" :key="item.key" class="choice" :href="link(mode, item.key)" :aria-current="item.key === profile ? 'true' : undefined">{{ item.label }}</a>
        </nav>
      </div>
      <button class="justify-self-start rounded-md bg-brand-700 px-4 py-2.5 text-sm font-semibold text-white hover:bg-brand-900 disabled:opacity-60 sm:ml-auto" type="button" :disabled="pending" @click="refresh">
        {{ pending ? 'Actualisation…' : 'Actualiser la file' }}
      </button>
    </div>

    <p v-if="error" role="alert" class="mb-4 rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-900">{{ error }}</p>
    <p v-if="pending && !snapshot" role="status" class="py-6 text-sm text-slate-600">Chargement de la file…</p>

    <section v-if="snapshot" aria-label="Résultat de la décision" class="mb-6 grid gap-3 sm:grid-cols-3">
      <div class="rounded-xl border border-slate-200 bg-white p-4">
        <p class="text-xs font-semibold text-slate-600">Règle appliquée</p>
        <p class="mt-2 text-lg font-bold text-ink">{{ priority ? 'Criticité et échéance' : 'Ordre d’arrivée' }}</p>
      </div>
      <div class="rounded-xl border border-slate-200 bg-white p-4">
        <p class="text-xs font-semibold text-slate-600">Source de la décision</p>
        <p class="mt-2 text-lg font-bold" :class="snapshot.decision === 'fallback' ? 'text-amber-800' : 'text-ink'">{{ source }}</p>
      </div>
      <div class="rounded-xl border border-slate-200 bg-white p-4">
        <p class="text-xs font-semibold text-slate-600">Interventions critiques</p>
        <p class="mt-2 text-lg font-bold tabular-nums text-ink">{{ criticalCount }} / {{ snapshot.interventions.length }}</p>
      </div>
    </section>

    <section v-if="snapshot" aria-labelledby="queue-title" class="overflow-hidden rounded-xl border border-slate-200 bg-white">
      <div class="flex flex-wrap items-center justify-between gap-3 border-b border-slate-200 px-4 py-4">
        <h2 id="queue-title" class="font-bold text-ink">File de traitement</h2>
        <a :href="apiUrl" target="_blank" rel="noopener" class="rounded text-sm font-semibold text-brand-700 hover:underline">Voir la réponse API</a>
      </div>
      <div class="overflow-x-auto" tabindex="0" role="region" aria-label="Tableau des interventions">
        <table class="w-full min-w-[680px] border-collapse">
          <thead class="bg-slate-50">
            <tr>
              <th class="table-heading" scope="col">Rang</th>
              <th class="table-heading" scope="col">Intervention</th>
              <th class="table-heading" scope="col">Criticité</th>
              <th class="table-heading" scope="col">Reçue (UTC)</th>
              <th class="table-heading" scope="col">Échéance (UTC)</th>
              <th v-if="priority" class="table-heading" scope="col">Règle de tri</th>
            </tr>
          </thead>
          <tbody class="divide-y divide-slate-100">
            <tr v-for="(row, index) in snapshot.interventions" :key="row.id" class="hover:bg-slate-50/80">
              <td class="data-cell tabular-nums text-slate-500">{{ index + 1 }}</td>
              <th scope="row" class="data-cell text-left font-semibold text-ink">
                {{ row.title }}
                <span class="mt-1 block text-xs font-normal text-slate-600">{{ row.id }} · {{ row.site }}</span>
              </th>
              <td class="data-cell">
                <span class="inline-flex rounded-full px-2.5 py-1 text-xs font-semibold ring-1 ring-inset" :class="badge[row.criticality][1]">{{ badge[row.criticality][0] }}</span>
              </td>
              <td class="data-cell tabular-nums text-slate-700">{{ hour(row.receivedAt) }}</td>
              <td class="data-cell tabular-nums" :class="row.deadline ? 'text-slate-700' : 'font-semibold text-amber-800'">{{ row.deadline ? hour(row.deadline) : 'Non renseignée' }}</td>
              <td v-if="priority" class="data-cell text-slate-700">{{ row.reason }}</td>
            </tr>
          </tbody>
        </table>
      </div>
    </section>
  </main>
</template>
```

À retenir côté front :

- le mode et le profil viennent de l'**URL** (`?mode=legacy&profile=qa`) ;
- le front appelle `/api/interventions` et **affiche** le résultat. Il ne trie rien et ne lit aucun flag ;
- la carte « Source de la décision » traduit le champ `decision` de l'API (`config`, `yaml`, `goff`, `fallback`).

#### `web/nginx.conf` — le serveur web du front

```nginx
server {
    listen 8080;
    server_name localhost;
    root /usr/share/nginx/html;
    index index.html;

    # Resolve "api" on each request: the container gets recreated by the Legacy rebuild step.
    resolver 127.0.0.11 valid=5s ipv6=off;
    set $api_upstream http://api:8080;

    location ~ ^/(api|bundles)/ {
        proxy_pass $api_upstream;
        proxy_set_header Host $http_host;
        proxy_set_header X-Forwarded-Proto $scheme;
    }

    location / {
        try_files $uri $uri/ /index.html;
    }
}
```

- `/api/...` et `/bundles/...` (les fichiers de Swagger) sont **transmis** au conteneur `api` ;
- tout le reste sert l'application Vue compilée ;
- `resolver 127.0.0.11` est le DNS interne de Docker. Sans lui, nginx mémoriserait l'adresse IP de `api` au démarrage, et perdrait la connexion quand on recrée le conteneur `api` à l'étape 1.

#### `web/Dockerfile`

```dockerfile
FROM node:22-alpine AS build
WORKDIR /app
COPY package*.json ./
RUN npm ci
COPY index.html vite.config.js ./
COPY src ./src
RUN npm run build

FROM nginx:alpine
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist /usr/share/nginx/html
```

C'est un **build multi-étapes** : une image Node compile le front, puis seule la version compilée (`dist`) est copiée dans une image nginx légère.

#### `web/.dockerignore`

```
node_modules
dist
```

#### Générer le `package-lock.json`

`npm ci` exige un fichier `package-lock.json`, qui fixe les versions exactes. Génère-le une fois, sans installer Node sur ta machine :

```bash
docker run --rm -v "$PWD/web":/app -w /app node:22-alpine npm install --package-lock-only
```

Commite ce fichier. Côté PHP, `composer install` fonctionne sans `composer.lock` (il le calcule pendant le build). Pour figer les versions PHP aussi, tu peux en générer un de la même façon :

```bash
docker run --rm -v "$PWD/api":/app -w /app composer:2 composer update --no-install --ignore-platform-reqs
```

### 4.4 `compose.yaml` — version 1

```yaml
name: dispatch-demo

services:
  api:
    build: ./api
    environment:
      APP_ENV: prod

  web:
    build: ./web
    depends_on:
      - api
    ports:
      - "127.0.0.1:${DISPATCH_PORT:-8088}:8080"
```

- Seul `web` est **publié** sur ta machine, et uniquement sur `127.0.0.1`, donc invisible depuis le réseau ;
- `api` n'est joignable que par `web`, via le réseau interne de Compose ;
- `${DISPATCH_PORT:-8088}` : le port 8088 par défaut, modifiable si besoin.

> Il manque encore un fichier pour démarrer : `feature_flags.yaml`. C'est l'objet de la partie suivante.

---

## Partie 5 — Étape 1 : Legacy, le flag compilé avec l'application

### 5.1 Le principe

C'est la manière la plus courante de démarrer avec des flags : **le flag est une ligne de configuration de l'application**. Il est versionné avec le code, copié dans l'image, et lu au démarrage.

### 5.2 Le fichier du flag

`api/config/packages/feature_flags.yaml` :

```yaml
# Mode "Legacy" : le flag fait partie de la configuration Symfony.
# Il est copié dans l'image Docker et compilé dans le conteneur de services au build.
# Changer la valeur impose de reconstruire et redéployer l'API :
#   docker compose up -d --build api
parameters:
  feature.smart_dispatch: false
```

`parameters:` déclare un **paramètre Symfony** nommé `feature.smart_dispatch`. Le préfixe `feature.` est une simple convention pour regrouper les flags.

### 5.3 Comment le flag est reconnu dans l'application

Voici le chemin complet, de la ligne YAML jusqu'à l'écran :

```mermaid
flowchart TD
    Y["config/packages/feature_flags.yaml<br/>feature.smart_dispatch: false"] -->|1. chargé par le Kernel<br/>MicroKernelTrait| C[Conteneur de services compilé]
    C -->|"2. services.yaml : $compiledFlag: '%feature.smart_dispatch%'"| F[FlagDecision<br/>constructeur]
    F -->|"3. resolve() renvoie enabled + reason 'config'"| Q[QueueProvider<br/>choisit la règle de tri]
    Q -->|"4. JSON : strategy + decision"| V[App.vue<br/>affiche 'Config compilée']
```

1. Au démarrage, le **Kernel** charge tous les fichiers de `config/packages/` : le paramètre `feature.smart_dispatch` existe désormais.
2. Dans `services.yaml`, la syntaxe `'%feature.smart_dispatch%'` dit : « donne la valeur de ce paramètre à l'argument `$compiledFlag` du constructeur de `FlagDecision` ».
3. Quand une requête arrive, `QueueProvider` appelle `FlagDecision::resolve()`, qui renvoie `enabled` et `reason: 'config'`.
4. `QueueProvider` trie la file en conséquence, et la réponse JSON contient `"decision": "config"`.

> **Point clé** : en environnement `prod`, Symfony **compile** la configuration une seule fois, dans un cache. Ici, c'est même fait **pendant le build de l'image**, par `assets:install`. La valeur est donc figée dans l'image.

### 5.4 Lancer et vérifier

```bash
docker compose up --build
```

Le premier build télécharge les images et les dépendances : compte quelques minutes. Ouvre ensuite :

- l'application : http://localhost:8088. Tu dois voir **Ordre d'arrivée** et la source **Config compilée** ;
- Swagger : http://localhost:8088/api/docs ;
- la réponse brute :

```bash
curl 'http://localhost:8088/api/interventions?mode=legacy&profile=standard'
```

```json
{"mode":"legacy","profile":"standard","strategy":"arrival","decision":"config","interventions":[...]}
```

### 5.5 Changer la valeur et constater la limite

```bash
sed -i 's/smart_dispatch: false/smart_dispatch: true/' api/config/packages/feature_flags.yaml
```

Actualise la page : **rien ne change**. Le conteneur tourne toujours avec l'ancienne image. Il faut **reconstruire et redéployer** :

```bash
docker compose up -d --build api
```

Après quelques secondes, actualise : la règle passe à **Criticité et échéance**, et `INT-1071` (critique, sans échéance) tombe en bas de la file. C'est le défaut volontaire.

Remets la valeur d'origine pour la suite :

```bash
sed -i 's/smart_dispatch: true/smart_dispatch: false/' api/config/packages/feature_flags.yaml
docker compose up -d --build api
```

### 5.6 Bilan de l'étape 1

| ✅ Avantages | ❌ Limites |
|---|---|
| Très simple : une ligne de YAML, aucune dépendance. | **Basculer = reconstruire et redéployer** : minutes, voire heures en vrai (revue, CI, déploiement). |
| Versionné avec le code, donc traçable dans Git. | **Global** : tout le monde a la même valeur, aucun ciblage possible. |
| Valeur identique sur toutes les instances d'une même version. | Impossible de couper en urgence rapidement : c'est un mauvais kill switch. |
| Aucun coût à l'exécution (valeur déjà en mémoire). | |

> **Question pour la suite** : et si on sortait le flag de l'image pour le changer sans redéployer ?

---

## Partie 6 — Étape 2 : Legacy ++, le flag relu à chaud

### 6.1 Le principe

On garde **le même booléen global**, mais on le place dans un fichier **hors de l'image**, partagé avec le conteneur par un **volume**. L'API **relit le fichier à chaque requête**.

### 6.2 Les modifications

**1. Créer le fichier du flag** `flags/features.yaml` :

```yaml
smart_dispatch: false
```

**2. Monter le dossier `flags/` dans l'API** (`compose.yaml`, service `api`) :

```yaml
  api:
    build: ./api
    environment:
      APP_ENV: prod
    volumes:
      - ./flags:/app/demo-flags:ro
```

Le dossier `flags/` de ta machine apparaît dans le conteneur sous `/app/demo-flags`. `:ro` signifie *read-only* : l'API peut le lire, pas le modifier.

**3. Donner le chemin du fichier au service** (`api/config/services.yaml`) :

```yaml
  App\Dispatch\FlagDecision:
    arguments:
      $compiledFlag: '%feature.smart_dispatch%'
      $legacyFile: '%kernel.project_dir%/demo-flags/features.yaml'
```

**4. Ajouter la branche `legacy-plus` dans `FlagDecision`** (version 2) :

```php
<?php

declare(strict_types=1);

namespace App\Dispatch;

use Symfony\Component\Yaml\Exception\ParseException;
use Symfony\Component\Yaml\Yaml;

final readonly class FlagDecision
{
    private const FLAG = 'smart_dispatch';

    public function __construct(
        private bool $compiledFlag,
        private string $legacyFile,
    ) {
    }

    /** @return array{enabled: bool, reason: string} */
    public function resolve(string $mode, string $profile): array
    {
        // Legacy: value compiled into the container at build time; changing it needs a rebuild.
        if ($mode === 'legacy') {
            return ['enabled' => $this->compiledFlag, 'reason' => 'config'];
        }

        // Legacy ++: same global boolean, but the mounted file is re-read on every request.
        try {
            $flags = is_readable($this->legacyFile) ? Yaml::parseFile($this->legacyFile) : null;
            $value = is_array($flags) ? ($flags[self::FLAG] ?? null) : null;
        } catch (ParseException) {
            $value = null;
        }

        return is_bool($value)
            ? ['enabled' => $value, 'reason' => 'yaml']
            : ['enabled' => false, 'reason' => 'fallback'];
    }
}
```

La logique de la branche `legacy-plus` :

1. lire le fichier avec `Yaml::parseFile()` **à chaque appel** ;
2. récupérer la clé `smart_dispatch` ;
3. si c'est bien un booléen → `reason: 'yaml'` ;
4. sinon (fichier absent, YAML invalide, valeur comme `"oui"`) → **repli** : `enabled: false`, `reason: 'fallback'`. On ne fait jamais planter la requête à cause d'un flag.

**5. Accepter le nouveau mode** dans `QueueProvider.php` :

```php
        if (!in_array($mode, ['legacy', 'legacy-plus'], true) || !in_array($profile, ['standard', 'qa'], true)) {
```

**6. Le documenter dans Swagger** (`QueueSnapshot.php`) :

```php
new Parameter(name: 'mode', in: 'query', schema: ['type' => 'string', 'enum' => ['legacy', 'legacy-plus'], 'default' => 'legacy']),
```

### 6.3 Comment le flag est reconnu

```mermaid
flowchart TD
    H["flags/features.yaml<br/>(sur ta machine)"] -->|volume ./flags:/app/demo-flags:ro| M["/app/demo-flags/features.yaml<br/>(dans le conteneur)"]
    M -->|"lu à CHAQUE requête<br/>Yaml::parseFile()"| F[FlagDecision<br/>branche legacy-plus]
    F -->|"enabled + reason 'yaml' ou 'fallback'"| Q[QueueProvider]
    Q --> V[App.vue<br/>affiche 'Fichier YAML']
```

Différence avec l'étape 1 : Symfony ne connaît plus la **valeur** du flag, seulement le **chemin** du fichier. La valeur est lue au moment de la requête.

### 6.4 Tester

Reconstruis une dernière fois, puisque le code PHP a changé :

```bash
docker compose up -d --build
```

Ouvre http://localhost:8088/?mode=legacy-plus&profile=standard, puis clique sur **Ouvrir le profil QA** pour avoir deux fenêtres côte à côte.

```bash
printf 'smart_dispatch: true\n' > flags/features.yaml
```

Clique sur **Actualiser la file** dans les deux fenêtres : elles basculent **immédiatement**, sans rebuild… mais **toutes les deux**.

Teste aussi le repli avec un YAML invalide :

```bash
printf 'smart_dispatch: [\n' > flags/features.yaml
```

Actualise : la source devient **Valeur de repli**, et **personne n'a été prévenu**. Remets la valeur correcte :

```bash
printf 'smart_dispatch: false\n' > flags/features.yaml
```

### 6.5 Bilan de l'étape 2

| ✅ Ce qui s'améliore | ❌ Ce qui reste |
|---|---|
| **Bascule immédiate**, sans rebuild ni redéploiement. | Toujours **global** : tout le monde ou personne. |
| Fonctionne comme un vrai kill switch. | **Pas de ciblage** : impossible d'activer pour la QA seule sans écrire `if ($profile === 'qa')` dans le code. |
| | **Pas d'historique** : qui a changé la valeur, et quand ? |
| | **Repli silencieux** : un YAML cassé coupe la fonctionnalité pour tous, sans alerte. |
| | Avec plusieurs serveurs, il faut que **chacun** voie le même fichier au même moment. |
| | Spécifique à PHP : un autre service (Python, JS) devrait réécrire la même logique. |

> **Question pour la suite** : comment activer pour **certains** utilisateurs seulement, sans mettre de règle dans le code ?

---

## Partie 7 — Étape 3 : OpenFeature + GO Feature Flag

### 7.1 Les deux briques

**OpenFeature** est un **standard ouvert** (projet de la CNCF, la fondation qui héberge Kubernetes) qui définit **comment une application demande la valeur d'un flag**. Il fournit un **SDK** (une bibliothèque) dans chaque langage, avec la même API partout :

```php
$client->getBooleanDetails('smart_dispatch', false, $context);
//                          nom du flag      repli   qui demande
```

OpenFeature **ne décide rien** lui-même. Il délègue à un **provider**, un adaptateur vers un moteur de flags.

**GO Feature Flag (GOFF)** est un **moteur de flags** open source. Il lit des **règles** dans un fichier et répond à la question : « pour ce flag et ce contexte, quelle variation ? ». Ici, il tourne dans un conteneur séparé, le **relay proxy**, et répond en HTTP.

> **Analogie** : OpenFeature est une **prise électrique standard** ; GO Feature Flag est **une centrale** parmi d'autres ; le **provider** est le câble entre les deux. Changer de centrale (pour un autre moteur, comme Flagd ou Unleash) revient à changer de câble, sans toucher aux appareils, c'est-à-dire au code métier.

| Notion OpenFeature | Signification | Dans Dispatch |
|---|---|---|
| **SDK** | La bibliothèque installée dans l'application. | `open-feature/sdk` (installé par le provider) |
| **Provider** | L'adaptateur vers un moteur précis. | `GoFeatureFlagProvider` |
| **Client** | L'objet sur lequel on appelle `getBooleanDetails()`. | `$api->getClient()` |
| **Evaluation context** | Les informations sur l'appelant. | `new MutableEvaluationContext('dispatch-qa')` |
| **Targeting key** | L'identifiant principal du contexte. | `dispatch-qa` / `dispatch-standard` |
| **Details** | Le résultat : valeur, variation, raison, erreur éventuelle. | `$details->getValue()`, `$details->getError()` |

### 7.2 Les fichiers de GO Feature Flag

**1. La configuration du relay proxy** — `flags/goff-proxy.yaml` :

```yaml
server:
  port: 1031
pollingInterval: 1000
retrievers:
  - kind: file
    path: /goff/flags.goff.yaml
```

- `port: 1031` : le port HTTP du proxy (le port standard de GOFF) ;
- `retrievers` : **où lire les règles**. Ici un fichier. En vrai, on peut brancher GitHub, GitLab, S3… ;
- `pollingInterval: 1000` : le proxy **relit les règles toutes les 1000 ms**. Pas besoin de le redémarrer.

**2. Les règles du flag** — `flags/flags.goff.yaml` :

```yaml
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

À lire ainsi :

- le flag `smart_dispatch` a **deux variations** : `priority` (vaut `true`) et `arrival` (vaut `false`) ;
- **règle de ciblage** : si la `targetingKey` du contexte est `dispatch-qa`, renvoyer `priority` ;
- **règle par défaut** : pour tous les autres, renvoyer `arrival`.

**3. Deux presets** pour la démo, qu'on copie à la place de `flags.goff.yaml` :

`flags/presets/qa.yaml`, identique au fichier ci-dessus (ciblage QA actif) :

```yaml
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

`flags/presets/off.yaml`, où le flag est coupé pour tout le monde (pas de règle de ciblage) :

```yaml
smart_dispatch:
  variations:
    priority: true
    arrival: false
  defaultRule:
    variation: arrival
```

### 7.3 Les modifications côté application

**1. Ajouter le conteneur `flags` et l'adresse du moteur** (`compose.yaml`, version finale) :

```yaml
name: dispatch-demo

services:
  api:
    build: ./api
    environment:
      APP_ENV: prod
      GOFF_ENDPOINT: http://flags:1031
    volumes:
      - ./flags:/app/demo-flags:ro

  flags:
    image: gofeatureflag/go-feature-flag:v1.57.2
    volumes:
      - ./flags:/goff:ro

  web:
    build: ./web
    depends_on:
      - api
    ports:
      - "127.0.0.1:${DISPATCH_PORT:-8088}:8080"
```

- `flags` utilise l'**image officielle** de GOFF, avec une version figée. Il trouve sa config dans `/goff/goff-proxy.yaml`, d'où le montage du dossier `flags/` sur `/goff` ;
- `flags` n'a **pas de `ports:`** : il n'est joignable que par `api`, sur le réseau interne ;
- `GOFF_ENDPOINT: http://flags:1031` est **la seule chose** que l'application sait du moteur ;
- `api` ne dépend **pas** de `flags` (`depends_on`) : l'API doit fonctionner même si le moteur est arrêté.

**2. Injecter l'adresse dans le service** (`api/config/services.yaml`, version finale) :

```yaml
services:
  _defaults:
    autowire: true
    autoconfigure: true

  App\Dispatch\QueueProvider:
    arguments:
      $fixtureFile: '%kernel.project_dir%/data/interventions.json'

  App\Dispatch\FlagDecision:
    arguments:
      $compiledFlag: '%feature.smart_dispatch%'
      $legacyFile: '%kernel.project_dir%/demo-flags/features.yaml'
      $goffEndpoint: '%env(GOFF_ENDPOINT)%'
```

`%env(GOFF_ENDPOINT)%` lit la variable d'environnement fournie par Compose.

**3. `FlagDecision` — version finale** (`api/src/Dispatch/FlagDecision.php`) :

```php
<?php

declare(strict_types=1);

namespace App\Dispatch;

use GuzzleHttp\Client;
use OpenFeature\OpenFeatureAPI;
use OpenFeature\Providers\GoFeatureFlag\config\Config;
use OpenFeature\Providers\GoFeatureFlag\GoFeatureFlagProvider;
use OpenFeature\implementation\flags\MutableEvaluationContext;
use Symfony\Component\Yaml\Exception\ParseException;
use Symfony\Component\Yaml\Yaml;

final readonly class FlagDecision
{
    private const FLAG = 'smart_dispatch';

    public function __construct(
        private bool $compiledFlag,
        private string $legacyFile,
        private string $goffEndpoint,
    ) {
    }

    /** @return array{enabled: bool, reason: string} */
    public function resolve(string $mode, string $profile): array
    {
        // Legacy: value compiled into the container at build time; changing it needs a rebuild.
        if ($mode === 'legacy') {
            return ['enabled' => $this->compiledFlag, 'reason' => 'config'];
        }

        // Legacy ++: same global boolean, but the mounted file is re-read on every request.
        if ($mode === 'legacy-plus') {
            try {
                $flags = is_readable($this->legacyFile) ? Yaml::parseFile($this->legacyFile) : null;
                $value = is_array($flags) ? ($flags[self::FLAG] ?? null) : null;
            } catch (ParseException) {
                $value = null;
            }

            return is_bool($value)
                ? ['enabled' => $value, 'reason' => 'yaml']
                : ['enabled' => false, 'reason' => 'fallback'];
        }

        $config = new Config(
            endpoint: $this->goffEndpoint,
            httpclient: new Client(['timeout' => 1.5, 'connect_timeout' => 0.5]),
        );

        $api = OpenFeatureAPI::getInstance();
        $api->setProvider(new GoFeatureFlagProvider($config));
        $context = new MutableEvaluationContext('dispatch-'.$profile);
        $details = $api->getClient()->getBooleanDetails(self::FLAG, false, $context);

        return $details->getError() !== null
            ? ['enabled' => false, 'reason' => 'fallback']
            : ['enabled' => $details->getValue() === true, 'reason' => 'goff'];
    }
}
```

La nouvelle branche `targeted`, ligne par ligne :

1. `new Config(...)` : on configure le provider avec l'adresse du moteur et un client HTTP aux **timeouts courts** (1,5 s au total, 0,5 s pour se connecter). Un moteur lent ne doit pas bloquer la requête ;
2. `setProvider(new GoFeatureFlagProvider($config))` : on branche OpenFeature sur GOFF ;
3. `new MutableEvaluationContext('dispatch-'.$profile)` : on construit le **contexte**. Le premier argument est la `targetingKey`, ici `dispatch-qa` ou `dispatch-standard` ;
4. `getBooleanDetails('smart_dispatch', false, $context)` : on demande la valeur, avec **`false` comme repli** ;
5. si le SDK signale une erreur (moteur arrêté, timeout, flag inconnu) → `fallback` ; sinon → la valeur, avec `reason: 'goff'`.

> **Note** : ici, le provider est recréé à chaque requête. C'est volontairement simple pour la démo. Dans une vraie application, on le configurerait **une seule fois**, dans un service Symfony dédié. Voir `state/IMPROVEMENTS.md`, item A1.

**4. Accepter le mode `targeted`** dans `QueueProvider.php` (version finale) :

```php
        if (!in_array($mode, ['legacy', 'legacy-plus', 'targeted'], true) || !in_array($profile, ['standard', 'qa'], true)) {
```

**5. Le documenter dans Swagger** (`QueueSnapshot.php`, version finale) :

```php
new Parameter(name: 'mode', in: 'query', schema: ['type' => 'string', 'enum' => ['legacy', 'legacy-plus', 'targeted'], 'default' => 'legacy']),
```

### 7.4 Comment le flag est reconnu

```mermaid
sequenceDiagram
    participant V as App.vue
    participant Q as QueueProvider
    participant F as FlagDecision
    participant S as SDK OpenFeature + provider GOFF
    participant P as Relay proxy GOFF (conteneur flags)
    participant R as flags.goff.yaml

    P->>R: relit les règles toutes les secondes
    V->>Q: GET /api/interventions?mode=targeted&profile=qa
    Q->>F: resolve('targeted', 'qa')
    F->>S: getBooleanDetails('smart_dispatch', false, targetingKey='dispatch-qa')
    S->>P: requête HTTP vers http://flags:1031
    P-->>S: variation 'priority' (true)
    S-->>F: details (valeur true, pas d'erreur)
    F-->>Q: enabled=true, reason='goff'
    Q-->>V: JSON trié + decision='goff'
```

Le point essentiel : **le code ne contient aucune règle de ciblage**. Il envoie le contexte (« je suis `dispatch-qa` ») et reçoit une valeur. La règle `targetingKey eq "dispatch-qa"` vit uniquement dans `flags.goff.yaml`.

### 7.5 Tester

```bash
docker compose up -d --build
```

1. **Le ciblage** : ouvre http://localhost:8088/?mode=targeted&profile=qa puis http://localhost:8088/?mode=targeted&profile=standard.
   - QA : **Criticité et échéance**, source **GO Feature Flag** ;
   - Standard : **Ordre d'arrivée**, source **GO Feature Flag**.

   Même flag, même code : la valeur dépend de **qui demande**.
2. **Le kill switch** :
   ```bash
   cp flags/presets/off.yaml flags/flags.goff.yaml
   ```
   Attends une seconde (le `pollingInterval`), actualise : la QA repasse en ordre d'arrivée.
3. **Le repli** :
   ```bash
   docker compose stop flags
   ```
   Actualise : **Ordre d'arrivée**, source **Valeur de repli**. L'application fonctionne toujours. Relance le moteur :
   ```bash
   docker compose up -d flags
   cp flags/presets/qa.yaml flags/flags.goff.yaml
   ```
4. **L'indépendance des méthodes** : passe `flags/features.yaml` à `true`. En mode OpenFeature, **rien ne change**, puisque GOFF ne lit pas ce fichier.

### 7.6 Bilan de l'étape 3

| ✅ Ce que l'on gagne | Pourquoi |
|---|---|
| **Ciblage** sans toucher au code | Les règles sont dans `flags.goff.yaml`. Une nouvelle règle = un changement de config, pas une modification du code. |
| **Bascule en ~1 seconde** | Le proxy relit ses règles en continu. |
| **Repli explicite** | `decision: fallback` dit clairement qu'on est en mode dégradé. |
| **Standard multi-langage** | Un service Python ou JS utiliserait le même vocabulaire et le même moteur. |
| **Moteur interchangeable** | Changer de moteur = changer de provider, pas de code métier. |
| **Évolutif** | Pourcentages, A/B testing, historique via un dépôt Git, export des évaluations… |

| ⚠️ Ce que ça coûte | |
|---|---|
| Un conteneur de plus à exploiter. | |
| Un appel réseau par évaluation, qu'il faut borner par des timeouts. | |
| Une nouvelle notion (le contexte) à construire correctement : en vrai, à partir de l'utilisateur connecté, pas d'un paramètre d'URL. | |

---

## Partie 8 — Comparer les trois méthodes

| | Legacy | Legacy ++ | OpenFeature + GOFF |
|---|---|---|---|
| Où vit le flag | `api/config/packages/feature_flags.yaml`, **copié dans l'image** | `flags/features.yaml`, **monté en volume** | `flags/flags.goff.yaml`, lu par le **relay proxy** |
| Comment Symfony le reçoit | Paramètre `%feature.smart_dispatch%`, compilé | Chemin du fichier, lu à chaque requête | Adresse du moteur `%env(GOFF_ENDPOINT)%` |
| Changer la valeur | Modifier + `docker compose up -d --build api` | Modifier le fichier | Modifier les règles |
| Délai d'effet | Durée du build + redéploiement | Immédiat | ~1 seconde |
| Ciblage | ❌ | ❌ | ✅ |
| En cas d'erreur | Valeur non booléenne : erreur 500 à la première requête | Repli **silencieux** | Repli **visible** (`fallback`) |
| `decision` dans l'API | `config` | `yaml` / `fallback` | `goff` / `fallback` |

| Situation | Legacy | Legacy ++ | OpenFeature |
|---|---|---|---|
| `feature_flags.yaml` à `true`, **sans** rebuild | Rien ne change | Rien ne change | Rien ne change |
| … puis `docker compose up -d --build api` | Les deux profils basculent | Rien ne change | Rien ne change |
| `features.yaml` à `true` | Rien ne change | Les deux profils basculent, immédiatement | Rien ne change |
| `docker compose stop flags` | Rien ne change | Rien ne change | Tout le monde en repli |

**Quand utiliser quoi ?**

- **Legacy** : une valeur qui change très rarement et qui suit la version du code (un réglage technique, par exemple).
- **Legacy ++** : un petit projet, une seule instance, et un besoin de kill switch simple.
- **OpenFeature + moteur** : dès qu'on veut cibler, déployer progressivement, savoir ce qui se passe, ou partager les flags entre plusieurs services.

---

## Partie 9 — Dépannage

| Symptôme | Cause probable | Solution |
|---|---|---|
| `npm ci` échoue au build de `web` | Pas de `package-lock.json` | Voir « Générer le `package-lock.json` » en 4.3. |
| Le port 8088 est déjà pris | Une autre application l'utilise | `DISPATCH_PORT=8090 docker compose up`, puis ouvrir le port 8090. |
| Erreur 400 « Mode ou profil invalide » | Le mode n'est pas encore ajouté dans `QueueProvider` | Vérifie la liste `in_array($mode, [...])`. |
| Erreur 500 au premier appel | Paramètre ou variable manquant (`%feature.smart_dispatch%`, `GOFF_ENDPOINT`) | `docker compose logs api` pour lire l'erreur. |
| Le changement Legacy n'a aucun effet | Normal ! | Il faut `docker compose up -d --build api`. |
| Le changement OpenFeature n'a pas d'effet | Le proxy n'a pas encore relu le fichier | Attendre une seconde et actualiser. |
| « Valeur de repli » juste après `docker compose up` | Le proxy GOFF démarre plus lentement que l'API | Attendre quelques secondes et actualiser. |
| 502 Bad Gateway après un rebuild | nginx ne retrouve pas le nouveau conteneur `api` | Vérifier les lignes `resolver` et `set $api_upstream` de `nginx.conf`. |
| `sed: command not found` ou fichiers corrompus sous Windows | Commandes lancées hors de WSL | Lancer toutes les commandes dans le terminal WSL, avec le projet dans le système de fichiers WSL. |
| Rancher Desktop : les conteneurs ne se joignent pas | Moteur `containerd` sélectionné | Choisir le moteur `dockerd (moby)` dans les préférences de Rancher Desktop. |

Commandes utiles :

```bash
docker compose ps              # état des conteneurs
docker compose logs -f api     # journaux de l'API en continu
docker compose logs -f flags   # journaux du moteur GOFF
docker compose down            # tout arrêter
```

---

## Partie 10 — Pour aller plus loin

- Le **scénario de démo minuté** : `README.md`, section « Présentation en huit minutes ».
- Le **mode d'emploi technique** du projet : `MODOP.md`.
- Les **améliorations possibles**, classées par catégorie (architecture, résilience, qualité…) : `state/IMPROVEMENTS.md`. Les plus formatrices :
  - configurer le provider une seule fois (A1) ;
  - journaliser le repli (R1) ;
  - transformer les modes Legacy en providers OpenFeature (A3) ;
  - un rollout progressif par pourcentage (F1).
- Documentation officielle : [openfeature.dev](https://openfeature.dev) · [gofeatureflag.org](https://gofeatureflag.org) · [symfony.com/doc](https://symfony.com/doc) · [api-platform.com/docs](https://api-platform.com/docs)

---

## Glossaire

| Terme | Définition |
|---|---|
| **A/B testing** | Servir deux versions à deux groupes et comparer les résultats. |
| **API Platform** | Bundle Symfony qui génère une API REST documentée à partir de classes PHP. |
| **Autowiring** | Mécanisme par lequel Symfony devine les dépendances à injecter d'après les types. |
| **Bind mount / volume** | Dossier de l'hôte partagé en direct avec un conteneur. |
| **Build** | Construction d'une image Docker ; ce qui est copié est figé. |
| **Bundle** | Module qui ajoute des fonctionnalités à Symfony. |
| **CNCF** | Cloud Native Computing Foundation, fondation qui héberge Kubernetes et OpenFeature. |
| **Compilation du conteneur** | Étape où Symfony transforme toute sa config en code PHP mis en cache. |
| **Conteneur (Docker)** | Instance en cours d'exécution d'une image. |
| **Conteneur de services (Symfony)** | Objet qui crée et fournit les services de l'application. |
| **Contexte d'évaluation** | Informations sur l'appelant, utilisées pour le ciblage. |
| **Deploy / Release** | Mettre le code en production / rendre la fonctionnalité visible. |
| **Évaluation** | Calcul de la valeur d'un flag pour un contexte donné. |
| **Fallback (repli)** | Valeur utilisée quand le flag ne peut pas être évalué. |
| **Feature flag** | Interrupteur dans le code, piloté par la configuration. |
| **GO Feature Flag (GOFF)** | Moteur de feature flags open source. |
| **Injection de dépendances** | Fournir à une classe ce dont elle a besoin par son constructeur. |
| **Kill switch** | Flag utilisé pour couper une fonctionnalité en urgence. |
| **OpenFeature** | Standard ouvert pour évaluer des feature flags, avec un SDK par langage. |
| **Paramètre Symfony** | Valeur nommée de la configuration, utilisée avec `%nom%`. |
| **Polling** | Relecture périodique d'une source (ici, toutes les secondes). |
| **Provider** | Adaptateur entre le SDK OpenFeature et un moteur précis. |
| **Relay proxy** | Le serveur GOFF qui répond aux demandes d'évaluation en HTTP. |
| **Retriever** | Source d'où GOFF lit les règles (fichier, Git, S3…). |
| **State provider** | Service API Platform qui fabrique les données d'une réponse. |
| **Targeting / ciblage** | Règle qui choisit une variation selon le contexte. |
| **Targeting key** | Identifiant principal du contexte d'évaluation. |
| **Variation** | Une valeur possible d'un flag. |
