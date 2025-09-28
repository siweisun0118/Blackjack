"""Parse strategy CSV files into json files."""
import csv
import json


def parse_files():
    splitting_file = './Basic Strategy/pair_splitting.csv'
    soft_totals_file = './Basic Strategy/soft_totals.csv'
    hard_totals_file = './Basic Strategy/hard_totals.csv'

    splitting_dev_file = './Basic Strategy Deviations/pair_splitting.csv'
    soft_totals_dev_file = './Basic Strategy Deviations/soft_totals.csv'
    hard_totals_dev_file = './Basic Strategy Deviations/hard_totals.csv'

    parse_splitting(splitting_file)

def parse_splitting(in_file):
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
            for el in row[1:]:
                for upcard in header:
                    strategy_dict[hand][upcard] = el

    write_to_json(in_file, strategy_dict)

def write_to_json(in_file, strategy_dict):
    """Write results to file in JSON format."""
    out_file = in_file[:-4] + '.json'
    with open(out_file, 'w', encoding='utf-8') as f:
        json.dump(strategy_dict, f, indent=4)
