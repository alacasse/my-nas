# Essai local de TrueNAS

Préparation du 12 octobre 2026, autorisée pour découvrir TrueNAS avant de choisir la plateforme du NAS. Cet essai ne constitue pas une décision de migration. Le NAS actuel reste hors du périmètre.

**Essai en cours :** TrueNAS est installé et démarré. Le compte administrateur a été configuré par l'utilisateur. Un pool `trial` et un partage SMB `media` ont ensuite été créés dans la VM : [test des accès drew en lecture/écriture et Kodi en lecture seule](truenas-smb-trial.md), avec 29 opérations SMB conformes. Aucun mot de passe administrateur n'a été lu ; les comptes SMB ont leurs propres identifiants de test privés.

Les essais suivants sont terminés : [récupération ciblée depuis un snapshot](truenas-snapshot-trial.md) et [Custom App Compose/Git avec restauration de données](truenas-compose-trial.md). TrueNAS répond à ces besoins dans la VM ; aucune migration matérielle n’est décidée.

L’[essai d’import ZFS représentatif](truenas-import-trial.md) est également terminé : pool jetable `nas` importé, partage du dossier racine `media` accepté et droits SMB vérifiés, y compris après arrêt/démarrage propre de la VM. **L’état courant exige `start --import-trial`** pour retrouver les quatre disques supplémentaires de ce pool.

## Environnement

| Élément | Configuration de l'essai |
| --- | --- |
| Hôte | Fedora 44, Ryzen 5 5600X, 32 Go de RAM ; QEMU 10.2.2 et KVM déjà présents. |
| Système invité | TrueNAS Community Edition 25.10.7, ISO officielle et contrôle SHA-256. |
| Ressources | 2 vCPU et 8 Gio de RAM ; démarrage refusé si moins de 10 Gio sont disponibles sur l'hôte. |
| Disque système | `boot.qcow2`, capacité virtuelle 32 Gio, numéro virtuel `trial-disk-0`. |
| Disques de données | `data-1.qcow2` à `data-4.qcow2`, 16 Gio chacun, numéros virtuels `trial-disk-1` à `trial-disk-4`. |
| Disques de l’essai d’import | Quatre `import-1.qcow2` à `import-4.qcow2`, 4 Gio chacun, serials `import-trial-1` à `import-trial-4`, attachés seulement avec `--import-trial`. |
| Emplacement privé | `.local/truenas-vm/`, ignoré par Git, permissions du dossier 0700. |
| Réseau | Réseau utilisateur QEMU, `restrict=on`, IPv6 désactivé ; aucun pont sur le LAN. |
| Interface Web | `http://127.0.0.1:18080` ou `https://127.0.0.1:18443` depuis Fedora seulement. |
| Partage SMB de test | `127.0.0.1:18445` vers le port 445 invité, accessible depuis Fedora seulement. |
| Application Redis | `127.0.0.1:16379` vers le port 16379 invité ; usage fictif uniquement. |
| Console | VNC sur `127.0.0.1:5959`, socket série privé `serial.sock`, socket QMP privé `qmp.sock`. |

Les disques QCOW2 grossissent avec leur contenu : les 96 Gio virtuels du socle, auxquels s’ajoutent les 16 Gio de l’essai d’import, ne sont pas préalloués. Prévoir aussi environ 2,34 Go pour l'ISO. Tous ces fichiers reposent sur le même stockage physique Fedora : cet essai ne mesure ni les performances du NAS, ni la tolérance à une panne physique, ni SMART.

L'invité ne peut pas initier de connexion vers le LAN, le NAS, l'hôte ou Internet. Seules les redirections locales explicites permettent à Fedora de joindre l'interface de la VM. Aucun disque physique, répertoire partagé de l'hôte ou partage du NAS n'est attaché. Aucun paquet, réseau libvirt ou service de l'hôte n'est installé ou reconfiguré. La VM ne démarre pas automatiquement avec Fedora.

## Commandes

Depuis `/home/alacasse/projects/my-nas` :

```bash
# État courant
python3 scripts/truenas-vm.py status

# Démarrer l’état courant, avec les disques du pool d’import nas
python3 scripts/truenas-vm.py start --import-trial

# Demander un arrêt normal, puis vérifier qu'il est terminé
python3 scripts/truenas-vm.py stop
python3 scripts/truenas-vm.py status
```

`start` sans option conserve le démarrage initial à cinq disques : il ne présente pas le pool jetable `nas` désormais enregistré. Pour cet état de laboratoire, utiliser `--import-trial` à chaque démarrage. L’option est interdite avec `--installer`. `prepare-import`, VM arrêtée, crée uniquement les quatre images supplémentaires absentes et refuse une image existante invalide ; elle ne les réinitialise jamais.

`stop` demande l'arrêt ACPI de l'invité ; il ne le tue pas de force. Attendre l'état `stopped` avant de considérer les fichiers comme fermés. Les mots de passe et les exports de configuration restent hors Git. Le port HTTPS présente le certificat local de cet invité ; le navigateur peut demander de confirmer son utilisation.

