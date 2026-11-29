import unittest

from classic import panorama


class PanoramaTests(unittest.TestCase):
    def test_inject_adds_include_and_badge_once(self):
        layout = (
            '<root>\n'
            '\t<styles>\n'
            '\t\t<include src="s2r://panorama/styles/base.vcss" />\n'
            '\t</styles>\n'
            '\t<Panel id="BrawlMsg">\n'
            '\t\t<Panel class="brawl_icon" />\n'
            '\t\t<Label text="#Citadel_StreetBrawl_Tooltip_Modified" />\n'
            '\t</Panel>\n'
            '</root>\n'
        )
        result = panorama.inject_layout(layout)
        self.assertIn(panorama.INCLUDE, result)
        self.assertIn('id="ClassicMsg"', result)
        self.assertIn("#DeadlockClassic_Tooltip_Modified", result)
        self.assertEqual(result, panorama.inject_layout(result))

    def test_inject_refuses_layout_without_brawl_panel(self):
        with self.assertRaises(Exception):
            panorama.inject_layout("<root><styles></styles></root>")


if __name__ == "__main__":
    unittest.main()
