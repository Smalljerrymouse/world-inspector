"""Build a reproducible offline example with synthetic metadata only."""
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tests.test_mods import FAB, jar
from worldinspector.app import save
from worldinspector.mods import inspect_mods


def demo():
    with TemporaryDirectory() as tmp:
        before = Path(tmp) / 'before'
        after = Path(tmp) / 'after'
        before.mkdir()
        after.mkdir()
        for folder in [before, after]:
            jar(folder, 'orchard', depends={'harvest_api': '>=1.0'})
            jar(folder, 'market', depends={'orchard': '*'})
            jar(folder, 'kitchen', depends={'orchard': '*', 'utensils': '>=2'})
        jar(before, 'harvest_api')
        jar(before, 'utensils', version='2.1')
        jar(after, 'utensils', version='1.8')
        result = inspect_mods(before, dict(FAB, side='client'), target=after)
        assert result['stats']['newErrors'] == 2
        assert result['paths']['market'] == ['market', 'orchard', 'harvest_api']
        print(save(before, Path.cwd()/'WorldInspector-Reports', result, after))


if __name__ == '__main__':
    demo()
