# Handoff — Dispatch, démo feature flags

> À lire en premier par toute personne ou IA qui reprend ce projet.
> Dernière mise à jour : 2026-12-06.

## 1. Le projet en deux phrases

Dispatch est un **projet d'étude** destiné à être présenté à une autre équipe pour lui apprendre à utiliser les feature flags. Un seul flag (`smart_dispatch`) choisit la règle de tri d'une file d'interventions fictive, et la démo montre **trois façons de piloter ce flag**, de la plus rudimentaire à la plus outillée.

## 2. Règles à respecter quand on fait évoluer le projet

1. **C'est un tutoriel, pas un produit.** Chaque changement doit rendre une notion plus visible pour le public. Si un changement complique le récit sans rien montrer, ne pas le faire.
2. **Rester neutre.** Ne citer aucune entreprise, aucun client ni aucun projet réel dans le code ou les docs. Le mode Legacy se présente comme « la façon la plus courante de démarrer avec des flags ».
3. **Le défaut de tri est volontaire.** Dans `QueueProvider::compareCandidate()`, une intervention critique **sans échéance** passe derrière les autres. C'est le sujet d'une étape de la démo (INT-1071). Ne pas le corriger.
4. **Garder les contrats existants** :
   - `mode` vaut `legacy`, `legacy-plus` ou `targeted` ;
   - `profile` vaut `standard` ou `qa` ;
   - `decision` (dans la réponse API) vaut `config`, `yaml`, `goff` ou `fallback` ;
   - toute modification de ces valeurs doit être reportée dans le README, le MODOP, `App.vue` et `QueueSnapshot.php`.
5. **Le README et le MODOP font partie du livrable.** Tout changement de comportement doit y être reflété : scénario minuté du README, sections du MODOP.
6. **Environnement** : le projet a été conçu sous WSL2 avec Docker Desktop. Le poste actuel utilise **Rancher Desktop** (moteur dockerd/moby attendu). Rien n'a encore été testé sous Rancher.

## 3. Architecture

