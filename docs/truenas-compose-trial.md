# Essai Compose/Git dans TrueNAS

Réalisé le 12 octobre 2026 dans la VM locale TrueNAS 25.10.7. Aucune migration décidée et aucun accès au NAS, à la Shield ou au routeur. Redis sert uniquement de base clé-valeur fictive, sans compte externe ni données personnelles.

## Résultat mesuré

| Vérification | Résultat |
| --- | --- |
| Installation | `app.create`, `custom_app=true`, YAML du dépôt ; app `redis-trial` visible dans Apps. |
| Démarrage | État API `RUNNING`, conteneur `healthy`, réponse `PONG` depuis Fedora. |
| Donnée | Clé `truenas-trial:synthetic-note`, valeur `DONNEE FICTIVE - TrueNAS Compose Git - 2026-10-12`. |
| Redémarrage applicatif | `app.stop` puis `app.start` ; valeur identique et AOF actif, écritures `ok`. |
| Reconstruction | `app.delete` puis `app.create` avec exactement le même YAML ; nouvel identifiant de conteneur, mêmes données. |
| Contrôle négatif | Données mises de côté, app redémarrée `RUNNING` ; vérification de la valeur échoue comme attendu. |
| Restauration réelle | Archive à froid exportée sur Fedora puis retransférée ; trois fichiers AOF/RDB restaurés à empreintes identiques, valeur relue identique après démarrage. |
| Interface | Apps > redis-trial affiche Running et son bind mount. L'alerte de catalogue reste attendue. |

Preuves filtrées : [rapport JSON](inventory/truenas-vm-compose-tests-2026-10-12.json) et [isolation/disques/ports relus](inventory/truenas-vm-isolation-2026-10-12.json). La valeur récupérée a pour SHA-256 `84cef5ed583ddd02fab52a296777b97895b9cf55a7e5a191dceda4b13be67ec8`.

Ce résultat distingue trois choses : reconstruire le service depuis Git, conserver ses données lors d'une recréation, puis récupérer ces données depuis une sauvegarde. Le contrôle négatif confirme que le premier ne garantit pas les deux autres.

## Recette et stockage

- [Compose versionné](../docker/truenas-redis/compose.yaml) : Redis **7.4.11**, image officielle `redis:7.4-alpine` résolue lors de l'essai, architecture `linux/amd64`.
- Le YAML utilise l'identifiant immuable de l'image locale `sha256:f84b0c4678011602b9b98c227a4dcd5468bf8b088b02fdd4165cb7758bad8058` et `pull_policy: never`. Un cache absent fait échouer le déploiement ; il faut réimporter l'image.
- Pool Apps : `trial`, dataset interne `trial/ix-apps` géré par TrueNAS. Ne pas éditer ses fichiers générés.
- Données explicites : dataset `trial/appdata/redis-trial`, monté dans `/mnt/trial/appdata/redis-trial`, lié au `/data` du conteneur ; UID/GID `999:1000`, mode `0700` configurés par API.
- Redis utilise AOF avec `appendfsync always`. Limites : 128 Mio, 0,5 CPU ; utilisateur non root, racine du conteneur en lecture seule, aucune capacité Linux ajoutée.
- Le dossier doit exister : `create_host_path: false` empêche sa création silencieuse à un mauvais emplacement.
- Redis n'a pas d'authentification dans ce laboratoire. Ce YAML est spécifique à la VM isolée et ne doit pas être exposé au LAN ni repris tel quel en production.

Le choix du bind mount est intentionnel : dans TrueNAS 25.10.7, `app.delete` utilise Compose `down` avec suppression des volumes Docker ordinaires. `remove_ix_volumes=false` ne constitue pas une protection générale des volumes nommés. Le dataset explicite a effectivement survécu à la suppression de l'app.

## Réseau et préparation hors ligne

QEMU conserve `restrict=on,ipv6=off`. Les ports Fedora restent liés exclusivement à `127.0.0.1` : Web 18080/18443, SMB 18445, Redis 16379 et VNC 5959. Redis écoute sur l'adresse privée invitée `10.0.2.15:16379`, accessible seulement via la redirection locale. Le réseau Docker interne peut disposer d'IPv6 ; la sortie IPv6 de la VM reste désactivée dans QEMU.

