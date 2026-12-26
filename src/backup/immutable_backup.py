"""Incremental snapshots with a verified COMPLIANCE-locked S3 bucket."""
from src.backup.incremental_backup import IncrementalBackup

class ImmutableBackup(IncrementalBackup):
    def __init__(self,*args,lock_client,**kwargs):
        super().__init__(*args,**kwargs)
        self.lock_client=lock_client
    def _require_compliance(self):
        config=self.lock_client.get_object_lock_configuration(Bucket=self.bucket).get("ObjectLockConfiguration",{})
        retention=config.get("Rule",{}).get("DefaultRetention",{})
        if config.get("ObjectLockEnabled")!="Enabled" or retention.get("Mode")!="COMPLIANCE":raise ValueError("COMPLIANCE default retention required")
        if not retention.get("Days") and not retention.get("Years"):raise ValueError("Retention duration required")
    def initialize_repository(self):
        self._require_compliance()
        super().initialize_repository()
    def backup(self,source,version,manifest_path):
        self._require_compliance()
        return super().backup(source,version,manifest_path)
