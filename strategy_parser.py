"""Parse strategy CSV files into json files."""
import csv
import json


SPLITTING_CSV = './Basic Strategy/pair_splitting.csv'
SOFT_TOTALS_CSV = './Basic Strategy/soft_totals.csv'
HARD_TOTALS_CSV = './Basic Strategy/hard_totals.csv'
SPLITTING_DEV_CSV = './Basic Strategy Deviations/pair_splitting.csv'
SOFT_TOTALS_DEV_CSV = './Basic Strategy Deviations/soft_totals.csv'
HARD_TOTALS_DEV_CSV = './Basic Strategy Deviations/hard_totals.csv'

SPLITTING_JSON = './Basic Strategy/pair_splitting.json'
SOFT_TOTALS_JSON = './Basic Strategy/soft_totals.json'
HARD_TOTALS_JSON = './Basic Strategy/hard_totals.json'
SPLITTING_DEV_JSON = './Basic Strategy Deviations/pair_splitting.json'
SOFT_TOTALS_DEV_JSON = './Basic Strategy Deviations/soft_totals.json'
HARD_TOTALS_DEV_JSON = './Basic Strategy Deviations/hard_totals.json'

def parse_files():
    """List of files that need to be parsed"""
    parse_csv(SPLITTING_CSV)
    parse_csv(SOFT_TOTALS_CSV)
    parse_csv(HARD_TOTALS_CSV)
    parse_csv(SPLITTING_DEV_CSV)
    parse_csv(SOFT_TOTALS_DEV_CSV)
    parse_csv(HARD_TOTALS_DEV_CSV)

def parse_csv(in_file):
    """Parse splitting basic strategy."""
    strategy_dict = {}
    with open(in_file, 'r', encoding='utf-8') as f:
        csvreader = csv.reader(f)

        # Handle header row
        header = next(csvreader)[1:]

        # Handle remaining rows
        for row in csvreader:
            hand = row[0]
            strategy_dict[hand] = {}
            for i,el in enumerate(row[1:]):
                strategy_dict[hand][header[i]] = el

    write_to_json(in_file, strategy_dict)

def write_to_json(in_file, strategy_dict):
    """Write results to file in JSON format."""
    out_file = in_file[:-4] + '.json'
    with open(out_file, 'w', encoding='utf-8') as f:
        json.dump(strategy_dict, f, indent=4)
