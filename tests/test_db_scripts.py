"""The database scripts and make commands (OPS-05, OPS-06), with fake docker and systemctl commands."""

import os
import shutil
import subprocess
from pathlib import Path

import pytest

PROJECT = Path(__file__).parent.parent

# A dump is good if it says "readable". Each call is logged, so tests can tell what reached the database.
FAKE_DOCKER = """#!/usr/bin/env bash
echo "$*" >> "$DOCKER_LOG"
case "$*" in
    *pg_dump*) printf '%s' "$DUMP"; exit "$DUMP_STATUS" ;;
    *pg_restore*--file=/dev/null*) [[ $(cat) == readable ]] ;;
    *pg_restore*) cat > /dev/null; exit "$RESTORE_STATUS" ;;
    *printenv*) echo stocks ;;
esac
"""


class Scripts:
    """A copy of the scripts without the Compose files, and with its own home folder, so not even a mistake here
    reaches the real database or schedule."""

    def __init__(self, folder):
        self.project = folder / 'project'
        self.backup_dir = folder / 'backups' / 'stockanalyst'
        self.home = folder / 'home'
        self.docker_log = folder / 'docker.log'
        self.docker_log.touch()
        for name in ('scripts', 'ops'):
            shutil.copytree(PROJECT / name, self.project / name)
        shutil.copy(PROJECT / 'Makefile', self.project)
        (folder / 'bin').mkdir()
        for name, content in {'docker': FAKE_DOCKER, 'systemctl': '#!/bin/sh\n'}.items():
            command = folder / 'bin' / name
            command.write_text(content)
            command.chmod(0o755)

    def run(self, *command, answer='', dump='readable', dump_status=0, restore_status=0):
        env = os.environ | {
            'PATH': f'{self.docker_log.parent / "bin"}:{os.environ["PATH"]}',
            'BACKUP_DIR': str(self.backup_dir),
            'HOME': str(self.home),
            'DOCKER_LOG': str(self.docker_log),
            'DUMP': dump,
            'DUMP_STATUS': str(dump_status),
            'RESTORE_STATUS': str(restore_status),
        }
        return subprocess.run(
            command, check=False, cwd=self.project, env=env, input=answer, capture_output=True, text=True
        )

    def backup(self, *label, **options):
        return self.run('scripts/db_backup.sh', *label, **options)

    def restore(self, *args, **options):
        return self.run('scripts/db_restore.sh', *args, **options)

    def backups(self):
        return sorted(path.name for path in self.backup_dir.iterdir()) if self.backup_dir.exists() else []

    def add_backup(self, name, content='readable'):
        self.backup_dir.mkdir(parents=True, exist_ok=True)
        path = self.backup_dir / name
        path.write_text(content)
        return path

    def scheduled_service(self):
        path = self.home / '.config/systemd/user/stockanalyst-backup.service'
        return path.read_text() if path.exists() else None

    def docker_was_asked_to(self, action):
        return action in self.docker_log.read_text()


@pytest.fixture
def scripts(tmp_path):
    return Scripts(tmp_path)


def daily_backups(count):
    return [f'stockanalyst-daily-2026-01-{day:02}T000000Z.dump' for day in range(1, count + 1)]


def test_a_backup_is_named_after_its_label(scripts):
    assert scripts.backup().returncode == 0
    assert scripts.backup('before-reset').returncode == 0
    before_reset, manual = scripts.backups()
    assert before_reset.startswith('stockanalyst-before-reset-') and before_reset.endswith('Z.dump')
    assert manual.startswith('stockanalyst-manual-') and manual.endswith('Z.dump')


def test_only_the_owner_can_read_the_backups(scripts):
    scripts.backup()
    [name] = scripts.backups()
    assert scripts.backup_dir.stat().st_mode & 0o777 == 0o700
    assert (scripts.backup_dir / name).stat().st_mode & 0o777 == 0o600


@pytest.mark.parametrize(
    'failure',
    [
        {'dump_status': 1},
        {'dump': 'read', 'dump_status': 1},
        {'dump': 'truncated'},
        {'dump': ''},
    ],
)
def test_a_failed_backup_is_an_error_and_changes_no_file(scripts, failure):
    earlier = daily_backups(20)
    for name in earlier:
        scripts.add_backup(name)
    result = scripts.backup('daily', **failure)
    assert result.returncode != 0
    assert 'Backup failed' in result.stderr
    assert scripts.backups() == earlier


def test_a_folder_that_cannot_be_created_is_an_error(scripts):
    scripts.backup_dir.parent.write_text('a file where the folder should be')
    result = scripts.backup()
    assert result.returncode != 0
    assert "can't create" in result.stderr


@pytest.mark.parametrize('label', ['../escape', 'daily-2', 'Two words'])
def test_labels_that_would_confuse_the_file_names_are_rejected(scripts, label):
    assert scripts.backup(label).returncode != 0
    assert scripts.backups() == []


def test_a_daily_backup_deletes_only_the_oldest_daily_ones(scripts):
    others = [
        'stockanalyst-before-reset-2025-01-01T000000Z.dump',
        'stockanalyst-daily-extra-2025-01-01T000000Z.dump',
        'stockanalyst-manual-2025-01-01T000000Z.dump',
    ]
    for name in daily_backups(16) + others:
        scripts.add_backup(name)
    assert scripts.backup('daily').returncode == 0
    kept = scripts.backups()
    assert set(others) <= set(kept)
    daily = [name for name in kept if name not in others]
    assert len(daily) == 14
    assert daily[:13] == daily_backups(16)[3:]


def test_other_backups_delete_nothing(scripts):
    for name in daily_backups(16):
        scripts.add_backup(name)
    assert scripts.backup('manual').returncode == 0
    assert len(scripts.backups()) == 17


