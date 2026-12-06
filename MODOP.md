# Mode d'emploi — Feature flags dans Dispatch

Ce document explique à l'équipe les **trois manières de piloter une fonctionnalité** telles qu'elles sont implémentées dans ce projet. Elles forment une progression : chacune règle un problème de la précédente.

- **Méthode 1 — Legacy** : un flag `true` / `false` dans la configuration Symfony, compilé avec l'application. C'est la façon la plus courante de démarrer avec des flags ;
- **Méthode 2 — Legacy ++** : le même booléen, sorti dans un fichier YAML monté et relu à chaque requête. Une amélioration, mais pas suffisante ;
- **Méthode 3 — GO Feature Flag + OpenFeature** : un moteur de décision dédié avec ciblage, intégré à l'API via le SDK OpenFeature.

Pour chaque méthode : le branchement (qui parle à qui, quel fichier est monté où) et le déroulé d'une requête. En fin de document : les difficultés des méthodes legacy et les avantages de passer à GO Feature Flag + OpenFeature.

> Périmètre : la démo est en lecture seule. Le flag choisit seulement la règle de tri de la file des interventions — il ne modifie aucune donnée.

---

## 1. La règle métier pilotée par le flag

Le flag `smart_dispatch` choisit comment trier la file des interventions (`api/data/interventions.json`) :

- flag `false` → **Ordre d'arrivée** : tri par `receivedAt`, puis `id` (`compareArrival`) ;
- flag `true` → **Criticité et échéance** : tri par criticité (`critique` > `haute` > `standard`), puis échéance (`compareCandidate`).

Tout le reste (API, tri, UI) est identique dans les trois méthodes — c'est voulu : on ne change **que la façon de décider** si le flag est activé.

Le point d'entrée est le même endpoint : `GET /api/interventions?mode=…&profile=…`, avec deux paramètres de démonstration :

- `mode=legacy` → méthode 1 (Legacy, config compilée) ; `mode=legacy-plus` → méthode 2 (Legacy ++, fichier relu à chaud) ; `mode=targeted` → méthode 3 (OpenFeature) ;
- `profile=standard` ou `qa` → sert de contexte d'évaluation en méthode 3. Les deux méthodes Legacy l'ignorent.

---

## 2. Méthode 1 (Legacy) : le flag compilé avec l'application

### 2.1 Branchement

```mermaid
flowchart LR
    B[ Navigateur<br/>?mode=legacy ] -->|/api/interventions| N[nginx conteneur web]
    N -->|proxy_pass http://api:8080| A[API Symfony<br/>conteneur api]
    A -->|paramètre du conteneur de services| P[( feature.smart_dispatch<br/>compilé au build de l'image )]
```

Le flag est un paramètre Symfony (`api/config/packages/feature_flags.yaml`) :

```yaml
parameters:
  feature.smart_dispatch: false
```

Il est injecté au service comme n'importe quel paramètre (`api/config/services.yaml`) :

```yaml
App\Dispatch\FlagDecision:
  arguments:
    $compiledFlag: '%feature.smart_dispatch%'
```

Le dossier `api/config` n'est **pas** monté en volume : le `Dockerfile` le copie dans l'image (`COPY config ./config`), puis le build compile le conteneur de services Symfony en environnement `prod`. La valeur fait donc partie de l'artefact livré, au même titre que le code.

### 2.2 Comment ça fonctionne (déroulé d'une requête)

Dans `FlagDecision::resolve()` (branche `mode === 'legacy'`) : la valeur est déjà en mémoire, injectée au constructeur. Pas de lecture de fichier, pas de réseau : décision `{enabled: valeur, reason: 'config'}`. L'UI affiche **Config compilée** comme source.

### 2.3 Comment le changer en pratique

```bash
sed -i 's/smart_dispatch: false/smart_dispatch: true/' api/config/packages/feature_flags.yaml
docker compose up -d --build api   # reconstruire l'image, puis recréer le conteneur
```

