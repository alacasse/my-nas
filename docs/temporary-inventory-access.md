# Accès temporaire à l'inventaire privilégié

Accès activé par l'utilisateur le 12 octobre 2026, puis vérifié par une collecte réussie à 19 h 46 UTC. Il autorise `drew` à exécuter sans mot de passe un collecteur précis, sans argument, pour compléter l'inventaire OMV et Docker. Il ne donne pas de nouvelle autorisation générale d'exécuter des commandes root.

## Portée

- Lecture de champs sélectionnés de la configuration OMV : dossiers partagés, SMB, NFS, SSH et métadonnées de planification présentes dans la section crontab.
- Lecture des conteneurs Docker : images déclarées et identifiants d'image, état, montages, ports, mode réseau et politique de redémarrage.
- Vérification de la présence d'un marqueur de sauvegarde à un emplacement fixe.
- Aucune lecture de contenu média, aucun affichage des environnements, mots de passe, clés, commandes ou labels des conteneurs.
- Aucun changement de service, de conteneur, de partage ou de propriété ZFS.

Le collecteur ne constitue pas une exportation complète permettant à elle seule une restauration. Les champs libres exclus et les éventuelles sections OMV non couvertes restent à examiner séparément si nécessaire.

## Installation par l'utilisateur

Depuis Fedora, copier les deux fichiers préparés vers le NAS :

```bash
scp -F /dev/null -i ~/.ssh/nas-downloads-ed25519 \
  /home/alacasse/projects/my-nas/scripts/nas-readonly-inventory.py \
  /home/alacasse/projects/my-nas/scripts/install-nas-readonly-inventory.py \
  drew@192.168.50.151:/home/drew/
```

Puis, dans la session **root sur le NAS** :

```bash
/usr/bin/python3 -I /home/drew/install-nas-readonly-inventory.py
```

L'installateur vérifie l'empreinte du collecteur, refuse de remplacer une installation existante et exige des répertoires parents appartenant à root, non modifiables par les autres comptes. Il crée :

- `/usr/local/libexec/nas-readonly-inventory/collect` : programme appartenant à root ;
- `expires` dans le même répertoire : expiration fixée à 48 heures après installation ;
- `sudoers.candidate` dans le même répertoire : copie de la règle examinable ;
- `/etc/sudoers.d/99-nas-readonly-inventory` : seule nouvelle autorisation sudo.

La règle est vérifiée par `visudo`, publiée comme fichier complet et suivie d'une vérification de la configuration sudo globale. L'installateur ne change ni SSH ni les groupes, ne lance pas le collecteur et n'installe aucun paquet.

## Utilisation et expiration

L'agent peut exécuter par sa connexion SSH existante, jusqu'à l'expiration :

```bash
sudo -n /usr/local/libexec/nas-readonly-inventory/collect
```

Le résultat est du JSON filtré. Chaque section signale ses erreurs sans afficher de données brutes. Le mode Python isolé et l'environnement fixe évitent qu'un répertoire ou une variable de l'utilisateur choisisse les modules, le serveur Docker ou les exécutables utilisés.

Après 48 heures, le programme refuse toute collecte. Cette expiration utilise l'horloge du NAS ; la règle sudo reste présente jusqu'à son retrait explicite. Elle ne donne alors accès qu'au même programme expiré.

## Retrait depuis la session root

Pour révoquer immédiatement la nouvelle autorisation :

```bash
rm -- /etc/sudoers.d/99-nas-readonly-inventory
```

Les fichiers restants peuvent ensuite être supprimés avec leurs chemins exacts :

```bash
rm -- /usr/local/libexec/nas-readonly-inventory/collect \
  /usr/local/libexec/nas-readonly-inventory/expires \
  /usr/local/libexec/nas-readonly-inventory/sudoers.candidate
rmdir -- /usr/local/libexec/nas-readonly-inventory
```

## Validation avant installation

Vérifications locales : syntaxe Python, empreinte attendue, exclusion de secrets sur une configuration synthétique, résolution des références de partages, rejet d'identifiants Docker invalides, refus des arguments, expiration avant toute collecte et analyse de la règle par `visudo`. Une revue indépendante contrôle la restriction des privilèges et les chemins d'échec de l'installation.

Après activation, l'appel non interactif a réussi sur le NAS : sections OMV et Docker sans erreur, six conteneurs sans troncature et marqueur de sauvegarde présent. La sortie filtrée est conservée dans [le relevé JSON](inventory/omv-docker-2026-10-12.json). Cette validation du chemin autorisé ne constitue ni un test de restauration ni un essai exhaustif des refus de la politique sudo sur le NAS. L'heure exacte d'expiration n'a pas été relevée ; le programme la calcule à partir de l'instant d'installation et refuse la collecte après 48 heures.

Références : [syntaxe sudoers et arguments](https://www.sudo.ws/docs/man/1.9.5/sudoers.man/), [validation avec visudo](https://www.sudo.ws/docs/man/visudo.man/).