Pour préparer un nouvel essai, placer l'ISO et son fichier `.iso.sha256` officiels dans le dossier privé, puis exécuter `prepare`. Cette commande crée seulement les images manquantes et contrôle les images existantes ; elle ne les réinitialise pas. Une image existante invalide fait échouer la commande et demande une inspection manuelle.

```bash
python3 scripts/truenas-vm.py prepare
python3 scripts/truenas-vm.py start --installer
```

Le mode `--installer` n'attache que le disque système virtuel et l'ISO. Il sert à installer ou réinstaller le système de test ; ne pas l'utiliser pour reprendre une VM déjà installée. L'installation peut effacer le contenu du disque système virtuel. Le lanceur n'exécute lui-même aucune commande de formatage. Le démarrage normal attache les cinq disques, sans l'ISO. `--import-trial` y ajoute les quatre disques jetables.

## Ce que l'on veut évaluer

1. **Administration courante** : navigation, visibilité de ZFS, utilisateurs, droits et préparation d'un partage ; est-ce plus agréable et compréhensible qu'OMV pour les tâches réellement utiles ?
2. **Stockage de test** : créer un pool `trial` RAIDZ1 avec les quatre disques virtuels de 16 Gio, puis des datasets `media`, `appdata` et `backup`. Utiliser uniquement des données synthétiques.
3. **Récupération** : prendre un snapshot, modifier un petit fichier de test et vérifier sa récupération ; exporter la configuration dans un emplacement privé et noter ce qu'elle permet de restaurer.
4. **Automatisation** : évaluer l'API et la possibilité de conserver les recettes de configuration dans Git, puis préparer une petite application Compose.
5. **Décision** : retenir TrueNAS seulement si l'administration, l'automatisation et la récupération sont suffisamment simples. La migration du pool existant reste un chantier séparé.

L'accès SMB depuis Windows ou la Shield n'est pas exposé. Le catalogue Apps, les téléchargements directs d'images Docker, les mises à jour et les services externes ne fonctionnent pas avec cette isolation. L'essai Custom App a utilisé une image téléchargée sur Fedora et transférée explicitement. Après accord de l'utilisateur, la passerelle virtuelle invitée `10.0.2.2` a été ajoutée par API pour satisfaire Apps, sans retirer `restrict=on` ni ouvrir Internet. Une absence de catalogue dans cette VM ne démontre pas une panne de TrueNAS.

## État de validation

Vérifications effectuées le 12 octobre 2026, jusqu'à 21 h 04 UTC environ :

- ISO de 2 339 317 760 octets téléchargée depuis le site officiel ; SHA-256 conforme au fichier officiel : `54ce9441ce66966a392e28f63604ca3c2c083d0bec4db7bb5af2f74f7a007c8e`.
- Installation réussie de 25.10.7 sur `vda` (le fichier `boot.qcow2` uniquement), en mode BIOS et console série. L'option « Configure using Web UI » a reporté la création du mot de passe à la première ouverture.
- Arrêt ACPI de l'installateur avec la commande `stop`, état `stopped` confirmé, puis démarrage normal sans ISO réussi.
- QMP confirme les cinq fichiers QCOW2 attendus ; la console invitée détecte un disque de 32 Gio et quatre de 16 Gio. Aucun disque physique attaché.
- `ss` confirme les trois écoutes QEMU sur `127.0.0.1` uniquement. Les arguments du processus utilisent le réseau utilisateur restreint ; aucun test réseau n'a sollicité le NAS.
- HTTP 200 sur `/ui/` ; le navigateur affiche le formulaire de création du mot de passe administrateur. VM laissée en marche pour l'utilisateur.
- Environ 5,7 Gio réellement occupés par le dossier de l'essai, ISO incluse, à ce stade.
- Six tests de sécurité du lanceur réussis : séparation des disques d'installation, réseau restreint, unicité des disques, vérification des images et de la somme de contrôle, refus des liens et nettoyage d'une création échouée sans effacer un fichier préexistant ou remplacé. Revue indépendante effectuée ; correction de la reprise après création échouée validée.

Commande de validation du lanceur : `PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s scripts/tests -p test_truenas_vm.py`.

Complément du même jour : pool de données et partage SMB créés via l'API locale, droits des comptes testés depuis Fedora. Voir le [rapport SMB](truenas-smb-trial.md). Compléments terminés : snapshots/récupération ciblée et application Compose avec persistance, reconstruction et restauration à froid. Restent non validées : automatisation distante authentifiée et récupération après panne/réinstallation complète. L'essai ne constitue donc pas encore une validation de migration ni de reconstruction du NAS.

## Sources

- [ISO officielle 25.10.7 et somme SHA-256](https://download.truenas.com/TrueNAS-SCALE-Goldeye/25.10.7/)
- [Documentation QEMU, réseau utilisateur et option restrict](https://www.qemu.org/docs/master/system/qemu-manpage.html)
- [Documentation d'installation TrueNAS](https://www.truenas.com/docs/scale/gettingstarted/install/installingscale/)
