# Dispatch — Feature flags appliqués à une règle métier

Dispatch montre, sur une file d’interventions terrain fictive, comment passer d’un interrupteur YAML global à une activation ciblée. L’API décide du tri. Vue affiche le résultat et la source de la décision.

## Démarrer sur WSL2

Prévoir Docker avec Compose dans WSL2. Extraire le projet dans un dossier WSL, puis, depuis le dossier qui contient `compose.yaml` :

```bash
docker compose up --build
```

Ouvrir [Dispatch](http://localhost:8088) ou [Swagger](http://localhost:8088/api/docs). Le premier build télécharge les images et les dépendances. Pour les démarrages suivants, `docker compose up` réutilise les images construites. Si le port est occupé, utiliser `DISPATCH_PORT=8090 docker compose up` et ouvrir le port 8090.

Le port web écoute sur le poste local. Symfony et le relay proxy communiquent sur le réseau Compose. Les profils Standard et QA sont des entrées de démonstration choisies dans l’URL. Dans une vraie application, PHP construirait le contexte à partir de l’utilisateur authentifié.

## Présentation en sept minutes

| Temps | Manipulation | Résultat attendu |
| --- | --- | --- |
| 0:00–1:00 | Dans Dispatch, garder **YAML global** et ouvrir le second profil. | Les deux fenêtres affichent **Ordre d’arrivée**. La demande critique **INT-1071** est première. |
| 1:00–2:30 | Dans le terminal, exécuter la commande d’activation YAML ci-dessous. Cliquer sur **Actualiser la file** dans les deux fenêtres. | Les deux basculent sur **Criticité et échéance**. Le changement de fichier suffit à activer la fonctionnalité à l’exécution. |
| 2:30–4:30 | Sélectionner **OpenFeature** dans les deux fenêtres. Comparer le profil **QA** au profil **Standard**. | La QA voit le nouveau tri. Le profil Standard garde l’ordre d’arrivée, même si le YAML historique est encore à `true`. |
| 4:30–5:30 | Sur la QA, retrouver **INT-1071**, puis cliquer sur **Voir la réponse API**. | Une intervention critique sans échéance passe derrière les autres. La règle expérimentale contient volontairement ce défaut. |
| 5:30–7:00 | Exécuter la commande d’arrêt ci-dessous, puis actualiser la QA après le rechargement du fichier. | Les deux profils voient l’ordre d’arrivée. Le tableau affiche toujours **GO Feature Flag** comme source de la décision. |

Activer le mode historique pour tous :

```bash
printf 'smart_dispatch: true\n' > flags/features.yaml
```

Couper la fonctionnalité en mode OpenFeature :

```bash
cp flags/presets/off.yaml flags/flags.goff.yaml
```

Le proxy vérifie la configuration toutes les secondes. Actualiser après une seconde si la première requête arrive avant le rechargement.

### Répéter la démo

```bash
printf 'smart_dispatch: false\n' > flags/features.yaml
cp flags/presets/qa.yaml flags/flags.goff.yaml
```

Après le rechargement, ouvrir deux fenêtres en mode **YAML global**. Pour vérifier le repli, passer la QA en mode OpenFeature et exécuter `docker compose stop flags`. Actualiser. La règle revient à **Ordre d’arrivée**, avec **Valeur de repli** comme source. Relancer ensuite avec `docker compose up -d flags`.

## Lire l’architecture

- `api/src/Dispatch/FlagDecision.php` lit le YAML historique ou demande une décision au SDK OpenFeature via le provider PHP officiel de GO Feature Flag.
- `api/src/Dispatch/QueueProvider.php` applique la règle de tri commune et expose le résultat via API Platform.
- `flags/features.yaml` porte le booléen global. `flags/flags.goff.yaml` porte la règle ciblée. Le paramètre `mode` sélectionne la source utilisée pour la requête.
- `web/src/App.vue` affiche la file et permet de comparer les profils. Le tri est calculé dans PHP.
- La démo est en lecture seule. Désactiver un flag modifie les prochaines décisions et ne compense pas les effets déjà exécutés dans un scénario de production.

Arrêter les services avec `docker compose down`.