def test_restoring_backs_up_the_current_data_first(scripts):
    backup = scripts.add_backup('chosen.dump')
    result = scripts.restore(str(backup), answer='y\n')
    assert result.returncode == 0, result.stderr
    assert str(backup) in result.stdout and 'stocks' in result.stdout
    assert any(name.startswith('stockanalyst-before-restore-') for name in scripts.backups())
    calls = scripts.docker_log.read_text()
    assert calls.index('pg_dump') < calls.index('--single-transaction')


@pytest.mark.parametrize('answer', ['', '\n', 'n\n', 'yes please\n'])
def test_a_restore_that_is_not_confirmed_does_nothing(scripts, answer):
    backup = scripts.add_backup('chosen.dump')
    assert scripts.restore(str(backup), answer=answer).returncode != 0
    assert not scripts.docker_was_asked_to('--single-transaction')
    assert scripts.backups() == ['chosen.dump']


def test_a_restore_stops_if_the_current_data_cannot_be_backed_up(scripts):
    backup = scripts.add_backup('chosen.dump')
    assert scripts.restore(str(backup), answer='y\n', dump_status=1).returncode != 0
    assert not scripts.docker_was_asked_to('--single-transaction')


def test_a_damaged_or_missing_file_is_not_restored(scripts):
    damaged = scripts.add_backup('damaged.dump', content='truncated')
    for file in (str(damaged), 'missing.dump', ''):
        assert scripts.restore(file, answer='y\n').returncode != 0
    assert not scripts.docker_was_asked_to('--single-transaction')


def test_restoring_into_another_database_makes_no_backup(scripts):
    backup = scripts.add_backup('chosen.dump')
    assert scripts.restore(str(backup), 'restore_check', answer='y\n').returncode == 0
    assert scripts.docker_was_asked_to('sh restore_check')
    assert scripts.backups() == ['chosen.dump']


def test_naming_the_app_database_still_backs_it_up(scripts):
    backup = scripts.add_backup('chosen.dump')
    assert scripts.restore(str(backup), 'stocks', answer='y\n').returncode == 0
    assert len(scripts.backups()) == 2


def test_a_reset_backs_up_before_deleting(scripts):
    assert scripts.run('make', 'db-reset', answer='y\n').returncode == 0
    assert any(name.startswith('stockanalyst-before-reset-') for name in scripts.backups())
    calls = scripts.docker_log.read_text()
    assert calls.index('pg_dump') < calls.index('down -v')


def test_a_reset_stops_if_the_backup_fails(scripts):
    result = scripts.run('make', 'db-reset', answer='y\n', dump_status=1)
    assert result.returncode != 0
    assert 'Nothing was deleted' in result.stderr
    assert not scripts.docker_was_asked_to('down -v')


def test_a_reset_that_is_not_confirmed_does_nothing(scripts):
    scripts.run('make', 'db-reset', answer='n\n')
    assert scripts.docker_log.read_text() == ''


def test_a_reset_can_skip_the_backup_and_says_so(scripts):
    result = scripts.run('make', 'db-reset', 'SKIP_BACKUP=1', answer='y\n', dump_status=1)
    assert result.returncode == 0
    assert 'WITHOUT a backup' in result.stdout + result.stderr
    assert scripts.docker_was_asked_to('down -v')
    assert scripts.backups() == []


@pytest.mark.parametrize('database', ['dbname=stocks', 'postgresql:///stocks', 'host=localhost dbname=stocks'])
def test_a_connection_string_cannot_avoid_the_backup(scripts, database):
    backup = scripts.add_backup('chosen.dump')
    assert scripts.restore(str(backup), database, answer='y\n').returncode != 0
    assert not scripts.docker_was_asked_to('--single-transaction')


def test_a_restore_that_fails_is_an_error_and_applies_no_schema(scripts):
    backup = scripts.add_backup('chosen.dump')
    result = scripts.run('make', 'db-restore', f'FILE={backup}', answer='y\n', restore_status=1)
    assert result.returncode != 0
    assert 'the database is as it was' in result.stderr
    assert 'Applying' not in result.stdout


def test_a_relative_backup_folder_is_rejected(scripts):
    result = scripts.run('env', 'BACKUP_DIR=relative', 'scripts/db_backup.sh')
    assert result.returncode != 0
    assert not (scripts.project / 'relative').exists()


def test_the_daily_backup_uses_the_project_and_the_chosen_folder(scripts):
    assert scripts.run('make', 'db-backup-schedule', 'BACKUP_DIR=/mnt/my backups').returncode == 0
    service = scripts.scheduled_service()
    assert f'WorkingDirectory={scripts.project}\n' in service
    assert 'BACKUP_DIR=/mnt/my backups"\n' in service


@pytest.mark.parametrize('folder', ['/mnt/R&D', '/mnt/100%home', '/mnt/a|b', 'relative', ''])
def test_a_folder_that_systemd_would_misread_is_not_scheduled(scripts, folder):
    result = scripts.run('make', 'db-backup-schedule', f'BACKUP_DIR={folder}')
    assert result.returncode != 0
    assert 'BACKUP_DIR' in result.stderr
    assert scripts.scheduled_service() is None


def test_the_status_shows_the_latest_backup(scripts):
    assert 'Latest backup: none' in scripts.run('make', 'db-status').stdout
    older, latest = 'stockanalyst-manual-older.dump', 'stockanalyst-daily-latest.dump'
    for day, name in enumerate([older, latest]):
        os.utime(scripts.add_backup(name), times=(day * 86400, day * 86400))
    status = scripts.run('make', 'db-status').stdout
    assert latest in status and older not in status
