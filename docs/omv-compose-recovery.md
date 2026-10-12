# Suivi Git et reconstruction du NAS OMV

Direction retenue le 12 octobre 2026 : conserver OMV pour administrer le NAS, gérer les applications avec des fichiers Docker Compose et conserver dans Git ce qui permet de les reconstruire. Portainer est exclu du socle prévu. Son éventuelle désinstallation reste une opération distincte sur le NAS.

Cette note définit la cible. Elle ne constitue ni un inventaire vérifié de la configuration actuelle ni une procédure de restauration déjà testée. Les anciens documents Ubuntu, Kubernetes et Flux décrivent une autre architecture et ne sont pas le mode opératoire de cette cible.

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

## Prochaine étape

L'[inventaire en lecture seule](omv-inventory-2026-10-12.md) inclut maintenant les champs OMV et Docker du collecteur privilégié et un relevé JSON filtré. Comparer l'existant aux services que l'on souhaite réellement conserver, puis définir leurs fichiers Compose et leurs procédures de récupération. Réévaluer l'accès invité au partage `config` avant d'y placer des secrets applicatifs. L'affectation du SSD reste une décision séparée.

## Références

- [FAQ OMV 8 — configuration et restauration](https://docs.openmediavault.org/en/8.x/faq.html)
- [Docker Compose — modèle de configuration](https://docs.docker.com/compose/intro/compose-application-model/)