| Élément | Rôle |
|---|---|
| `compose.yaml` | 3 services : `api` (Symfony 7.4 + API Platform, PHP 8.3), `flags` (relay proxy GO Feature Flag v1.57.2), `web` (Vue 3 + Vite servi par nginx, port `127.0.0.1:8088`). |
| `api/src/Dispatch/FlagDecision.php` | Choisit la source du flag selon `mode` et renvoie `{enabled, reason}`. |
| `api/src/Dispatch/QueueProvider.php` | Provider API Platform : valide `mode`/`profile`, appelle `FlagDecision`, trie la file. |
| `api/src/Api/QueueSnapshot.php` | Ressource `GET /api/interventions` et documentation OpenAPI. |
| `api/config/packages/feature_flags.yaml` | **Legacy** : paramètre `feature.smart_dispatch`, copié dans l'image Docker (pas de volume). |
| `flags/features.yaml` | **Legacy ++** : booléen relu à chaque requête (dossier `flags/` monté dans l'API en `/app/demo-flags`). |
| `flags/flags.goff.yaml`, `flags/goff-proxy.yaml`, `flags/presets/` | **OpenFeature** : règles GOFF (ciblage `targetingKey eq "dispatch-qa"`), config du proxy (polling 1 s), presets `qa` / `off`. |
| `web/src/App.vue` | UI : sélection du mode et du profil, affichage de la file et de la source de la décision. |
| `web/nginx.conf` | Sert le front et proxifie `/api` et `/bundles` vers `api:8080`. |

Versions verrouillées (`api/composer.lock`) : `open-feature/sdk` **2.4.0**, `open-feature/go-feature-flag-provider` **1.2.0**.

## 4. Ce qui a été fait dans cette session

### Objectif
Avant cette session, la démo opposait deux modes : un « legacy » (fichier YAML relu à chaque requête) et OpenFeature. Ce legacy était **plus souple qu'un vrai legacy**, puisqu'il basculait à chaud sans redéployer, ce qui affaiblissait la démonstration. Plutôt que de le remplacer, on a **ajouté une étape** pour obtenir une progression en trois temps :

| Bouton | Sous-titre | `mode` | `decision` | Changer la valeur |
|---|---|---|---|---|
| Legacy | Compilé avec l'app | `legacy` | `config` | Modifier la config, **reconstruire et redéployer** l'API |
| Legacy ++ | Fichier relu à chaud | `legacy-plus` | `yaml` | Modifier `flags/features.yaml` |
| OpenFeature | Ciblage par contexte | `targeted` | `goff` | Modifier `flags/flags.goff.yaml` (relu chaque seconde) |

> ⚠️ Changement de sens : `mode=legacy` désignait auparavant le fichier relu à chaud. Il désigne maintenant la version compilée, et l'ancien comportement est sous `mode=legacy-plus`.

### Fichiers ajoutés
- `api/config/packages/feature_flags.yaml` : `parameters: feature.smart_dispatch: false`.
- `state/HANDOFF.md` (ce fichier) et `state/IMPROVEMENTS.md`.

### Fichiers modifiés
- `api/config/services.yaml` : argument `$compiledFlag: '%feature.smart_dispatch%'` pour `FlagDecision`.
- `api/src/Dispatch/FlagDecision.php` :
  - nouveau paramètre de constructeur `bool $compiledFlag` ;
  - la branche `legacy` renvoie `['enabled' => $compiledFlag, 'reason' => 'config']` ;
  - l'ancienne lecture du YAML passe sous la branche `legacy-plus`.
- `api/src/Dispatch/QueueProvider.php` : `legacy-plus` ajouté aux modes acceptés.
- `api/src/Api/QueueSnapshot.php` : `legacy-plus` ajouté à l'enum OpenAPI de `mode`.
- `web/src/App.vue` :
  - trois modes, avec `label` et `hint` (sous-titre affiché sous le bouton) ;
  - lecture de `mode` depuis l'URL en le validant contre cette liste ;
  - libellé de source `config` → « Config compilée ».
- `web/nginx.conf` : `resolver 127.0.0.11 valid=5s` et `proxy_pass $api_upstream`. **Pourquoi** : l'étape Legacy recrée le conteneur `api`, et sans résolution dynamique nginx garderait l'ancienne IP (risque de 502).
- `README.md` :
  - phrase d'introduction ;
  - section « Présentation en huit minutes » : tableau des 3 modes et scénario minuté ;
  - commandes d'activation par mode et « Répéter la démo » ;
  - section architecture.
- `MODOP.md` :
  - restructuré en trois méthodes : §2 Legacy (nouvelle), §3 Legacy ++, §4 OpenFeature ;
  - sections suivantes renumérotées jusqu'à §10 ;
  - tableau de comparaison à 3 colonnes (§5) ;
  - difficulté n°0 « Basculer = déployer » (§6) ;
  - `curl` pour les 3 modes (§8) ;
  - limite connue sur la coupure pendant le rebuild (§10).

### Commandes clés
```bash
# Legacy : activer (rebuild obligatoire)
sed -i 's/smart_dispatch: false/smart_dispatch: true/' api/config/packages/feature_flags.yaml
docker compose up -d --build api

# Legacy ++ : activer
printf 'smart_dispatch: true\n' > flags/features.yaml

# OpenFeature : couper / rétablir le ciblage QA
cp flags/presets/off.yaml flags/flags.goff.yaml
cp flags/presets/qa.yaml  flags/flags.goff.yaml
```

## 5. État : rien n'a été exécuté

La machine où les changements ont été faits n'a ni PHP, ni Node, ni Docker. **Aucun build ni test n'a été lancé.** À vérifier :

- [ ] `docker compose up --build` réussit sous Rancher Desktop.
- [ ] Les trois boutons s'affichent correctement : le sous-titre sur deux lignes ne casse pas la barre de modes, y compris sur mobile.
- [ ] `?mode=legacy` affiche la source « Config compilée », `?mode=legacy-plus` « Fichier YAML », `?mode=targeted` « GO Feature Flag ».
- [ ] Après la commande d'activation Legacy, les deux profils passent à « Criticité et échéance ». Mesurer la durée du rebuild : le cache Docker devrait éviter de relancer `composer install`.
- [ ] nginx continue de joindre l'API après la recréation du conteneur (pas de 502 persistant). Le résolveur `127.0.0.11` suppose le DNS intégré de Docker : à vérifier sous Rancher.
- [ ] Swagger (`/api/docs`) liste bien les 3 valeurs de `mode`.
- [ ] `docker compose stop flags` produit toujours « Valeur de repli » en mode OpenFeature.

## 6. Supports de présentation

- `presentation/01-plan-presentation.md` : plan des slides (20 slides, environ 40 min), pour un public qui débute en feature flags et en Symfony.
- `presentation/02-guide-complet.md` : guide pas à pas pour comprendre les notions et **reconstruire le projet de zéro**, étape par étape (Legacy → Legacy ++ → OpenFeature).
  - Il contient une copie du code. **Toute modification du code ou des fichiers de config doit y être reportée** : `FlagDecision.php`, `QueueProvider.php`, `QueueSnapshot.php`, `services.yaml`, `compose.yaml`, `App.vue`, `nginx.conf`.

- `presentation/03-slides.md` : les slides Marp (20 slides, avec notes de présentateur), construites à partir du plan, avec le thème `presentation/themes/orange-dark.css`.
  - Les slides sont en **Markdown pur, sans HTML**. Les schémas sont des images SVG dans `presentation/diagrams/`, générées par `python3 presentation/diagrams/build.py` (Marp ne supporte pas Mermaid). Pour modifier un schéma, éditer `build.py` puis relancer le script.
  - Le thème doit être déclaré dans `markdown.marp.themes`, et le dossier doit être de confiance (*trusted workspace*). Il l'est dans `dispatch-gofeature/.vscode/settings.json` (VS Code ouvert sur le projet) et dans `../.vscode/settings.json` (VS Code ouvert sur le dossier parent `workspace/`).
  - La slide « Démo live » cite les noms des tâches VS Code. **Si un nom de tâche change, le reporter dans cette slide.**
- `.vscode/tasks.json` : une tâche VS Code par commande de la démo (préparation, scénarios 1 à 3 avec le repli, remise à zéro, outils). Elle s'ouvre avec Ctrl+Shift+P → « Tasks: Run Task ».
  - Les commandes y sont recopiées. **Si une commande du README ou du MODOP change, la reporter ici aussi.**

## 7. Pour aller plus loin

Les améliorations proposées mais **non réalisées** sont décrites dans [IMPROVEMENTS.md](IMPROVEMENTS.md), avec leur priorité, la manière de les faire et des critères de validation.
