# Point de reprise — TrueNAS et préparation de la migration

Mis à jour le 12 octobre 2026, après les essais et la discussion avec l’utilisateur. Lire cette note en premier pour reprendre le travail ; les rapports liés conservent les procédures et preuves détaillées.

## Direction et autorisations

TrueNAS est désormais la cible privilégiée pour préparer la suite. L’utilisateur estime que les essais répondent à ses besoins et ne voit pas de raison de prolonger l’évaluation en VM. La recommandation formulée dans la discussion est de passer à la préparation d’une migration récupérable, plutôt que d’accumuler d’autres démonstrations.

Cela **ne constitue pas une autorisation de migrer ou de modifier le NAS actuel**. La bascule, sa date, le disque système cible et les choix matériels restent à décider. La présente étape ne fait que conserver le point de reprise. Ne pas transformer la liste des limites ci-dessous en une nouvelle campagne de tests obligatoire sans besoin concret.

Le besoin reste simple : administration du stockage et des partages par TrueNAS, applications décrites par nos propres fichiers Compose dans Git et gérées par Apps/API, données et secrets sauvegardés séparément. Pas de Portainer ni de Kubernetes dans ce socle. Une seule décision importante à la fois.

## Ce qui est effectivement validé

Tous ces essais portent sur la VM locale **TrueNAS Community Edition 25.10.7**, avec des données fictives. Aucun contact avec le NAS, la Shield ou le routeur pendant ces essais.

| Besoin | Résultat et preuve |
| --- | --- |
| Partage SMB | Pool `trial` RAIDZ1, dataset `trial/media`, partage `media` ; `drew` UID 3000 peut modifier, `kodi` UID 3001 peut lire, accès anonyme refusé. [29 opérations conformes](truenas-smb-trial.md). |
| Récupération ciblée | Fichier supprimé puis récupéré depuis un snapshot, contenu et ACL vérifiés, fichiers voisins et fichier créé après snapshot conservés. [11 contrôles SMB](truenas-snapshot-trial.md). Aucun rollback global du dataset. |
| Application Compose/Git | Custom App `redis-trial` créée par `app.create`, YAML versionné, accès local et persistance vérifiés après arrêt/démarrage de l’app et suppression/recréation depuis la recette. [Rapport Compose](truenas-compose-trial.md). |
| Restauration de données applicatives | Archive à froid exportée sur Fedora, retransférée et restaurée ; empreintes et valeur Redis identiques. Un contrôle négatif échoue avec des données absentes alors que l’app démarre. |
| Import d’une organisation représentative | Pool jetable `nas`, RAIDZ1, un dataset racine avec `media` et `config` comme répertoires ; import via API et partage `/mnt/nas/media` acceptés sans déplacement de fichiers ni dataset enfant. [11 entrées originales intactes et 24 opérations SMB après réglage](truenas-import-trial.md). |
| Redémarrage après import | Arrêt propre, démarrage avec neuf disques, `boot_id` différent ; `nas` revient automatiquement ONLINE, même GUID. Les 13 entrées préexistantes et leurs métadonnées restent identiques, comptes/ACL conservés, 28 opérations SMB conformes, Redis relu identique. [Preuves avant/après](inventory/truenas-vm-import-reboot-state-2026-10-12.json). |

Les modifications de scripts et les résultats ont été revus indépendamment. Les 13 tests du lanceur passaient au dernier changement de code. Le dernier essai de redémarrage a modifié seulement la documentation et les preuves.

### Conclusions à conserver

