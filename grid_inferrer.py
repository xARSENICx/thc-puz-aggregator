"""
CSP Grid Inferrer for UK-style crosswords.
"""


def infer_grid(across_lengths, down_lengths, width=15, height=15):
    """
    Infer a crossword grid layout from clue numbers and their lengths.
    
    Args:
        across_lengths: dict mapping clue number -> total length for across clues
        down_lengths: dict mapping clue number -> total length for down clues
        width: grid width (default 15)
        height: grid height (default 15)
    
    Returns:
        A width*height grid (list of lists) with '.' for black cells and '0' for
        light cells, or None if no valid grid could be found.
    """
    # Build the lights array (1-indexed)
    all_nums = sorted(set(list(across_lengths.keys()) + list(down_lengths.keys())))
    max_num = max(all_nums) if all_nums else 0
    
    # lights[i] = {'A': length, 'D': length} for clue number i
    lights = [None]  # index 0 unused
    for i in range(1, max_num + 1):
        entry = {}
        if i in across_lengths:
            entry['A'] = across_lengths[i]
        if i in down_lengths:
            entry['D'] = down_lengths[i]
        if entry:
            lights.append(entry)
        else:
            # Missing clue number — gap in sequence
            lights.append(None)
    
    # Validate: no gaps allowed
    for i in range(1, len(lights)):
        if lights[i] is None:
            return None  # can't have missing clue numbers
    
    # Symmetry function: 180 degree rotation
    def sym_180(r, c):
        return (height - 1 - r, width - 1 - c)
    
    # Try candidates: 4 chequered patterns + 1 non-chequered
    candidates = []
    
    # Chequered patterns
    for rowpar in range(2):
        for colpar in range(2):
            grid = [['_'] * width for _ in range(height)]
            for r in range(height):
                for c in range(width):
                    if (r % 2) != rowpar and (c % 2) != colpar:
                        grid[r][c] = '.'
            candidates.append(grid)
    
    # Non-chequered
    candidates.append([['_'] * width for _ in range(height)])
    
    for base_grid in candidates:
        inferrer = GridInferrer(base_grid, lights, width, height, sym_180)
        results = []
        inferrer.infer(results, label_idx=1, cursor_r=0, cursor_c=0)
        if results:
            return results[0]
    
    return None


