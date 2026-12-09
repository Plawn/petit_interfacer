import os
import re
import unittest

README = os.path.join(os.path.dirname(__file__), '..', '..', 'readme.md')


@unittest.skipUnless(os.path.exists(README), 'readme.md not available')
class ReadmeExamplesTests(unittest.TestCase):
    def test_python_examples_run(self):
        with open(README) as f:
            blocks = re.findall(r'```python\n(.*?)```', f.read(), re.S)
        self.assertTrue(blocks)
        for i, block in enumerate(blocks):
            with self.subTest(block=i):
                exec(compile(block, f'readme_block_{i}', 'exec'), {'__name__': f'readme_block_{i}'})
