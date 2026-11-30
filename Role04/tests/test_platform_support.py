"""Portable startup and Windows staging regressions, without model downloads."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from platform_support import acquire_server_lock, stage_directory, python_environment


class PlatformTests(unittest.TestCase):
    def test_stale_lock_reused_live_lock_excluded_and_exit_releases(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / '.gui-server.lock'
            path.write_text('99999999')
            code = ('from platform_support import acquire_server_lock; '
                    'import sys; lock=acquire_server_lock(sys.argv[1])')
            env = {**python_environment(), 'PYTHONPATH': str(Path(__file__).resolve().parents[1] / 'scripts')}
            with acquire_server_lock(path):
                result = subprocess.run([sys.executable, '-c', code, str(path)], env=env, capture_output=True)
                self.assertNotEqual(result.returncode, 0)
            result = subprocess.run([sys.executable, '-c', code, str(path)], env=env, capture_output=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            with acquire_server_lock(path):
                self.assertEqual(path.read_text(), str(os.getpid()))

    def test_windows_stages_without_symlink_permission(self):
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / 'source'
            target = Path(folder) / 'target'
            source.mkdir()
            (source / '한글.txt').write_text('내용', encoding='utf-8')
            with patch('platform_support.os.name', 'nt'), patch.object(Path, 'symlink_to', side_effect=OSError('privilege')):
                stage_directory(source, target)
            self.assertFalse(target.is_symlink())
            self.assertEqual((target / '한글.txt').read_text(encoding='utf-8'), '내용')
            (target / '한글.txt').write_text('changed', encoding='utf-8')
            self.assertEqual((source / '한글.txt').read_text(encoding='utf-8'), '내용')

    def test_nested_team_updater_uses_portable_staging(self):
        import refresh_workspace
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / 'source').mkdir()
            (root / 'source' / '한글.txt').write_text('text', encoding='utf-8')
            (root / 'update_data.py').write_text(
                "from pathlib import Path\ndef update(root, runner, snapshot):\n"
                "    (root/'target').symlink_to(root/'source', target_is_directory=True)\n",
                encoding='utf-8')
            import shutil
            with patch('refresh_workspace.stage_directory', side_effect=shutil.copytree) as staging:
                refresh_workspace.main(root)
            staging.assert_called_once_with(root.resolve() / 'source', root.resolve() / 'target')
            self.assertFalse((root / 'target').is_symlink())
            self.assertEqual((root / 'target' / '한글.txt').read_text(), 'text')


if __name__ == '__main__':
    unittest.main()
