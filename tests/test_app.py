import unittest


class AppEntryTests(unittest.TestCase):
    def test_app_module_imports_and_exposes_main(self):
        from rhi_mynd import app

        self.assertTrue(callable(app.main))

    def test_root_launcher_imports(self):
        import importlib.util
        import os

        path = os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
            "mynd_app.py")
        spec = importlib.util.spec_from_file_location("mynd_app", path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        self.assertTrue(callable(module.main))


if __name__ == "__main__":
    unittest.main()
