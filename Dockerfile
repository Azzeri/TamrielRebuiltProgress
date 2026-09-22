FROM python:3.11-slim

WORKDIR /app

# Instalacja zależności
RUN pip install --no-cache-dir bottle requests beautifulsoup4

# Skopiowanie aplikacji
COPY app.py tr_quests_scraper.py ./

EXPOSE 18492

CMD ["python", "app.py"]
