import os
import urllib.robotparser
import requests

URL = "https://www.openrent.co.uk/properties-to-rent/london?term=London"
USER_AGENT = "RentalAnalyserStudentProject/1.0 (university coursework)"

# 1. Check robots.txt allows this page
robots = urllib.robotparser.RobotFileParser("https://www.openrent.co.uk/robots.txt")
robots.read()
allowed = robots.can_fetch(USER_AGENT, URL)
print("Allowed by robots.txt:", allowed)

if allowed:
    # 2. Fetch the page once
    response = requests.get(URL, headers={"User-Agent": USER_AGENT}, timeout=20)
    print("Status code:", response.status_code)
    print("Page size:", len(response.text), "characters")

    # 3. Save it so we can study the layout
    os.makedirs("../data/scraped", exist_ok=True)
    with open("../data/scraped/sample_page.html", "w", encoding="utf-8") as f:
        f.write(response.text)
    print("Saved to data/scraped/sample_page.html")