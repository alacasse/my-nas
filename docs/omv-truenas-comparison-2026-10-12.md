# OMV et TrueNAS dans leurs versions stables actuelles

Comparaison du 12 octobre 2026. Recherche documentaire uniquement ; aucun accès nouveau au NAS, aucune installation. Les caractéristiques locales ci-dessous proviennent de l'[inventaire du 12 octobre](omv-inventory-2026-10-12.md), pas de mesures effectuées pendant cette recherche.

Priorités précisées par l'utilisateur : une solution intégrée à préparer en quelques séances plutôt qu'un produit maison à développer pendant des semaines ; Docker Compose d'abord, Kubernetes éventuellement plus tard pour apprendre. OMV et TrueNAS restent tous deux en contention. Aucun calendrier de migration n'est garanti avant validation du stockage et des sauvegardes.

## Versions publiées

**OMV 8.5.11-1, Synchrony, sur Debian 13** : paquet présent dans le dépôt public et annoncé le 10 octobre. Le changelog de développement contient déjà 8.5.12-1, mais cela ne prouve pas sa publication ; la comparaison retient le paquet distribué. [Dépôt officiel](https://packages.openmediavault.org/public/dists/synchrony/main/binary-amd64/Packages), [annonce](https://www.openmediavault.org/?p=4419), [versions](https://docs.openmediavault.org/en/8.x/releases.html).

**Documenté :** la version recommandée « General » est **TrueNAS Community Edition 25.10.7**, maintenance publiée le 2 septembre 2026. **27.0.0-RC.1**, publiée le 6 octobre, relève des préversions « Early Adopter » ; 28 est en nightly. Le tableau mentionne des bêta 26 antérieures sous la branche 27, sans version stable 26. Comparer les plateformes sur 25.10.7 évite d'attribuer au produit stable des fonctionnalités expérimentales. [Statut et calendrier officiels](https://www.truenas.com/docs/softwarestatus/).

## Comparaison pour ce NAS

Les appréciations ci-dessous synthétisent les capacités documentées dans les sections suivantes ; elles ne proviennent pas d'un essai comparatif sur la machine.

| Critère | OMV 8.5.11 | TrueNAS CE 25.10.7 |
| --- | --- | --- |
| Positionnement | Serveur Debian administré et extensible par plugins. | Système NAS intégré, centré sur ZFS et son middleware. |
| Stockage ZFS | Plugin OMV-Extras et combinaison noyau/modules à maintenir. | Gestion ZFS intégrée au produit. |
| Windows, Fedora, Kodi | Partages SMB/NFS, comptes et droits. | Partages SMB/NFS, comptes et droits. |
| Applications | Docker Compose via OMV-Extras ou exploitation CLI choisie. | Docker et applications personnalisées Compose gérées par Apps. |
| Agent et Git | Fichiers Compose faciles à suivre ; RPC pour les services gérés par OMV. | YAML dans Git, déploiement par API versionnée ; ne pas confondre API et obligation de passer manuellement par l'interface. |
| Liberté sur le système | Plus proche d'une Debian classique ; respecter les fichiers générés par OMV. | Extensions via apps/VM/API ; personnalisation des paquets hôte hors cadre normal. |
| Récupération système | Méthode à choisir : image système, outils communautaires et procédures. | Export/import de configuration et boot environments intégrés. |
| Données et apps | Sauvegardes propres aux applications nécessaires. | Même besoin ; le retour système ne restaure pas leurs données. |
| Migration depuis l'existant | Continuité des concepts et chemins, mais passage OMV 6 → 8 à préparer. | Import ZFS documenté ; conventions de chemins, droits et datasets à adapter. |
| Kubernetes futur | Plugin K3s existant ; option facultative à isoler du stockage de production. | Laboratoire possible dans une VM ; Apps repose sur Docker. |

**Appréciation matérielle :** aucun motif établi d'acheter de la RAM pour le socle envisagé. Les 16 Go ne départagent pas les deux plateformes à eux seuls. Aucune mesure ne permet d'affirmer que l'une accélérera Kodi ou consommera un nombre précis de Go de moins que l'autre.

## Capacités et limites OMV

ZFS est pris en charge via OMV-Extras ; OMV recommande sur AMD64 le noyau Proxmox avec ses modules précompilés. Le plugin sait gérer datasets, snapshots, scrubs et réplication : ces fonctions ne sont pas exclusives à TrueNAS. La différence est leur intégration et leur cycle de maintenance. [Support ZFS](https://docs.openmediavault.org/en/8.x/administration/storage/filesystems.html), [plugin ZFS OMV 8](https://wiki.omv-extras.org/doku.php?id=omv8:omv8_plugins:zfs).

Docker Compose est fourni par OMV-Extras, avec gestion des fichiers et sauvegardes applicatives planifiées. Ses substitutions spécifiques de chemins/UID sont facultatives : pour la portabilité, préférer des fichiers Compose standards lorsque possible. L'outil `omv-rpc` appelle les mêmes services que l'interface web ; les fichiers de services gérés par OMV peuvent être régénérés. Définir un seul responsable pour chaque réglage évite des modifications CLI écrasées ensuite. [Compose](https://wiki.omv-extras.org/doku.php?id=omv8:docker_in_omv), [RPC](https://docs.openmediavault.org/en/8.x/development/tools/omv_rpc.html), [FAQ](https://docs.openmediavault.org/en/8.x/faq.html).

La FAQ ne promet pas un export/import intégré complet de configuration ; `config.xml` est une référence pour réinstaller. Il existe toutefois des solutions communautaires : plugin Backup pour le système, et `omv-regen` pour régénérer des configurations. Ce dernier annonce OMV 6/7/8 mais **uniquement au sein de la même version majeure**, et ne reprend pas automatiquement toutes les personnalisations CLI ni les données. Il ne faut donc pas le présenter comme une migration OMV 6 → 8. [Plugins](https://wiki.omv-extras.org/doku.php?id=omv8:omv8_plugins:summary_omv8_plugins), [omv-regen](https://github.com/xhente/omv-regen).

Les mises à jour utilisent APT ; `omv-release-upgrade` passe à la version majeure suivante. Continuité OMV ne signifie pas mise à niveau directe 6 → 8 sans préparation : comparer le parcours par versions à une réinstallation propre, en tenant compte des anciens plugins et du noyau ZFS. [Mises à jour OMV](https://docs.openmediavault.org/en/8.x/various/apt.html).

OMV possède aussi un plugin officiel K3s, distinct de Compose. Sa présence laisse ouverte la piste pédagogique future sans la rendre nécessaire aujourd'hui. [Plugins officiels](https://www.openmediavault.org/?page_id=2014).

## Compose et administration par agent dans TrueNAS

**Documenté :** le gestionnaire Apps utilise Docker ; « Install via YAML » accepte du Docker Compose. L'API `app.create` expose `custom_app`, `custom_compose_config` et `custom_compose_config_string` : un agent peut donc soumettre une configuration versionnée sans saisir tout dans l'interface. Le client `midclt` et l'API WebSocket versionnée sont documentés. [Compose](https://www.truenas.com/docs/scale/25.10/scaleuireference/apps/installcustomappscreens/), [création API](https://api.truenas.com/v25.10/api_methods_app.create.html), [client API](https://api.truenas.com/).

**Interprétation :** la voie intégrée est de piloter Apps par API/UI. Un `docker compose up` directement sur l'hôte ne démontre pas l'inscription ni la gestion du déploiement dans TrueNAS ; aucune garantie de cette intégration n'est établie ici. Compose ouvre une piste crédible pour qBittorrent + Gluetun, avec réseau partagé, périphérique TUN et capacités adaptées. **Non testé :** compatibilité exacte du YAML, redémarrage et arrêt du trafic en cas de perte VPN ; aucune preuve de kill switch sur TrueNAS.

TrueNAS documente la modification des paquets de l'hôte comme un mode développeur non pris en charge. Pour les outils maison, préférer des apps ou une VM et l'API système. Ce cadre réduit la liberté sur l'hôte, mais ne bloque pas le développement d'applications ni le pilotage par agent. [Mode développeur](https://www.truenas.com/docs/scale/25.10/scaletutorials/systemsettings/advanced/developermode/).

## Import : résultat local et limites restantes

**Documenté :** l'import externe doit passer par UI/API. Le code correspondant au tag **TS-25.10.7** importe avec `altroot=/mnt`, normalise certaines propriétés ACL du dataset racine et réinitialise les mountpoints des datasets enfants, sauf exceptions internes. L'import est donc une opération de gestion qui peut modifier des propriétés, pas seulement lire le pool. [Import documenté](https://www.truenas.com/docs/scale/25.10/printview/scaletutorials/), [source de l'import 25.10.7](https://raw.githubusercontent.com/truenas/middleware/TS-25.10.7/src/middlewared/middlewared/plugins/pool_/import_pool.py).

**Cas fourni :** les médias sont dans un répertoire `/nas/media` du seul dataset racine `nas`. TrueNAS recommande des datasets enfants pour les partages. **Testé depuis cette recherche :** un pool synthétique RAIDZ1 reproduisant cette organisation a été importé dans la VM 25.10.7 ; le partage `/mnt/nas/media` est accepté sans dataset enfant ni déplacement de fichiers. Les 11 entrées originales conservent contenu et métadonnées. L'import change `aclinherit` de `restricted` à `discard`. Les UID historiques 1001/1002 ont été reproduits avec des comptes distincts ; une ACL de partage SMB permet Drew en modification et Kodi en lecture, sans modifier les droits locaux. Les 24 opérations SMB postérieures passent. Voir l'[essai détaillé et ses preuves](truenas-import-trial.md). **Non établi :** import du vrai pool OMV/OpenZFS 2.0.7, reprise après réinstallation et retour vers cet ancien ZFS. Le redémarrage propre de la VM après import est depuis validé : pool retrouvé automatiquement, 13 entrées préexistantes identiques et 28 opérations SMB conformes. La fixture a été créée sous ZFS 2.3.9 avec un profil de compatibilité 2.0. Créer `nas/media` comme dataset ne déplace pas automatiquement les fichiers présents : cette organisation future reste une décision distincte. [Partages et datasets](https://www.truenas.com/docs/scale/25.10/gettingstarted/printpreview/).

## Disques, mémoire et restauration

**Documenté :** les apps exigent un pool de stockage choisi. Le boot-pool est réservé au système ; les disques de démarrage ne servent pas au stockage utilisateur. **Conséquence :** le SSD système de 120 Go ne fournit pas, dans le schéma pris en charge, un espace Apps séparé. Le pool HDD peut héberger les apps ; réaffecter le SSD L2ARC constituerait une décision distincte, non proposée comme action ici. [Pool Apps](https://www.truenas.com/docs/scale/25.10/printview/gettingstarted/), [séparation boot/données](https://www.truenas.com/wp-content/uploads/2023/04/SCALE_Evaluation_Guide_2023.pdf).

Les 16 Go ECC dépassent le minimum 8 Go ; l'ARC et les applications se partagent néanmoins la RAM. Aucun blocage mémoire établi pour les services actuels ; les photos devront être dimensionnées. [Guide matériel stable](https://www.truenas.com/docs/scale/25.10/gettingstarted/scalehardwareguide/).

La sauvegarde de configuration doit inclure **Export Password Secret Seed**, conservé confidentiellement. Les boot environments permettent un retour système mais **ne restaurent ni pools de données ni apps** : YAML, versions d'images, volumes persistants et sauvegardes applicatives cohérentes restent nécessaires. Éviter la mise à niveau des fonctionnalités ZFS pendant une transition réversible. [Sauvegarde configuration](https://www.truenas.com/docs/scale/25.10/gettingstarted/printpreview/), [limite des boot environments](https://www.truenas.com/docs/scale/25.10/scaletutorials/systemsettings/managebootenvironscale/), [upgrade ZFS](https://www.truenas.com/docs/scale/25.10/scaletutorials/scaletutorialsprint/).

## Avis et prochaine vérification

**OMV favorise la continuité et la liberté Docker/CLI ; TrueNAS favorise l'intégration ZFS et les mécanismes de récupération du système.** Pour vouloir exploiter un NAS plutôt que développer son socle, TrueNAS mérite autant d'attention qu'OMV. Préférence conditionnelle : TrueNAS si l'on accepte son cadre et que la reprise des données/apps se valide simplement ; OMV si conserver les chemins et la souplesse Debian/Compose prime.

Les deux peuvent héberger les outils personnels futurs sans imposer le développement d'un produit NAS. Aucun bénéfice de vitesse Kodi n'est démontré par le changement de plateforme. L'effort porte sur l'installation, les droits et la restauration, pas sur remplir la machine avec des fonctions inutilisées.

Avant de trancher : compléter l’essai d’import synthétique par la reprise après réinstallation et la compatibilité avec l’ancien ZFS, puis tester un Compose qBittorrent/VPN isolé. Mettre cet effort en regard d'un scénario OMV 8 propre avec les mêmes critères. Le succès doit inclure reprise après réinstallation, données/permissions préservées et absence de trafic torrent hors VPN. Les essais locaux postérieurs sont décrits ci-dessous ; aucun import du pool de production n'est autorisé par cette note.

## Complément : essais locaux terminés

Les [snapshots et la récupération ciblée](truenas-snapshot-trial.md), ainsi qu’une [Custom App Compose/Git](truenas-compose-trial.md), sont maintenant testés sur la VM 25.10.7. La donnée Redis survit au redémarrage et à la recréation ; elle a aussi été restaurée depuis une archive à froid exportée sur Fedora. Cela conforte l’adéquation de TrueNAS pour la récupération et la gestion par agent, sans valider la migration du matériel, le VPN, les clients Windows/Shield ni la reprise complète du système. Le rapport détaille le prérequis de route virtuelle et la limite de support de l’import Docker hors ligne. Aucune décision de migration.

L’[import d’un pool synthétique](truenas-import-trial.md) valide maintenant le partage de `media` dans le dataset racine sans réorganisation. Les fichiers et leurs métadonnées sont préservés ; les chemins et une propriété ACL ZFS changent. L’identité UID et les permissions SMB demandent une adaptation explicite. Cette preuve réduit l’incertitude sur l’organisation des médias, mais ne prouve ni l’import du vrai pool OMV 2.0.7, ni son retour vers OMV, ni une reprise après réinstallation. La persistance après arrêt/démarrage propre a été vérifiée, y compris les droits SMB. Le pool jetable reste conservé dans la VM avec ses quatre disques supplémentaires.
