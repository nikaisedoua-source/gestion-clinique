# Site d'essai public : patients fictifs, un clic par profil, données recréées à chaque démarrage.
# L'hébergeur (Render, Koyeb, Fly.io…) fournit l'HTTPS et la variable PORT.
FROM python:3.13-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PYTHONUTF8=1
WORKDIR /app
COPY *.py ./
COPY static ./static
RUN useradd --create-home clinique && mkdir essai && chown clinique essai
USER clinique
EXPOSE 8080
ENV PORT=8080
HEALTHCHECK --interval=30s --timeout=3s CMD python -c "import urllib.request,os; urllib.request.urlopen(f'http://127.0.0.1:{os.environ[\"PORT\"]}/api/health', timeout=2)"
CMD ["python", "lancer.py", "--en-ligne"]