- TrueNAS répond aux besoins évalués de récupération et de services gérés avec Compose/Git. La reconstruction du service et la récupération de ses données ont été vérifiées séparément.
- L’organisation actuelle des médias n’impose pas, à elle seule, de déplacer les fichiers pour les partager. Un futur découpage en datasets est une décision distincte, pas un préalable démontré à l’import.
- Les propriétaires sont des identités numériques : recréer un nom de compte avec un autre UID ne donne pas les mêmes droits. Les aliases de laboratoire `import-drew` UID 1001 et `import-kodi` UID 1002 ont servi à le vérifier ; ils ne prescrivent pas les noms des comptes de production.
- L’ACL de `import-media` accorde CHANGE à 1001 et READ à 1002. Elle limite SMB ; elle ne rend pas les modes Unix locaux larges plus restrictifs pour les autres accès. Ne pas confondre ACL du partage et ACL des fichiers.
- L’import peut écrire des propriétés : dans l’essai, `aclinherit` passe de `restricted` à `discard` et le point de montage effectif devient `/mnt/nas`. Les fichiers et leurs métadonnées contrôlées sont préservés.
- Un snapshot reste sur son pool. Git conserve une recette. Aucun des deux ne remplace une sauvegarde indépendante des données et des secrets.

## VM conservée et reprise locale

Dernier état vérifié à la fin du redémarrage : VM active, shell de maintenance refermé, pools `trial` et `nas` ONLINE, application `redis-trial` fonctionnelle. Cet état est historique : relire `status` à la reprise.

| Élément | Valeur |
| --- | --- |
| Hôte et ressources | Fedora, QEMU/KVM ; 8 Gio de RAM, 2 vCPU. |
| Disques privés | `.local/truenas-vm/` : système 32 Gio, quatre disques `data-*.qcow2` de 16 Gio, quatre `import-*.qcow2` de 4 Gio. Aucun disque physique attaché. |
| Pool d’import | `nas`, GUID `3300004347723734437`, monté `/mnt/nas`, partage `import-media`. |
| Accès depuis Fedora | Web `http://127.0.0.1:18080/ui/`, HTTPS `https://127.0.0.1:18443/`, SMB `127.0.0.1:18445`, Redis `127.0.0.1:16379`, VNC `127.0.0.1:5959`. |
| Isolation | QEMU `restrict=on`, `ipv6=off`, toutes les écoutes sur loopback. Passerelle invitée `10.0.2.2` ajoutée par API avec accord explicite pour Apps ; aucune ouverture des connexions sortantes LAN/Internet. |
| Catalogue et images | Alerte de catalogue attendue. Image Redis téléchargée sur Fedora puis transférée explicitement ; aucun téléchargement Internet depuis l’invité. |

Depuis `/home/alacasse/projects/my-nas` :

```bash
python3 scripts/truenas-vm.py status
# Seulement si arrêtée : les neuf disques doivent être attachés.
python3 scripts/truenas-vm.py start --import-trial
# Lecture de la donnée Redis attendue, sans la recréer :
python3 scripts/truenas-redis-check.py
# Pour arrêter proprement, puis attendre stopped :
python3 scripts/truenas-vm.py stop
python3 scripts/truenas-vm.py status
```

Ne pas utiliser `start` seul pour cet état : il n’attache que les cinq disques initiaux. Ne pas relancer l’installateur, la création de fixture ou une procédure destructive pour « reprendre ». Les noms de démonstration existants doivent être conservés. Le lanceur exige 10 Gio disponibles sur Fedora ; le dernier démarrage a d’abord été refusé, puis a réussi après que l’utilisateur a libéré de la mémoire. Ne pas contourner cette garde ni arrêter d’autres applications à sa place.

### Recettes, secrets et données privées

