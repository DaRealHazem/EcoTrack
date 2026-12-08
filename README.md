# EcoTrack

EcoTrack est une petite application Django en français pour enregistrer ses déplacements, estimer le CO₂ évité par rapport à la voiture individuelle et demander un conseil de mobilité à une IA.

## Démarrage local

Prérequis : Python 3.10 ou plus récent.

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python manage.py migrate
python manage.py runserver
```

Ouvrir ensuite `http://127.0.0.1:8000/`, créer un compte puis enregistrer des trajets. Les comptes ne voient et ne modifient que leurs propres trajets.

## Conseil IA

L’application utilise l’API OpenAI avec un appel HTTP limité à 8 secondes. Aucune clé n’est conservée dans le code ou la base de données. Dans PowerShell, définir la clé avant de démarrer le serveur :

```powershell
$env:OPENAI_API_KEY = "votre-cle"
$env:OPENAI_MODEL = "gpt-4o-mini"
python manage.py runserver
```

Sans clé, le reste de l’application reste utilisable et l’interface affiche explicitement que le conseil IA n’est pas configuré. Le tableau de bord mesure le temps de réponse côté service et navigateur. Après chaque conseil, l’utilisateur peut noter son utilité ; le tableau de bord présente le pourcentage d’avis positifs et le temps de réponse moyen. Ces retours sont une mesure qualitative, pas un score de précision scientifique.

## Tests et couverture

```powershell
python manage.py test
coverage run manage.py test
coverage report -m
```

Les tests couvrent les calculs et validations des modèles, le CRUD, l’isolation des comptes, la protection CSRF, les endpoints IA, les erreurs API et l’enregistrement des retours.

## Intégration continue et déploiement local

Le workflow GitHub Actions exécute les contrôles Django et la suite de tests à chaque push ou pull request. Pour lancer la version conteneurisée, copier `.env.example` vers `.env` (`Copy-Item .env.example .env` dans PowerShell), remplacer la clé de démonstration, puis exécuter :

```powershell
docker compose up --build
```

L’application est ensuite accessible sur `http://localhost:8000`. La base SQLite est conservée dans `data/`. Pour un déploiement public, utiliser HTTPS, renseigner un nom d’hôte réel et activer les options de cookies sécurisés et de redirection TLS ci-dessous.

## Configuration de déploiement

Définir `DJANGO_SECRET_KEY`, `DJANGO_DEBUG=False` et `DJANGO_ALLOWED_HOSTS` dans l’environnement de déploiement. `DATABASE_URL` permet d’utiliser PostgreSQL ; sans cette variable, l’application conserve SQLite pour le développement local. En HTTPS derrière un proxy, définir également `DJANGO_SECURE_COOKIES=True`, `DJANGO_SSL_REDIRECT=True` et `DJANGO_TRUST_PROXY_SSL=True`. `DJANGO_HSTS_SECONDS` active HSTS (0 par défaut, 31536000 secondes dans la configuration Render) ; `DJANGO_HSTS_INCLUDE_SUBDOMAINS` active sa portée sur les sous-domaines. Collecter les fichiers statiques avec `python manage.py collectstatic`. Ne jamais publier les clés API ou la clé Django.

### Déploiement Render

Le fichier `render.yaml` décrit le service Django et sa base PostgreSQL dans la région de Francfort. Pour le déployer, pousser ce projet vers un dépôt Git accessible, puis créer un **Blueprint** dans le tableau de bord Render et connecter ce dépôt. Render installera les dépendances, collectera les fichiers statiques, appliquera les migrations au démarrage et générera une clé Django secrète. Saisir `OPENAI_API_KEY` comme variable secrète dans Render ; l’application reste utilisable sans cette clé, mais sans les conseils IA.

Si le nom du service ou son domaine change, mettre à jour `DJANGO_ALLOWED_HOSTS` et `CSRF_TRUSTED_ORIGINS` dans `render.yaml`. Les plans gratuits Render sont destinés aux démonstrations : le service web s’arrête après une période d’inactivité et la base PostgreSQL gratuite expire après 30 jours. Choisir un plan PostgreSQL payant pour conserver les données au-delà de cette période.

Les estimations d’émissions sont des ordres de grandeur pédagogiques : 0,21 kg CO₂/km pour la voiture individuelle, 0,05 pour les transports en commun et 0,09 pour le covoiturage. Elles sont centralisées dans `mobility/models.py` et doivent être citées comme hypothèses lors de la soutenance.
