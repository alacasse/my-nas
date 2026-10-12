# Documentation

## Direction actuelle

- [Suivi Git et reconstruction du NAS OMV](omv-compose-recovery.md) : direction retenue le 12 octobre 2026, OMV + Docker Compose, sans Portainer dans le socle prévu. Inventaire et restauration à valider.
- [Inventaire du 12 octobre 2026](omv-inventory-2026-10-12.md) : relevé actuel OMV, stockage et partages ; conteneurs historiques du 7 octobre identifiés séparément ; limites d'accès et de restauration.
- [Accès temporaire à l'inventaire privilégié](temporary-inventory-access.md) : installation manuelle d'un collecteur limité, expiration après 48 heures et retrait de son autorisation.

## Documentation de l'ancienne architecture

Les documents ci-dessous concernent le précédent projet Ubuntu / Kubernetes et ne constituent pas la procédure de reconstruction de la cible OMV.

- `os-rebuild.md`: notes for reinstalling Ubuntu 24.04.3 LTS and importing ZFS pool (to be added).
- `operations.md`: runbooks, troubleshooting, etc.
- `testing-install.md`: how to spin up a Multipass-based Ubuntu VM on Fedora (including firewalld rules) to rehearse installers.
- `app-storage-plan.md`: shared pattern for storing app configs/data on RAID (dev and prod).
- `prod-bootstrap.md`: end-to-end steps to rebuild the NAS in production (Ubuntu + ZFS + k3s + Flux + storage).

Use this folder for human-readable guidance.
