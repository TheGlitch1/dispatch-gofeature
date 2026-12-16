# Cartographie de la démo Dispatch : feature flags en 3 étapes

## Contexte

**L'application.** Dispatch affiche une file de 6 interventions terrain ([api/data/interventions.json](api/data/interventions.json)). Chaque intervention a une criticité (`critique`, `haute`, `standard`) et parfois une échéance. Le front Vue n'applique aucune règle : il appelle `GET /api/interventions?mode=…&profile=…`, et le PHP renvoie la file déjà triée, avec la source de sa décision.

**Le flag `smart_dispatch`** choisit la règle de tri :

| Valeur | Tri | Ordre obtenu avec les données |
|---|---|---|
| `false` | Ordre d'arrivée (aujourd'hui) | 1071 → 1072 → 1073 → 1074 → 1075 → 1076 |
| `true` | Criticité, puis échéance (nouveauté) | 1074 → 1076 → 1073 → 1072 → 1075 → **1071** |

**Le problème qu'on cherche à résoudre.** On veut séparer le déploiement de l'activation. Le nouveau tri est livré, mais on veut :
1. pouvoir l'allumer sans redéployer ;
2. le réserver à un groupe pilote (QA) pendant que les opérateurs (Standard) gardent leur tri habituel ;
3. pouvoir le couper en quelques secondes si on trouve un défaut ;
4. garder l'application fonctionnelle même si le moteur de flags tombe.

Chaque étape de la démo montre jusqu'où une solution répond à ces besoins, et où elle s'arrête.

