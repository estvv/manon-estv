# What deploy/deploy.sh and deploy/setup.sh need to know about this project.
NAME=manon-estv
SITE_URL=https://manon.estv.fr
SERVICES=(web)
HEALTH_SERVICE=web
HEALTH_URL=http://127.0.0.1:8000/health
KEEP_FILES=()
