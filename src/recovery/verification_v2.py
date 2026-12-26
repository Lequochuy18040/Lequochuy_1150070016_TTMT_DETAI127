"""Single-pass verification and continuous Object Lock checks for official trials."""
from datetime import datetime, timezone, timedelta
from pathlib import Path
import re
import shutil
from src.core.checksum_manager import checksum

VERIFY_METHOD = 'sha256-single-pass-v2'


def compare_pair(root, selected_expected, t2_expected):
    actual = {p.relative_to(root).as_posix(): p for p in Path(root).rglob('*') if p.is_file()}
    names = set(actual)
    digests = {name: checksum(actual[name]) for name in names & (set(selected_expected) | set(t2_expected))}
    def build(expected):
        expected_names=set(expected)
        correct=sum(digests[name] == expected[name] for name in expected_names & names)
        wrong=len(expected_names & names)-correct
        return {'correct':correct,'missing':len(expected_names-names),'extra':len(names-expected_names),'wrong':wrong,'expected':len(expected_names),'accurate_fraction':correct/len(expected_names) if expected_names else None}
    return build(selected_expected), build(t2_expected)


def remove_restore_target(target, root):
    root=Path(root).resolve();target=Path(target)
    if target.is_symlink() or (hasattr(target,'is_junction') and target.is_junction()):
        raise ValueError('Restore target cannot be a link')
    resolved=target.resolve();parent=(root/'workspace/testing').resolve()
    if resolved.parent!=parent or not re.fullmatch(r'r[0-9a-f]{12}',resolved.name):
        raise ValueError('Unsafe restore cleanup target')
    for p in resolved.rglob('*'):
        if p.is_symlink() or (hasattr(p,'is_junction') and p.is_junction()):raise ValueError('Restore contains a link')
    if resolved.exists():shutil.rmtree(resolved)


class RetentionMonitor:
    def __init__(self, client, bucket, days, prefix='official-v1/', clock=None):
        self.client=client;self.bucket=bucket;self.days=days;self.prefix=prefix
        self.clock=clock or (lambda:datetime.now(timezone.utc))
        self.known={};self.warned=False

    def check(self):
        conf=self.client.get_object_lock_configuration(Bucket=self.bucket).get('ObjectLockConfiguration',{})
        if conf.get('ObjectLockEnabled')!='Enabled' or conf.get('Rule',{}).get('DefaultRetention')!={'Mode':'COMPLIANCE','Days':self.days}:
            raise RuntimeError('Immutable default COMPLIANCE policy changed or is disabled')
        now=self.clock();seen=set()
        for page in self.client.get_paginator('list_object_versions').paginate(Bucket=self.bucket,Prefix=self.prefix):
            for item in page.get('Versions',[]):
                key=(item['Key'],item['VersionId']);seen.add(key)
                if key not in self.known:
                    head=self.client.head_object(Bucket=self.bucket,Key=key[0],VersionId=key[1])
                    until=head.get('ObjectLockRetainUntilDate')
                    if head.get('ObjectLockMode')!='COMPLIANCE' or until is None:
                        raise RuntimeError('Immutable object version lacks COMPLIANCE')
                    self.known[key]=until
        if not seen:raise RuntimeError('Immutable official repository has no object versions')
        if set(self.known)-seen:raise RuntimeError('A previously checked immutable object version is missing')
        deadline=min(self.known.values())
        if deadline<=now:raise RuntimeError('An immutable object retention has expired')
        if deadline-now<=timedelta(hours=12) and not self.warned:
            print('WARNING: immutable retention expires within 12 hours:',deadline.isoformat(),flush=True);self.warned=True
        return deadline
