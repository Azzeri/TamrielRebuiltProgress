import json
import os
import sys
from bottle import route, run, static_file, request

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PORT = 18492  # Wysoki, zazwyczaj wolny port

@route('/')
def index():
    return static_file('tr_quests.html', root=BASE_DIR)

@route('/api/load')
def load():
    progress_path = os.path.join(BASE_DIR, 'progress.json')
    if os.path.exists(progress_path):
        try:
            with open(progress_path, 'r', encoding='utf-8') as f:
                return json.load(f)
        except json.JSONDecodeError:
            return {}
    return {}

@route('/api/save', method='POST')
def save():
    data = request.json
    progress_path = os.path.join(BASE_DIR, 'progress.json')
    with open(progress_path, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    return {'status': 'ok'}

if __name__ == '__main__':
    html_path = os.path.join(BASE_DIR, 'tr_quests.html')
    
    # Auto-generowanie szablonu w przypadku braku pliku html
    if not os.path.exists(html_path):
        print("[*] Brak pliku 'tr_quests.html'. Uruchamianie scrapera...")
        from tr_quests import run_scraper
        run_scraper()

    print(f"[*] Serwer wystartował na port {PORT}")
    run(host='0.0.0.0', port=PORT, quiet=True)