Modifier le fichier ne suffit pas : tant que l'image n'est pas reconstruite et redéployée, l'API sert l'ancienne valeur. Hors démo, cela veut dire une MR, une CI, un déploiement — pour basculer un booléen.

Ce qui est bien : la valeur est versionnée avec le code, identique sur toutes les instances d'une même version, et lue sans coût à l'exécution. Ce qui manque : la réactivité. Couper une fonctionnalité qui pose problème en production prend le temps d'un déploiement.

---

## 3. Méthode 2 (Legacy ++) : le même flag, relu à chaud dans un YAML

### 3.1 Branchement

```mermaid
flowchart LR
    B[ Navigateur<br/>?mode=legacy-plus ] -->|/api/interventions| N[nginx conteneur web]
    N -->|proxy_pass http://api:8080| A[API Symfony<br/>conteneur api]
    A -->|Yaml::parseFile à chaque requête| L[( /app/demo-flags/features.yaml<br/>= ./flags monté en lecture seule )]
```

Le branchement Docker (`compose.yaml`) :

```yaml
api:
  volumes:
    - ./flags:/app/demo-flags:ro   # le dossier flags/ du dépôt est monté dans l'API
```

Et le chemin injecté au service (`api/config/services.yaml`) :

```yaml
App\Dispatch\FlagDecision:
  arguments:
    $legacyFile: '%kernel.project_dir%/demo-flags/features.yaml'
```

Le fichier lui-même (`flags/features.yaml`) est un simple booléen :

```yaml
smart_dispatch: false
```

**Aucun service intermédiaire, aucun réseau, aucun redéploiement nécessaire** : l'API lit le fichier au moment de la requête, et le montage Docker fait qu'une modification locale est immédiatement visible dans le conteneur. C'est la réponse au défaut de la méthode 1 : on a sorti le flag de l'artefact livré.

### 3.2 Comment ça fonctionne (déroulé d'une requête)

Dans `api/src/Dispatch/FlagDecision::resolve()` (branche `mode === 'legacy-plus'`) :

1. lire le fichier : `Yaml::parseFile($this->legacyFile)` ;
2. en extraire `$flags['smart_dispatch']` ;
3. si la valeur est un booléen → décision `{enabled: valeur, reason: 'yaml'}` ;
4. sinon (fichier absent, illisible, YAML invalide, valeur non booléenne) → repli `{enabled: false, reason: 'fallback'}`.

Le code métier (`QueueProvider`) trie ensuite la file selon `enabled` et renvoie, avec les interventions, la métadonnée `decision: 'yaml'` — ce qui permet à l'UI d'afficher **Fichier YAML** comme source.

### 3.3 Comment le changer en pratique

```bash
printf 'smart_dispatch: true\n'  > flags/features.yaml   # active pour tout le monde
printf 'smart_dispatch: false\n' > flags/features.yaml   # coupe pour tout le monde
```

Pas de redémarrage, pas de déploiement : la requête suivante lit la nouvelle valeur. C'est tout ce que sait faire cette méthode — et c'est déjà beaucoup par rapport à la méthode 1, mais c'est son plafond : la valeur reste globale, sans ciblage ni audit, et un YAML invalide produit un repli silencieux.

---

## 4. Méthode 3 : GO Feature Flag + OpenFeature

### 4.1 Les deux briques et leurs rôles

- **GO Feature Flag** : un moteur de décision. Il tourne ici dans un conteneur dédié (le *relay proxy*, image `gofeatureflag/go-feature-flag:v1.57.2`), lit les règles dans `flags/flags.goff.yaml`, expose une API HTTP (port `1031`) et répond à la question : "pour le flag `smart_dispatch` et ce contexte, quelle valeur ?"
- **OpenFeature** : une abstraction (norme CNCF) côté application. Le code PHP n'appelle **pas** GO Feature Flag directement : il appelle l'API OpenFeature (`getBooleanDetails`), et un **provider** (`open-feature/go-feature-flag-provider`) traduit cet appel en requête HTTP vers le relay proxy. On pourrait changer de moteur plus tard en remplaçant uniquement le provider.

