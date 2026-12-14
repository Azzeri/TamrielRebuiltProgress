# Quest Journal

Quest checklist (to do / done / skipped) for Morrowind mods, built from the quest lists on UESP:
Tamriel Rebuilt, Project Cyrodiil and Skyrim: Home of the Nords.

## Run

```
docker compose up -d --build      # http://localhost:18492
```

Data lives in `data/` (not in git): `data/<source>/quests.json` is the list from UESP,
`data/<source>/progress.json` your progress, `data/backups/` a copy made before every update and import.

## Updating from UESP

"Update from UESP" (or `docker compose exec tr-quests python app.py update tr`) downloads the list and the
current revision of every quest page. Progress is keyed by wiki page, so the list order does not matter.

- **New**: quests added to the list since the previous update.
- **Changed**: skipped quests whose UESP page was edited after you skipped them, with a link to the diff
  and buttons to bring the quest back to to-do or keep it skipped.
- Renamed pages are followed through UESP redirects; marked quests that disappear from the list are kept
  in "No longer on the UESP list".

## Old data

On first start the app migrates `data/legacy-progress.json` (the old `progress.json`, keyed `q_1`…)
using `legacy/quests_v1.json`, the list it was made with. `deploy/deploy.sh` does this on the server.
