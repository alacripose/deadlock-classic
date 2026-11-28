import unittest

from classic.vdf import parse


class VdfTest(unittest.TestCase):
    def test_nested_library(self):
        text = r'"libraryfolders" { "0" { "path" "C:\\Steam" } "1" { "path" "D:\\Library" } }'
        data = parse(text)
        self.assertEqual(data["libraryfolders"]["0"]["path"], "C:\\Steam")
        self.assertEqual(data["libraryfolders"]["1"]["path"], "D:\\Library")

    def test_old_style_entry(self):
        text = r'"LibraryFolders" { "1" "D:\\SteamLibrary" }'
        data = parse(text)
        self.assertEqual(data["LibraryFolders"]["1"], "D:\\SteamLibrary")

    def test_escaped_quote(self):
        text = r'"key" "say \"hi\""'
        data = parse(text)
        self.assertEqual(data["key"], 'say "hi"')

    def test_empty(self):
        self.assertEqual(parse(""), {})

    def test_bad_value(self):
        with self.assertRaises(ValueError):
            parse('"key" {')


if __name__ == "__main__":
    unittest.main()
