# Essai d'import d'un pool ZFS synthétique dans TrueNAS

Essai du 12 octobre 2026 dans la VM locale TrueNAS 25.10.7. Le pool jetable `nas`, GUID `3300004347723734437`, a été importé par l'API ; son sous-répertoire `media` est partagé en SMB sans déplacement de fichiers ni création d'un dataset enfant. Les 11 entrées originales conservent contenu, UID/GID, modes, ACL POSIX simples et attributs étendus. Après réglage de l'ACL du partage, les 24 opérations SMB réussissent selon les attentes : Drew peut modifier, Kodi peut lire, l'accès anonyme est refusé.

Le NAS réel, la Shield et le routeur n'ont pas été contactés pendant cet essai. Aucun service Fedora n'a été reconfiguré. Les résultats portent exclusivement sur des images privées et des fichiers fictifs ; ils n'autorisent ni ne démontrent une migration du pool réel.

Preuves : [état avant/après import](inventory/truenas-vm-import-state-2026-10-12.json), [contrôles SMB](inventory/truenas-vm-import-smb-tests-2026-10-12.json), [isolation et disques attachés](inventory/truenas-vm-import-isolation-2026-10-12.json). Le [lanceur](../scripts/truenas-vm.py) et la [recette de fixture](../scripts/truenas-import-fixture.py) sont conservés dans le dépôt.

## Ce que la fixture reproduit

Quatre nouveaux QCOW2 de 4 Gio, `import-1.qcow2` à `import-4.qcow2`, portent les serials `import-trial-1` à `import-trial-4`. Ils s'ajoutent aux cinq disques de la VM initiale. La fixture reproduit un RAIDZ1, un seul dataset racine `nas`, et les répertoires `media`, `movies`, `tv`, `music`, `config`. Les UID 1001/1002, GID 100 et modes des chemins connus viennent de l'[inventaire existant](omv-inventory-2026-10-12.md). Les fichiers, leurs droits détaillés, leurs ACL simples et le xattr de démonstration sont synthétiques : aucune donnée du NAS n'a été copiée.

Le pool a été créé et exporté avec `zpool` **dans l'invité**, à l'extérieur de la gestion du middleware, puis découvert et importé via l'API TrueNAS. Le script exige la version exacte, les pools attendus, neuf identités/tailles précises, quatre périphériques vierges sans partitions ni signatures, et l'absence de rapport/mountpoint préexistant. La création n'utilise pas `-f`. Le transport de console utilisé est le helper local privé préexistant `.local/truenas-vm/console-run.py` ; aucun accès au stockage physique de Fedora n'est attaché à la VM.

La création utilise ZFS **2.3.9**, avec `compatibility=openzfs-2.0-linux`. Ce profil limite les fonctionnalités du pool ; il ne transforme pas cette création en une création par OMV/OpenZFS 2.0.7. Un véritable import depuis cette ancienne version et un retour vers elle restent à prouver.

## Import observé

Ces commandes ont été exécutées dans la console de cette VM, après création/export de la fixture. Elles décrivent l'opération terminée ; ne pas les relancer sur le pool désormais importé.

```bash
midclt call -j pool.import_find
midclt call -j pool.import_pool '{"guid":"3300004347723734437"}'
```

La découverte annonce `nas` ONLINE ; l'import renvoie `true`, inscrit le pool dans le middleware et crée une tâche de scrub activée. Le pool `trial` et son snapshot `trial/media@recovery-20261012` restent présents.

| Élément | Avant import | Après import |
| --- | --- | --- |
| Mountpoint effectif | `/mnt/import-fixture/nas` | `/mnt/nas` |
| `aclinherit` | `restricted`, valeur par défaut | `discard`, valeur locale |
| `acltype` | POSIX | POSIX |
| 11 entrées originales | Empreintes et métadonnées enregistrées | Identiques |
| Dataset enfant `nas/media` | Absent | Absent |
| Partage `import-media` | Absent | `/mnt/nas/media`, activé, `readonly=false` |

Le mountpoint initial inclut l'`altroot` de staging `/mnt/import-fixture` ; sans ce staging, le nom normal aurait été `/nas`. L'import le rend accessible sous `/mnt/nas`. Les autres propriétés relevées restent identiques. L'import a donc préservé les fichiers tout en modifiant une propriété ZFS : ce n'est pas une opération strictement sans écriture.

La recommandation TrueNAS de partager un dataset enfant demeure utile pour administrer quotas, snapshots et droits séparément. Elle n'empêche pas techniquement ce partage de sous-répertoire dans le cas testé. Aucun déplacement de médias n'a été nécessaire, et l'import n'a pas réorganisé les répertoires automatiquement.

