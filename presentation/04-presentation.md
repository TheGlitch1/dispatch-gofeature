---
marp: true
theme: orange-dark
paginate: true
lang: fr
title: Feature flags
description: Décider quand et pour qui activer une fonctionnalité
footer: Feature flags · Yassine
---

<!-- _class: lead -->
<!-- _paginate: false -->
<!-- _footer: '' -->

# Feature flags

Décider quand et pour qui activer une fonctionnalité

<!--
Bonjour à tous, et merci d'être là.

Je vais commencer par une situation que vous avez sûrement déjà rencontrée. Le code est prêt et on peut le déployer aujourd'hui. Mais on veut ouvrir la fonctionnalité à un petit groupe jeudi. Comment on sépare ces deux décisions ?

[Pause]

Pour qu'on parle tous de la même chose, je vais prendre un exemple qui va nous suivre pendant toute la présentation : un nouvel écran de recherche. Côté PHP, l'API qui renvoie les résultats est prête. Côté front, que vous soyez sur Vue ou sur React, le nouveau composant est prêt aussi. Il ne manque qu'une chose : décider quand, et pour qui, on l'allume.

On va avancer en cinq temps. D'abord trois situations que vous avez sûrement déjà vécues. Ensuite quelques notions de base, avec des scénarios concrets. Puis trois façons de piloter un flag, de la plus simple à la plus outillée. Je vous montrerai ensuite tout ça en vrai, sur une petite application. Et on terminera par ce qu'on peut réutiliser chez nous.

Et pour commencer, revenons à la question que je viens de poser, et regardons ce qu'on fait aujourd'hui sans aucun outil.
-->

---

<!-- header: 'Partie 1 · Le problème' -->

# Situation 1 · Le code est prêt, mais pas la date

- Le nouvel écran de recherche est **terminé mardi**
- Le métier veut l'**ouvrir jeudi**, à un petit groupe
- Sans flag : **garder une branche** de côté, ou **déployer et tout montrer** dès mardi

> C'est le **déploiement** qui décide du jour de l'ouverture.

<!--
Mardi, l'écran de recherche est terminé, testé, relu. Mais le métier veut l'ouvrir jeudi : il y a une communication à préparer, une équipe à prévenir.

Sans flag, on a deux options, et aucune n'est confortable.

Première option : on garde le code sur une branche jusqu'à jeudi. Pendant ce temps, le reste de l'équipe continue d'avancer sur la branche principale. Jeudi matin, on merge, on règle les conflits en urgence, on relance la CI et on déploie, le jour même où tout le monde attend la nouveauté. Si quelque chose bloque, c'est l'ouverture qui glisse.

Deuxième option : on déploie mardi, et la fonctionnalité est visible par tout le monde dès mardi. Deux jours trop tôt.

Dans les deux cas, c'est notre calendrier de déploiement qui décide du jour de l'ouverture, alors que ça devrait être une décision du métier.

Et il y a un deuxième souci dans la demande : « à un petit groupe ».
-->

---

# Situation 2 · On voudrait un avis avant d'ouvrir à tous

- La recette ne ressemble **jamais tout à fait** à la production
- On voudrait que **quelques utilisateurs** essaient d'abord
- Sans flag : une seule version en production → **tout le monde ou personne**

> Impossible de **choisir qui** voit la nouveauté.

<!--
Pourquoi un petit groupe ? Parce qu'on sait tous que la recette ne ressemble jamais tout à fait à la production. Les données sont plus propres, les volumes plus petits, et surtout, ce ne sont pas les vrais utilisateurs qui testent.

Ce qu'on voudrait, c'est que quelques collègues volontaires essaient le nouvel écran, avec leurs vraies recherches, pendant quelques jours. On recueille leurs retours, on corrige, et seulement ensuite on ouvre à tout le monde.

Sauf qu'en production, sans flag, il n'y a qu'une seule version de l'application. Soit le nouvel écran est déployé, et tout le monde le voit. Soit il ne l'est pas, et personne ne le voit. Il n'y a pas d'entre-deux.

Alors, faute de mieux, on fait ce qu'on fait souvent : on livre à tout le monde, et on croise les doigts. C'est là qu'arrive la troisième situation.
-->

---

# Situation 3 · Un bug en production

![w:1100](diagrams/01-bug-cycle.svg)

- Pendant tout ce temps, **les utilisateurs subissent le bug**
- Revenir en arrière demande **un nouveau déploiement**

> Et si on pouvait simplement **l'éteindre** ?

<!--
Imaginez. On a livré le nouvel écran de recherche à tout le monde, mardi soir. Tout était passé : les tests, la revue, la recette. Mercredi matin, un premier message arrive au support : pour certains clients, la recherche ne renvoie plus rien.

Que se passe-t-il à ce moment-là ? Quelqu'un cherche la cause, écrit un correctif, ouvre une merge request. Il faut une revue, la CI doit passer, puis on redéploie. Dans le meilleur des cas, ça prend une heure. Souvent, c'est une demi-journée.

Et pendant tout ce temps, ce sont les utilisateurs qui subissent le bug.

On peut aussi se dire : « on fait un rollback ». Sauf qu'un rollback, c'est aussi un déploiement. Et il retire tout ce qu'on a livré mardi, pas seulement l'écran de recherche : les autres corrections de la release repartent avec.

Alors, si on pouvait simplement éteindre le nouvel écran, remettre l'ancien, et ne pas toucher au reste ?

[Pause]

Ces trois situations ont un point commun, et c'est exactement ce que règle un feature flag.
-->

---

<!-- _class: dense -->

# L'idée en une phrase

Un **feature flag** est un interrupteur dans le code, piloté **de l'extérieur du code**.

| Dans une gare                                 | Dans notre application                           |
| --------------------------------------------- | ------------------------------------------------ |
| Les deux voies sont **déjà posées**           | L'ancien et le nouvel écran sont **déjà livrés** |
| Le **levier** choisit la voie                 | Le **flag** choisit l'écran                      |
| L'aiguilleur ne **reconstruit pas** les rails | On ne **redéploie pas** pour changer d'écran     |

![w:660](diagrams/02-switch.svg)

<!--
Le point commun, c'est que sans flag, mettre le code en production et le montrer aux utilisateurs, c'est le même geste. Pour ouvrir jeudi, il faut déployer jeudi. Pour cibler un groupe, il faudrait deux productions. Et pour revenir en arrière, il faut redéployer.