Le premier `docker.update` a enregistré le pool Apps mais échoué avec `Unable to determine default interface`. L'invité n'avait pas de route par défaut. Après accord explicite de l'utilisateur, `network.configuration.update` a défini `ipv4gateway=10.0.2.2`, puis `service.start docker` a réussi. **Cette passerelle virtuelle ne retire pas le blocage QEMU** : aucun changement de `restrict`, pont, pare-feu ou service Fedora. Aucun accès Internet invité n'a été activé. Aucun test n'a sollicité le LAN.

Le téléchargement a été effectué sur Fedora avec Skopeo déjà installé, puis transféré vers la VM par SMB. L'archive image fait **39 888 384 octets** ; SHA-256 `f3b1989bc9a23995bef27071d68595f72f582299626f72d48c2ab591fdb60c44`. Digest du manifeste source : `sha256:858f009f9709ce576febc734aa78b8f6d624b82571f9ddb6bda4377c833b3499`.

**Limite de support :** le cycle de l'app et sa configuration passent par les API publiques TrueNAS. L'import hors ligne utilise `docker image load`, commande Docker documentée ; aucune API publique TrueNAS `app.image.load` n'a été trouvée. C'est une préparation technique validée dans cette VM, pas une garantie d'un workflow d'import officiellement pris en charge par TrueNAS. Aucun fichier système géré ni paquet TrueNAS n'a été modifié.

## Reprise et reconstruction

Les commandes Fedora ci-dessous partent de la racine de `my-nas`. Les commandes `midclt` et Docker suivantes s'exécutent **dans le shell de maintenance de la VM**, ouvert depuis la console locale ; aucun mot de passe administrateur ne figure dans Git ou dans les commandes. L'essai a utilisé ce client local, pas une nouvelle clé API distante.

### 1. Retrouver les ingrédients

Sur Fedora :

```bash
python3 scripts/truenas-vm.py status
docker compose -f docker/truenas-redis/compose.yaml config --quiet
# Contrôle en lecture seule de la donnée actuellement récupérée :
python3 scripts/truenas-redis-check.py
```

Si la VM est arrêtée, la démarrer avec `scripts/truenas-vm.py start --import-trial` pour l’état courant incluant le pool de l’[essai d’import](truenas-import-trial.md). Le lanceur conserve désormais la redirection Redis. Pour la VM déjà active pendant l'essai, elle a été ajoutée par QMP avec `hostfwd_add net0 tcp:127.0.0.1:16379-:16379`.

Sur une VM d'essai reconstruite, retrouver d'abord le pool, le partage et les comptes selon les [prérequis SMB](truenas-smb-trial.md). Ne jamais lancer une recréation de pool sur des disques contenant les données à récupérer. Dans la VM, vérifier les états avant les opérations :

```bash
midclt call docker.config
midclt call docker.status
midclt call pool.dataset.query '[ ["id", "=", "trial/appdata/redis-trial"] ]'
midclt call app.query
```

Seulement si ces éléments sont absents : sélectionner `trial` via `midclt call -j docker.update '{"pool":"trial","enable_image_updates":false}'`, créer `trial/appdata` puis `trial/appdata/redis-trial` via `pool.dataset.create` avec `type=FILESYSTEM, share_type=GENERIC`, puis appliquer :

```bash
midclt call -j filesystem.setperm \
  '{"path":"/mnt/trial/appdata/redis-trial","uid":999,"gid":1000,"mode":"0700"}'
```

La passerelle virtuelle autorisée est enregistrée dans la configuration de cette VM. Pour reproduire cette VM isolée seulement, son appel était `midclt call network.configuration.update '{"ipv4gateway":"10.0.2.2"}'`. Vérifier auparavant que QEMU a toujours `restrict=on,ipv6=off`. En cas d'échec d'initialisation, relire l'état avant de réessayer : le pool peut déjà être enregistré. `midclt call service.start docker` a permis de reprendre l'initialisation après correction de la route.

### 2. Retrouver l'image et transférer le YAML

Réutiliser l'archive privée existante si son empreinte correspond. Sinon, sur Fedora :