class GridInferrer:
    def __init__(self, grid, lights, w, h, sym_fn):
        self.w = w
        self.h = h
        self.grid = [row[:] for row in grid]  # deep copy
        self.lights = lights  # 1-indexed
        self.sym = sym_fn
    
    def clone(self):
        new = GridInferrer.__new__(GridInferrer)
        new.w = self.w
        new.h = self.h
        new.grid = [row[:] for row in self.grid]
        new.lights = self.lights  # shared, read-only
        new.sym = self.sym
        return new
    
    def set_grid(self, r, c, val):
        """Set cell (r,c) and its symmetric counterpart. Returns False on conflict."""
        if not (0 <= r < self.h and 0 <= c < self.w):
            return False
        if self.grid[r][c] != '_' and self.grid[r][c] != val:
            return False
        sr, sc = self.sym(r, c)
        if self.grid[sr][sc] != '_' and self.grid[sr][sc] != val:
            return False
        self.grid[r][c] = val
        self.grid[sr][sc] = val
        # no4x4 enforcement: if we just placed a '0' and 3 neighbors in a 
        # 2x2 block are also '0', force the 4th to be '.'
        if val == '0':
            if not self._enforce_no4x4(r, c):
                return False
        return True
    
    def _enforce_no4x4(self, r, c):
        """If placing '0' at (r,c) creates three '0's in a 2x2, force the 4th to '.'."""
        for dr, dc in [(-1, -1), (-1, 0), (0, -1), (0, 0)]:
            # Check the 2x2 block with top-left at (r+dr, c+dc)
            tr, tc = r + dr, c + dc
            if not (0 <= tr < self.h - 1 and 0 <= tc < self.w - 1):
                continue
            cells = [(tr, tc), (tr, tc+1), (tr+1, tc), (tr+1, tc+1)]
            zeros = sum(1 for cr, cc in cells if self.grid[cr][cc] == '0')
            undecided = [(cr, cc) for cr, cc in cells if self.grid[cr][cc] == '_']
            if zeros == 3 and len(undecided) == 1:
                ur, uc = undecided[0]
                if not self.set_grid(ur, uc, '.'):
                    return False
        return True
    
    def can_start_a(self, r, c):
        """Can an across light start at (r,c)?"""
        if not (0 <= r < self.h and 0 <= c < self.w):
            return False
        if self.grid[r][c] == '.':
            return False
        if (c == 0 or self.grid[r][c-1] == '.') and \
           (c < self.w - 1 and self.grid[r][c+1] != '.'):
            return True
        return False
    
    def can_start_d(self, r, c):
        """Can a down light start at (r,c)?"""
        if not (0 <= r < self.h and 0 <= c < self.w):
            return False
        if self.grid[r][c] == '.':
            return False
        if (r == 0 or self.grid[r-1][c] == '.') and \
           (r < self.h - 1 and self.grid[r+1][c] != '.'):
            return True
        return False
    
    def can_start(self, r, c):
        return self.can_start_a(r, c) or self.can_start_d(r, c)
    
    def _next_cell(self, r, c):
        """Return next cell in row-major order, or None."""
        c += 1
        if c >= self.w:
            c = 0
            r += 1
        if r >= self.h:
            return None
        return (r, c)
    
    def map_light(self, direction, length, cursor_r, cursor_c, start_r, start_c):
        """
        Place a light of given direction and length at (cursor_r, cursor_c).
        Blacken all cells from (start_r, start_c) up to cursor that could 
        be spurious starts. Returns a new GridInferrer or None on conflict.
        """
        if length <= 1:
            return None
        
        mapped = self.clone()
        
        # Blacken cells between start and cursor that could be starts
        r, c = start_r, start_c
        while (r, c) != (cursor_r, cursor_c):
            if r >= self.h:
                return None
            if mapped.can_start(r, c):
                # Try to blacken this cell
                if mapped.grid[r][c] == '_' or mapped.grid[r][c] == '.':
                    if not mapped.set_grid(r, c, '.'):
                        # Can't blacken, try to prevent it being a start
                        if mapped.can_start_a(r, c):
                            nr, nc = r, c + 1
                            if nr < self.h and nc < self.w:
                                if not mapped.set_grid(nr, nc, '.'):
                                    return None
                        if mapped.can_start_d(r, c):
                            nr, nc = r + 1, c
                            if nr < self.h and nc < self.w:
                                if not mapped.set_grid(nr, nc, '.'):
                                    return None
                else:
                    # It's '0' and it's a start — conflict
                    return None
            
            nxt = mapped._next_cell(r, c)
            if nxt is None:
                return None
            r, c = nxt
        
        # Now place the actual light
        if direction == 'A':
            if not mapped.can_start_a(cursor_r, cursor_c):
                return None
            for k in range(length):
                cc = cursor_c + k
                if cc >= self.w or cursor_r >= self.h:
                    return None
                # Must stay on same row
                if not mapped.set_grid(cursor_r, cc, '0'):
                    return None
            # Cell after light must be black (if exists and same row)
            end_c = cursor_c + length
            if end_c < self.w:
                if not mapped.set_grid(cursor_r, end_c, '.'):
                    return None
        
        elif direction == 'D':
            if not mapped.can_start_d(cursor_r, cursor_c):
                return None
            for k in range(length):
                rr = cursor_r + k
                if rr >= self.h:
                    return None
                if not mapped.set_grid(rr, cursor_c, '0'):
                    return None
            # Cell after light must be black (if exists and same col)
            end_r = cursor_r + length
            if end_r < self.h:
                if not mapped.set_grid(end_r, cursor_c, '.'):
                    return None
        
        # Cell before light must be black
        if direction == 'A' and cursor_c > 0:
            if not mapped.set_grid(cursor_r, cursor_c - 1, '.'):
                return None
        if direction == 'D' and cursor_r > 0:
            if not mapped.set_grid(cursor_r - 1, cursor_c, '.'):
                return None
        
        return mapped
    
    def is_connected(self):
        """Check that all non-black cells are connected via BFS."""
        cells = []
        for r in range(self.h):
            for c in range(self.w):
                if self.grid[r][c] != '.':
                    cells.append((r, c))
        if not cells:
            return False
        
        visited = set()
        queue = [cells[0]]
        visited.add(cells[0])
        while queue:
            r, c = queue.pop(0)
            for dr, dc in [(-1,0),(1,0),(0,-1),(0,1)]:
                nr, nc = r+dr, c+dc
                if 0 <= nr < self.h and 0 <= nc < self.w and \
                   (nr, nc) not in visited and self.grid[nr][nc] != '.':
                    visited.add((nr, nc))
                    queue.append((nr, nc))
        
        return len(visited) == len(cells)
    
    def infer(self, results, label_idx, cursor_r, cursor_c):
        """Recursive backtracking to place all lights."""
        if label_idx >= len(self.lights):
            # All lights placed — finalize remaining cells as black
            final = self.clone()
            for r in range(self.h):
                for c in range(self.w):
                    if final.grid[r][c] == '_':
                        final.grid[r][c] = '.'
            
            # Verify: no spurious numbered cells after the last label
            r, c = cursor_r, cursor_c
            while r < self.h:
                if final.can_start(r, c):
                    return  # spurious start — invalid
                nxt = final._next_cell(r, c)
                if nxt is None:
                    break
                r, c = nxt
            
            if final.is_connected():
                results.append(final.grid)
            return
        
        light = self.lights[label_idx]
        start_r, start_c = cursor_r, cursor_c
        num_unset = 0
        max_to_blacken = 6
        
        r, c = cursor_r, cursor_c
        while r < self.h and num_unset <= max_to_blacken:
            if self.grid[r][c] == '.':
                nxt = self._next_cell(r, c)
                if nxt is None:
                    break
                r, c = nxt
                continue
            
            if self.grid[r][c] == '_':
                num_unset += 1
            
            # Try placing the light(s) for this label at (r, c)
            candidate = self.clone()
            ok = True
            
            # Get next cell after placement for recursive call
            next_r, next_c = r, c + 1
            if next_c >= self.w:
                next_c = 0
                next_r += 1
            
            for direction in ['A', 'D']:
                if direction not in light:
                    continue
                length = light[direction]
                candidate = candidate.map_light(direction, length, r, c, start_r, start_c)
                if candidate is None:
                    ok = False
                    break
            
            if ok and candidate is not None:
                candidate.infer(results, label_idx + 1, next_r, next_c)
                if results:
                    return  # found a solution
            
            nxt = self._next_cell(r, c)
            if nxt is None:
                break
            r, c = nxt


def print_grid(grid):
    """Debug helper to visualize a grid."""
    for row in grid:
        print(''.join('█' if c == '.' else '·' for c in row))
