"""Full backup: a separate Restic repository per version."""
from src.backup.backup_common import BackupBase,VERSIONS

class FullBackup(BackupBase):
    def backup(self,source,version,manifest_path):
        if version not in VERSIONS:raise ValueError("Invalid version")
        repository=self.repo(version)
        self.initialize(repository)
        return self.snapshot(repository,source,version,manifest_path)
    def verify(self,version,snapshot_id,manifest_path,target):
        if version not in VERSIONS:raise ValueError("Invalid version")
        repository=self.repo(version);self.check(repository)
        return self.restore_and_verify(repository,snapshot_id,manifest_path,target)
