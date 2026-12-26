"""Incremental backup: three snapshots sharing one Restic repository."""
import json
from src.backup.backup_common import BackupBase,VERSIONS

class IncrementalBackup(BackupBase):
    def initialize_repository(self):self.initialize(self.repo())
    def backup(self,source,version,manifest_path):
        if version not in VERSIONS:raise ValueError("Invalid version")
        snapshots=json.loads(self.execute(self.repo(),["snapshots","--json"]))
        actual=[tag for snapshot in snapshots for tag in snapshot.get("tags",[]) if tag in VERSIONS]
        if actual != list(VERSIONS[:VERSIONS.index(version)]):
            raise ValueError("Versions must be backed up once in T0, T1, T2 order")
        return self.snapshot(self.repo(),source,version,manifest_path)
    def verify(self,version,snapshot_id,manifest_path,target):
        if version not in VERSIONS:raise ValueError("Invalid version")
        self.check(self.repo())
        return self.restore_and_verify(self.repo(),snapshot_id,manifest_path,target)
