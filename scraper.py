import requests
from bs4 import BeautifulSoup
import re
from datetime import datetime
import sys

def get_clues_from_blog(date_str):
    date_obj = datetime.strptime(date_str, "%d/%m/%Y")
    search_query = date_obj.strftime("%d %b %Y")
    
    search_url = f"https://thehinducrosswordcorner.blogspot.com/search?q={search_query.replace(' ', '+')}"
    resp = requests.get(search_url)
    soup = BeautifulSoup(resp.text, 'html.parser')
    
    post = soup.find('h3', class_='post-title')
    if not post or not post.find('a'):
        raise Exception(f"Could not find a blog post for {date_str}")
    
    post_title = post.get_text(strip=True)
    # Support formats like:
    # "No. 14737 - Tuesday 10 Mar 2026 - Hypatia"
    # "No 14738, Wednesday 11 Mar 2026, Hypatia"
    number = "Unknown"
    author = "Unknown"
    
    num_match = re.search(r"No\.?\s*(\d+)", post_title)
    if num_match:
        number = num_match.group(1)
    
    # Author is usually the last part after the last hyphen or comma
    parts = re.split(r'[-–,]', post_title)
    if len(parts) >= 3:
        author = parts[-1].strip()
    elif len(parts) == 2: # Sometimes it's just No. XYZ - Author
        author = parts[-1].strip()
    
    post_url = post.find('a')['href']
    post_resp = requests.get(post_url)
    post_soup = BeautifulSoup(post_resp.text, 'html.parser')
    content = post_soup.find('div', class_='post-body').get_text()
    content = content.replace('\xa0', ' ')
    content = ' '.join(content.split())
    
    across_match = re.search(r"ACROSS", content)
    down_match = re.search(r"DOWN", content)
    
    if not across_match or not down_match:
        raise Exception("Could not find ACROSS or DOWN sections")
        
    across_text = content[across_match.start():down_match.start()]
    down_text = content[down_match.start():]
    
    clue_pattern = re.compile(r"(\d+)\s+((?:(?!\d+\s+).)*?)\s+\((\d+[\d\-,]*)\)")
    
    across_clues = []
    down_clues = []
    answers_map = []
    
    for direction, text, clue_list, ans_list in [
        ("A", across_text, across_clues, answers_map), 
        ("D", down_text, down_clues, answers_map)
    ]:
        matches = list(clue_pattern.finditer(text))
        for i, match in enumerate(matches):
            label = match.group(1)
            clue_text = match.group(2).strip()
            length_str = match.group(3)
            
            clue_list.append(f"{label} {clue_text} ({length_str})")
            
            # Find answer
            start_search = match.end()
            end_search = matches[i+1].start() if i+1 < len(matches) else len(text)
            remainder = text[start_search:end_search]
            
            ans_match = re.search(r"([A-Z\-]{2,}(?:\s+[A-Z\-]{2,})*)", remainder)
            if ans_match:
                answer = ans_match.group(1).replace(' ', '').replace('-', '')
                ans_list.append(f"{label}{direction} {answer}")

    return {
        "Title": f"The Hindu Crossword No. {number}",
        "Author": author,
        "ACROSS CLUES": across_clues,
        "DOWN CLUES": down_clues,
        "ANSWERS": answers_map
    }

if __name__ == "__main__":
    import json
    if len(sys.argv) > 1:
        date_arg = sys.argv[1]
        try:
            result = get_clues_from_blog(date_arg)
            print(json.dumps(result, indent=2))
        except Exception as e:
            print(f"Error: {e}")
            sys.exit(1)
