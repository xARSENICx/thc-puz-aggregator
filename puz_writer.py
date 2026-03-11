"""
PUZ file writer using puzpy.
Takes inferr grid + scraper output and produces a standard .puz file.
"""
import puz
import re


def create_puz(grid, scraper_data, filename):
    """
    Create a .puz file from an inferred grid and scraper data.
    
    Args:
        grid: 15x15 list of lists ('.' for black, '0' for light)
        scraper_data: dict with Title, Author, ACROSS CLUES, DOWN CLUES, ANSWERS
        filename: output .puz filename
    """
    height = len(grid)
    width = len(grid[0])
    
    # Parse answers into a lookup: {("1","A"): "TULIPS", ...}
    answer_map = {}
    for ans_entry in scraper_data["ANSWERS"]:
        m = re.match(r"(\d+)([AD])\s+(.+)", ans_entry)
        if m:
            answer_map[(m.group(1), m.group(2))] = m.group(3)
    
    # Number the cells and build solution grid
    solution = [['.' if grid[r][c] == '.' else '?' for c in range(width)] for r in range(height)]
    clue_numbers = {}  # (r,c) -> number
    num = 0
    
    for r in range(height):
        for c in range(width):
            if grid[r][c] == '.':
                continue
            starts_a = (c == 0 or grid[r][c-1] == '.') and (c < width - 1 and grid[r][c+1] != '.')
            starts_d = (r == 0 or grid[r-1][c] == '.') and (r < height - 1 and grid[r+1][c] != '.')
            if starts_a or starts_d:
                num += 1
                clue_numbers[(r, c)] = num
                
                # Fill in across answer
                if starts_a and (str(num), 'A') in answer_map:
                    ans = answer_map[(str(num), 'A')]
                    for k, ch in enumerate(ans):
                        if c + k < width:
                            solution[r][c + k] = ch
                
                # Fill in down answer
                if starts_d and (str(num), 'D') in answer_map:
                    ans = answer_map[(str(num), 'D')]
                    for k, ch in enumerate(ans):
                        if r + k < height:
                            solution[r + k][c] = ch
    
    # Build solution string
    solution_str = ''.join(''.join(row) for row in solution)
    
    # Build fill string (player state): '.' for black, '-' for empty light
    fill_str = ''.join('.' if c == '.' else '-' for c in solution_str)
    
    # Build ordered clue list (standard .puz order: for each numbered cell, across then down)
    # Parse clue text from scraper data
    across_clue_map = {}
    for clue_str in scraper_data["ACROSS CLUES"]:
        m = re.match(r"(\d+)\s+(.+)", clue_str)
        if m:
            across_clue_map[m.group(1)] = m.group(2)
    
    down_clue_map = {}
    for clue_str in scraper_data["DOWN CLUES"]:
        m = re.match(r"(\d+)\s+(.+)", clue_str)
        if m:
            down_clue_map[m.group(1)] = m.group(2)
    
    ordered_clues = []
    for r in range(height):
        for c in range(width):
            if (r, c) in clue_numbers:
                n = str(clue_numbers[(r, c)])
                starts_a = (c == 0 or grid[r][c-1] == '.') and (c < width - 1 and grid[r][c+1] != '.')
                starts_d = (r == 0 or grid[r-1][c] == '.') and (r < height - 1 and grid[r+1][c] != '.')
                if starts_a and n in across_clue_map:
                    ordered_clues.append(across_clue_map[n])
                if starts_d and n in down_clue_map:
                    ordered_clues.append(down_clue_map[n])
    
    # Create puz object
    p = puz.Puzzle()
    p.title = scraper_data.get("Title", "The Hindu Crossword")
    p.author = scraper_data.get("Author", "Unknown")
    p.width = width
    p.height = height
    p.solution = solution_str
    p.fill = fill_str
    p.clues = ordered_clues
    
    p.save(filename)
    return filename
