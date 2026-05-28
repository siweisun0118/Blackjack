"""Unit tests for shared/strategy_parser.py."""
import json

from shared import strategy_parser


def _write_csv(path, rows):
    """Write the given rows to a CSV file at ``path``."""
    path.write_text('\n'.join(','.join(row) for row in rows) + '\n', encoding='utf-8')


def test_parse_csv_produces_nested_json(tmp_path):
    """parse_csv turns a strategy CSV into a nested {hand: {dealer: action}} JSON."""
    csv_path = tmp_path / 'sample.csv'
    _write_csv(csv_path, [
        ['', '2', '3', 'T'],
        ['16', 'S', 'H', 'H'],
        ['17', 'S', 'S', 'S'],
    ])
    strategy_parser.parse_csv(str(csv_path))

    json_path = tmp_path / 'sample.json'
    assert json_path.exists()
    data = json.loads(json_path.read_text(encoding='utf-8'))
    assert data['16']['2'] == 'S'
    assert data['16']['T'] == 'H'
    assert data['17']['3'] == 'S'


def test_write_to_json_replaces_extension(tmp_path):
    """write_to_json writes the dict to a .json file beside the source .csv."""
    in_file = str(tmp_path / 'data.csv')
    strategy_parser.write_to_json(in_file, {'A': {'2': 'Y'}})
    out_path = tmp_path / 'data.json'
    assert out_path.exists()
    assert json.loads(out_path.read_text(encoding='utf-8')) == {'A': {'2': 'Y'}}
