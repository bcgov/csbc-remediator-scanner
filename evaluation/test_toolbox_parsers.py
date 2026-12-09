import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools.toolbox.errors import ParserError  # noqa: E402
from tools.toolbox.parsers import parse_nmap_xml, parse_zap_json  # noqa: E402

HOST = ('<?xml version="1.0"?><nmaprun><host><status state="up"/>'
        '<address addr="127.0.0.1" addrtype="ipv4"/><ports><port protocol="tcp" portid="8080">'
        '<state state="open"/><service name="http"/>{}</port></ports></host></nmaprun>')


class ParserTests(unittest.TestCase):
    def test_nmap_and_zap_refuse_unsafe_documents(self):  # parsers.py:80-82,128-129,283-284
        for parse, data in ((parse_nmap_xml, b'<!DOCTYPE a [<!ENTITY x "y">]><nmaprun/>'),
                            (parse_nmap_xml, b"<other/>"), (parse_zap_json, b"{}")):
            with self.assertRaises(ParserError):
                parse(data)


if __name__ == "__main__":
    unittest.main()
