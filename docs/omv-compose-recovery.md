# Suivi Git et reconstruction du NAS OMV

**Point de reprise après les essais TrueNAS :** voir [la synthèse pour la suite](truenas-next-steps.md). L’utilisateur juge les essais suffisants ; TrueNAS est la cible privilégiée pour préparer une migration récupérable, sans autorisation de bascule. Les paragraphes suivants conservent l’historique des choix et les besoins de reconstruction.

Direction initialement retenue le 12 octobre 2026 : conserver OMV pour administrer le NAS, gérer les applications avec des fichiers Docker Compose et conserver dans Git ce qui permet de les reconstruire. Portainer est exclu du socle prévu. Son éventuelle désinstallation reste une opération distincte sur le NAS.

Choix de plateforme rouvert ensuite par l'utilisateur : explorer les solutions NAS actuelles et la possibilité de développer un projet open source réutilisable avant de décider. Voir le [comparatif et les pistes de projet](nas-alternatives-sources-2026-10-12.md). OMV + Compose reste un scénario de référence ; ni sa migration ni le remplacement par Kubernetes ne sont décidés à ce stade. Les besoins de conservation des données, de suivi Git et de récupération restent valables.

Précision suivante : démarrer avec Docker Compose et garder Kubernetes pour un apprentissage ultérieur. Le temps de préparation et de maintenance compte davantage que construire un socle maison. Le [comparatif ciblé OMV / TrueNAS](omv-truenas-comparison-2026-10-12.md) maintient les deux solutions intégrées en contention, sans décision de migration.

Étape suivante autorisée : [essayer TrueNAS dans une VM locale isolée](truenas-vm-trial.md), sans toucher au NAS actuel. Le choix de migrer reste ouvert ; l'essai doit permettre de juger l'administration, le stockage, l'automatisation et la récupération.

Cette note définit la cible. Elle ne constitue ni un inventaire vérifié de la configuration actuelle ni une procédure de restauration déjà testée. Les anciens documents Ubuntu, Kubernetes et Flux décrivent une autre architecture et ne sont pas le mode opératoire de cette cible.

## Services et usages retenus

Précisions de l'utilisateur du 12 octobre 2026 : Plex n'est pas utilisé ; l'utilité de Kodi headless n'est pas identifiée ; l'essai GPhotoSync n'a pas été concluant. Le besoin de conserver sur le NAS une copie des photos et vidéos Google reste souhaité pour plus tard.

| Élément | Place dans la reconstruction |
| --- | --- |
| Portainer | Exclu du socle ; gestion des applications par fichiers Compose et agent. |
| MariaDB historique | Exclu du nouveau périmètre par décision antérieure ; aucune configuration MySQL/MariaDB dans le profil Kodi Shield vérifié le 12 octobre. |
| phpMyAdmin | Non retenu dans le socle proposé : interface d'administration de bases, sans besoin identifié après exclusion de MariaDB. |
| Plex | Exclu : aucun usage déclaré. |
| Kodi headless sur le NAS | Non retenu pour le socle ; aucun besoin identifié de mise à jour centralisée d'une bibliothèque partagée. Le Kodi de la Shield reste distinct. |
| Ancien conteneur GPhotoSync | Non retenu ; conserver le besoin de sauvegarde Google Photos, avec une méthode à réévaluer. |
| Sauvegarde des photos et vidéos Google | Usage futur souhaité : récupération initiale, ajouts ultérieurs et vérification de la copie locale. |

Ces choix concernent la cible. Ils ne déclenchent aucune suppression de conteneur, de configuration, de base ou de photos existantes.

