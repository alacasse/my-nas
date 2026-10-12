# Inventaire OMV et Docker du 12 octobre 2026

Premier état de référence pour la reconstruction OMV + Compose décrite dans [le plan de récupération](omv-compose-recovery.md). Relevés SSH en lecture seule le 12 octobre 2026, vers 19 h 31–34 UTC, complétés par le collecteur privilégié à partir de 19 h 46 UTC (15 h 46 à Montréal). L'utilisateur a installé l'accès temporaire ; les collectes n'ont modifié aucun service, conteneur, paquet ni réglage de stockage.

Les observations privilégiées actuelles sont conservées dans [le relevé JSON filtré](inventory/omv-docker-2026-10-12.json), avec son horodatage précis. Elles remplacent les métadonnées Docker historiques du 7 octobre utilisées dans la première version de cette note. Aucun contenu média, secret, environnement de conteneur, numéro de série ou export brut n'est ajouté au dépôt.

## Système observé

| Élément | Valeur |
| --- | --- |
| OS | Debian GNU/Linux 11, bullseye |
| Noyau | `5.4.203-1-pve` |
| OMV | `6.9.16-1` |
| OMV Extras | `6.3.6` |
| Plugin OMV ZFS | `6.0.14` |
| ZFS userspace | `2.0.7-pve1` |
| Docker CE | `5:29.1.4-1~debian.11~bullseye` |
| Compose historique | `docker-compose 1.28.4`, build `cabd5cfb` |
| Plugin Compose | `docker compose` indisponible ; paquet `docker-compose-plugin` non installé |

Le binaire Compose historique est accessible avec `/usr/local/bin` dans le PATH, bien qu'aucun paquet Debian `docker-compose` ne soit installé. Ces versions décrivent l'existant ; les versions cibles de la reconstruction restent à choisir.

Docker, Samba et SSH sont `active/running` et activés au démarrage. NFS est `active/exited` et activé au démarrage. `nas-files-backup.service` est inactif.

## Stockage observé

Un dataset apparaît dans `zfs list` : `nas`, monté sur `/nas`, avec `1.43T` utilisés et `6.37T` disponibles selon ZFS. `zpool list` rapporte le pool `ONLINE`, taille `10.9T`, allocation `1.97T`, libre `8.94T`. Ces deux vues comptabilisent différemment l'espace et ne doivent pas être assimilées.

| Propriété de `nas` | Valeur | Source ZFS |
| --- | --- | --- |
| `primarycache` | `metadata` | locale |
| `secondarycache` | `all` | locale |
| `recordsize` | `1M` | locale |
| `compression` | `off` | défaut |
| `atime` | `off` | locale |
| `mountpoint` | `/nas` | défaut |

La racine `/` est sur ext4, actuellement `/dev/sdb2`. Le disque USB de sauvegarde est monté en lecture/écriture sur `/mnt/backup-inspection`, actuellement `/dev/sdg2`, type `fuseblk`. Les noms `/dev/sdX` sont des observations temporaires, jamais des identifiants suffisants pour une restauration ou un formatage.

La topologie RAIDZ1 et le rôle du SSD L2ARC ont été étudiés précédemment ; ce relevé ne refait ni l'inspection SMART ni l'inventaire des disques physiques. L'affectation future du SSD et `primarycache=all` restent des décisions séparées.

## Réseau et partages observés

- Interface du LAN : `eno4`, IPv4 `192.168.50.151/24`.
- Route par défaut : `192.168.50.1` via `eno4`.
- DNS amont de `eno4` : `192.168.50.124`, vérifié avec `resolvectl dns eno4`. `/etc/resolv.conf` référence le relais local `127.0.0.53`.
- Pont Docker : `docker0`, `172.17.0.1/16`.

| Partage SMB | Chemin | Invités autorisés | Lecture seule | Visible |
| --- | --- | --- | --- | --- |
| `media` | `/nas/media/` | oui | non | oui |
| `config` | `/nas/config/` | oui | non | oui |

Les deux partages ont `create mask=0664` et `directory mask=0775`. Il s'agit de paramètres Samba observés ; les ACL complètes et les droits effectifs depuis les clients n'ont pas été contrôlés. L'accès invité et les permissions existantes doivent être réévalués avant d'être reproduits.

La configuration interne OMV précise `guest=allow` pour `media` et `guest=only` pour `config`, tous deux avec `readonly=0`. Le service SMB utilise `WORKGROUP` et un protocole minimal `SMB2`. Les cinq dossiers partagés déclarés dans OMV sont `media`, `config`, `movies`, `tv` et `music`, tous sur `/nas`. Le dossier `music` correspond à `/nas/media/music/` ; sa déclaration ne signifie pas qu'un partage réseau distinct est actif.

