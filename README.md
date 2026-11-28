# Cursus — Plateforme e-learning (Django)

Plateforme e-learning complète : cours, leçons, ressources, quiz, devoirs, notes, forum, messagerie, notifications,
tableaux de bord par rôle et rapports. **Python + Django + SQLite + Bootstrap 5 + Chart.js.**

---------------------------------------------------------------------

## 1. Installation sur Windows

Prérequis : **Python 3.10 ou plus** (https://www.python.org/downloads/ — cochez « Add python.exe to PATH » à l'installation).
Vérifiez dans l'invite de commandes : `python --version`

> **Une connexion Internet est nécessaire** pour afficher correctement l'interface (Bootstrap, icônes, polices et Chart.js
> sont chargés depuis des CDN).

### Méthode rapide
Décompressez le ZIP, puis **double-cliquez sur `lancer_windows.bat`**. Il crée l'environnement, installe, migre,
charge les données de démo et démarre le serveur.

### Méthode pas à pas (recommandée pour comprendre)
Ouvrez **l'invite de commandes (cmd)** ou PowerShell **dans le dossier du projet** (celui qui contient `manage.py`).
Astuce : dans l'Explorateur, tapez `cmd` dans la barre d'adresse du dossier puis Entrée.

| # | Commande | Rôle |
|---|----------|------|
| 1 | `python -m venv venv` | Crée un environnement virtuel (dossier `venv`) |
| 2 | `venv\Scripts\activate` | L'active (PowerShell : `venv\Scripts\Activate.ps1`) |
| 3 | `python -m pip install -r requirements.txt` | Installe Django et Pillow |
| 4 | `python manage.py migrate` | Crée la base SQLite (`db.sqlite3`) |
| 5 | `python manage.py seed_demo` | (Facultatif) Charge les comptes et cours de démonstration |
| 6 | `python manage.py runserver` | Démarre le serveur |

Puis ouvrez **http://127.0.0.1:8000/**. Arrêt du serveur : `Ctrl + C`.

Pour créer votre propre administrateur (sans données de démo) : `python manage.py createsuperuser`.

## 2. Comptes de démonstration

Créés par `seed_demo` (adresses `@demo.local`). **Mot de passe de tous les comptes : `Demo1234!`**

| Rôle | Identifiant |
|------|-------------|
| Administrateur | `admin` |
| Enseignant | `prof.karim` (2 cours), `prof.leila` (1 cours) |
| Responsable pédagogique | `resp.sami` |
| Étudiants | `etu.yasmine`, `etu.omar`, `etu.nour`, `etu.ali`, `etu.salma` |

Les données de démo sont signalées par le domaine `@demo.local` et le contenu « de démonstration ». Pour les retirer
sans toucher à vos vraies données : `python manage.py seed_demo --clear`.

## 3. Tester chaque rôle (parcours conseillés)

Utilisez une fenêtre de navigation privée par rôle, ou déconnectez-vous entre chaque test.

**Étudiant (`etu.yasmine`)**
1. Tableau de bord : progression par cours, devoirs à rendre, notes.
2. *Catalogue* → s'inscrire à un cours → ouvrir une leçon → **Marquer comme terminée** : la progression augmente.
3. Passer le quiz du cours (le score est calculé immédiatement) ; rendre un devoir (fichier PDF ou texte).
4. *Forum* du cours : créer une discussion. *Messages* : écrire à un enseignant. Cloche : notifications.

**Enseignant (`prof.karim`)**
1. *Mes cours* → **Gérer le contenu** : ajouter chapitres, leçons, réordonner (flèches), joindre PDF / vidéo / lien.
2. Créer un quiz (questions à choix unique, multiples, textuelles) et un devoir.
3. *À corriger* → noter un rendu, puis **Publier les notes** : l'étudiant est notifié.
4. *Étudiants* d'un cours : inscrire/retirer, voir la progression. *Rapports* : statistiques et export CSV.

**Responsable pédagogique (`resp.sami`)** : vue globale, étudiants à progression faible (< 30 %), rapports et exports.

**Administrateur (`admin`)** : *Utilisateurs* (créer, modifier, désactiver, réinitialiser le mot de passe, supprimer),
*Catégories*, *Paramètres* (nom, inscriptions ouvertes/fermées, inscription libre aux cours), statistiques globales,
et l'interface Django Admin (`/django-admin/`).

## 4. Fonctionnalités et règles importantes

- **Rôles** : le rôle n'est jamais choisi à l'inscription publique (toujours *étudiant*). Les droits sont vérifiés côté serveur
  sur chaque vue ; un enseignant ne peut agir que sur **ses** cours, un étudiant que sur **ses** inscriptions.
