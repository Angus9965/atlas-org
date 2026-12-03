# ATLAS2 M9 implemented command reference

- Backup create + rotation: `python -B tools\atlas_ops_backup.py create --root C:\ATLAS-Backups\2026-12-02\atlas2-m9\ops-backups --label m9 --keep 10`
- Tested restore drill (scratch only): `python -B tools\atlas_ops_backup.py restore-drill --backup <run-dir> --scratch <new-scratch-path>`
- Focused tests: `python -B -m unittest testing.test_ops_backup -v`
- Full local CI: `python -B tools\atlas_ci.py --repo C:\ATLAS\org --output <new-evidence-dir>`
- Integrity: `python -B tools\atlas_control_plane.py integrity --db C:\ATLAS\state\atlas-control-plane.db`