Pour expliquer la solution, j'aime bien l'image de l'aiguillage de train. Dans une gare, les deux voies existent déjà. Quand un train arrive, personne ne pose de nouveaux rails : l'aiguilleur bouge un levier, et le train part à gauche ou à droite.

Un feature flag, c'est ce levier. Dans notre cas, les deux voies, ce sont l'ancien et le nouvel écran de recherche. Les deux sont dans le code livré. Et le flag, c'est une valeur que le code consulte au moment où quelqu'un ouvre la recherche : true, on affiche le nouvel écran ; false, on garde l'habituel.

Le point important, c'est qui tient le levier. Ce n'est pas un développeur qui modifie le code et qui redéploie. C'est une configuration, qu'on peut changer à part.

Reprenons nos trois situations. Mardi, je déploie le code avec le levier sur l'ancienne voie, et jeudi je le bascule. Pour le petit groupe, il me faudra un levier qui tienne compte de la personne : on verra comment. Et mercredi matin, je remets le levier sur l'ancienne voie ; le correctif, je le fais ensuite, au calme.

Ça a l'air tout simple, mais ça change quelque chose d'assez profond dans notre façon de livrer. C'est ce qu'on va voir maintenant, avec quelques notions de base.
-->

---

<!-- header: 'Partie 2 · Les notions de base' -->

# Déployer ≠ Activer

- **Déployer** — mettre une nouvelle version du **code** en production
- **Activer** — rendre la **fonctionnalité visible** aux utilisateurs

![w:1000](diagrams/03-deploy-release.svg)

<!--
Aujourd'hui, pour la plupart d'entre nous, déployer et activer, c'est la même chose. Le code arrive en production, et au même instant tous les utilisateurs voient la nouveauté. C'est le haut du schéma.

Avec un flag, on sépare ces deux gestes. Déployer, c'est un geste technique : on met le code en production, mais il reste éteint. Activer, c'est une décision produit : on rend la fonctionnalité visible. Et on peut l'activer en plusieurs fois : d'abord pour la QA, puis pour une équipe pilote, puis pour tout le monde. C'est le bas du schéma.

Concrètement, ça veut dire qu'on peut déployer un mardi à quatorze heures, quand toute l'équipe est là pour surveiller, et activer le jeudi pour le groupe pilote, sans repasser par la CI.

S'il n'y a qu'une idée à retenir de cette présentation, c'est celle-là : déployer n'est pas activer.

Maintenant, à quoi ça sert concrètement ? Je vous propose quatre scénarios, toujours avec notre écran de recherche. Le premier, vous le connaissez déjà.
-->

---

# Scénario 1 · La recherche plante en production

|               |                                                     |
| ------------- | --------------------------------------------------- |
| **Sans flag** | Correctif ou rollback → revue, CI, redéploiement    |
| **Avec flag** | Je passe le flag à `false` → l'ancien écran revient |

> **Kill switch** : on éteint d'abord, on corrige ensuite.

<!--
C'est notre mercredi matin. Sans flag, la seule sortie, c'est un déploiement : soit le correctif, soit le rollback.

Avec un flag, la première action n'est plus d'écrire du code, c'est de couper. On passe le flag à false, et dès la requête suivante, les utilisateurs retrouvent l'ancien écran. Le nouveau code est toujours là, mais plus personne ne passe par lui. C'est ce qu'on appelle un kill switch, un interrupteur d'urgence.

L'intérêt, c'est que l'urgence disparaît. Le correctif suit le circuit normal : revue, tests, déploiement. Personne ne pousse un hotfix à la va-vite à neuf heures du matin.

Il y a quand même une condition : l'ancien écran doit toujours fonctionner. Si on ne l'a plus testé depuis trois mois, le kill switch risque de nous ramener sur un autre bug. On en reparlera dans les coûts.

Le kill switch, c'est réagir quand le problème est déjà là. Le deuxième scénario, c'est éviter qu'il touche tout le monde d'un coup.
-->

---

# Scénario 2 · Ouvrir l'écran par paliers

| Lundi                     | Mercredi | Vendredi  |
| ------------------------- | -------- | --------- |
| **10 %** des utilisateurs | **50 %** | **100 %** |

- Entre deux paliers : on regarde les **erreurs**, les **temps de réponse**, le **support**
- Un souci ? On **redescend à 0 %**

> Un problème à 10 % touche **une personne sur dix**, pas tout le monde.

<!--
Même avec de bons tests, la production nous réserve toujours des surprises : des données qu'on n'avait pas en recette, une charge qu'on n'avait pas simulée, un navigateur un peu exotique.

Alors on ouvre par paliers. Lundi, dix pour cent des utilisateurs voient le nouvel écran. On regarde les erreurs, les temps de réponse, les retours du support. Si tout va bien, on passe à cinquante pour cent mercredi, puis à tout le monde vendredi. Et si quelque chose cloche à dix pour cent, on redescend à zéro : on n'a touché qu'une personne sur dix.

Un détail qui compte : un même utilisateur doit voir le même écran d'une visite à l'autre. On ne tire pas au sort à chaque requête, sinon quelqu'un verrait l'écran changer à chaque fois qu'il recharge la page. Les outils de flags gèrent ça en se basant sur l'identifiant de l'utilisateur.

Ici, on choisit les gens au hasard. Mais parfois, on veut justement choisir qui.
-->

---

# Scénario 3 · Les volontaires d'abord

- Quelques collègues **volontaires** testent le nouvel écran
- Sur les **vraies données** de production
- Tous les autres gardent l'écran **habituel**

> Tester en production, **mais pour un groupe choisi**.

<!--
Revenons à notre jeudi. On a quelques collègues, disons l'équipe support, qui ont accepté de tester le nouvel écran. Ce qu'ils vont nous apporter, aucune recette ne peut le remplacer : ils vont chercher de vrais clients, avec de vraies données, dans leur vrai quotidien.

Avec un flag, ce groupe voit le nouvel écran, et tout le monde à côté garde l'habituel. Si l'équipe support tombe sur un souci, il ne concerne qu'elle, et elle sait qu'elle est en test.

On peut faire pareil avec la QA : elle teste directement en production, sur le même déploiement que tout le monde. Fini le « ça marchait en recette ».

