# Comparatif NAS et pistes de projet open source

Recherche du 12 octobre 2026. Choix exprimé par l'utilisateur : **explorer les deux avant de décider**, entre une solution NAS existante et le développement d'un projet personnel réutilisable, éventuellement open source et semi-professionnel. OMV n'est plus une cible arrêtée ; Kubernetes n'est pas encore un choix renouvelé.

Périmètre : recherche documentaire, aucune installation ni modification du NAS. Matériel et besoins issus du contexte utilisateur et de l'[inventaire](omv-inventory-2026-10-12.md) : Xeon D1521, 4 cœurs/8 threads, 16 Go ECC, pool OpenZFS 2.0.7 de quatre HDD en RAIDZ1, SSD système et L2ARC de 120 Go chacun ; médias SMB/NFS pour Shield, qBittorrent derrière VPN, photos à venir. **Aucune mesure nouvelle du NAS et aucune migration éprouvée ici.**

## OMV actuel reste un candidat

**Documenté.** OMV 8 est la version stable sur Debian 13. Le support ZFS passe par le plugin tiers OMV-Extras ; la documentation OMV recommande sur AMD64 le noyau Proxmox avec modules ZFS précompilés. Le plugin Compose gère les applications Docker. [Versions](https://docs.openmediavault.org/en/8.x/releases.html), [ZFS](https://docs.openmediavault.org/en/8.x/administration/storage/filesystems.html), [Compose](https://wiki.omv-extras.org/doku.php?id=omv8:docker_in_omv).

L'outil `omv-rpc` appelle les mêmes services que l'interface web. Préférer les outils de la plateforme pour les fonctions qu'elle administre : OMV peut écraser des réglages système existants lorsqu'il prend en charge un service. [RPC](https://docs.openmediavault.org/en/8.x/development/tools/omv_rpc.html), [installation Debian](https://docs.openmediavault.org/en/8.x/installation/on_debian.html).

**Appréciation :** OMV + Compose reste pertinent pour conserver des fonctions NAS familières et développer de l'automatisation autour. Utiliser un agent n'oblige pas à remplacer OMV. Le suivi Git doit toutefois couvrir les intentions et procédures de reconstruction ; l'export de configuration seul ne constitue pas une restauration testée. L'intégration noyau/ZFS/plugins reste à valider avant migration.

## TrueNAS Community Edition

**Documenté.** CE est le successeur Linux de SCALE, gratuit ; la communication actuelle emploie aussi « open-core ». Il faut distinguer composants ouverts, produit gratuit et reproductibilité complète : l'éditeur annonce des scripts de construction internes pour TrueNAS 27. [CE](https://www.truenas.com/truenas-community-edition/), [politique actuelle](https://www.truenas.com/blog/building-a-bridge-between-community-enterprise/), [déclaration de l'éditeur sur les builds](https://forums.truenas.com/t/clearing-the-air-on-build-scripts/64357).

Les apps utilisent **Docker depuis 24.10**, après Kubernetes. Les apps personnalisées acceptent Docker Compose YAML et des montages de chemins persistants. Ce n'est donc plus nécessairement une plateforme Kubernetes. [Transition 24.10](https://www.truenas.com/docs/scale/24.10/gettingstarted/printpreview/), [Compose et volumes, documentation 25.10](https://www.truenas.com/docs/scale/25.10/scaleuireference/apps/installcustomappscreens/).

L'API versionnée JSON-RPC 2.0 sur WebSocket, introduite en 25.04, dispose du client Python et de `midclt`. Elle fournit une voie d'administration par agent/CLI ; maintenir ses appels et YAML dans Git est envisageable, mais la documentation ne promet pas une reconstruction intégrale automatique depuis Git. SMB/NFS sont inclus. [API](https://api.truenas.com/), [fonctionnalités](https://www.truenas.com/wp-content/uploads/2026/03/TrueNAS_Features_Table_February_2026.pdf).

Le guide stable 25.10 indique 8 Go minimum et explique que RAM, apps, VM et ARC se partagent les ressources. **Recommandation :** les 16 Go et le SSD système dépassent les minima ; commencer sans VM lourdes et mesurer les besoins de l'application photos. Ce constat ne prouve pas les performances futures. [Matériel et dimensionnement](https://www.truenas.com/docs/scale/25.10/gettingstarted/scalehardwareguide/).

L'import de pools créés ailleurs est prévu, mais TrueNAS demande de passer par UI/API : importer directement avec `zpool import` peut désynchroniser sa gestion. Une mise à niveau des fonctionnalités ZFS peut empêcher le retour à l'ancien système et est irréversible. **Recommandation :** examiner fonctionnalités actives, datasets, ACL, UID/GID et sauvegardes avant tout essai ; conserver les feature flags anciens pendant une éventuelle transition. Support documenté ≠ import du pool actuel validé. [Import](https://www.truenas.com/docs/scale/25.10/printview/scaletutorials/), [mise à niveau](https://www.truenas.com/docs/scale/25.10/scaletutorials/scaletutorialsprint/).

## HexOS

**Documenté.** HexOS s'appuie sur TrueNAS et ajoute une gestion simplifiée des partages/apps. Le site affiche HexOS 1.0, une licence à vie par serveur à 199 $ en accès anticipé, puis 299 $ ; sauvegarde cloud, assistance premium et services mesurés sont exclus. **Incertitude :** les anciennes pages de lancement parlent toujours de bêta, alors que le site présente 1.0. La recherche ne permet pas de certifier un statut stable précis ; ne pas déduire l'état actuel d'une ancienne roadmap. [Site et prix](https://hexos.com/), [ancien programme bêta](https://hub.hexos.com/topic/4-hexos-early-access-program-read-me-first/?tab=comments), [changements du 2 octobre 2026](https://docs.hexos.com/release-notes/command-deck/2026-10-02).

**Recommandation :** intérêt limité pour ce besoin : l'achat vise surtout la simplification de l'interface, alors que la priorité est CLI/Compose/Git. Aucune garantie d'import du pool existant par HexOS n'est établie ici.

## Unraid

**Documenté.** Les pools ZFS externes peuvent être importés ; la procédure inclut tous leurs disques, notamment L2ARC. L'import conserve un pool ZFS : il ne transforme pas le RAIDZ1 en array Unraid à parité indépendante. Docker est disponible et une API GraphQL est intégrée depuis 7.2. [Pools et import](https://docs.unraid.net/unraid-os/advanced-configurations/optimize-storage/zfs-storage/), [API](https://docs.unraid.net/API/).

Tarifs affichés : Starter 49 $/six périphériques, Unleashed 109 $/illimités, Lifetime 249 $/illimités. Les deux premiers incluent un an de mises à jour ; extension facultative de 36 USD/an, licence d'utilisation perpétuelle. [Achat](https://account.unraid.net/buy), [conditions](https://docs.unraid.net/unraid-os/troubleshooting/licensing-faq/).

**Recommandation :** possible techniquement, mais ses avantages d'array flexible sont moins décisifs en conservant le RAIDZ1. La licence et la couche propre à Unraid ajoutent un coût ; la reconstruction complète depuis Compose/Git et l'import exact restent à tester. Aucune raison documentaire ici de convertir les disques.

## ZimaOS comme référence de serveur personnel

**Documenté.** ZimaOS propose un catalogue d'applications, Docker Compose et une API. Sa documentation inclut ZFS, mais le guide consulté illustre surtout une création manuelle en ligne de commande ; il ne démontre pas la migration gérée de ce RAIDZ1 ni sa récupération complète après réinstallation. Le dépôt principal se présente comme un dépôt de distribution d'images : son existence publique ne démontre pas que tout le produit est libre et reconstructible. [Documentation](https://www.zimaspace.com/docs/), [guide ZFS](https://www.zimaspace.com/docs/developer/zfs-setup), [dépôt](https://github.com/IceWhaleTech/ZimaOS).

**Appréciation :** intéressant comme inspiration pour un serveur personnel accessible et extensible ; pas de raison suffisante ici pour le préférer à OMV ou TrueNAS pour les données existantes.

## Construire sur Linux avec Compose ou Kubernetes

**Architecture proposée.** Debian 13, OpenZFS, Samba/NFS et Docker Compose, avec configuration de l'hôte automatisée et versionnée, formeraient une base plus directement maîtrisable pour un projet personnel. Ce n'est pas un produit NAS prêt à l'emploi : mises à jour, droits, sauvegardes, alertes et restauration deviennent une responsabilité du projet. Cockpit pourrait fournir une interface d'administration facultative ; ce n'est pas à lui seul un remplacement intégré d'OMV. [Debian](https://www.debian.org/releases/trixie/), [applications Cockpit](https://cockpit-project.org/applications.html).

**Kubernetes est une option technique, pas une définition du produit.** K3s documente un minimum serveur de 2 cœurs et 2 Go, hors dimensionnement des applications ; 16 Go n'interdisent donc pas cette piste. Un serveur unique demeure un point de panne unique. Les volumes, sauvegardes et services NAS demandent toujours une conception propre. [Prérequis K3s](https://docs.k3s.io/installation/requirements), [architecture](https://docs.k3s.io/architecture).

**Appréciation :** Compose semble suffisant pour les quelques services personnels actuellement retenus. K3s + Flux aurait plus de valeur si l'apprentissage Kubernetes, les contrôleurs, plusieurs nœuds ou la distribution d'une plateforme Kubernetes font partie du but. Le coût est surtout l'exploitation de composants supplémentaires ; aucun benchmark local ne permet de chiffrer leur impact RAM/CPU. Ni Kubernetes ni une machine plus puissante ne sont nécessaires uniquement pour versionner la configuration.

## Ce que l'ancien projet apporte

**Constat dans le dépôt.** Le [plan historique](../PLAN.md) vise Ubuntu sur SSD, conservation de ZFS, k3s mononœud, Flux/Kustomize, SOPS et tests en VM. Des scripts d'installation, overlays et manifests applicatifs existent. Les ensembles monitoring et base de données contiennent encore `resources: []`, et le périmètre NAS Kubernetes ne fournit pas à lui seul la gestion SMB/NFS et des identités d'OMV. [Infrastructure](../infrastructure/README.md), [monitoring](../apps/monitoring/kustomization.yaml), [base de données](../apps/database/kustomization.yaml), [applications NAS](../apps/nas/kustomization.yaml).

Ce dépôt est une base d'expérimentation réutilisable, pas la preuve d'un produit NAS complet ou déployé. Le stockage CSI demande notamment une nouvelle validation avant réutilisation. L'[inventaire courant](omv-inventory-2026-10-12.md) reste celui d'OMV et Docker.

**Hypothèse de produit à explorer :** un NAS déclaratif, reconstructible et pilotable par API ou agent, avec une interface légère. La valeur serait une procédure fiable qui transforme une configuration en services vérifiés : prévoir les changements, les appliquer avec des droits limités, vérifier le résultat et documenter la récupération. Une première tranche pourrait couvrir un partage, une application et une restauration sur disques de test. Ce périmètre reste proposé, sans décision d'implémentation.

Pour devenir réutilisable par d'autres, il faudrait définir les utilisateurs visés, les matériels et versions supportés, les migrations, les frontières de privilèges, les tests de récupération, la documentation et la licence. L'objectif semi-professionnel n'implique pas de reconstruire Linux, ZFS ou Samba ; il implique de rendre leur assemblage fiable et maintenable. Une extension d'OMV ou un outil complémentaire reste aussi une voie possible.

## Exploration proposée avant décision

**Avis issu de cette comparaison :** comparer en priorité OMV 8, TrueNAS CE et Linux + ZFS + Compose. TrueNAS est l'alternative intégrée la plus pertinente à OMV pour ce pool ZFS ; Linux + Compose est la piste de construction personnelle la plus simple à examiner. Garder k3s comme variante explicite de cette dernière si son intérêt pédagogique ou produit est confirmé. HexOS, Unraid et ZimaOS restent des références, sans avantage décisif établi pour ces besoins.

Comparer ces pistes sur le même scénario, avant de choisir : reprendre un pool de test, partager un dossier avec les bons droits, déployer un service à partir de fichiers versionnés, puis restaurer configuration et données après réinstallation. Distinguer la qualité du NAS quotidien, l'effort de maintenance et le plaisir ou potentiel du projet open source. Un essai en VM ou sur disques de test reste à préparer, pas à exécuter sur le pool de production.

Avant une décision de migration, le critère utile est une restauration reproductible sur disques de test : configuration système, identités/ACL, partages, données persistantes et secrets, puis preuve que le trafic torrent s'arrête lorsque le VPN tombe. Git seul ne sauvegarde ni les données ni les secrets.