Kodi headless servait notamment à actualiser une bibliothèque Kodi partagée via MySQL sans garder un lecteur allumé. L'image LinuxServer présente dans l'inventaire est abandonnée. [Documentation du projet](https://github.com/linuxserver-archive/docker-kodi-headless)

### Vérification de la dépendance Kodi à MariaDB

Le 12 octobre 2026 à 19 h 58 UTC, une lecture ADB ciblée de `advancedsettings.xml` sur la Shield n'a trouvé ni section `videodatabase` ni section `musicdatabase`. `profiles.xml` déclare un seul profil, le profil principal, avec `lastloaded=0`. Les seuls champs retenus sont dans [le relevé filtré](inventory/kodi-database-settings-2026-10-12.json). Aucun mot de passe, contenu de médiathèque ou fichier XML brut n'a été ajouté au dépôt ; Kodi n'a pas été redémarré.

Cette configuration correspond au fonctionnement SQLite local documenté par Kodi. Elle ne configure pas de dépendance des bibliothèques vidéo et musicale à MariaDB. Le relevé porte sur les fichiers de configuration, pas sur une trace d'exécution ; il ne démontre pas l'absence de tout autre client MariaDB. [Paramètres officiels Kodi](https://kodi.wiki/view/Advancedsettings.xml#musicdatabase/videodatabase)

La décision de ne pas reprendre MariaDB et de ne pas sauvegarder les anciennes bases applicatives figurait déjà dans `nas-downloads/docs/kodi-database.md`, daté du 7 octobre. La vérification actuelle conforte cette direction sans arrêter le serveur existant. phpMyAdmin est une interface d'administration de MySQL/MariaDB ; aucun usage indépendant n'a été identifié pour la cible. [Documentation phpMyAdmin](https://docs.phpmyadmin.net/en/latest/intro.html)

### Socle proposé et ordre de préparation

| Étape | Résultat attendu | État |
| --- | --- | --- |
| Socle NAS | OMV, ZFS, partages Windows/Fedora/Shield, comptes et droits documentés. | Existant inventorié ; versions cibles et procédure de réinstallation à préparer. |
| Récupération | Configuration Git disponible hors NAS, secrets protégés, sauvegardes et essai de restauration. | Configuration suivie localement ; copie Git distante, sauvegardes récurrentes et restauration non validées. |
| Première application | Téléchargement directement sur le NAS avec VPN et blocage du trafic en cas de panne VPN. | Périmètre de `nas-downloads` ; fichiers Compose et déploiement à préparer. |
| Photos personnelles | Copie Google Photos sur le NAS, puis ajouts et vérification. | Besoin futur retenu ; méthode et fréquence à valider. |

Aucun des six conteneurs historiques n'est nécessaire au socle proposé sur la base des usages déclarés et des vérifications disponibles. Cela définit ce que l'on souhaite reconstruire, sans autoriser leur arrêt ou leur suppression dans l'installation actuelle. Les bases locales et paramètres de Kodi sur la Shield font partie de la récupération du lecteur ; ils ne sont pas couverts par la seule copie des médias du NAS.

### Sauvegarde Google Photos à préparer ultérieurement

Le projet `gilesknap/gphotos-sync` est archivé. Depuis mars 2025, la Library API limite la consultation aux médias créés par l'application, ce qui remet en cause l'ancienne méthode d'accès global à la photothèque. Cela ne démontre pas la cause de l'échec historique de l'essai utilisateur. [Projet](https://github.com/gilesknap/gphotos-sync), [changements Google](https://developers.google.com/photos/support/updates)

Piste proposée : commencer par Google Takeout. Google documente un export ponctuel et des exports tous les deux mois pendant un an, avec une option pour les données Photos nouvelles ou modifiées lorsque Photos est le seul produit sélectionné. Conserver aussi les fichiers JSON de métadonnées. L'acheminement vers le NAS et le degré d'automatisation restent à valider ; la planification de l'export ne garantit pas sa récupération automatique. [Aide Google](https://support.google.com/accounts/answer/3024190?hl=fr)

Critères proposés : vérifier l'intégrité des archives, la présence de photos et vidéos lisibles, la conservation des métadonnées et une seconde copie hors du NAS. Le stockage local doit préserver les fichiers déjà sauvegardés même s'ils sont ensuite supprimés chez Google. Volume total, fréquence souhaitée et méthode de récupération restent inconnus. Aucune connexion au compte Google, export, installation ou opération sur les photos n'a été effectuée.

### Idée future facultative : télécommande VPN sur téléphone

Notée à la demande de l'utilisateur le 12 octobre 2026 comme un « nice to have », aussi pour le plaisir de développer un petit outil. Ce projet ne fait pas partie du socle ni des travaux prioritaires de reconstruction.

Idée : une petite application web accessible sur téléphone, Windows et Fedora permettrait de choisir, pour la Shield ou un ordinateur, entre Internet habituel et un profil VPN préconfiguré, notamment une sortie américaine. Le téléphone appellerait une API sur le NAS, qui agirait sur les affectations VPN Fusion du routeur ASUS. Le trafic Internet continuerait de passer par le routeur ; le NAS servirait uniquement de télécommande.

Avant tout développement, vérifier la méthode de pilotage et sa compatibilité avec le routeur et son firmware. Prévoir un accès local authentifié, des secrets hors Git et un affichage de l'état réellement relu sur le routeur. La protection VPN permanente de qBittorrent resterait indépendante. L'accès au catalogue américain de Netflix ne serait pas garanti.

Statut : idée conservée pour plus tard, sans échéance ni autorisation de déploiement ou de modification du NAS ou du routeur.

## Ce que Git doit conserver

| Périmètre | Contenu à suivre |
| --- | --- |
| OMV | Versions du système et des plugins, services activés, réseau, comptes et groupes nécessaires avec UID/GID, partages, chemins, droits et tâches planifiées utiles. |
| Stockage | Rôle des disques, datasets et propriétés ZFS retenues, points de montage et correspondance entre stockage et services. Les identifiants matériels sensibles restent dans un inventaire privé séparé. |
| Docker | Fichiers Compose, versions des images validées, ports, réseaux, volumes, dépendances et exemples de variables sans valeurs secrètes. |
| Exploitation | Étapes d'installation, de mise à jour, de vérification, de sauvegarde et de restauration pour chaque service. |
| Historique | Motif de chaque changement et révision réellement déployée, avec date et résultat des vérifications. |

Chaque réglage doit être identifié comme observé, prévu ou appliqué. Une modification manuelle dans OMV doit aussi être reportée dans l'inventaire pour éviter un décalage avec Git. Pour Docker, les fichiers versionnés servent de référence de déploiement.

Le dépôt `my-nas` peut porter l'inventaire global et la reconstruction. Si `nas-downloads` conserve les fichiers du service de téléchargement, le dossier global doit référencer sa révision précise plutôt que dupliquer ses fichiers.

## Ce qui doit être sauvegardé séparément

Git conserve la recette de reconstruction. Les données persistantes des applications, les bases, les états de téléchargement et les fichiers personnels nécessitent leurs propres sauvegardes. Chaque service doit indiquer quels dossiers sauver et comment obtenir une sauvegarde cohérente ; une base active peut nécessiter un export ou une méthode propre à l'application.

Les mots de passe, clés VPN et autres secrets doivent être récupérables depuis un stockage protégé hors du NAS. Un fichier ignoré par Git n'est pas une sauvegarde. Les exports bruts OMV doivent être considérés comme sensibles et conservés dans une sauvegarde protégée ; seuls des extraits vérifiés et expurgés peuvent entrer dans Git.

Une copie du dépôt et les éléments nécessaires à sa récupération doivent être accessibles si le NAS est indisponible. Les sauvegardes essentielles doivent également disposer d'une copie hors de cette machine. Leur destination, fréquence et rétention restent à choisir.

## Particularité de la restauration OMV

OMV conserve sa configuration dans `/etc/openmediavault/config.xml`. Sa documentation présente ce fichier comme une référence pour une réinstallation propre, sans procédure générale de sauvegarde et restauration de configuration. Le conserver ne garantit donc pas une restauration complète, notamment entre versions majeures. OMV génère aussi certains fichiers système : les recopier directement ne remplace pas une configuration cohérente dans OMV.

La reconstruction doit associer un inventaire lisible, une copie privée de la configuration et des étapes validées pour la version OMV retenue. L'automatisation pourra être ajoutée progressivement après validation de ces étapes.

## Ordre de reconstruction à valider

1. Récupérer le dépôt, les secrets et les sauvegardes depuis une autre machine.
2. Installer la version OMV prévue, puis retrouver le stockage existant sans le recréer ni le formater.
3. Recréer les utilisateurs, les droits, les chemins et les partages nécessaires.
4. Installer Docker et Compose dans les versions validées et restaurer les données applicatives avant le démarrage des services.
5. Démarrer les services selon leurs dépendances et vérifier leurs fonctions réelles, notamment l'accès réseau et le confinement VPN du téléchargement.
6. Consigner le résultat et les corrections dans Git.

Un essai sur une machine ou une VM isolée, avec des données de test, devra confirmer la procédure. Un service qui démarre avec un volume vide ne prouve pas que ses données ont été restaurées. Aucun essai, déploiement ou changement du NAS n'est réalisé par cette note.

## Résultat des essais TrueNAS

Le 12 octobre, les essais locaux ont validé une [récupération ciblée avec ACL](truenas-snapshot-trial.md) et une [Custom App Compose/Git](truenas-compose-trial.md) : persistance après redémarrage, suppression/recréation depuis le YAML, puis restauration de la donnée depuis une archive à froid exportée sur Fedora. Un contrôle avec des données absentes échoue malgré une app démarrée. Les preuves restent limitées à la VM ; sauvegardes indépendantes, reprise après réinstallation et migration matérielle ne sont pas validées. Aucun choix de migration ni changement du NAS actuel.

L’[essai d’import représentatif](truenas-import-trial.md) a ensuite confirmé que TrueNAS accepte le partage d’un simple dossier `media` dans le dataset racine importé. Les UID/GID sont conservés et doivent être associés volontairement aux comptes cibles. La politique Drew en modification/Kodi en lecture a été appliquée au partage de test. Après arrêt/démarrage propre de la VM, le pool revient automatiquement, les 13 entrées préexistantes restent identiques et 28 contrôles SMB passent sans réappliquer les droits. Cette fixture ne reproduit pas les ACL inconnues ni toutes les fonctionnalités du pool réel.

## Prochaine étape

L'[inventaire en lecture seule](omv-inventory-2026-10-12.md), la vérification Kodi et le comparatif des plateformes sont disponibles. Évaluer les essais TrueNAS locaux terminés, puis valider sauvegardes et reprise après réinstallation avant de choisir la plateforme ; la compatibilité exacte du pool réel et ses ACL restent à vérifier en préparation distincte. Préparer ensuite sa version cible et une procédure de reconstruction tenant compte des sauvegardes, de ZFS et du retour arrière, avant de produire les fichiers de déploiement de la première application. Réévaluer l'accès invité au partage `config` avant d'y placer des secrets applicatifs. L'affectation du SSD reste une décision séparée.

## Références

- [FAQ OMV 8 — configuration et restauration](https://docs.openmediavault.org/en/8.x/faq.html)
- [Docker Compose — modèle de configuration](https://docs.docker.com/compose/intro/compose-application-model/)