La différence avec le scénario précédent, c'est qu'on ne prend plus un pourcentage au hasard : on choisit des personnes. Il faut donc que le code sache qui fait la demande. On y reviendra, c'est ce qu'on appellera le contexte.

Dernier scénario : quand on ne sait tout simplement pas lequel des deux écrans est le meilleur.
-->

---

# Scénario 4 · Lequel des deux écrans marche le mieux ?

|                              | Groupe A | Groupe B |
| ---------------------------- | -------- | -------- |
| Écran                        | Habituel | Nouveau  |
| Recherches suivies d'un clic | **?**    | **?**    |

> Sans mesure **choisie avant de commencer**, ce n'est pas un test A/B.

<!--
Parfois, on n'est pas sûr. Le nouvel écran est plus joli, d'accord, mais est-ce que les gens trouvent plus vite ce qu'ils cherchent ? Plutôt que d'en débattre en réunion, on peut mesurer.

On répartit les utilisateurs en deux groupes, au hasard mais de façon stable. Le groupe A garde l'écran habituel, le groupe B voit le nouveau. Et on compare un indicateur qu'on a choisi avant de commencer : par exemple, la part des recherches qui se terminent par un clic sur un résultat.

J'insiste sur le « avant ». Si on choisit l'indicateur après avoir regardé les chiffres, on trouvera toujours quelque chose qui donne raison au nouvel écran. Et sans mesure du tout, ce n'est pas un test A/B : c'est juste deux versions en production.

Le flag s'occupe de la répartition. La mesure, c'est à nous de la prévoir.

Ces quatre scénarios, je vous les ai mis côte à côte.
-->

---

<!-- _class: dense -->

# À quoi ça sert concrètement

| Usage                      | Quand                        | Ce que ça apporte                                        |
| -------------------------- | ---------------------------- | -------------------------------------------------------- |
| **Kill switch**            | Un bug en production         | Revenir à l'ancien comportement **en quelques secondes** |
| **Activation progressive** | Une nouveauté risquée        | **Limiter l'impact** d'un problème : 10 %, 50 %, 100 %   |
| **Groupe pilote**          | Un besoin de vrais retours   | **Tester en production** sans exposer tout le monde      |
| **Test A/B**               | Un doute entre deux versions | **Décider sur une mesure**, pas sur une intuition        |

<!--
Si je résume : le kill switch, c'est pour réagir vite. L'activation progressive, pour limiter la casse. Le groupe pilote, pour avoir de vrais retours sans tout exposer. Et le test A/B, pour trancher avec des chiffres.

Vous voyez que ce sont quatre besoins différents, mais un seul mécanisme : une valeur, consultée par le code, et qu'on change en dehors du code. C'est pour ça que les feature flags sont devenus aussi courants.

Et il y a un bénéfice commun à tous ces usages : on retrouve de la sérénité sur les mises en production. Livrer devient moins risqué, parce qu'on sait qu'on peut revenir en arrière en quelques secondes.

Mais ce n'est pas gratuit. Avant de vous montrer comment on les met en place, je préfère être honnête sur ce que ça coûte.
-->

---

# Ce que coûte ce choix

| Coût                                               | Comment le limiter                                                |
| -------------------------------------------------- | ----------------------------------------------------------------- |
| **Deux comportements** à maintenir                 | Tester avec le flag **activé et désactivé**                       |
| Des flags oubliés deviennent **de la dette**       | Un **responsable** et une **date de retrait** par flag temporaire |
| Un **point de panne** de plus si un service décide | Un **repli sûr**, et un repli **visible**                         |

<!--
Premier coût : tant que le flag existe, on a deux écrans de recherche dans le code. Les deux doivent marcher, donc les deux doivent être testés. Sinon, le jour où on coupe le flag, on retombe sur un ancien écran cassé. En pratique, nos tests doivent tourner avec le flag activé, et avec le flag désactivé.

Deuxième coût, et c'est le plus sournois : les flags oubliés. Un flag temporaire qui reste deux ans, c'est un if de plus que personne n'ose toucher. Quand on en a dix, on ne sait plus quelles combinaisons existent vraiment en production. La parade est simple : chaque flag temporaire a un responsable et une date de retrait, dès sa création.

Troisième coût, qui arrive dès que la décision dépend d'un service externe : ce service peut tomber. Il faut donc prévoir ce que fait l'application dans ce cas : c'est la valeur de repli. Et il faut que ce repli se voie. Sinon, on croit que le pilote tourne alors que personne ne voit le nouvel écran. Vous verrez ça en vrai pendant la démo.

Ces coûts existent dès le premier flag, et ils grossissent si on laisse les flags s'accumuler.

Avant de passer à la technique, il nous manque juste quelques mots pour parler de tout ça précisément.
-->

---

# Le vocabulaire minimal

| Terme               | Signification                     | Dans notre exemple                    |
| ------------------- | --------------------------------- | ------------------------------------- |
| **Flag**            | Le nom de l'interrupteur          | `nouvel_ecran_recherche`              |
| **Variation**       | Une valeur possible               | `nouveau` (true) · `habituel` (false) |
| **Valeur de repli** | Si on ne peut pas décider         | `false` → écran habituel              |
| **Contexte**        | _Qui_ demande                     | L'utilisateur, son groupe             |
| **Ciblage**         | Telle variation pour tel contexte | Groupe pilote → `nouveau`             |

<!--
Cinq mots, et vous pourrez suivre tout le reste.

Le flag, c'est le nom de l'interrupteur. Chez nous : nouvel_ecran_recherche. Un nom qui dit ce qui se passe quand il vaut true.

Les variations, ce sont les valeurs possibles. Ici, c'est un booléen, donc deux variations : nouveau ou habituel. On peut aussi avoir des flags qui renvoient du texte ou un nombre, mais on va rester sur un booléen.

La valeur de repli, c'est ce qu'on utilise quand on n'arrive pas à décider. Pour nous, false, donc l'écran habituel : le comportement le plus sûr.

Le contexte, c'est ce qu'on sait de la personne qui fait la demande : son identifiant, son groupe, son pays…

Et le ciblage, c'est la règle qui relie un contexte à une variation : « si l'utilisateur fait partie du groupe pilote, il voit le nouvel écran ».