| Export NFS | Source montée | Clients autorisés | Options relevées hors identifiant d'export |
| --- | --- | --- | --- |
| `/export/movies` | `/nas/media/movies` | `192.168.50.0/24` | `ro,subtree_check,insecure,crossmnt` |
| `/export/tv` | `/nas/media/tv` | `192.168.50.0/24` | `ro,subtree_check,insecure,crossmnt` |
| `/export` | racine NFS | `192.168.50.0/24` | `ro,fsid=0,root_squash,no_subtree_check` |

Les bind mounts locaux des deux répertoires sont en lecture/écriture, alors que leurs exports NFS sont en lecture seule. La présence de SMB et NFS sur le serveur ne prouve pas le protocole actuellement utilisé par Kodi ; aucun contrôle du client Shield n'a été réalisé ici.

OMV déclare les versions NFS `3,4,4.1,4.2` et le service SSH activé sur le port 22.

## Identités et permissions observées

| Compte | UID | GID principal | Groupes supplémentaires relevés |
| --- | --- | --- | --- |
| `nvidia` | 1000 | 100 (`users`) | `users` |
| `drew` | 1001 | 100 (`users`) | `root`, `sudo`, `users`, `openmediavault-admin`, `ssh-access`, `drew` |
| `kodi` | 1002 | 100 (`users`) | `users` |

Ces identités servent à interpréter les propriétaires des fichiers. Leur présence ne décide pas de leur maintien, ni de celui des privilèges actuels. Le compte système `wsdd` existe également ; sa recréation relève du paquet qui l'installe.

| Chemin | Mode Unix | UID:GID |
| --- | --- | --- |
| `/nas` | `0755` | `0:0` |
| `/nas/media` | `2777` | `0:100` |
| `/nas/config` | `2777` | `100:100` |
| `/export/movies` | `2777` | `0:100` |
| `/export/tv` | `2775` | `1001:100` |
| `/var/lib/docker` | `0710` | `0:0` |

## Docker observé avec le collecteur privilégié

Le compte SSH n'a toujours pas d'accès direct au socket Docker. La commande sudo limitée au collecteur a toutefois réussi et fournit maintenant les métadonnées des six conteneurs, sans troncature. Trois sont actifs et trois sont arrêtés. Les ports TCP 3306, 8000, 8095 et 9000 ont aussi été observés en écoute sur toutes les adresses IPv4/IPv6 lors du relevé initial.

Le tableau suivant provient du relevé privilégié actuel. Les variables d'environnement, commandes et labels ne sont pas repris. Tous les montages listés sont en lecture/écriture.

| Conteneur | Image déclarée | État au 12 octobre | Montage hôte → conteneur |
| --- | --- | --- | --- |
| `MariaDB` | `lscr.io/linuxserver/mariadb:latest` | running | `/nas/config/mariadb` → `/config` |
| `PhpMyAdmin` | `phpmyadmin/phpmyadmin:latest` | running | `/nas/config/phpmyadmin/config` → `/etc/phpmyadmin/config.user.inc.php` |
| `portainer` | `portainer/portainer-ce` | running | volume `portainer_data` sous `/var/lib/docker/volumes/portainer_data/_data` → `/data` ; `/var/run/docker.sock` → `/var/run/docker.sock` |
| `Plex` | `lscr.io/linuxserver/plex:latest` | exited | `/nas/config/plex` → `/config` ; `/nas/media/movies` → `/movies` ; `/nas/media/music` → `/music` ; `/nas/media/tv` → `/tv` |
| `Kodi` | `linuxserver/kodi-headless:latest` | exited | `/nas/config/kodi` → `/config/.kodi` |
| `GPhotoSync` | `gilesknap/gphotos-sync:latest` | exited | `/nas/config/gsync` → `/config` ; `/nas/media/photos/gsync` → `/storage` |

Les liaisons de ports configurées sont MariaDB 3306→3306, PhpMyAdmin 8095→80, Portainer 8000→8000 et 9000→9000. Le conteneur Kodi arrêté a aussi 8080→8080 et 9090→9090 configurés ; cela ne signifie pas que ces ports sont actuellement en écoute.

