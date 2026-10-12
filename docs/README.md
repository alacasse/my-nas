# Documentation

## Direction actuelle

- **[Point de reprise TrueNAS](truenas-next-steps.md)** : à lire en premier. Essais jugés suffisants, TrueNAS privilégié pour la préparation ; preuves, VM conservée, limites, sauvegardes et décisions avant une migration qui reste non autorisée.
- [Import et redémarrage du pool jetable](truenas-import-trial.md) : organisation du NAS reproduite, données et droits conservés après redémarrage, 28 contrôles SMB conformes.
- [Récupération ciblée depuis un snapshot](truenas-snapshot-trial.md) et [Custom App Compose/Git](truenas-compose-trial.md) : récupération de fichiers, reconstruction du service et restauration de sa donnée testées séparément.
- [Droits du partage SMB dans la VM](truenas-smb-trial.md) : `drew` en lecture/écriture, `kodi` en lecture seule, 29 opérations de test vérifiées depuis Fedora.
- [Essai local de TrueNAS en VM](truenas-vm-trial.md) : VM jetable isolée sur Fedora, sans accès au NAS ; commandes et critères d'évaluation.
- [OMV et TrueNAS actuels](omv-truenas-comparison-2026-10-12.md) : OMV 8.5.11 et TrueNAS CE 25.10.7 ; Docker, ZFS, récupération et contraintes de migration pour le NAS existant.
- [Comparatif NAS et projet open source](nas-alternatives-sources-2026-10-12.md) : choix de plateforme rouvert le 12 octobre 2026 ; explorer solution existante et projet personnel avant de décider.
- [Suivi Git et reconstruction du NAS OMV](omv-compose-recovery.md) : scénario de référence OMV + Docker Compose, sans Portainer dans le socle prévu. Plateforme à réévaluer ; inventaire et restauration à valider.
- [Inventaire du 12 octobre 2026](omv-inventory-2026-10-12.md) : relevé actuel OMV, stockage, partages et conteneurs, complété par le collecteur privilégié ; JSON filtré et limites de restauration.
- [Accès temporaire à l'inventaire privilégié](temporary-inventory-access.md) : installation manuelle d'un collecteur limité, expiration après 48 heures et retrait de son autorisation.

## Documentation de l'ancienne architecture

Les documents ci-dessous concernent le précédent projet Ubuntu / Kubernetes et ne constituent pas la procédure de reconstruction de la cible actuellement évaluée.

- `os-rebuild.md`: notes for reinstalling Ubuntu 24.04.3 LTS and importing ZFS pool (to be added).
- `operations.md`: runbooks, troubleshooting, etc.
- `testing-install.md`: how to spin up a Multipass-based Ubuntu VM on Fedora (including firewalld rules) to rehearse installers.
- `app-storage-plan.md`: shared pattern for storing app configs/data on RAID (dev and prod).
- `prod-bootstrap.md`: end-to-end steps to rebuild the NAS in production (Ubuntu + ZFS + k3s + Flux + storage).

Use this folder for human-readable guidance.
