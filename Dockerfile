# Le site : un petit serveur Python (stdlib seule) qui sert la page et les
# fichiers asciis/*.py ; le navigateur les exécute lui-même (Pyodide).
# Alpine : wget (busybox) pour /health.
FROM python:3.13-alpine

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

WORKDIR /app

COPY server.py ./
COPY asciis/ asciis/
COPY web/ web/

USER nobody
EXPOSE 8000
# --no-reload : pas de surveillance des fichiers en production.
CMD ["python", "server.py", "--host", "0.0.0.0", "--port", "8000", "--no-reload"]
