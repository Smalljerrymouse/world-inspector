import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from worldinspector.app import save
from worldinspector import locales


class Languages(unittest.TestCase):
    def test_templates(self):
        for file in Path(locales.__file__).parent.glob('*.html'):
            with self.subTest(page=file.name):
                self.assertNotRegex(locales.english(file.read_text(encoding='utf8')), '[一-龥]')

    def test_single_file(self):
        with TemporaryDirectory() as d:
            path = Path(d)/'world'
            path.mkdir()
            report = save(path, d, {'mode':'mods','name':'</script><script>boom'}, lang='en')
            text = report.read_text(encoding='utf8')
            self.assertIn('Mod dependencies', text)
            self.assertIn('依赖与升级检查', text)
            self.assertNotIn('</script><script>boom', text)

    def test_messages(self):
        self.assertEqual(locales.translate('服务端','en'), 'Server')
        self.assertEqual(locales.translate('服务端','zh'), '服务端')
        self.assertEqual(locales.translate('缺少必需依赖','en'), 'Required dependency missing')