### 4.2 Branchement

```mermaid
flowchart LR
    B[ Navigateur<br/>?mode=targeted&profile=qa ] -->|/api/interventions| N[nginx conteneur web]
    N -->|proxy_pass http://api:8080| A[API Symfony<br/>conteneur api]
    A -->|SDK OpenFeature + provider GOFF<br/>requête HTTP vers :1031| F[GO Feature Flag relay proxy<br/>conteneur flags]
    F -->|relecture toutes les 1000 ms| Y[( /goff/flags.goff.yaml )]
    F -->|réponse JSON : valeur + raison| A
```

Le branchement Docker (`compose.yaml`) :

```yaml
api:
  environment:
    GOFF_ENDPOINT: http://flags:1031   # l'API rejoint le proxy par le réseau Compose

flags:
  image: gofeatureflag/go-feature-flag:v1.57.2
  volumes:
    - ./flags:/goff:ro                 # flags.goff.yaml + goff-proxy.yaml montés ici
```

Trois points à comprendre :

- **Le service `flags` n'est pas publié sur l'hôte** (pas de `ports:`) : seul le réseau interne Compose y accède, via le nom de service DNS `flags`. La variable `GOFF_ENDPOINT=http://flags:1031` est **toute** la configuration que l'application connaît du moteur.
- Le même dossier `flags/` du dépôt est monté deux fois : `/app/demo-flags` dans l'API (pour Legacy ++) et `/goff` dans le proxy (pour GOFF). Les deux méthodes regardent des fichiers différents du même dossier. La méthode 1, elle, n'utilise aucun volume.
- Le navigateur, lui, ne parle **jamais** au proxy GOFF : il appelle `/api/...`, proxifié par nginx vers l'API (`location ~ ^/(api|bundles)/ → proxy_pass http://api:8080`).

### 4.3 Configuration du proxy (`flags/goff-proxy.yaml`)

```yaml
server:
  port: 1031           # port d'écoute du relay proxy (port GOFF standard)
pollingInterval: 1000  # relecture du fichier de flags toutes les 1000 ms
retrievers:
  - kind: file
    path: /goff/flags.goff.yaml
```

- `retrievers` : la source des règles. Ici un fichier ; en production on brancherait GitHub, GitLab, S3, une base… (mêmes concepts, autres `kind`).
- `pollingInterval: 1000` : le proxy ne redémarre pas quand le fichier change, il le **relit chaque seconde**. D'où le petit délai d'~1 s à respecter en démo entre une modification et l'actualisation.

### 4.4 Le flag avec ciblage (`flags/flags.goff.yaml`)

```yaml
smart_dispatch:
  variations:
    priority: true     # ce que renvoie la variation "priority"
    arrival: false     # ce que renvoie la variation "arrival"
  targeting:
    - query: 'targetingKey eq "dispatch-qa"'   # règle ciblée
      variation: priority
  defaultRule:
    variation: arrival                          # pour tout le monde
```

Même flag booléen que les méthodes Legacy (`priority` = `true`, `arrival` = `false`), mais **la valeur dépend désormais de l'identité transmise dans le contexte** : le profil QA reçoit `true`, le profil Standard reçoit `false` — sans toucher au fichier ni redéployer.

### 4.5 Comment ça fonctionne (déroulé d'une requête)

Dans `FlagDecision::resolve()` (branche `mode === 'targeted'`) :