Les trois premiers mots suffisent pour un flag simple. Le contexte et le ciblage n'arriveront qu'à la dernière étape de ce qui suit.

[Pause]

On a vu à quoi servent les flags et ce qu'ils coûtent. Passons maintenant au comment.
-->

---

<!-- header: 'Partie 3 · Trois façons de piloter un flag' -->

# La progression

![w:1000](diagrams/05-stairs.svg)

<!--
Pour piloter notre flag, je vous propose trois façons de faire, en montant une marche à la fois.

Première marche : le flag est une valeur de configuration, compilée avec l'application. Je l'appelle « Legacy », parce que c'est souvent comme ça qu'on commence.

Deuxième marche : on sort cette valeur dans un fichier, relu à chaud. Je l'appelle « Legacy plus plus ».

Troisième marche : on confie la décision à un moteur dédié, GO Feature Flag, qu'on interroge à travers un standard, OpenFeature.

Chaque marche règle le problème de la précédente, mais révèle sa propre limite. Et à chaque fois, le code métier, c'est-à-dire nos deux écrans de recherche, ne bouge pas : seule la façon d'obtenir la valeur change.

On commence par la plus simple.
-->

---

# Étape 1 — Legacy : le flag compilé

Le flag est un **paramètre Symfony**, embarqué dans la version livrée.

```yaml
# config/packages/feature_flags.yaml
parameters:
  feature.nouvel_ecran_recherche: false
```

```yaml
# config/services.yaml
App\Recherche\RechercheController:
  arguments:
    $nouvelEcran: "%feature.nouvel_ecran_recherche%"
```

<!--
C'est la façon la plus naturelle de démarrer, et beaucoup d'entre vous l'ont sûrement déjà fait. On déclare un paramètre dans la configuration Symfony, à false. Puis, dans services.yaml, on l'injecte dans le service qui en a besoin, ici le contrôleur de recherche. La syntaxe avec les deux signes pourcent, c'est Symfony qui remplace le nom du paramètre par sa valeur.

Le contrôleur reçoit un simple booléen dans son constructeur. Il ne lit jamais le fichier lui-même : c'est Symfony qui lui donne la valeur. Ensuite, il renvoie au front, dans sa réponse JSON, quelque chose comme « nouvelEcran: true », et le composant Vue ou React affiche le bon écran. Le front ne décide rien, il affiche.

C'est simple, c'est versionné avec le code, c'est relu en merge request. Franchement, pour beaucoup de cas, c'est déjà très bien.

Le problème arrive le jour où on veut changer la valeur.
-->

---

# Étape 1 — Ce qui coince

- Changer la valeur = **modifier, reconstruire, redéployer**
- La valeur est la même **pour tout le monde**
- Le mercredi matin, on attend **toujours un déploiement**

> On a sorti la valeur du code… mais pas de la **version livrée**.

<!--
En production, Symfony compile sa configuration une seule fois, au moment du déploiement. Si je change false en true dans le fichier, l'application qui tourne garde l'ancienne valeur. Pour qu'elle prenne la nouvelle, il faut reconstruire et redéployer, exactement comme pour du code.

Et la valeur est la même pour tout le monde : impossible de dire « true pour l'équipe support, false pour les autres ».

Revenez à notre mercredi matin : la recherche plante, je veux couper. Avec cette méthode, je modifie le fichier, je relance la CI, je redéploie. J'ai un peu gagné, parce que c'est un changement d'une ligne, facile à relire. Mais je dépends toujours d'un déploiement.

Ce qu'il faudrait, c'est pouvoir changer la valeur sans toucher à ce qui est livré. C'est la deuxième marche.
-->

---

# Étape 2 — Legacy ++ : le fichier relu à chaud

```yaml
# /etc/app/flags.yaml
nouvel_ecran_recherche: true
```

```php
$flags = Yaml::parseFile('/etc/app/flags.yaml');
$nouvelEcran = ($flags['nouvel_ecran_recherche'] ?? false) === true;
```

> _Rappel : à l'étape 1, la valeur était figée dans la version livrée._
> Ici, bascule **immédiate**, sans build ni redéploiement.

<!--
Alors, on sort la valeur de la version livrée. Le fichier vit sur le serveur, ou dans un volume monté, et c'est le PHP qui le relit à chaque requête. Symfony ne connaît plus la valeur, seulement le chemin du fichier.

Regardez la deuxième ligne de PHP : si la clé n'existe pas, ou si la valeur n'est pas exactement true, on retombe sur false. C'est déjà une petite valeur de repli.

Résultat : pour changer la valeur, j'édite le fichier, et la requête suivante prend la nouvelle valeur. Pas de build, pas de CI, pas de redéploiement. Mercredi matin, je passe à false, et en quelques secondes tout le monde retrouve l'ancien écran.

C'est un vrai progrès. Mais on n'a pas tout réglé.
-->

---

# Étape 2 — Ce qui coince

- Toujours **pour tout le monde** : pas de groupe pilote
- **Qui** a changé la valeur, et **quand** ? Rien ne le dit
- Un YAML mal écrit → une erreur, ou un **repli silencieux**
- Plusieurs serveurs → **plusieurs fichiers** à garder identiques

<!--
Premier point : la valeur est toujours globale. Le fichier dit true ou false, pour tout le monde. Notre jeudi avec l'équipe support, on ne sait toujours pas le faire.

Deuxième point : la traçabilité. Quelqu'un a modifié un fichier sur un serveur. Qui ? À quelle heure ? Pourquoi ? Si ce fichier n'est pas versionné, on n'en sait rien.

Troisième point : si quelqu'un fait une faute de frappe dans le YAML, deux choses peuvent arriver, selon la façon dont on a codé la lecture. Soit le parsing lève une exception, et c'est la recherche qui tombe en erreur. Soit on attrape l'erreur et on revient à false, mais sans que personne ne s'en rende compte : c'est un repli silencieux.

Et enfin, si l'application tourne sur plusieurs serveurs, il faut que le même fichier soit partout, au même moment.

Le premier point est le plus bloquant pour nous. Alors, comment on fait pour n'activer le nouvel écran que pour le groupe pilote ?
-->

---

# Et si je veux cibler le groupe pilote ?

```yaml
# /etc/app/flags.yaml
nouvel_ecran_recherche:
  groupes: [support]
```

