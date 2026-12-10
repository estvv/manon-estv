# Le site : un serveur Python (stdlib + numpy) qui calcule les animations
# ASCII et les envoie au navigateur. Alpine : wget (busybox) pour /health.
FROM python:3.13-alpine

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt

COPY server.py ./
COPY asciis/ asciis/
COPY web/ web/

USER nobody
EXPOSE 8000
# --no-reload : pas de surveillance des fichiers en production.
CMD ["python", "server.py", "--host", "0.0.0.0", "--port", "8000", "--no-reload"]