- Recette suivie : [docker/truenas-redis/compose.yaml](../docker/truenas-redis/compose.yaml). Dataset de données `/mnt/trial/appdata/redis-trial`, UID/GID `999:1000`. Le YAML est propre au laboratoire isolé : Redis sans authentification, image locale immuable et `pull_policy: never`. Ne pas le déployer tel quel sur le LAN.
- La [procédure Compose](truenas-compose-trial.md) précise l’image hors ligne, son import et les limites de support. L’API Apps gère l’application ; l’import de l’image a utilisé `docker load` dans la console. Le pilotage par API distante authentifiée reste à préparer ; les essais utilisaient `midclt` dans la console locale.
- Sauvegarde Redis fictive : `.local/truenas-vm/redis-data-backup.tar`. Empreinte et procédure dans le rapport Compose. Le dataset explicite a survécu à `app.delete` ; ne pas généraliser cette protection aux volumes Docker ordinaires.
- Fichiers d’authentification privés : `smb-drew.auth`, `smb-kodi.auth`, `import-drew.auth`, `import-kodi.auth`, sous `.local/truenas-vm/`. Identifiants d’import aussi dans `import-test-credentials.json`. Ne jamais les afficher, les copier dans une note ou les ajouter à Git.
- Compte administrateur configuré par l’utilisateur. Ne pas demander son mot de passe dans la conversation. Le helper privé `console-run.py` nécessite un shell Linux déjà ouvert ; relire le menu de console avant de choisir son numéro, puis refermer le shell après usage.
- Snapshots et données du laboratoire, archives privées et dépôt local reposent sur Fedora. Leur présence ne démontre pas une sauvegarde hors de cet hôte. Les fichiers privés sont exclus de Git, donc un clone seul ne recrée pas intégralement le laboratoire.

## NAS réel : observations conservées, pas de nouveau contrôle

L’[inventaire du 12 octobre](omv-inventory-2026-10-12.md) reste la référence, avec ses limites. OMV `6.9.16-1`, Debian 11, OpenZFS `2.0.7-pve1`. Un dataset racine `nas`, monté `/nas` ; `media` et `config` sont des répertoires. Drew UID 1001, Kodi UID 1002, GID principal 100. Ne pas reproduire automatiquement les anciens privilèges administrateur de Drew.

Le pool était ONLINE. Les ACL complètes, les fonctionnalités ZFS exactes et un inventaire matériel récent ne sont pas couverts par la fixture. Elle a été créée sous ZFS 2.3.9 avec `compatibility=openzfs-2.0-linux` : cela ne prouve pas un véritable import depuis le moteur 2.0.7 ni un retour vers lui. Les noms `/dev/sdX` de l’inventaire sont temporaires ; ne jamais les traiter comme des identifiants suffisants pour installer ou effacer.

Les partages réels `media` et `config` autorisaient les invités ; `config` était même déclaré `guest=only`. Réévaluer cela avant d’y placer des secrets. Les propriétés `primarycache=metadata`, `secondarycache=all`, `recordsize=1M`, `compression=off`, `atime=off` décrivent l’existant, pas une recommandation de reconduction. Le rôle futur du SSD et les réglages de cache restent des choix séparés.

La bibliothèque Kodi de la Shield utilise SMB selon les contrôles antérieurs. Son nom de serveur `OPENMEDIAVAULT` et les chemins existants doivent être pris en compte avant de changer nom/IP/partages. La configuration Kodi vérifiée le 12 octobre ne contient pas de base MySQL/MariaDB ; préserver néanmoins la base SQLite locale, les paramètres et les chemins du lecteur. Les accès Windows/Shield à TrueNAS et les performances matérielles ne sont pas testés.

La copie média USB du 7 octobre est annoncée `TERMINE ET VERIFIE` par son statut et un marqueur existe. L’inventaire n’a ni recalculé ses empreintes ni effectué une restauration. L’archive privée de configuration OMV existe également ; ni l’une ni l’autre ne suffit à affirmer aujourd’hui une récupération complète. Destination, actualité, couverture et possibilité de relire les sauvegardes sont à établir avant la bascule.

L’accès privilégié temporaire au collecteur OMV a été installé par l’utilisateur avec expiration après 48 heures ; la règle sudo demeure après expiration. Voir [sa portée et son retrait](temporary-inventory-access.md). Son existence ne donne pas une autorisation générale d’agir sur le NAS ; ne pas le renouveler ou le retirer sans demande applicable.

