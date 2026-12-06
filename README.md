# Dispatch — Feature flags appliqués à une règle métier

Dispatch montre, sur une file d’interventions terrain fictive, comment passer d’un interrupteur global, d’abord compilé avec l’application puis relu à chaud, à une activation ciblée. L’API décide du tri. Vue affiche le résultat et la source de la décision.

## Démarrer sur WSL2

Prévoir Docker avec Compose dans WSL2. Extraire le projet dans un dossier WSL, puis, depuis le dossier qui contient `compose.yaml` :

```bash
docker compose up --build
```

Ouvrir [Dispatch](http://localhost:8088) ou [Swagger](http://localhost:8088/api/docs). Le premier build télécharge les images et les dépendances. Pour les démarrages suivants, `docker compose up` réutilise les images construites. Si le port est occupé, utiliser `DISPATCH_PORT=8090 docker compose up` et ouvrir le port 8090.

Le port web écoute sur le poste local. Symfony et le relay proxy communiquent sur le réseau Compose. Les profils Standard et QA sont des entrées de démonstration choisies dans l’URL. Dans une vraie application, PHP construirait le contexte à partir de l’utilisateur authentifié.

## Présentation en huit minutes

La démo suit trois étapes. Chacune règle un problème de la précédente et laisse voir sa limite :

| Mode | Où vit le flag | Changer la valeur | Limite |
| --- | --- | --- | --- |
| **Legacy** | Config Symfony, compilée dans l’image | Reconstruire et redéployer l’API | Lent, coupure courte, global |
| **Legacy ++** | Fichier monté, relu à chaque requête | Modifier le fichier | Global, sans ciblage ni audit, repli silencieux |
| **OpenFeature** | Règles GO Feature Flag | Modifier les règles, relues chaque seconde | — |

| Temps | Manipulation | Résultat attendu |
| --- | --- | --- |
| 0:00–1:00 | Ouvrir Dispatch en mode **Legacy**, puis ouvrir le second profil. | Les deux fenêtres affichent **Ordre d’arrivée**, source **Config compilée**. La demande critique **INT-1071** est première. |
| 1:00–2:30 | Exécuter la commande d’activation **Legacy** ci-dessous. Pendant le build, cliquer sur **Actualiser la file** : l’ancienne valeur reste servie. Actualiser après le redémarrage. | Les deux fenêtres basculent sur **Criticité et échéance**, mais seulement après reconstruction et redéploiement de l’API. |
| 2:30–3:30 | Passer les deux fenêtres en **Legacy ++**, puis exécuter la commande d’activation **Legacy ++**. Actualiser. | D’abord **Ordre d’arrivée**, puis bascule immédiate des deux fenêtres, sans build. Plus rapide, mais toujours pour tout le monde. |
| 3:30–5:30 | Sélectionner **OpenFeature** dans les deux fenêtres. Comparer le profil **QA** au profil **Standard**. | La QA voit le nouveau tri. Le profil Standard garde l’ordre d’arrivée, alors que les deux modes Legacy sont à `true`. |
| 5:30–6:30 | Sur la QA, retrouver **INT-1071**, puis cliquer sur **Voir la réponse API**. | Une intervention critique sans échéance passe derrière les autres. La règle expérimentale contient volontairement ce défaut. |
| 6:30–8:00 | Exécuter la commande d’arrêt OpenFeature ci-dessous, puis actualiser la QA après le rechargement du fichier. | Les deux profils voient l’ordre d’arrivée. Le tableau affiche toujours **GO Feature Flag** comme source de la décision. |

Activer le mode **Legacy** pour tous (le flag est compilé : il faut reconstruire l’API) :

```bash
sed -i 's/smart_dispatch: false/smart_dispatch: true/' api/config/packages/feature_flags.yaml
docker compose up -d --build api
```

Activer le mode **Legacy ++** pour tous (le fichier est relu à chaque requête) :

```bash
printf 'smart_dispatch: true\n' > flags/features.yaml
```

Couper la fonctionnalité en mode **OpenFeature** :

```bash
cp flags/presets/off.yaml flags/flags.goff.yaml
```

Le proxy vérifie la configuration toutes les secondes. Actualiser après une seconde si la première requête arrive avant le rechargement.

### Répéter la démo

```bash
sed -i 's/smart_dispatch: true/smart_dispatch: false/' api/config/packages/feature_flags.yaml
docker compose up -d --build api
printf 'smart_dispatch: false\n' > flags/features.yaml
cp flags/presets/qa.yaml flags/flags.goff.yaml
```

Après le rechargement, ouvrir deux fenêtres en mode **Legacy**. Pour vérifier le repli, passer la QA en mode OpenFeature et exécuter `docker compose stop flags`. Actualiser. La règle revient à **Ordre d’arrivée**, avec **Valeur de repli** comme source. Relancer ensuite avec `docker compose up -d flags`.

## Lire l’architecture

- `api/src/Dispatch/FlagDecision.php` choisit la source selon le mode : le paramètre compilé (Legacy), le fichier YAML relu à chaud (Legacy ++) ou le SDK OpenFeature, via le provider PHP officiel de GO Feature Flag.
- `api/src/Dispatch/QueueProvider.php` applique la règle de tri commune et expose le résultat via API Platform.
- `api/config/packages/feature_flags.yaml` porte le booléen compilé (Legacy). `flags/features.yaml` porte le booléen relu à chaud (Legacy ++). `flags/flags.goff.yaml` porte la règle ciblée. Le paramètre `mode` (`legacy`, `legacy-plus`, `targeted`) sélectionne la source utilisée pour la requête.
- `web/src/App.vue` affiche la file et permet de comparer les profils. Le tri est calculé dans PHP.
- La démo est en lecture seule. Désactiver un flag modifie les prochaines décisions et ne compense pas les effets déjà exécutés dans un scénario de production.

Arrêter les services avec `docker compose down`.
