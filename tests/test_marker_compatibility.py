"""Legacy DB markers must participate in selection before fixtures execute."""
import os
import subprocess
import sys

import pytest
from etl.config import PROJECT_ROOT


@pytest.mark.parametrize('level', ['function', 'class', 'module'])
def test_db_alias_obeys_both_selections(tmp_path, level):
    db_test = 'def test_database():\n    raise AssertionError("DB test entered pure selection")\n'
    if level == 'function':
        text = 'import pytest\n@pytest.mark.db\n' + db_test
    elif level == 'class':
        text = 'import pytest\n@pytest.mark.db\nclass TestDatabase:\n    def test_database(self):\n        raise AssertionError("DB test entered pure selection")\n'
    else:
        text = 'import pytest\npytestmark=pytest.mark.db\n' + db_test
    path = tmp_path/'test_synthetic.py'
    (tmp_path/'conftest.py').write_text('from tests.conftest import pytest_collection_modifyitems, pure_database_tripwire\n',encoding='utf-8')
    path.write_text(text, encoding='utf-8')
    (tmp_path/'test_pure.py').write_text('def test_pure():\n    assert True\n',encoding='utf-8')
    env = {**os.environ, 'PYTHONPATH': str(PROJECT_ROOT)}
    # Keep the temporary config on the same drive as tmp_path. Using the
    # project's pytest.ini directly makes pytest compute a cross-drive rootdir
    # on Windows and scan C:\Documents and Settings during collection.
    local_ini = tmp_path / 'pytest.ini'
    local_ini.write_text(
        '[pytest]\n'
        f'pythonpath = {PROJECT_ROOT.as_posix()}\n'
        'markers =\n'
        '    db: legacy alias for a test that needs MySQL (also marked integration)\n'
        '    integration: opens MySQL, directly or through fixtures\n',
        encoding='utf-8',
    )
    for selection, collect in [('not integration', False), ('integration', True)]:
        args = [sys.executable, '-B', '-m', 'pytest', '-c', str(local_ini), str(tmp_path), '-m', selection, '-q', '-o', 'addopts=']
        if collect:
            args.append('--collect-only')
        result = subprocess.run(args, cwd=tmp_path, env=env, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=60)
        assert result.returncode == 0, result.stdout + result.stderr
        if collect:
            assert 'test_database' in result.stdout and 'test_pure' not in result.stdout
        else:
            assert '1 passed' in result.stdout and '1 deselected' in result.stdout