## Suite utile : préparer une bascule récupérable

**Prochain travail proposé, non exécuté :** rédiger le plan de migration concret en commençant par la couverture des sauvegardes et le choix du disque système. Réutiliser les preuves présentes ; ne pas recommencer les essais déjà concluants par défaut.

1. Définir ce qui doit absolument survivre, où se trouve sa copie indépendante et comment la vérifier : fichiers personnels/médias, configuration utile, secrets retenus, données des applications conservées, paramètres et base Kodi. Faire apparaître les manques avant toute intervention destructive.
2. Compléter, dans un périmètre explicitement autorisé, les seules informations nécessaires du matériel et du pool réel : identités stables des disques système/données/cache, état, fonctionnalités, éventuel chiffrement et clés, ACL et UID/GID. Préparer l’import sans upgrade des fonctionnalités ZFS ni réécriture récursive des permissions par défaut.
3. Choisir la version TrueNAS à installer, le support système, la fenêtre d’arrêt et le retour arrière. Préserver un moyen de relancer l’ancien système et les sauvegardes ; ne pas supposer qu’un pool modifié sous TrueNAS redeviendra utilisable sous OMV. La VM a testé 25.10.7, pas toutes les versions futures.
4. Préparer réseau, comptes, noms de partages et chemins compatibles avec les clients, puis les critères de réception : fichiers lisibles, Drew en modification, Kodi en lecture, refus anonymes, lecture réelle Windows/Shield, état du pool et services retenus.
5. Décrire la reconstruction et les sauvegardes récurrentes : configuration TrueNAS exportée avec son secret seed dans un stockage privé protégé, recettes Git récupérables hors NAS, données applicatives sauvegardées avec une méthode cohérente. La réinstallation/reprise complète et la perte physique d’un disque restent non testées ; décider si une répétition ciblée apporte quelque chose avant la bascule.

Ce plan devra être présenté avant installation/import sur le vrai matériel. Aucune date, aucun effacement, aucune modification réseau ou migration de production ne découle de cette note.

### Services : garder le périmètre choisi

Le [suivi des usages](omv-compose-recovery.md) conserve les choix : Portainer, MariaDB historique, phpMyAdmin, Plex, Kodi headless et ancien GPhotoSync ne sont pas retenus pour le socle. Cela n’autorise aucune suppression sur le NAS actuel. La première application utile envisagée est qBittorrent avec VPN ; son Compose et son blocage effectif du trafic en cas de panne VPN restent à préparer dans le périmètre de `nas-downloads`, sans dupliquer ses sources ici. Redis était seulement une démonstration.

Sauvegarde Google Photos et télécommande VPN sur téléphone sont des idées ultérieures. Kubernetes reste un apprentissage séparé. Ne pas exécuter les anciens scripts globaux du dépôt, liés notamment à Ubuntu/Kubernetes/Flux, pour appliquer cette cible.

## Repères Git et discipline de reprise

- Dépôt de suivi : `/home/alacasse/projects/my-nas`, documentation dans `docs`, branche au dernier contrôle `docs/omv-compose-recovery`.
- `4e5ad3f` : récupération snapshot et Compose ; `f16fabc` : import synthétique ; `1ba6f06` : redémarrage après import et droits SMB.
- Ces résultats sont dans des commits locaux, sans push. Relire `git status` et préserver tout changement ultérieur avant d’éditer.
- Conserver les secrets hors Git. Ne jamais monter un partage du NAS ou un disque physique dans la VM. Ne pas changer l’isolation, les services/paquets/pare-feu Fedora ni contacter NAS/Shield/routeur sans autorisation pertinente pour la nouvelle étape.
- Pour les changements de code ou de configuration non triviaux, obtenir la revue indépendante prévue par les instructions. Les commits auxquels Codex contribue portent `Co-authored-by: Codex <codex@openai.com>`.
