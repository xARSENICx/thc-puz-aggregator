#!/usr/bin/env python3
"""
THC-PUZ-Aggregator: Scrape → Infer Grid → Write .puz
Usage: python thc-puz-aggregator.py DD/MM/YYYY
"""
import sys
import re
from scraper import get_clues_from_blog
from grid_inferrer import infer_grid, print_grid
from puz_writer import create_puz


def parse_lengths(clue_list):
    """Extract clue number -> total length from clue strings like '1 Some clue (6)'."""
    lengths = {}
    for clue_str in clue_list:
        m = re.match(r"(\d+)\s+.*\(([\d,\-]+)\)\s*$", clue_str)
        if m:
            num = int(m.group(1))
            len_str = m.group(2)
            total = sum(int(x) for x in re.split(r'[,\-]', len_str))
            lengths[num] = total
    return lengths


def main():
    if len(sys.argv) != 2:
        print("Usage: python thc-puz-aggregator.py DD/MM/YYYY")
        sys.exit(1)
    
    date_arg = sys.argv[1]
    
    # Step 1: Scrape
    print(f"[1/3] Scraping blog for {date_arg}...")
    try:
        data = get_clues_from_blog(date_arg)
    except Exception as e:
        print(f"[-] Scraper error: {e}")
        sys.exit(1)
    
    print(f"      Title: {data['Title']}")
    print(f"      Author: {data['Author']}")
    print(f"      Across clues: {len(data['ACROSS CLUES'])}, Down clues: {len(data['DOWN CLUES'])}")
    
    # Step 2: Infer grid
    print("[2/3] Inferring grid via CSP...")
    across_lengths = parse_lengths(data["ACROSS CLUES"])
    down_lengths = parse_lengths(data["DOWN CLUES"])
    
    grid = infer_grid(across_lengths, down_lengths)
    if grid is None:
        print("[-] CSP inference failed. Could not determine grid layout.")
        sys.exit(1)
    
    print("      Grid inferred successfully!")
    print_grid(grid)
    
    # Step 3: Write .puz
    # Extract puzzle number for filename
    num_match = re.search(r"No\.\s*(\d+)", data["Title"])
    puzzle_num = num_match.group(1) if num_match else "Unknown"
    import os
    if not os.path.exists("Puzzles"):
        os.makedirs("Puzzles")
    filename = os.path.join("Puzzles", f"THC-{puzzle_num}.puz")
    
    print(f"[3/3] Writing {filename}...")
    create_puz(grid, data, filename)
    print(f"[+] Done! Output saved in Puzzles folder: {filename}")


if __name__ == "__main__":
    main()