1. construire la config du provider : endpoint `GOFF_ENDPOINT` + client HTTP Guzzle (timeout 1,5 s, connexion 0,5 s) ;
2. enregistrer le `GoFeatureFlagProvider` sur `OpenFeatureAPI` ;
3. construire le **contexte d'évaluation** : `new MutableEvaluationContext('dispatch-' . $profile)` → le `targetingKey` vaut `dispatch-qa` ou `dispatch-standard` ;
4. appeler `getBooleanDetails('smart_dispatch', false, $context)` : nom du flag, **valeur de repli** (`false`), contexte ;
5. le provider envoie la requête HTTP au proxy ; le proxy évalue le `targeting` (`targetingKey eq "dispatch-qa"`) et renvoie la variation ;
6. si le SDK signale une erreur (proxy injoignable, flag inconnu, timeout…) → repli `{enabled: false, reason: 'fallback'}` ; sinon `{enabled: valeur, reason: 'goff'}`.

La réponse API contient alors `decision: 'goff'` (ou `'fallback'`), et l'UI affiche **GO Feature Flag** ou **Valeur de repli**.

> Le `targetingKey` est la notion OpenFeature qui identifie **à qui l'on demande**. En démo, il vient d'un paramètre d'URL ; dans une vraie application, il viendrait de l'utilisateur authentifié (ou du tenant, de l'organisation…). Le ciblage vit dans la config GOFF, jamais dans le code.

### 4.6 Le repli (fallback) : quand le moteur tombe

```bash
docker compose stop flags   # puis actualiser en mode OpenFeature, après ~1 s
```

L'appel SDK échoue, `getBooleanDetails` renvoie une erreur, l'API retombe sur la valeur de repli `false` : **ordre d'arrivée, API toujours disponible**, source affichée "Valeur de repli". Relancer avec `docker compose up -d flags`.

Principe central : **une indisponibilité du moteur de flags ne doit jamais casser l'application**.

### 4.7 Manipuler les flags GOFF en démo

| Objectif | Commande | Effet (après ~1 s) |
| --- | --- | --- |
| Couper pour tous, QA comprise | `cp flags/presets/off.yaml flags/flags.goff.yaml` | Mode OpenFeature : tout le monde en ordre d'arrivée. |
| Réactiver le ciblage QA | `cp flags/presets/qa.yaml flags/flags.goff.yaml` | QA voit "Criticité et échéance", Standard reste en ordre d'arrivée. |

---

## 5. Comparer les trois méthodes dans l'UI

Ouvrir deux fenêtres, l'une en profil Standard, l'autre en QA (bouton **Ouvrir le profil…**), et basculer le sélecteur **Mode de démo** :

| Situation | Legacy (`legacy`) | Legacy ++ (`legacy-plus`) | OpenFeature (`targeted`) |
| --- | --- | --- | --- |
| `feature_flags.yaml` passé à `true`, **sans** rebuild | **Rien ne change** : l'image en cours contient l'ancienne valeur. | Rien ne change : autre fichier. | Rien ne change. |
| … puis `docker compose up -d --build api` | Les **deux** fenêtres passent à "Criticité et échéance". | Rien ne change. | Rien ne change. |
| `features.yaml` à `true` | Rien ne change. | Les **deux** fenêtres passent à "Criticité et échéance", immédiatement. | Chaque fenêtre garde sa valeur ciblée : QA activée, Standard coupé. |
| `docker compose stop flags` | Rien ne change. | **Rien ne change** : le legacy ne dépend pas du proxy. | Tout le monde en "Valeur de repli" (ordre d'arrivée). |

Ces lignes résument l'exercice : Legacy est **global et lié au déploiement** ; Legacy ++ est **global et lié au fichier** ; GOFF est **ciblé et lié au contexte**. Chacun ignore les autres, ce qui montre bien l'indépendance des branchements.

Commandes de préparation :

```bash
# Activer Legacy pour tous (rebuild obligatoire)
sed -i 's/smart_dispatch: false/smart_dispatch: true/' api/config/packages/feature_flags.yaml
docker compose up -d --build api

# Activer Legacy ++ pour tous
printf 'smart_dispatch: true\n' > flags/features.yaml

# Couper le flag ciblé GOFF
cp flags/presets/off.yaml flags/flags.goff.yaml

# Réinitialiser la démo
sed -i 's/smart_dispatch: true/smart_dispatch: false/' api/config/packages/feature_flags.yaml
docker compose up -d --build api
printf 'smart_dispatch: false\n' > flags/features.yaml
cp flags/presets/qa.yaml flags/flags.goff.yaml
```

---

## 6. Les difficultés des méthodes legacy

À exposer à l'équipe — ce sont les raisons pour lesquelles on migre.

0. **(Legacy) Basculer = déployer.** Avec le flag compilé, couper une fonctionnalité défaillante prend le temps d'une MR, d'une CI et d'un déploiement. Legacy ++ règle **uniquement** ce point ; tous les suivants restent vrais pour les deux méthodes.
1. **Tout ou rien.** Un booléen global s'applique à toutes les instances, tous les utilisateurs, tous les environnements. Impossible d'activer pour une équipe pilote, une région ou 5 % du trafic. Ici : dès que `features.yaml` passe à `true`, la QA **et** le Standard basculent — voir §5.
2. **Pas de contexte.** Le fichier ne sait pas *à qui* il parle : ni utilisateur, ni tenant, ni appareil. Tout ciblage devrait être réécrit à la main dans le code (`if (user.profile === 'qa')`) — exactement ce qu'on veut éliminer.
3. **Pas d'audit ni de traçabilité.** Qui a changé la valeur, quand, pourquoi ? Un `git diff` sur un fichier est tout ce qu'on a ; pas d'historique applicatif, pas de rattachement à une feature ou un ticket.
4. **Le "déploiement par fichier" reste risqué.** Modifier le fichier nécessite un accès au serveur (ou au dépôt) et propage **instantanément** l'effet, sans progressivité. Une faute de frappe YAML invalide le fichier — l'API tombe sur la valeur de repli pour tout le monde, sans prévenir.
5. **Pas d'observabilité de la décision.** On ne sait pas combien d'utilisateurs ont vu la nouvelle version, ni si l'activation a d'abord dégradé certaines requêtes. Ici, le `reason: 'config'` ou `'yaml'` est le maximum d'information possible.
6. **Propagation lente ou incohérente selon l'infra.** Ce qui marche en démo (montage fichier + lecture à chaque requête) suppose que chaque instance voie le même fichier. Avec plusieurs serveurs, CDN, caches ou déploiements décalés, les instances peuvent rester désynchronisées.
7. **Passage à l'échelle mauvais.** Un flag par fonctionnalité multiplié par des dizaines de fonctionnalités = un fichier de plus en plus critique, modifié à la main, sans revue outillée ni tests de règles.
8. **Couplage au runtime.** La lecture se fait avec la lib YAML de **ce** langage (PHP/Symfony). Un worker Python ou un front JavaScript devrait réimplémenter le parsing et la gestion d'erreur, chacun dans son coin.

## 7. Les avantages de GO Feature Flag + OpenFeature

En réponse, point par point :

1. **Ciblage progressif et contextualisé** (contre n°1–2) : des règles (`targetingKey`, attributs, pourcentages, listes) déclarent *qui* voit quoi. On peut lancer une feature par pilote puis élargir — ce que le booléen ne saura jamais exprimer.
2. **Le code applicatif ne porte plus la logique de ciblage** (contre n°2) : `FlagDecision` demande une valeur ; c'est la configuration GOFF qui décide. Un nouveau ciblage = un changement de config, pas une PR.
3. **Standard ouvert, pas de lock-in** (contre n°8) : OpenFeature est une norme CNCF avec des SDK pour tous les langages. Les mêmes conventions en PHP, Python, JS… ; changer de moteur (GOFF → LaunchDarkly, Unleash…) = changer de provider, pas de code métier.
4. **Décision externalisée et indépendante du cycle de déploiement** (contre n°0) : les règles vivent dans un dépôt de config (ou un futur admin UI), relues à chaud par le proxy (`pollingInterval`) — et, en branchant un retriever GitHub/GitLab, avec revue par MR et historique (contre n°3).
5. **Repli intégré par conception** (contre n°4) : la valeur de repli est un paramètre de l'appel (`getBooleanDetails(..., false, ...)`), testé dans la démo (`stop flags`). L'application ne tombe jamais à cause du moteur ; avec le legacy, un YAML invalide produit bien un repli… mais silencieux et pour tout le monde.
6. **Observabilité de la décision** (contre n°5) : la réponse du SDK porte une raison et une variante ; la réponse API expose `decision` et l'UI l'affiche. En production, on instrumente ces `reason` en logs/metrics pour compter qui voit quelle variante.
7. **Sécurité de surface réduite** : le moteur n'est exposé que sur le réseau interne, l'application n'a qu'une variable d'environnement à connaître (`GOFF_ENDPOINT`), et le public n'y a jamais accès — le navigateur ne parle qu'à l'API.
8. **Prêt pour la suite** : experiments A/B, features temps réel, notifications de changement — tout cela se branche sur le proxy ou l'écosystème GOFF sans retoucher le code métier (contre n°6–7).

**En résumé pour l'équipe :** Legacy répond à "coupé ou activé pour tout le monde, au prochain déploiement" ; Legacy ++ à "coupé ou activé pour tout le monde, maintenant", sans garantie ni visibilité. GO Feature Flag + OpenFeature répond à "à qui, quand, combien, et quoi s'il tombe" — avec le code métier, lui, inchangé : c'est tout l'intérêt de l'abstraction.

---

## 8. Démarrer et vérifier

```bash
docker compose up --build   # premier build long ; ensuite docker compose up
# UI : http://localhost:8088   Swagger : http://localhost:8088/api/docs
# Port occupé ? : DISPATCH_PORT=8090 docker compose up
```

```bash
curl 'http://localhost:8088/api/interventions?mode=legacy&profile=standard'        # méthode 1
curl 'http://localhost:8088/api/interventions?mode=legacy-plus&profile=standard'   # méthode 2
curl 'http://localhost:8088/api/interventions?mode=targeted&profile=qa'           # méthode 3
```

Rappel : le proxy relit son fichier chaque seconde — après une modification, actualiser une deuxième fois si la première requête est trop rapide.

## 9. Check-list pour ajouter un nouveau flag (hors démo)

1. **Définir le flag** dans la config GOFF (`variations`, `targeting`, `defaultRule`) — sans code.
2. **Décider du contexte d'évaluation** : `targetingKey` et attributs (utilisateur authentifié, tenant, région…).
3. **Choisir une valeur de repli sûre** — ici `false` = ancien comportement.
4. **Consommer via OpenFeature uniquement** : un helper unique façon `FlagDecision`, une structure `{enabled, reason}` plutôt qu'un booléen brut, pour l'observabilité.
5. **Ne jamais réécrire le ciblage dans le code** : `if (user.profile === 'qa')` est exactement ce qu'OpenFeature remplace.

## 10. Limites connues de la démo (à dire à l'équipe)

- Le provider GOFF est instancié à chaque requête (acceptable en démo ; dans une vraie app Symfony, on l'initialiserait une fois, en service).
- Le `targetingKey` vient de l'URL, donc n'importe qui peut se faire passer pour la QA — purement pédagogique.
- L'API est `stateless` ; pas de cache de décision côté applicatif.
- Pendant `docker compose up -d --build api`, l'ancienne image sert les requêtes jusqu'à la recréation du conteneur ; une ou deux requêtes peuvent échouer au moment du redémarrage. nginx résout le nom `api` via le DNS de Docker pour suivre le nouveau conteneur.
- La règle "flag activé" contient un défaut de tri volontaire (une intervention critique sans échéance passe derrière les autres) : c'est le sujet de la discussion EIP, pas un bug.