## UID historiques et droits SMB

Les comptes de la démonstration précédente, `drew` UID 3000 et `kodi` UID 3001, sont inchangés. Deux comptes de laboratoire supplémentaires, `import-drew` UID 1001 et `import-kodi` UID 1002, utilisent le GID 100 afin de reproduire les identités numériques historiques. Tous sont sans rôle administrateur ; les nouveaux comptes utilisent un shell `nologin`.

Avant l'ACL du partage, quatre contrôles établissent la différence : `drew` UID 3000 ne peut pas lire le fichier privé `0600` appartenant à 1001, tandis que `import-drew` le peut ; `import-kodi` peut créer puis supprimer un fichier dans le répertoire `2777`. Le nom de connexion seul ne restaure donc pas une identité numérique, et les droits locaux larges ne rendent pas Kodi lecteur seulement.

Le réglage appliqué au partage était :

```bash
midclt call sharing.smb.setacl '{"share_name":"import-media","share_acl":[{"ae_perm":"CHANGE","ae_type":"ALLOWED","ae_who_id":{"id_type":"USER","id":1001}},{"ae_perm":"READ","ae_type":"ALLOWED","ae_who_id":{"id_type":"USER","id":1002}}]}'
```

Les 24 opérations postérieures testent lecture/listage des fichiers, création, écrasement, renommage et suppression pour Drew ; lecture pour Kodi et refus de ses mutations, y compris dans les sous-répertoires ; refus anonyme. Toutes passent via `127.0.0.1:18445`. Les 11 entrées originales sont encore inchangées après ces opérations.

Cette ACL filtre **le partage SMB**. Les modes locaux restent larges sur plusieurs répertoires ; elle ne protège pas ces chemins contre un accès local ou un autre protocole. Inversement, elle ne donne pas à Kodi accès aux fichiers privés `0600` : les droits des fichiers continuent de s'appliquer.

Les nouveaux secrets restent dans `.local/truenas-vm/import-test-credentials.json`, `import-drew.auth` et `import-kodi.auth`, fichiers privés `0600` exclus de Git. Le rapport public ne contient aucune valeur d'identifiant secret.

## Limites et reprise

La VM reste active avec neuf disques et les pools `trial` et `nas` ONLINE. Le pool synthétique et les preuves sont conservés pour inspection. La prochaine vérification utile est sa persistance après redémarrage, puis la relecture et la matrice des droits SMB. Ce redémarrage n'a pas encore été réalisé après l'import.

Si la VM est arrêtée, la reprendre depuis la racine du dépôt avec `python3 scripts/truenas-vm.py start --import-trial` : le démarrage standard attache seulement cinq disques et ne présente pas les quatre disques du pool `nas`. Ne pas relancer la recette `--create` : les gardes refusent l'état désormais existant et aucune réinitialisation n'est attendue.

La consultation peut commencer dans l'interface locale, ou dans la console avec `midclt call pool.query`, `midclt call sharing.smb.query` et `midclt call sharing.smb.getacl '"import-media"'`. Utiliser les fichiers d'authentification privés pour les lectures SMB, sans afficher leur contenu. Une nouvelle création doit faire l'objet d'un autre scénario explicite ; conserver les images actuelles.

Non validés : vrai pool OMV 2.0.7, ACL complexes du NAS, gros volumes, snapshots importés, panne/réinstallation, retour à l'ancien ZFS, NFS, Windows/Shield et services applicatifs sur ce pool. Aucun upgrade ZFS ni import de production n'est proposé par cette note.

Références : API [découverte](https://api.truenas.com/v25.10/api_methods_pool.import_find.html), [import](https://api.truenas.com/v25.10/api_methods_pool.import_pool.html), [ACL du partage](https://api.truenas.com/v25.10/api_methods_sharing.smb.setacl.html). Le site API v25.10 affiche actuellement la documentation v25.10.5 ; les détails d'implémentation sont confrontés au tag exact 25.10.7 : [import_pool.py](https://raw.githubusercontent.com/truenas/middleware/TS-25.10.7/src/middlewared/middlewared/plugins/pool_/import_pool.py) et [validation SMB dans smb.py](https://raw.githubusercontent.com/truenas/middleware/TS-25.10.7/src/middlewared/middlewared/plugins/smb.py).

## Validation du dépôt

Les 13 tests du lanceur passent avec `PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s scripts/tests -p test_truenas_vm.py`. Une revue indépendante du diff, des gardes de création et de la cohérence des preuves ne relève aucun problème bloquant. La réexécution de la recette de création dans l’état final a été refusée avant écriture, car le pool `nas` est déjà géré.
