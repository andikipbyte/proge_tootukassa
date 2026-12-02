TÖÖTUKASSA JOB OFFER SEARCH CLI

================================================================================



A lightweight Python command-line application that queries the Estonian

Unemployment Insurance Fund (Eesti Töötukassa) public GraphQL API to search

and display active job listings by keyword.





FEATURES

--------------------------------------------------------------------------------

- Interactive Keyword Search: Filter job offers by keyword (otsisona), or leave

  the prompt blank to fetch the latest available listings across all categories.

- Zero External Dependencies: Built exclusively with Python's built-in standard

  library (json and urllib.request) — no pip install or virtual environment

  setup required.

- Clean Terminal Output: Displays each matching job's title, employer (falling

  back to brand name if the company name is omitted), approval date, and total

  result count.





REQUIREMENTS

--------------------------------------------------------------------------------

- Python 3.9 or higher (uses built-in list[dict] type annotations)

- Active internet connection (to reach https://www.tootukassa.ee/web/graphql)





INSTALLATION & USAGE

--------------------------------------------------------------------------------

1. Clone or download the project files to your local machine:

   git clone <your-repository-url>

   cd <your-project-folder>



2. Run the script from your terminal:

   python main.py

   (Replace main.py with your actual .py filename if different.)



3. Enter a search keyword when prompted (or press Enter immediately to list

   all recent job offers):

   Sisesta märksõna (tühi = kõik): arendaja





EXAMPLE OUTPUT

--------------------------------------------------------------------------------

Sisesta märksõna (tühi = kõik): tarkvara

1. Tarkvaraarendaja — Näidis OÜ (2026-12-01)

2. Vanem tarkvarainsener — Tehnoloogia AS (2026-11-29)

...



Kokku: 20



If no matching job offers are found, the program prints:

Sobivaid tööpakkumisi ei leitud.





HOW IT WORKS

--------------------------------------------------------------------------------

1. GraphQL Query (QUERY):

   Sends a POST request containing a GraphQL jobOfferSearch query to

   https://www.tootukassa.ee/web/graphql requesting the first 20 matching edges

   along with four fields:

   - nimetus        (Job title)

   - asutusNimi     (Organization name)

   - brandNimi      (Brand name)

   - kinnitamineKp  (Approval/publication date)



2. HTTP Request (search_jobs):

   Serializes the query and search variable (otsisona) into a UTF-8 JSON

   payload using urllib.request.Request and parses the JSON response.



3. CLI Formatting (main):

   Prompts the user in Estonian, handles empty inputs/results gracefully, and

   formats each listing into a numbered list.





PROJECT STRUCTURE

--------------------------------------------------------------------------------

- tootukassa_working.py     Main application script (API query + CLI interface)

- README.txt  Project documentation





AUTHORS

--------------------------------------------------------------------------------

- Group Project Team (Andikipbyte, Gekonsa, jaanusju-coder)