```php
$groupes = $flags['nouvel_ecran_recherche']['groupes'] ?? [];
$nouvelEcran = in_array($utilisateur->groupe(), $groupes, true);
```

> Ça marche. Mais **chaque nouvelle forme de règle**, c'est du PHP à modifier et à redéployer.

<!--
Soyons honnêtes : avec un YAML et un if en PHP, on peut tout à fait le faire. On met la liste des groupes dans le fichier, et le PHP vérifie si l'utilisateur en fait partie. Ajouter un groupe, c'est éditer le fichier, sans redéployer. Pour un besoin aussi simple, ça tient.

Le problème arrive avec la demande suivante. Le produit vous dit : « en plus de l'équipe support, on voudrait dix pour cent des autres utilisateurs ». Ou « seulement les utilisateurs d'un pays ». Ou « tout le monde sauf tel client ». À chaque fois, la forme de la règle change, donc le PHP change : nouveau code, nouvelle revue, nouveau déploiement. Et si un autre service a besoin du même flag, il faut réécrire la même logique ailleurs, et espérer qu'elle reste identique.

En fait, flag après flag, on est en train de réécrire un petit moteur de règles maison. Et c'est exactement ce que la troisième marche nous évite.
-->

---

# Étape 3 — OpenFeature + GO Feature Flag

**Code PHP** → **SDK OpenFeature** → **Provider** → **GO Feature Flag** → règles

| Brique              | Rôle                                                                                          |
| ------------------- | --------------------------------------------------------------------------------------------- |
| **OpenFeature**     | Un **standard** (CNCF) : la même API dans tous les langages pour demander la valeur d'un flag |
| **GO Feature Flag** | Le **moteur** : il évalue les règles, rechargées à chaud                                      |
| **Provider**        | L'**adaptateur** entre les deux : changer de moteur = changer de provider                     |

<!--
À la troisième marche, on sépare deux choses : la question, et la règle.

La question, c'est le code qui la pose : « est-ce que j'affiche le nouvel écran pour cette personne ? ». Pour la poser, on utilise OpenFeature. OpenFeature, ce n'est pas un serveur qu'on installe : c'est un standard, porté par la CNCF, la fondation qui héberge aussi Kubernetes. Il définit une API pour demander la valeur d'un flag, et cette API est la même en PHP, en JavaScript, en Go ou en Java.

La règle, elle, vit dans un moteur. Ici, GO Feature Flag, un moteur open source qui lit un fichier de règles et le recharge à chaud. Il tourne à côté de l'application, dans son propre conteneur.

Entre les deux, il y a le provider : l'adaptateur qui traduit l'appel OpenFeature en appel vers GO Feature Flag.

Une image pour s'en souvenir : OpenFeature, c'est la prise électrique standard. GO Feature Flag, c'est une centrale parmi d'autres. Et le provider, c'est le câble. Si demain on veut changer de centrale, on change le câble, pas les appareils.

Concrètement, qu'est-ce que ça nous apporte de plus que le fichier et le if ?
-->

---

<!-- _class: dense -->

# Ce que ça apporte de plus

| Besoin                             | Fichier + `if` PHP              | OpenFeature + GO Feature Flag      |
| ---------------------------------- | ------------------------------- | ---------------------------------- |
| Ajouter un groupe                  | Modifier le fichier             | Modifier la règle                  |
| Passer à 10 % des utilisateurs     | **Modifier le PHP**, redéployer | Modifier la règle                  |
| Le même flag dans un autre service | Réécrire la logique             | La même règle, le SDK du langage   |
| Le moteur ne répond pas            | À prévoir soi-même              | Valeur de repli **à chaque appel** |
| Changer d'outil plus tard          | Tout réécrire                   | Changer de provider                |

<!--
Reprenons les demandes du produit, une par une.

Ajouter un groupe : dans les deux cas, on modifie un fichier. Match nul.

Passer à dix pour cent des utilisateurs : avec notre if, il faut écrire du PHP, avec un calcul qui garantit qu'un même utilisateur tombe toujours du même côté. Avec GO Feature Flag, c'est quelques lignes dans la règle : le moteur sait déjà le faire.

Le même flag ailleurs : si un autre service, en Node par exemple, a besoin de savoir si l'utilisateur voit le nouvel écran, il interroge le même moteur avec le SDK OpenFeature de son langage. La règle n'existe qu'à un seul endroit. Et pour le front, on garde le même principe : l'API renvoie la décision, le composant affiche.

Le moteur qui ne répond pas : avec OpenFeature, la valeur de repli fait partie de chaque appel. On ne peut pas l'oublier.

Et changer d'outil plus tard, c'est changer de provider.

Au fond, le gain principal, c'est que l'équipe peut faire évoluer la règle sans toucher au PHP, et sans le redéployer, tant que le contexte envoyé contient l'information nécessaire. Voyons à quoi ressemble cette règle.
-->

---

# Le ciblage en pratique

```yaml
# flags.goff.yaml — la règle, lue par GO Feature Flag
nouvel_ecran_recherche:
  variations:
    nouveau: true
    habituel: false
  targeting:
    - query: 'groupe eq "support"'
      variation: nouveau
  defaultRule:
    percentage:
      nouveau: 10
      habituel: 90
```

> Le code envoie le **contexte**, la règle **décide**. Aucun `if` sur le groupe dans le PHP.

<!--
Voici la règle, dans le fichier de GO Feature Flag. On déclare le flag et ses deux variations, nouveau et habituel. Puis le ciblage : si l'attribut groupe du contexte vaut support, on sert nouveau. Pour tous les autres, c'est la règle par défaut. J'en ai profité pour y mettre l'activation progressive : dix pour cent voient le nouvel écran, quatre-vingt-dix pour cent l'habituel.

Côté PHP, le code envoie seulement le contexte : l'identifiant de l'utilisateur, qui sert aussi à garder chaque personne du même côté du pourcentage, et son groupe. Il n'y a aucun if sur le groupe dans le code.

Jeudi, si l'équipe pilote doit s'agrandir, ou si on veut passer de dix à cinquante pour cent, on modifie ce fichier. Le moteur le recharge, et c'est en place en quelques secondes, sans toucher au PHP.

Et le kill switch, dans tout ça ? C'est la même chose : on met tout le monde sur habituel dans la règle. Le moteur répond alors false, et c'est une décision volontaire.