Tous les conteneurs ont la politique `unless-stopped`, `privileged=false`, `readonly_rootfs=false` et un champ utilisateur Docker vide. Plex utilise le réseau `host` ; les cinq autres le mode `bridge`. Ces champs ne constituent pas un inventaire complet des droits internes ou des connexions réseau.

Les identifiants SHA-256 des images locales sont enregistrés dans le JSON. Les références déclarées restent mutables (`latest` ou tag absent) ; les digests de registre utilisables pour récupérer les mêmes images n'ont pas été collectés. Les dépendances, paramètres applicatifs non secrets, réseaux complets et données nécessaires restent à préciser pour chaque service retenu. Aucun fichier Compose exécutable n'est déduit de cet inventaire incomplet.

Portainer est exclu de la cible, mais son processus est toujours présent sur le NAS : rien n'a été désinstallé. Les anciens conteneurs documentés ici ne sont pas automatiquement retenus pour la reconstruction. Le service de téléchargement prévu dans `nas-downloads` reste un projet distinct ; cet inventaire ne prouve aucun déploiement de cette cible.

## Sauvegardes et limites de récupération

Le fichier `/var/lib/nas-files-backup/status` indique : `2026-10-08T02:19:37-04:00 TERMINE ET VERIFIE`, pour la copie média du 7 octobre sur le disque USB. Le collecteur privilégié confirme maintenant la présence de `/mnt/backup-inspection/nas-files-2026-10-07/VERIFIED.txt`. Aucun parcours, recalcul d'empreintes, lecture du contenu de ce marqueur ou test de restauration des médias n'a été effectué. Le statut et le marqueur étayent le résultat annoncé par le script, sans constituer une nouvelle vérification du contenu sauvegardé.

L'archive privée de configuration du 7 octobre est lisible localement hors du dépôt. Elle permet l'extraction des métadonnées historiques ci-dessus. Sa présence ne garantit pas une sauvegarde complète des données applicatives ou des secrets, et son empreinte n'a pas été recalculée ici.

Les timers système ont été listés. Le sélecteur de tâches crontab du collecteur n'a retourné aucune entrée OMV ; les autres mécanismes de planification et les crontabs système/utilisateur n'ont pas été inventoriés intégralement. La présence d'une ancienne copie terminée ne démontre pas une sauvegarde récurrente.

## Méthode reproductible

Premier relevé par SSH avec le compte existant, sans `sudo`, installation ni écriture distante. Les commandes exécutées comprennent :

```text
dpkg-query -W -f='${Package}\t${Version}\t${db:Status-Status}\n' openmediavault* docker-ce docker-compose docker-compose-plugin zfsutils-linux
uname -r
docker compose version
docker-compose --version
docker ps -a --format '{{.Names}}\t{{.Image}}\t{{.State}}'
zpool list -H -o name,size,alloc,free,health
zfs list -H -o name,mountpoint,used,available
zfs get -H -o name,property,value,source primarycache,secondarycache,recordsize,compression,atime,mountpoint nas
testparm -s --section-name=media --parameter-name=path
resolvectl dns eno4
systemctl show docker.service -p ActiveState -p SubState -p UnitFileState
systemctl list-timers --all --no-pager --no-legend
```

`testparm` a été répété pour les six paramètres du tableau SMB et les deux partages ; `systemctl show` pour Docker, Samba, NFS, SSH et le service de copie. Les montages ont été sélectionnés dans `/proc/self/mountinfo`, les comptes via `pwd`/`grp`, les modes via `stat`, les exports via `/etc/exports`. Seuls les champs pertinents ont été conservés dans cette note.

Après activation manuelle de [l'accès limité](temporary-inventory-access.md), deux appels à `sudo -n /usr/local/libexec/nas-readonly-inventory/collect` ont confirmé le fonctionnement puis produit le JSON enregistré. Le collecteur lit des champs OMV autorisés, utilise un format Docker fixe et vérifie uniquement la présence du marqueur de sauvegarde. Aucun shell root général n'a été utilisé par l'agent.

## Prochaine étape limitée

Le socle d'inventaire OMV et Docker est maintenant établi. Avant de déployer des secrets applicatifs, réévaluer le partage `config` accessible aux invités et ses permissions. Préserver les chemins et UID/GID utiles, sans reproduire automatiquement les anciens privilèges.

Ensuite, retenir un premier service souhaité, définir sa configuration Compose, ses données et sa sauvegarde, puis préparer une restauration isolée. La suppression des anciens services et toute intervention sur le NAS restent des opérations distinctes. Ce dépôt contient désormais un état de référence partiel, pas encore un système de reconstruction validé.
