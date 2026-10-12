# Essai des droits SMB dans TrueNAS

Essai autorisé et réalisé le 12 octobre 2026 dans la VM locale TrueNAS 25.10.7. Aucun accès ni changement sur le NAS actuel, Windows ou la Shield. Les fichiers utilisés sont de petits textes fictifs.

## Résultat

Les 29 opérations SMB exécutées depuis Fedora vers `127.0.0.1:18445` ont donné le résultat attendu. Les contenus téléchargés ont aussi été comparés aux originaux.

| Identité | Lecture et navigation | Création et modification | Renommage et suppression |
| --- | --- | --- | --- |
| `drew` | Réussies | Réussies | Réussis |
| `kodi` | Réussies, y compris dans un sous-dossier | Refusées avec `NT_STATUS_ACCESS_DENIED` | Refusés avec `NT_STATUS_ACCESS_DENIED` |
| Anonyme | Accès au partage refusé | Non testé séparément | Non testé séparément |

Les huit tentatives interdites de Kodi portaient sur : création à la racine du partage, création dans le dossier de test, écrasement d'un fichier existant, création dans un sous-dossier, création d'un répertoire, renommage, suppression d'un fichier et suppression d'un répertoire vide. La lecture suivante a confirmé que le fichier visé était intact.

Les fichiers de démonstration restent dans `media/essai-20261012-212157/`, notamment `lecture.txt` et `sous-dossier/lecture.txt`.

## Configuration appliquée

- Pool `trial`, RAIDZ1 sur les quatre disques virtuels de 16 Gio (`vdb` à `vde`). Le disque de démarrage `vda` n'a pas été utilisé. Pool relu `ONLINE`.
- Dataset `trial/media`, monté dans `/mnt/trial/media`, avec ACL NFSv4, mode `RESTRICTED` et propriétaire `root`.
- Partage SMB `media`, activé, pointant vers ce dataset. Service `cifs` démarré et activé au démarrage de la VM.
- Comptes SMB `drew` (UID 3000) et `kodi` (UID 3001), chacun avec son groupe principal créé automatiquement. Aucun rôle d'administration TrueNAS, aucun sudo, shell `nologin` et authentification SSH par mot de passe désactivée.
- Aucun groupe commun `media` n'a été créé : cet essai utilise deux droits nominatifs pour rendre la différence entre comptes explicite.

ACL du dataset, héritée par les fichiers et sous-dossiers :

| Entrée | Permission |
| --- | --- |
| Propriétaire `root` (`owner@`) | `FULL_CONTROL` |
| Utilisateur `drew` | `MODIFY` |
| Utilisateur `kodi` | `READ` |

Le partage lui-même n'est pas globalement en lecture seule (`readonly=false`), sinon `drew` ne pourrait pas écrire. La distinction entre les deux comptes est appliquée par l'ACL du dataset. Aucun droit d'écriture n'est accordé au groupe automatique `builtin_users`. Les ACL héritées ont été vérifiées par les opérations réelles sur les fichiers créés par `drew`.

## Accès depuis Fedora

Dans la barre d'adresse du gestionnaire de fichiers :

```text
smb://127.0.0.1:18445/media
```

Utiliser `drew` ou `kodi`. Leurs mots de passe aléatoires sont propres à la VM et disponibles uniquement dans le fichier local privé `.local/truenas-vm/smb-test-credentials.json` (permissions 0600, dossier 0700, exclu de Git). Aucun mot de passe du NAS ou de l'administrateur TrueNAS n'a été réutilisé. Ne pas copier ces identifiants dans Git ou dans une conversation.

Le gestionnaire de fichiers peut conserver une session SMB entre deux connexions : déconnecter le partage avant de changer de compte. Les tests automatisés ont utilisé un nouveau processus `smbclient` pour chaque opération afin de ne pas mélanger les identités.

Exemples de vérification sans mot de passe dans la ligne de commande, depuis la racine du dépôt :

```bash
smbclient //127.0.0.1/media -I 127.0.0.1 -p 18445 \
  -A .local/truenas-vm/smb-drew.auth -c 'ls'

smbclient //127.0.0.1/media -I 127.0.0.1 -p 18445 \
  -A .local/truenas-vm/smb-kodi.auth -c 'ls'
```

Les deux fichiers d'authentification sont également privés et exclus de Git. La création des comptes et des ACL a utilisé l'API TrueNAS via `midclt`, depuis la console série de cette VM ; le shell de maintenance a ensuite été refermé.

## Isolation et persistance

Le lanceur conserve `restrict=on`, IPv6 désactivé et ajoute uniquement `127.0.0.1:18445` vers le port 445 invité. La même redirection a été ajoutée à chaud par QMP ; aucun redémarrage n'a été nécessaire. `ss` confirme l'écoute locale exclusive. Aucun pont réseau, règle de pare-feu hôte ou partage du NAS n'a été modifié.

Les comptes, le pool et le partage sont enregistrés sur les disques de la VM ; la redirection figure dans le lanceur pour les prochains démarrages. La persistance après redémarrage n'a pas été retestée pendant cet essai initial. Lors de l’[essai d’import suivant](truenas-import-trial.md), la VM a été redémarrée et le fichier récupéré depuis le snapshot a été relu par Kodi avec une empreinte identique. Les sept tests du lanceur passent et une revue indépendante des modifications et de la procédure a été effectuée.

## Preuves et limites

- [Configuration effective filtrée](inventory/truenas-vm-smb-state-2026-10-12.json).
- [Résultats des 29 opérations SMB](inventory/truenas-vm-smb-tests-2026-10-12.json).
- [Démarrage, arrêt et périmètre de la VM](truenas-vm-trial.md).

Cet essai valide les droits SMB des deux comptes avec le client Fedora installé. Il ne valide pas encore la connexion depuis Windows ou la Shield, la lecture vidéo dans Kodi, les performances du NAS ni une restauration après panne. La récupération ciblée et ses droits sont désormais validés dans [l’essai snapshot](truenas-snapshot-trial.md). Les anciens partages et comptes OMV restent inchangés.

Les recettes non secrètes et résultats sont suivis dans Git. Cela ne remplace pas une sauvegarde des disques virtuels, des données ou un export privé de configuration TrueNAS.

Références : [API des ACL](https://api.truenas.com/v25.10/api_methods_filesystem.setacl.html), [création d'utilisateurs](https://api.truenas.com/v25.10/api_methods_user.create.html), [création de partages SMB](https://api.truenas.com/v25.10/api_methods_sharing.smb.create.html).