Reste la question que je vous ai posée dans les coûts : que se passe-t-il quand le moteur, lui, ne répond plus ?
-->

---

# Le repli (fallback)

```php
$details = $client->getBooleanDetails('nouvel_ecran_recherche', false, $contexte);
```

| Situation                                  | L'utilisateur voit | Ce que je dois savoir        |
| ------------------------------------------ | ------------------ | ---------------------------- |
| **Kill switch** : le moteur répond `false` | L'écran habituel   | Rien d'anormal : c'est voulu |
| **Repli** : le moteur ne répond pas        | L'écran habituel   | Le moteur est **en panne**   |

> Le moteur de flags ne doit **jamais casser l'application**, et on doit **voir** qu'on est en mode dégradé.

<!--
Voilà l'appel côté PHP. Le deuxième paramètre, false, c'est la valeur de repli. Si le moteur est arrêté, si le réseau coupe, si la réponse tarde, le SDK ne lève pas d'exception : il renvoie false, et l'utilisateur voit l'écran habituel. L'application continue de fonctionner. Et pour que la recherche n'attende pas le moteur, on met un timeout court sur l'appel, de l'ordre d'une seconde.

Maintenant, regardez le tableau. Sur les deux lignes, l'utilisateur voit exactement la même chose : l'écran habituel. Mais les deux situations n'ont rien à voir. En haut, on a coupé le flag : c'est une décision. En bas, le moteur est tombé : c'est une panne.

C'est pour ça qu'on demande des détails, et pas seulement une valeur : getBooleanDetails nous dit aussi s'il y a eu une erreur. On peut s'en servir pour écrire un log, alimenter une métrique, ou l'afficher. Sinon, on pourrait croire que le pilote tourne alors que personne ne voit le nouvel écran.

[Pause]

Maintenant qu'on a vu comment activer une fonctionnalité, choisir qui la voit et revenir au comportement habituel, je vais vous montrer comment ça se passe sur une petite application que j'ai préparée.
-->

---

<!-- header: 'Partie 4 · Démo' -->

# L'application Dispatch

- Une file d'**interventions terrain** : coupures, équipements en alerte…
- Chaque intervention a une **criticité** et parfois une **échéance**
- **Symfony + API Platform**, front **Vue**, le tout sous **Docker Compose**

![w:1100](diagrams/04-architecture.svg)

> Le navigateur ne lit jamais le flag : **c'est l'API qui décide**.

<!--
[Avant la séance, hors chrono : flags Legacy et Legacy ++ à false, preset QA en place. Lancer « Dispatch: Préparation — Cmd 1/1 ». Ouvrir Dispatch en Legacy, puis « Ouvrir le profil QA ». Standard à gauche, QA à droite.]

L'application s'appelle Dispatch. C'est une file d'interventions terrain, fictive : des coupures, des équipements en alerte, des contrôles. Chaque intervention a une criticité, critique, haute ou standard, et parfois une échéance.

Techniquement, c'est une stack qu'on connaît bien : du Symfony avec API Platform pour l'API, un front Vue, et tout ça tourne sous Docker Compose. Il y a un troisième conteneur, flags : c'est GO Feature Flag. Il ne servira qu'à la troisième marche.

Comme dans notre exemple, le front ne décide rien. Il demande la file à l'API, et c'est le PHP qui la renvoie déjà triée, avec la source de sa décision. Côté Vue, on se contente d'afficher.

Ici, la nouveauté n'est pas un écran : c'est la façon de trier la file.
-->

---

# Ce qu'on va comparer

| Flag `smart_dispatch` | Règle de tri                                                           |
| --------------------- | ---------------------------------------------------------------------- |
| `false`               | **Ordre d'arrivée** : la plus ancienne demande d'abord · _aujourd'hui_ |
| `true`                | **Criticité, puis échéance** : les urgences d'abord · _nouveauté_      |

**Standard** — les opérateurs · **QA** — l'équipe qui teste

> À regarder à l'écran : **Règle appliquée** et **Source de la décision**.

<!--
Aujourd'hui, les opérateurs traitent les interventions dans l'ordre d'arrivée : la plus ancienne d'abord. La nouveauté, c'est de trier par criticité, puis par échéance : les urgences d'abord. Le flag qui choisit entre les deux s'appelle smart_dispatch.

Et j'ai deux profils. Standard, ce sont les opérateurs : eux doivent garder leur tri habituel. QA, c'est l'équipe qui veut tester le nouveau tri. C'est exactement notre situation de départ, avec un groupe pilote.

Pendant la démo, j'aurai deux fenêtres côte à côte : Standard à gauche, QA à droite. Je vous demande de regarder surtout deux cases, en haut de l'écran : la règle appliquée, et la source de la décision. C'est la source qui vous dira laquelle des trois marches a décidé.

On va rejouer les trois marches, dans l'ordre.
-->

---

<!-- _class: dense -->

# Le déroulé

| Temps | Ce qu'on regarde                                               |
| ----- | -------------------------------------------------------------- |
| 0:00  | **Legacy** — la même file pour les deux profils                |
| 1:00  | Modifier la config, puis reconstruire l'API                    |
| 2:30  | **Legacy ++** — changer le fichier à chaud                     |
| 3:30  | **OpenFeature** — comparer les profils sur le même déploiement |
| 5:30  | Examiner une intervention et sa réponse API                    |
| 6:30  | Couper le flag, arrêter le moteur, puis le relancer            |

<!--
Voilà le programme, environ huit minutes. On commence par le flag compilé, puis le fichier relu à chaud, puis OpenFeature avec GO Feature Flag. Et on finira par le kill switch et le repli.

[0:00 · Passer au navigateur. Cliquer sur « Actualiser la file » dans les deux fenêtres.]

Je suis en mode Legacy, des deux côtés. Regardez les deux cases du haut : « Ordre d'arrivée », et comme source, « Config compilée ». Les deux profils voient exactement la même file. C'est normal : à cette marche, le flag est un paramètre Symfony, le même pour tout le monde.

Activons le nouveau tri.
-->

---

# 1 · La bascule globale

| Mode      | Le changement devient visible…        | Pour qui ?         |
| --------- | ------------------------------------- | ------------------ |
| Legacy    | après reconstruction et redéploiement | Standard **et** QA |
| Legacy ++ | dès la prochaine requête              | Standard **et** QA |

