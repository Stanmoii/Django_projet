# Gestion commerciale

ERP de gestion commerciale réalisé avec Django 5.1.

## Fonctionnalités

- **Référentiels** : catégories, produits, clients, fournisseurs
- **Achats fournisseurs** : commandes, lignes de commande, confirmation avec entrée en stock
- **Ventes clients** : commandes, lignes de commande, contrôle du stock disponible et sortie de stock
- **Facturation** : génération automatique des factures clients et fournisseurs
- **Règlements** : paiements en plusieurs tranches avec statut automatique (non réglée, partielle, réglée)
- **Stock** : mouvements automatiques (achats/ventes) et ajustements manuels
- **Tableau de bord** : chiffre d'affaires, achats, marge, soldes, alertes stock, top produits

## Installation

```powershell
# 1. Cloner le dépôt
git clone https://github.com/Stanmoii/Django_projet.git
cd Django_projet/Django_project

# 2. Créer et activer l'environnement virtuel
python -m venv .venv
.venv\Scripts\activate

# 3. Installer les dépendances
pip install -r requirements.txt

# 4. Migrer la base de données
python manage.py migrate

# 5. (optionnel) Charger des données de démonstration
python manage.py seed_demo

# 6. Lancer le serveur
python manage.py runserver
```

Ouvrir <http://127.0.0.1:8000/>.

## Administration

```powershell
python manage.py createsuperuser
```

Accès : <http://127.0.0.1:8000/admin/>

## Tests

```powershell
python manage.py test
```