```bash
skopeo copy --override-os linux --override-arch amd64 \
  docker://docker.io/library/redis@sha256:858f009f9709ce576febc734aa78b8f6d624b82571f9ddb6bda4377c833b3499 \
  docker-archive:.local/truenas-vm/redis-trial.tar:redis:trial-20261012
sha256sum .local/truenas-vm/redis-trial.tar
```

Une archive régénérée peut avoir une empreinte de tar différente ; contrôler surtout le digest source et l'identifiant de l'image importée, puis comparer l'empreinte du transfert entre Fedora et VM. Ne pas écraser l'archive conservée sans nécessité.

Le répertoire SMB `offline-images-20261012` existe déjà. Après vérification des noms de destination :

```bash
smbclient //127.0.0.1/media -I 127.0.0.1 -p 18445 \
  -A .local/truenas-vm/smb-drew.auth \
  -c 'put .local/truenas-vm/redis-trial.tar offline-images-20261012/redis-trial.tar; put docker/truenas-redis/compose.yaml offline-images-20261012/compose.yaml'
```

Dans la VM, comparer l'empreinte transférée puis importer si l'image manque :

```bash
sha256sum /mnt/trial/media/offline-images-20261012/redis-trial.tar
docker image load --input /mnt/trial/media/offline-images-20261012/redis-trial.tar
docker image inspect redis:trial-20261012 --format '{{.Id}}'
docker compose -f /mnt/trial/media/offline-images-20261012/compose.yaml config --quiet
```

L'identifiant doit correspondre à celui du Compose. La copie de la recette utilisée pendant l'essai existe également dans `/mnt/trial/appdata/redis-compose.yaml` ; son SHA-256, égal à celui de Git, est enregistré dans le rapport. Git reste la référence.

### 3. Restaurer les données avant de créer l'app

La sauvegarde à froid testée est `.local/truenas-vm/redis-data-backup.tar` sur Fedora, **10 240 octets**, SHA-256 `d15682133dc2b7c2f86d0b8b259f83b4740a07ce2a588d8f36165beb973f4de3`. Elle a été créée après `app.stop`, en archivant tout `appendonlydir` avec `tar --numeric-owner -cpf`, puis téléchargée et retransférée par SMB sous le nom `redis-data-returned.tar`.

Elle contient les trois fichiers de persistance, pas seulement le manifeste. Pour une nouvelle sauvegarde, arrêter l'app, utiliser un nouveau nom d'archive, exporter et vérifier la copie avant de redémarrer. Pour cette petite démonstration, l'arrêt évite une archive incohérente pendant une écriture.

Pour restaurer **cette archive vérifiée**, app arrêtée ou absente, et destination `appendonlydir` absente :

```bash
# Dans la VM, après transfert explicite depuis Fedora et vérification SHA-256 :
test ! -e /mnt/trial/appdata/redis-trial/appendonlydir && \
  tar --numeric-owner -xpf /mnt/trial/media/offline-images-20261012/redis-data-returned.tar \
  -C /mnt/trial/appdata/redis-trial
```

Ne pas extraire par-dessus une instance active. Comparer les trois empreintes au rapport avant de démarrer. Pendant le contrôle négatif, les anciennes données ont été conservées dans `.retained-before-recovery`, et les données vides dans `.retained-empty-control`, **au sein du dataset Redis**. Elles n'ont pas été supprimées. Une tentative de renommage vers le dataset parent a été refusée (`Invalid cross-device link`) sans déplacement ; le rangement final reste sur le même système de fichiers.

### 4. Recréer par API et vérifier la donnée

Quand `app.query` confirme que `redis-trial` est absent, dans la VM :

```python
import json
import pathlib
import subprocess

compose = pathlib.Path('/mnt/trial/media/offline-images-20261012/compose.yaml').read_text()
payload = {'app_name': 'redis-trial', 'custom_app': True,
           'custom_compose_config_string': compose}
subprocess.run(['midclt', 'call', '-j', 'app.create', json.dumps(payload)], check=True)
```

`app.create` démarre automatiquement l'app. Attendre le résultat du job puis l'état `RUNNING` et le healthcheck ; un job terminé peut encore retourner `DEPLOYING`. Depuis Fedora :

```bash
python3 scripts/truenas-redis-check.py
```

