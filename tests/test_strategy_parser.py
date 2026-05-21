"""Unit tests for shared/strategy_parser.py."""
import csv
import json
import os

from shared import strategy_parser


class TestStrategyParser:
    def test_parse_csv_creates_dict(self, tmp_path):
        """parse_csv writes a JSON dict with the expected key/value shape."""
        path = tmp_path / 'test.csv'
        with open(path, 'w', encoding='utf-8', newline='') as f:
            writer = csv.writer(f)
            writer.writerow(['hand', '2', '3', '4'])
            writer.writerow(['10', 'S', 'S', 'D'])
            writer.writerow(['11', 'D', 'D', 'D'])

        strategy_parser.parse_csv(str(path))
        json_path = str(path)[:-4] + '.json'
        assert os.path.isfile(json_path)

        with open(json_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
        assert data['10']['3'] == 'S'
        assert data['11']['4'] == 'D'

    def test_write_to_json_swaps_extension(self, tmp_path):
        """write_to_json swaps a .csv extension for .json on output."""
        path = tmp_path / 'foo.csv'
        strategy_parser.write_to_json(str(path), {'a': 1})
        assert os.path.isfile(str(path)[:-4] + '.json')

    def test_parse_files_invocation_smoke(self):
        """parse_files runs against the repo's bundled CSVs and produces JSONs."""
        strategy_parser.parse_files()
        assert os.path.isfile(strategy_parser.SPLITTING_JSON)
        assert os.path.isfile(strategy_parser.HARD_TOTALS_JSON)
        assert os.path.isfile(strategy_parser.SOFT_TOTALS_JSON)
