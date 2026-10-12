# Essai de récupération ciblée depuis un snapshot TrueNAS

Essai réalisé le 12 octobre 2026 dans la VM locale TrueNAS 25.10.7, sur des textes fictifs du dataset `trial/media`. Aucun accès ni changement sur le NAS actuel, Windows ou la Shield. Aucune migration n'est décidée.

## Résultat

Le fichier `snapshot-recovery-20261012/original.txt`, créé avant le snapshot `trial/media@recovery-20261012`, a été supprimé par `drew` via SMB. Une lecture SMB a confirmé son absence avec `NT_STATUS_OBJECT_NAME_NOT_FOUND`.

Son contenu a ensuite été récupéré depuis `.zfs/snapshot/recovery-20261012/`, par la console de maintenance de la VM. L'ACL NFSv4 et les UID/GID enregistrés avant suppression ont été réappliqués avec `filesystem.setacl`. La comparaison finale confirme l'identité du contenu et de l'ACL, y compris UID 3000 et GID 0.

Les 11 contrôles SMB ont réussi : suppression et absence initiales, lectures après récupération par les deux comptes, refus d'écrasement, suppression et création par `kodi`, puis création, renommage et suppression par `drew`. La lecture finale confirme encore le contenu original. Les deux fichiers de la démonstration SMB précédente sont inchangés et `apres-snapshot.txt`, créé après le snapshot, est conservé. La récupération n'a donc pas nécessité de revenir en arrière sur tout le dataset.

Preuve : [résultats et comparaisons](inventory/truenas-vm-snapshot-tests-2026-10-12.json). SHA-256 du fichier récupéré :

```text
a490782f4e75b01d78f375b774d2a8184364987dde7073bd8fbd30369d7eac37
```

## Procédure reproduite

Ces commandes s'exécutent dans le shell de maintenance de cette VM. Elles visent exclusivement ce fichier fictif. Pour un nouvel essai, choisir un nouveau dossier et un nouveau nom de snapshot afin de conserver les preuves existantes.

1. Créer `original.txt` via SMB avec `drew`, puis enregistrer ses droits avant suppression dans la console :

   ```bash
   midclt call filesystem.getacl \
     /mnt/trial/media/snapshot-recovery-20261012/original.txt \
     > /tmp/snapshot-original-acl.json
   ```

2. Créer le snapshot après le fichier original, avec l'API :

   ```bash
   midclt call pool.snapshot.create \
     '{"dataset":"trial/media","name":"recovery-20261012"}'
   ```

3. Créer un fichier distinct après le snapshot. Supprimer uniquement `original.txt` via SMB avec `drew`, puis vérifier que sa lecture renvoie `NT_STATUS_OBJECT_NAME_NOT_FOUND`.

4. Copier le contenu sans écraser un fichier existant, puis réappliquer l'ACL enregistrée. Dans la console, exécuter ce Python :

   ```python
   import json
   import pathlib
   import subprocess

   root = pathlib.Path('/mnt/trial/media')
   relative = pathlib.Path('snapshot-recovery-20261012/original.txt')
   source = root / '.zfs/snapshot/recovery-20261012' / relative
   destination = root / relative
   acl = json.loads(pathlib.Path('/tmp/snapshot-original-acl.json').read_text())

   assert not destination.exists() and not destination.is_symlink()
   with destination.open('xb') as output:
       output.write(source.read_bytes())

   payload = {
       'path': str(destination),
       'uid': acl['uid'],
       'gid': acl['gid'],
       'dacl': acl['acl'],
       'nfs41_flags': acl['aclflags'],
       'options': {'recursive': False},
   }
   subprocess.run(
       ['midclt', 'call', '-j', 'filesystem.setacl', json.dumps(payload)],
       check=True, capture_output=True, text=True,
   )
   restored_acl = json.loads(subprocess.check_output(
       ['midclt', 'call', 'filesystem.getacl', json.dumps(str(destination))],
       text=True,
   ))
   assert source.read_bytes() == destination.read_bytes()
   assert all(acl[key] == restored_acl[key]
              for key in ['uid', 'gid', 'acl', 'acltype', 'aclflags'])
   ```

5. Relire le fichier via SMB avec `drew` et `kodi` et comparer son contenu. Vérifier que `kodi` ne peut ni l'écraser ni le supprimer, que `drew` peut toujours créer, renommer et supprimer un autre fichier, et que le fichier créé après le snapshot ainsi que les autres démonstrations restent intacts. Refermer ensuite le shell de maintenance.

L'essai automatisé utilisait le même principe, avec l'ACL et les empreintes des autres fichiers enregistrées ensemble dans `/tmp/snapshot-trial-before.json`. Les accès SMB et leurs fichiers d'authentification privés sont décrits dans [l'essai des droits SMB](truenas-smb-trial.md). Ne pas publier ces identifiants.

Pour reprendre les droits depuis le snapshot lui-même, remplacer la lecture du fichier temporaire dans le Python ci-dessus par :

```python
acl = json.loads(subprocess.check_output(
    ['midclt', 'call', 'filesystem.getacl', json.dumps(str(source))], text=True,
))
```

## Interface et premier essai

L'interface a été réellement vérifiée dans **Datasets > media > Data Protection > Manage Snapshots**, à [l'adresse locale de la VM](http://127.0.0.1:18080/ui/datasets/snapshots/trial%2Fmedia). Elle affiche les deux snapshots `avant-suppression-20261012` et `recovery-20261012`. La récupération décrite ici a été réalisée par API et console ; la récupération depuis l'interface n'a pas été testée.

Le premier snapshot et le dossier `snapshot-demo-20261012` sont conservés. Lors de ce premier essai, `cp -a` a copié le contenu et l'ACL, mais a renvoyé `Operation not permitted` lors de la préservation des permissions avec les ACL NFSv4 en mode `RESTRICTED`. Cette commande n'est donc pas retenue comme procédure de récupération. L'essai suivant utilise une création exclusive du fichier et l'API des ACL, dont les résultats ont été comparés explicitement.

## Limites et reprise

Un snapshot conserve un état antérieur sur le même pool. Dans cette VM, les données et snapshots dépendent aussi du même hôte Fedora. Il permet de récupérer une suppression comme celle testée, mais ne remplace pas une sauvegarde indépendante : une perte du pool ou de l'hôte peut emporter les deux.

Cet essai porte sur un petit fichier et une ACL enregistrée avant la suppression. Il ne valide pas une restauration après panne, une récupération de gros volumes, la persistance après redémarrage ni les clients Windows et Shield. La lecture `filesystem.getacl` directement sur `/mnt/trial/media/.zfs/snapshot/recovery-20261012/snapshot-recovery-20261012/original.txt` a aussi réussi : UID 3000, GID 0 et trois entrées ACL. Une suppression imprévue peut donc reprendre les droits depuis ce snapshot, sans dépendre du fichier temporaire enregistré avant l'essai.

Les fichiers et les deux snapshots restent disponibles pour inspection. La reprise peut commencer par leur consultation dans l'interface et la relecture SMB du fichier récupéré. Une répétition doit utiliser de nouveaux noms ; ne pas relancer tel quel un scénario qui supprime le fichier conservé. Si la copie réussit mais l'application de l'ACL échoue, conserver le snapshot, examiner l'erreur et réappliquer les droits avant de déclarer la récupération terminée.

Références : [API de création des snapshots](https://api.truenas.com/v25.10/api_methods_pool.snapshot.create.html), [gestion des snapshots TrueNAS 25.10](https://www.truenas.com/docs/scale/25.10/scaletutorials/datasets/managesnapshotsscale/).