Le contrôle exige la valeur exacte et une persistance AOF saine. Il échoue si la donnée manque. L'option `--seed` ne sert qu'à créer la donnée initiale lors d'un **nouvel essai** ; ne pas l'utiliser pour prouver une restauration. Elle refuse d'écraser une clé existante.

Pour reproduire uniquement le cycle applicatif, sans remettre les données à zéro :

```bash
# Dans la VM :
midclt call -j app.stop redis-trial
midclt call -j app.start redis-trial
# Pour reconstruire, arrêter puis supprimer seulement l'app :
midclt call -j app.stop redis-trial
midclt call -j app.delete redis-trial '{"remove_images":false,"remove_ix_volumes":false}'
# Relire app.query et les données, puis refaire app.create ci-dessus.
```

Ne pas supprimer le dataset. L'essai a comparé les empreintes de données après `app.delete`, avant recréation. Refermer le shell de maintenance après intervention.

## Évaluation et limites

**Oui, TrueNAS répond aux deux besoins dans cette VM** : récupération ciblée avec ACL, et services gérés par Apps à partir d'un Compose conservé dans Git. La reconstruction et la restauration de la donnée ont été prouvées séparément. L'interface donne accès à l'état, aux journaux, au shell et aux volumes de la Custom App.

La sauvegarde exportée est hors VM, mais reste sur le même stockage physique Fedora : elle ne prouve pas une protection contre la perte de l'hôte. Git local n'est pas non plus une copie hors machine. L'essai n'a pas réinstallé TrueNAS, restauré son export de configuration ni simulé une panne matérielle. Le redémarrage complet de la VM a ensuite été effectué pour l’[essai d’import](truenas-import-trial.md) : la donnée Redis a été relue identique, sans redéploiement manuel de l’app. L'API distante authentifiée reste à préparer ; la console locale utilisée possède des privilèges administratifs.

Avant de préparer une migration : sauvegardes indépendantes vérifiées, export privé de configuration avec secret seed, répétition d'une réinstallation/reprise, compléments à l’[import synthétique réalisé](truenas-import-trial.md) pour la compatibilité exacte du pool OMV et ses ACL réelles, puis vérifications Windows/Shield et matériel réel. Le Compose qBittorrent/VPN avec preuve de blocage du trafic en panne VPN reste un essai distinct. Le placement des données Apps, le SSD, la mémoire et les performances réelles restent à décider ou mesurer. Aucun import du pool de production ni upgrade de fonctionnalités ZFS n'est autorisé par ce rapport.

## Validation et état laissé

Les sept tests du lanceur passent, le YAML est accepté par `docker compose config` sur Fedora et dans la VM, et une revue indépendante du diff n’a trouvé aucun problème bloquant. Les résultats live ont été vérifiés par l’agent principal ; la revue indépendante a contrôlé les fichiers et preuves sans accéder aux appareils. Les fichiers privés restent ignorés par Git.

VM et `redis-trial` laissés en fonctionnement, valeur restaurée disponible, deux snapshots conservés et pages Snapshots/Apps ouvertes. Aucun redémarrage automatique Fedora ajouté. Pour terminer la séance, utiliser `python3 scripts/truenas-vm.py stop` puis confirmer `stopped`. Les archives de test restent privées ; aucune copie indépendante hors Fedora n’a été créée.

## Sources

- [Custom App et YAML TrueNAS 25.10](https://www.truenas.com/docs/scale/25.10/scaleuireference/apps/installcustomappscreens/)
- [API app.create](https://api.truenas.com/v25.10/api_methods_app.create.html), [app.delete](https://api.truenas.com/v25.10/api_methods_app.delete.html), [docker.update](https://api.truenas.com/v25.10/api_methods_docker.update.html)
- [Source de suppression Apps, tag TS-25.10.7](https://raw.githubusercontent.com/truenas/middleware/TS-25.10.7/src/middlewared/middlewared/plugins/apps/crud.py)
- [Docker image load](https://docs.docker.com/reference/cli/docker/image/load/), [politique de téléchargement Compose](https://docs.docker.com/reference/compose-file/services/#pull_policy)
- [Isolation QEMU restrict](https://www.qemu.org/docs/master/system/invocation.html), [API de configuration réseau](https://api.truenas.com/v25.10/api_methods_network.configuration.update.html)
