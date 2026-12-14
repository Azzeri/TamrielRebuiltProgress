#!/usr/bin/env bash
# Deploys the pushed master to the home server. The first run moves the old progress.json into data/,
# where the app migrates it on start; a full copy of the folder is made before anything changes.
set -euo pipefail
HOST=${HOST:-maniek@192.168.0.173}
DIR=${DIR:-TRProgress}

ssh "$HOST" bash -s -- "$DIR" <<'REMOTE'
set -euo pipefail
cd ~/"$1"
stamp=$(date +%F-%H%M%S)
docker compose stop
cp -a ~/"$1" ~/"$1-backup-$stamp"
mkdir -p data
if [ -f progress.json ] && [ ! -f data/legacy-progress.json ] && [ ! -f data/tr/progress.json ]; then
  cp -p progress.json data/legacy-progress.json
fi
git checkout -- progress.json tr_quests.html 2>/dev/null || true
git pull --ff-only
docker compose up -d --build
sleep 3
docker logs --tail 5 tr-quests
echo "Backup: ~/$1-backup-$stamp"
REMOTE