**Le point central du code.** Tout passe par [FlagDecision.php:27](api/src/Dispatch/FlagDecision.php#L27), dans `resolve($mode, $profile)`. Selon le `mode` reçu dans l'URL, le flag est lu à trois endroits différents :

| Mode dans l'UI | `mode` dans l'URL | Où le flag est lu | Source affichée |
|---|---|---|---|
| Legacy | `legacy` | Paramètre Symfony `%feature.smart_dispatch%`, figé dans l'image Docker | **Config compilée** |
| Legacy ++ | `legacy-plus` | `flags/features.yaml`, relu à chaque requête (monté dans `/app/demo-flags`) | **Fichier YAML** |
| OpenFeature | `targeted` | GO Feature Flag via OpenFeature, contexte `dispatch-standard` ou `dispatch-qa` | **GO Feature Flag** |
| (panne ou erreur) | — | Valeur de repli `false` | **Valeur de repli** (en orange) |

À l'écran, on regarde deux cases : **Règle appliquée** et **Source de la décision**.

---

## État initial (avant la démo, hors chrono)

| Fichier | Contenu attendu |
|---|---|
| [api/config/packages/feature_flags.yaml](api/config/packages/feature_flags.yaml) | `feature.smart_dispatch: false` |
| [flags/features.yaml](flags/features.yaml) | `smart_dispatch: false` |
| [flags/flags.goff.yaml](flags/flags.goff.yaml) | Règle de ciblage QA : `targetingKey eq "dispatch-qa"` donne `priority`, et `defaultRule` donne `arrival` |

**Étapes :**
1. `docker compose up -d --build`, puis `docker compose ps` : `api`, `flags` et `web` doivent être *running*.
2. Fenêtre gauche : `http://127.0.0.1:8088/?mode=legacy&profile=standard`.
3. Fenêtre droite : cliquer sur « Ouvrir le profil QA », ce qui ouvre `?mode=legacy&profile=qa`.

---

## Scénario 1 : Legacy, le flag compilé (0:00 → 2:30)

**L'idée.** Le flag est un paramètre Symfony. On a sorti la valeur du code PHP, mais elle reste dans la version livrée : le dossier `config/` est copié dans l'image ([api/Dockerfile](api/Dockerfile), `COPY config ./config`) et compilé dans le conteneur de services. Il n'est pas monté en volume.

**Le problème montré.** Changer la valeur oblige à reconstruire et redéployer, et la valeur est la même pour tout le monde.

**Le câblage** ([api/config/services.yaml](api/config/services.yaml)) : `$compiledFlag: '%feature.smart_dispatch%'` est injecté dans `FlagDecision`.

### Étapes

| # | Action | Où / quoi | Comportement attendu |
|---|---|---|---|
| 1.1 | Cliquer sur « Actualiser la file » dans les deux fenêtres | — | Les deux affichent **Ordre d'arrivée** et **Config compilée**. Même file, INT-1071 en 1re position. |
| 1.2 | **Modifier la valeur** | Fichier [api/config/packages/feature_flags.yaml](api/config/packages/feature_flags.yaml), clé `parameters.feature.smart_dispatch` : passer `false` à **`true`** | Rien à l'écran pour l'instant |
| 1.3 | Actualiser les deux fenêtres | — | **Rien ne change** : toujours Ordre d'arrivée. Le fichier local dit `true`, mais l'API tourne sur une image construite avec `false`. C'est le message clé de l'étape. |
| 1.4 | Reconstruire et redéployer l'API | `docker compose up -d --build api` | Pendant le build, une actualisation sert encore l'ancienne valeur. |
| 1.5 | Après le redémarrage, actualiser les deux fenêtres | — | Les deux affichent **Criticité et échéance** et **Config compilée**. Une colonne « Règle de tri » apparaît. L'activation vaut pour Standard et pour QA. |

À retenir : activer a coûté un redéploiement, et on ne peut pas choisir qui voit la nouveauté.

---

## Scénario 2 : Legacy ++, le fichier relu à chaud (2:30 → 3:30)

**L'idée.** Le flag est sorti de la version livrée. `flags/` est monté dans le conteneur (`./flags:/app/demo-flags:ro` dans [compose.yaml](compose.yaml)) et le PHP relit le YAML à chaque requête ([FlagDecision.php:35-46](api/src/Dispatch/FlagDecision.php#L35-L46)).

**Le problème corrigé.** Plus de build ni de redéploiement.

**Les problèmes qui restent.** La valeur est toujours globale. On ne sait pas qui l'a changée ni quand. Avec plusieurs serveurs, il faut plusieurs fichiers identiques.

### Étapes

| # | Action | Où / quoi | Comportement attendu |
|---|---|---|---|
| 2.1 | Cliquer sur **Legacy ++** dans les deux fenêtres | L'URL passe à `mode=legacy-plus` | **Ordre d'arrivée** et **Fichier YAML**. Le fichier est encore à `false`, alors que Legacy est maintenant à `true` : ce sont deux sources indépendantes. |
| 2.2 | **Modifier la valeur** | Fichier [flags/features.yaml](flags/features.yaml), clé `smart_dispatch` : passer `false` à **`true`** | — |
| 2.3 | Actualiser les deux fenêtres | — | Bascule **immédiate** des deux côtés vers **Criticité et échéance** et **Fichier YAML**. Pas de build. Mais Standard (à gauche) a aussi le nouveau tri : pas de groupe pilote possible. |

**Option (slide « Un YAML mal écrit »).** Si on casse le YAML, par exemple `smart_dispatch: [`, ou qu'on met une valeur non booléenne comme `smart_dispatch: oui`, la source passe à **Valeur de repli** (en orange) et le tri revient à l'ordre d'arrivée. Ici, le repli est visible parce qu'on l'a codé nous-mêmes. Il faut remettre `true` juste après.

---

## Scénario 3 : OpenFeature + GO Feature Flag, le ciblage (3:30 → 5:30)

**L'idée.** Le PHP ne contient plus de `if` sur le groupe. Il envoie un contexte : `new MutableEvaluationContext('dispatch-'.$profile)` ([FlagDecision.php:55](api/src/Dispatch/FlagDecision.php#L55)), soit `dispatch-standard` ou `dispatch-qa`. La règle, dans le moteur, décide.

**Le problème corrigé.** Le même déploiement donne des résultats différents selon le profil. Changer de groupe pilote revient à modifier la règle, pas le PHP.

**La règle en place** ([flags/flags.goff.yaml](flags/flags.goff.yaml)) :
```yaml
targeting:
  - query: 'targetingKey eq "dispatch-qa"'
    variation: priority      # QA → true
defaultRule:
  variation: arrival         # tous les autres → false
```

### Étapes

| # | Action | Où / quoi | Comportement attendu |
|---|---|---|---|
| 3.1 | Cliquer sur **OpenFeature** dans les deux fenêtres | L'URL passe à `mode=targeted`. **Aucun fichier modifié, aucune commande lancée.** | **Standard** : Ordre d'arrivée. **QA** : Criticité et échéance. Les deux affichent **GO Feature Flag** comme source. Pourtant Legacy et Legacy ++ sont toujours à `true` : ce mode les ignore. |
| 3.2 | Le dire à l'oral | — | Même API, même déploiement. La seule différence est le contexte envoyé. |

**Option, non prévue dans la présentation : changer de groupe pilote en direct.** Pour illustrer « je modifie la règle, pas le PHP » :
- Fichier [flags/flags.goff.yaml](flags/flags.goff.yaml), ligne `query:` : remplacer `'targetingKey eq "dispatch-qa"'` par `'targetingKey eq "dispatch-standard"'`.
- Après environ 1 seconde (`pollingInterval: 1000` dans [flags/goff-proxy.yaml](flags/goff-proxy.yaml)), on actualise : les deux profils s'inversent.
- Il faut remettre la ligne d'origine avant le scénario 4.

---

## Scénario 4 : ce que la QA a trouvé, INT-1071 (5:30 → 6:30)

**L'idée.** Montrer à quoi sert un groupe pilote : trouver un défaut avant tout le monde.

**Le défaut (volontaire) dans le code.** Il se trouve dans [QueueProvider.php:64-70](api/src/Dispatch/QueueProvider.php#L64-L70), dans `compareCandidate`. Le premier critère du tri est `deadline === null`, avant la criticité. Une intervention sans échéance part donc en fin de file, même si elle est critique. Le commentaire [ligne 38](api/src/Dispatch/QueueProvider.php#L38) le signale.

### Étapes

| # | Action | Comportement attendu |
|---|---|---|
| 4.1 | Repérer **INT-1071** (« Coupure sur un lien d'accès », critique) dans les deux fenêtres | Standard : **rang 1** (reçue la première, à 08:12). QA : **rang 6**. Échéance « Non renseignée » en orange, et Règle de tri « **Échéance absente** ». |
| 4.2 | Côté QA, cliquer sur « Voir la réponse API » | JSON avec `"decision": "goff"`, `"strategy": "priority"`, puis pour INT-1071 `"deadline": null` et `"reason": "Échéance absente"`. Cela prouve que le défaut est dans l'API, pas dans Vue. |

**On ne corrige rien en direct.** On fait ce qu'on ferait en production : on coupe le flag.

---

## Scénario 5 : kill switch, panne du moteur, relance (6:30 → 8:00)

**L'idée.** Distinguer deux situations qui donnent le même résultat à l'utilisateur :
- **décision volontaire** : le moteur répond `false` ;
- **panne** : le moteur ne répond pas, et le PHP prend la valeur de repli.

Dans le code, l'appel `getBooleanDetails(self::FLAG, false, $context)` ([FlagDecision.php:56](api/src/Dispatch/FlagDecision.php#L56)) définit la valeur de repli `false`. Les timeouts sont courts (`timeout 1.5`, `connect_timeout 0.5`, [ligne 50](api/src/Dispatch/FlagDecision.php#L50)). Si `getError() !== null`, la source devient `fallback`.

### Étapes

| # | Action | Où / quoi | Comportement attendu |
|---|---|---|---|
| 5.1 | **Couper le flag (kill switch)** | Fichier [flags/flags.goff.yaml](flags/flags.goff.yaml) : **supprimer tout le bloc `targeting:`** (les 3 lignes `targeting:`, `- query: …`, `variation: priority`). Il reste `variations` et `defaultRule: variation: arrival`, c'est-à-dire exactement le contenu de [flags/presets/off.yaml](flags/presets/off.yaml). Plus rapide : changer `variation: priority` en `variation: arrival` sous le `query`. | — |
| 5.2 | Attendre environ 1 seconde, puis actualiser les deux fenêtres | — | QA revient à **Ordre d'arrivée**, Standard ne change pas. La source reste **GO Feature Flag** : le moteur fonctionne et répond non. |
| 5.3 | **Arrêter le moteur** | `docker compose stop flags` | — |
| 5.4 | Actualiser les deux fenêtres | — | Les files sont identiques et l'application répond toujours. La source devient **Valeur de repli**, en orange. |
| 5.5 | **Relancer le moteur** | `docker compose up -d flags` | — |
| 5.6 | Attendre quelques secondes, puis actualiser | — | La source redevient **GO Feature Flag** et le tri **reste** l'ordre d'arrivée. Le moteur est réparé, mais l'expérience n'est pas réactivée : la règle coupée est toujours en place. |

---

## Remise à zéro (après la démo)

| Fichier / commande | Quoi |
|---|---|
| [api/config/packages/feature_flags.yaml](api/config/packages/feature_flags.yaml) | `feature.smart_dispatch: true` → **`false`** |
| `docker compose up -d --build api` | Obligatoire : sans rebuild, l'API garde `true` |
| [flags/features.yaml](flags/features.yaml) | `smart_dispatch: true` → **`false`** |
| [flags/flags.goff.yaml](flags/flags.goff.yaml) | Remettre le bloc `targeting` QA (contenu identique à [flags/presets/qa.yaml](flags/presets/qa.yaml)) |

---

## Pièges à connaître

- **Le mode OpenFeature s'appelle `targeted` dans l'URL.** C'est utile si vous tapez l'URL à la main.
- **Changer de mode recharge la page**, et la file est donc relue automatiquement. Après une modification de fichier, il faut cliquer sur « Actualiser la file ».
- **Indentation YAML dans `flags.goff.yaml`.** Une erreur et GO Feature Flag ne charge plus la règle. Ce n'est pas un faux kill switch : l'API passe en repli. Relisez avant d'enregistrer.
- **Le volume monte le dossier `flags/` entier**, pas des fichiers isolés. Les sauvegardes de VS Code, qui remplacent le fichier, sont donc bien vues par le conteneur.
- **Le rebuild Legacy recrée le conteneur `api`.** nginx résout le nom `api` à nouveau toutes les 5 s ([web/nginx.conf](web/nginx.conf)). Si une actualisation échoue juste après le redémarrage, réessayez quelques secondes plus tard.