- **Progression** = leçons terminées ÷ leçons du cours, calculée à la demande (rien de stocké en double, rien de fictif).
- **Quiz** : correction automatique. Choix multiples = tout ou rien. Réponse textuelle : comparée (sans tenir compte de la
  casse) à la ou aux réponses attendues séparées par `|`. Tentatives limitées, date limite, et **bonnes réponses visibles
  selon la règle de l'enseignant** (jamais / après envoi / après la date limite).
- **Devoirs** : rendu fichier et/ou texte, remplaçable jusqu'à la correction, puis verrouillé. Une note reste invisible
  tant qu'elle n'est pas publiée.
- **Fichiers privés** : les documents ne sont jamais servis directement. Ils passent par une vue qui vérifie les droits ;
  noms de fichiers aléatoires, extensions et signatures contrôlées, taille limitée (50 Mo ressources, 20 Mo rendus).
  Seules les images de couverture et avatars sont publiques (`/media/covers/`, `/media/avatars/`).
- **Messagerie** : on ne peut écrire qu'aux personnes autorisées (un étudiant → ses enseignants, responsables et admins ;
  un enseignant → ses étudiants, collègues, responsables, admins). Seuls l'expéditeur et le destinataire lisent un message.
- **Export** : rapports par cours et suivi des étudiants en CSV (séparateur `;`, compatible Excel).

## 5. Structure du projet

```
elearning/
├── manage.py, requirements.txt, lancer_windows.bat, .env.example
├── config/                 # settings.py, urls.py, wsgi.py
├── apps/
│   ├── core/               # permissions, validateurs, utilitaires, paramètres plateforme, commande seed_demo
│   ├── accounts/           # User personnalisé (rôle), Profile, authentification, gestion des comptes
│   ├── courses/            # Category, Course, Enrollment, Chapter, Lesson, Resource
│   ├── learning/           # LessonProgress, Activity, calculs de progression, lecture des leçons
│   ├── assessments/        # Quiz, Question, Choice, tentatives, Devoirs, Rendus, Notes
│   ├── communication/      # Forum, messagerie, notifications
│   ├── dashboard/          # 4 tableaux de bord (requêtes d'agrégation, pas de tables propres)
│   └── reporting/          # rapports et exports CSV
├── templates/              # layouts/, components/ et un dossier par application
└── static/                 # css/app.css (design system), js/app.js
```

## 6. Lancer les tests

```
python manage.py test
```
73 tests : authentification, permissions par rôle, cours, upload sécurisé, progression, quiz (scores, tentatives,
règles d'affichage des réponses), devoirs et notes, forum, messagerie, notifications, tableaux de bord, rapports,
et un test qui ouvre les pages principales avec chaque rôle.

## 7. Réinitialiser la base de données

Arrêtez le serveur (`Ctrl + C`), puis :
```
del db.sqlite3
python manage.py migrate
python manage.py seed_demo
```
(Les fichiers envoyés restent dans le dossier `media\` ; supprimez-le aussi pour repartir de zéro.)

## 8. Résolution des erreurs courantes

| Message / problème | Solution |
|---|---|
| `'python' n'est pas reconnu...` | Réinstallez Python en cochant « Add to PATH », ou essayez `py` à la place de `python`. |
| `Activate.ps1 ... l'exécution de scripts est désactivée` (PowerShell) | Utilisez **cmd** (`venv\Scripts\activate`) ou exécutez `Set-ExecutionPolicy -Scope Process RemoteSigned`. |
| `ModuleNotFoundError: No module named 'django'` | L'environnement n'est pas activé : refaites l'étape 2, puis l'étape 3. |
| `No such table ...` / `no such column` | Exécutez `python manage.py migrate`. |
| `Error: That port is already in use` | `python manage.py runserver 8001`, puis ouvrez le port 8001. |
| Page sans style, icônes absentes, graphiques vides | Vérifiez la connexion Internet (CDN). |
| `Les données de démonstration existent déjà` | `python manage.py seed_demo --clear` puis relancez `seed_demo`. |
| Impossible de supprimer un enseignant | Il possède des cours : **désactivez** son compte à la place. |
| Mot de passe admin oublié | `python manage.py changepassword admin` |

## 9. Passage en production (rappel)

Copiez `.env.example` en `.env` et définissez `DJANGO_SECRET_KEY` (longue chaîne aléatoire), `DJANGO_DEBUG=False`
et `DJANGO_ALLOWED_HOSTS`. Servez les fichiers statiques (`python manage.py collectstatic`) via votre serveur web,
utilisez PostgreSQL (le code n'utilise que l'ORM, aucun SQL spécifique) et HTTPS.