<!--
[1:00 · Lancer « Dispatch: Scénario 1 Legacy — Cmd 1/2 ». Montrer la ligne true dans le terminal. Actualiser les deux files.]

J'ai passé le paramètre à true dans le fichier de configuration. Et pourtant… regardez : ordre d'arrivée, des deux côtés. Rien n'a bougé. Le fichier sur mon poste dit true, mais l'API qui répond a été construite avec l'ancienne valeur. C'est exactement la limite de la première marche.

[Lancer « Dispatch: Scénario 1 Legacy — Cmd 2/2 ». Pendant le build, cliquer sur « Actualiser la file » : l'ancienne valeur est toujours servie.]

Pour que ça change, je dois reconstruire l'API et la redéployer. Ça prend un peu de temps. Imaginez ce temps-là un mercredi matin, avec la recherche en panne.

[Après le redémarrage, actualiser les deux files.]

Voilà : « Criticité et échéance », des deux côtés, et la source est toujours « Config compilée ». J'ai activé le nouveau tri… mais pour tout le monde, et au prix d'un redéploiement.

[2:30 · Sélectionner « Legacy ++ » dans les deux fenêtres.]

Deuxième marche. Je passe en Legacy plus plus. On revient à l'ordre d'arrivée, et la source a changé : « Fichier YAML ». C'est le fichier relu à chaque requête, et il est encore à false.

[Lancer « Dispatch: Scénario 2 Legacy ++ — Cmd 1/1 ». Actualiser les deux files.]

J'écris true dans le fichier, j'actualise… et les deux fenêtres passent tout de suite à « Criticité et échéance ». Pas de build, pas de redéploiement. Mais regardez à gauche : les opérateurs aussi ont le nouveau tri. Je ne sais toujours pas le réserver à la QA.

Passons à la troisième marche.
-->

---

# 2 · Une règle, deux profils

![bg right:42% 88%](diagrams/09-targeting.svg)

**Standard** garde l'ordre d'arrivée.
**QA** voit le nouveau tri.

> Même déploiement, même source : **GO Feature Flag**.

<!--
[3:30 · Sélectionner « OpenFeature » dans les deux fenêtres, sans lancer de tâche. Comparer les deux cases du haut.]

Je passe en mode OpenFeature, des deux côtés. Je n'ai lancé aucune commande, je n'ai rien redéployé. Et regardez : à gauche, Standard est revenu à l'ordre d'arrivée. À droite, la QA a le nouveau tri, « Criticité et échéance ». Et ça, alors que les deux modes Legacy sont toujours à true.

Les deux fenêtres indiquent la même source : « GO Feature Flag ». Ce n'est pas un ancien serveur d'un côté et un nouveau de l'autre : c'est la même API, le même déploiement. Ce qui change, c'est le contexte. Le PHP envoie dispatch-standard d'un côté, dispatch-qa de l'autre, et c'est la règle du moteur, celle du schéma, qui les départage.

C'est la réponse à notre question du début : le code est déployé pour tout le monde, mais seul le groupe pilote voit la nouveauté. Et si demain je veux changer de groupe pilote, je modifie la règle, pas le PHP.

Maintenant que la QA a le nouveau tri, elle fait son travail : elle vérifie que le résultat a du sens.
-->

---

# 3 · Ce que la QA a trouvé

**INT-1071** — criticité **critique**, échéance **non renseignée**

| Standard · ordre d'arrivée | QA · nouveau tri        |
| -------------------------- | ----------------------- |
| **1re** de la file         | **Dernière** de la file |

> Le nouveau tri place les interventions sans échéance **après toutes les autres**.

<!--
[5:30 · Repérer INT-1071 dans les deux files.]

Regardez cette intervention, INT-1071 : une coupure sur un lien d'accès. Chez Standard, elle est en première position : c'est la plus ancienne. Chez la QA… elle est tout en bas. Dernière. Alors qu'elle est critique !

[Côté QA, cliquer sur « Voir la réponse API ».]

Allons voir ce que renvoie l'API. Son échéance est à null : personne ne l'a renseignée. Et le nouveau tri, avant même de regarder la criticité, envoie toutes les interventions sans échéance en fin de file. C'est un vrai défaut de la règle, et il est côté API, pas dans l'affichage Vue.

[Revenir aux deux files.]

Pensez à ce qui se serait passé si on avait livré ce tri à tous les opérateurs : une coupure critique traitée en dernier. Là, seule la QA l'a vu, et elle l'a trouvé avant tout le monde. C'est exactement à ça que sert un groupe pilote.

Et je n'ai pas besoin de corriger le tri en direct, devant vous. Je fais ce qu'on ferait en production : je coupe.
-->

---

# 4 · Couper, puis perdre le moteur

|                      | Standard et QA  | Source affichée     |
| -------------------- | --------------- | ------------------- |
| Je coupe le flag     | Ordre d'arrivée | GO Feature Flag     |
| J'arrête le moteur   | Ordre d'arrivée | **Valeur de repli** |
| Je relance le moteur | Ordre d'arrivée | GO Feature Flag     |

<!--
[6:30 · Lancer « Dispatch: Scénario 3 OpenFeature — Cmd 1/3 ». Attendre une seconde, puis actualiser les deux files.]

Je remplace la règle par une règle qui donne le tri habituel à tout le monde. J'attends une seconde, le temps que le moteur la recharge, et j'actualise. La QA retrouve l'ordre d'arrivée ; chez Standard, rien n'a changé. Et regardez la source : toujours « GO Feature Flag ». Le moteur fonctionne, et il répond non. C'est une décision volontaire : c'est le kill switch.

[7:00 · Lancer « Dispatch: Scénario 3 OpenFeature — Cmd 2/3 ». Actualiser les deux files.]

Maintenant, j'arrête carrément le moteur. J'actualise… Les files sont identiques à celles d'il y a un instant : ordre d'arrivée des deux côtés, l'application répond toujours. Ce qui a changé, c'est la source : « Valeur de repli ». Cette fois, personne n'a répondu non. C'est le PHP qui, faute de réponse, a pris la valeur de repli, false, donc le tri habituel. Et on le voit à l'écran.

C'est exactement la différence dont on parlait tout à l'heure : même résultat pour l'utilisateur, mais une décision d'un côté, une panne de l'autre.

[7:30 · Lancer « Dispatch: Scénario 3 OpenFeature — Cmd 3/3 ». Attendre quelques secondes, puis actualiser les deux files.]

Je relance le moteur. La source redevient « GO Feature Flag », et le tri reste l'ordre d'arrivée : j'ai réparé le moteur, je n'ai pas réactivé l'expérience. La règle coupée est toujours en place.

[8:00 · Revenir aux slides. Après la séance, hors chrono : « Dispatch: Remise à zéro — Cmd 1/4 » à « Cmd 4/4 », dans l'ordre.]

Voilà pour la démo.

[Pause]

Prenons un peu de recul sur ce qu'on vient de voir.
-->

---

<!-- header: 'Partie 5 · Bilan' -->

# Comparatif

|                        | Legacy                    | Legacy ++           | OpenFeature + GOFF       |
| ---------------------- | ------------------------- | ------------------- | ------------------------ |
| Changer la valeur      | Rebuild + redéploiement   | Modifier un fichier | Modifier une règle       |
| Délai                  | Le temps d'un déploiement | Prochaine requête   | ~1 seconde               |
| Ciblage                | Non                       | À coder soi-même    | **Oui**, dans la règle   |
| Repli                  | —                         | À coder soi-même    | **Prévu à chaque appel** |
| Standard multi-langage | Non                       | Non                 | **Oui**                  |

<!--
Si on remet les trois marches côte à côte : Legacy répond à la question « activé ou pas, pour tout le monde, au prochain déploiement ». Legacy plus plus : « activé ou pas, pour tout le monde, tout de suite ». Et OpenFeature avec GO Feature Flag : « pour qui, à partir de quand, et que se passe-t-il si le moteur tombe ».

Ça ne veut pas dire que la troisième colonne gagne à tous les coups. Elle a un coût : un conteneur de plus à faire tourner et à surveiller, et un appel réseau dans chaque décision. Les deux premières colonnes restent de bonnes réponses quand le besoin est simple.

En revanche, quelques règles valent quelle que soit la colonne choisie.
-->

---

# Les bonnes pratiques à retenir

- **Nommer** ce qui se passe quand c'est vrai : `nouvel_ecran_recherche`, pas `flag_v2`
- **Un seul point d'entrée** pour lire les flags dans le code
- **Le ciblage dans la règle**, pas de `if ($groupe === 'support')` dispersés
- **Le back décide**, le front affiche
- **Couper le moteur au moins une fois** avant la prod, pour voir le repli

<!--
D'abord, le nom. Un bon nom dit ce qui se passe quand le flag vaut true. Avec « nouvel_ecran_recherche », personne ne se trompe. Avec « flag_v2 » ou « disable_old », on finit toujours par se demander dans quel sens ça marche.

Ensuite, un seul point d'entrée. Dans Dispatch, toute la lecture du flag passe par une seule classe. Le jour où on change de méthode, ou de moteur, on ne touche qu'à elle.

Le ciblage reste dans la règle. Dès qu'on voit apparaître un if sur le groupe de l'utilisateur au milieu du code métier, c'est que la règle s'est échappée du moteur.

Pour nous qui avons du PHP et du Vue ou du React : le back décide, le front affiche. Si le front recalcule la règle de son côté, on finit avec deux versions de la vérité.

Et enfin, avant d'aller en production, coupez le moteur au moins une fois, comme je viens de le faire. C'est le seul moyen d'être sûr que le repli fonctionne et qu'on le voit.

Concrètement, qu'est-ce qu'on peut reprendre dans nos projets ?
-->

---

# Ce qu'on peut reprendre chez nous

| Besoin                                                                  | Ce qui suffit      |
| ----------------------------------------------------------------------- | ------------------ |
| Pouvoir couper le nouvel écran de recherche pour tout le monde          | Un **flag global** |
| Le montrer à l'équipe support pendant que les autres gardent l'habituel | Un **flag ciblé**  |

> **Dès qu'on ajoute un flag temporaire, on prévoit aussi quand le retirer.**

<!--
Revenons à notre écran de recherche. Si tout ce qu'on veut, c'est pouvoir le couper pour tout le monde en cas de problème, un flag global suffit. Un fichier relu à chaud fait très bien l'affaire, sans moteur ni conteneur de plus.

Si, en revanche, on veut le montrer à l'équipe support pendant que les autres gardent l'écran habituel, ou l'ouvrir par paliers, là, le ciblage apporte vraiment quelque chose. Et c'est là qu'OpenFeature et GO Feature Flag valent l'investissement.

Et s'il ne fallait garder qu'une idée pratique : dès qu'on ajoute un flag temporaire, on prévoit aussi quand le retirer. Dans le ticket qui crée le flag, on note qui le retirera et à quelle date. Le jour où le nouvel écran devient l'écran habituel, on supprime le flag et l'ancien code. Sinon, dans un an, on testera toujours deux écrans par habitude.

Merci de m'avoir écouté.
-->

---

<!-- _class: lead -->
<!-- _header: '' -->
<!-- _footer: '' -->

# Questions

Merci.

_[openfeature.dev](https://openfeature.dev) · [gofeatureflag.org](https://gofeatureflag.org)_

<!--
Je suis à votre disposition pour vos questions.

[Questions à anticiper]

« Et si le fichier de règles GO Feature Flag contient une erreur ? » — Le moteur garde la dernière configuration valide qu'il a chargée. Et même si le moteur tombe, l'application a sa valeur de repli, comme on l'a vu.

« Est-ce que ça ralentit chaque requête ? » — C'est un appel HTTP court, sur le réseau interne, et on le borne par un timeout. Dans Dispatch, il est d'une seconde et demie au maximum.

« Est-ce qu'on peut tout mettre sous flag ? » — Techniquement oui, mais chaque flag est une branche de code à tester, puis à supprimer. Je le réserverais aux changements qu'on veut pouvoir couper ou ouvrir progressivement.

« Quelle différence avec une permission ? » — Une permission dit qui a le droit de faire quelque chose. Un flag dit quelle version du code s'exécute. Le jour où la fonctionnalité est stable, le flag disparaît ; la permission, elle, reste.

« Et si on coupe un flag au milieu d'une opération ? » — Couper un flag change les prochaines décisions. Il n'annule pas ce qui a déjà été fait. C'est à prendre en compte pour tout ce qui écrit des données.
-->
