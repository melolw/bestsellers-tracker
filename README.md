# NYT bestseller tracker
*a data pipeline that collects weekly New York Times bestseller lists to analyze how books rise, fall and stay on the charts*
 
## about
 
This project builds a data pipeline around the New York Times Best Sellers lists.
Each week, it collects every list from the [NYT Books API](https://developer.nytimes.com/docs/books-product/1/overview),
stores the raw data, and turns it into a clean table of one row per book, per list, per week.
 
With a year of weeks collected, the data shows how bestsellers behave over time:
whether strong debuts last, whether books that enter low ever climb, and which lists change the fastest.
 
## results
 
Based on 53 weeks of data (December 2025 to December 2026). The full analysis, charts and caveats are in [`notebooks/02_analysis.ipynb`](notebooks/02_analysis.ipynb).
 
1. **Strong debuts mostly fade fast.** Of 383 books that debuted in the top 3 of a weekly list, only about half were still there in their 3rd consecutive week, 40% in their 4th, and 7.5% in their 13th. One book, *Strangers* by Belle Burden, stayed for 35 consecutive weeks.
2. **Books that enter low rarely climb.** Of 311 books that debuted in the bottom 4 ranks, 10.3% ever reached a better rank (11.0% when only counting debuts with at least 8 weeks of data). The exceptions can go far: *Theo of Golden* by Allen Levi went from rank 15 to rank 1 over a year.
3. **Adult lists change fastest, children's lists slowest.** On weekly lists, the share of new books per week ranges from 32.8% (Advice, How-To & Miscellaneous) to 2.5% (Children's & Young Adult Series). Monthly lists are shown separately, since their turnover is per month (16.2% to 30.8%).
 
## questions
 
1. **Do strong debuts last?**
   Of the books that debut in the top 3 of a weekly list (`weeks_on_list == 1` and `rank <= 3`), what share is still on that list without interruption 1, 2, 3, … weeks later? A book counts as gone from the first week it drops off, even if it re-enters later. For each N, only debuts with at least N weeks of data after them are counted, and the curve stops where fewer than 30 debuts remain.
   Re-entries (`rank_last_week == 0` with `weeks_on_list > 1`) are not counted as debuts.
 
2. **Do books that enter low ever climb?**
   Of the books that debut in the bottom 4 ranks of a weekly list, what share later reaches a better rank than its debut rank in any following week? Because list length can vary (e.g. 10 or 15 books), "bottom 4" is defined per list and week. Only debuts with at least 4 weeks of data after them are counted.
 
3. **Which lists change the fastest?**
   For each list, the turnover rate is the share of books that are new in each issue
   (`weeks_on_list == 1`), averaged over all collected issues. Monthly lists are counted
   once per issue and compared separately from weekly lists.
 
Questions 1 and 2 use weekly lists only: monthly issues are repeated in every weekly snapshot, so weeks aren't meaningful there.
 
## how to run
 
1. Clone the repo and create a virtual environment:
```bash
git clone https://github.com/melolw/bestsellers-tracker.git
cd bestsellers-tracker
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```
 
2. Get a free API key at [developer.nytimes.com](https://developer.nytimes.com) (enable the Books API),
   then create a `.env` file in the project root with the API key and the database settings:
```
NYT_API_KEY=your-key-here
POSTGRES_USER=bestsellers
POSTGRES_PASSWORD=choose-a-password
POSTGRES_DB=bestsellers
POSTGRES_PORT=5433
```
 
3. Start Postgres in Docker and create the table (requires [Docker](https://www.docker.com/)):
```bash
docker compose up -d
docker compose exec -T db psql -U bestsellers -d bestsellers < sql/schema.sql
```
   The database is reachable on your machine at `localhost:5433`. Change the port in `docker-compose.yml` and `.env` if it's already in use.
 
4. Run the pipeline from the project root:
```bash
python src/extract.py     # fetches the latest weeks into data/raw/ (skips weeks already saved)
python src/transform.py   # builds data/processed/bestsellers.csv
python src/load.py        # loads the processed table into Postgres
```
 
5. Open `notebooks/02_analysis.ipynb` and run all cells to reproduce the results, or query the data directly:
```bash
docker compose exec db psql -U bestsellers -d bestsellers
```
 
## how it works
 
1. **extract** (`src/extract.py`): fetches the latest week from the API, then walks back week by week using `previous_published_date` until `WEEKS_TO_FETCH` weeks are covered. Each week's response is saved untouched as `data/raw/lists_<date>.json`. Weeks that already have a file are loaded from disk instead of the API, so re-running only fetches new weeks. Calls are spaced 12 seconds apart (the API allows 5 requests per minute).
2. **transform** (`src/transform.py`): flattens every raw file into one row per book per list, checks each week's row count against the API's `num_results`, stacks all weeks, drops excluded lists, audio lists and ambiguous books, validates the result and saves `data/processed/bestsellers.csv`.
3. **load** (`src/load.py`): replaces the contents of the `bestsellers` table in Postgres with the processed data, in a single transaction, then checks that the table's row count matches the CSV. The table is defined in `sql/schema.sql`, and Postgres runs in Docker (`docker-compose.yml`).
4. **weekly run** (`.github/workflows/weekly.yml`): every Thursday morning (UTC), after the NYT releases its new lists, GitHub Actions runs extract and transform and commits the new raw file and the updated processed table back to the repository. It can also be started manually from the Actions tab.
5. **analysis** (`notebooks/02_analysis.ipynb`): answers the three questions from the processed table. `notebooks/01_explore_nyt.ipynb` documents how the API data and its quirks were explored.
 
## design decisions
 
- **raw data is saved before transforming**, so the transform can be fixed and re-run without calling the API again.
- **the processed table is fully rebuilt on every run** instead of updated incrementally: with this data size it takes about a second, and fixes to the transform apply to all weeks at once.
- **grain: one row per week, list and book** (`bs_published_date`, `list_id`, `title`, `author`).
- **books are identified by title + author.** Neither the ISBN nor `book_uri` is consistent enough (see data notes).
- **ambiguous books are dropped:** if two different books share the same title and author on the same list in the same week, that book is removed from that list for every week, because its rows can't be attributed to the right book.
- **audio lists are excluded** to keep the project focused on print and e-books.
- **lists that ended during the year are excluded** (`EXCLUDED_LIST_IDS`), because every book on them would look like it dropped off when the list stopped.
- **list frequency is kept** (`updated`: `WEEKLY` or `MONTHLY`), so the analysis can treat monthly lists correctly.
- **validation stops the pipeline** on missing keys, duplicate rows at the grain or out-of-range values, so bad data is never saved.
- **the database enforces the grain too:** the table's primary key is the four grain columns, so Postgres itself rejects duplicate rows.
- **the load is a full refresh, not an upsert:** the table is emptied and refilled in one transaction. This matches the fully rebuilt processed table, also removes rows that were dropped from the data, and never leaves the table empty or half-filled if the load fails. Upserts would only be needed for incremental loads.
- **Postgres runs in Docker**, so the database setup is the same on every machine and can be recreated with one command. Credentials are read from `.env` and never committed.
- **the data is committed to the repository:** each GitHub Actions run starts on an empty machine, so the raw files are versioned in Git, letting extract skip weeks already saved and transform rebuild from the full history. This works because the data is small (one JSON file per week); larger data would go to cloud storage instead.
- **Postgres stays local:** the scheduled run updates the files in the repository, and `load.py` refreshes the local database for analysis after a `git pull`.
- **the API key is a GitHub secret** in the scheduled run, passed only to the extract step.
- **CSV between transform and load for now**; Parquet would keep column types, but isn't needed at this size.
 
## data notes
 
- **debuts** have `weeks_on_list == 1` (never 0). **re-entries** are books with `rank_last_week == 0` but `weeks_on_list > 1`; `weeks_on_list` keeps counting across a gap.
- **five lists are monthly** (Paperback Nonfiction, Graphic Books and Manga, Business, Young Adult Paperback, Middle Grade Paperback). The weekly overview repeats the current monthly issue every week until the next one, so the same issue appears about four times. The `updated` field identifies them.
- **the NYT restructured its paperback lists in April 2026:** Paperback Nonfiction moved from ID 4 to ID 10004 with all counters reset (every book showed `weeks_on_list == 1`), and Mass Market (ID 10018) was discontinued. IDs 4 and 10018 are excluded, and the first issue of 10004 is excluded from the analysis.
- **list length can vary:** most lists have 10 or 15 books, but Advice, How-To & Miscellaneous had 11 in at least one week.
- **`published_date` is later than the release date**: it's the date of the print issue, while the list is released online the Wednesday before.
- **ISBNs are unreliable as a key:** `primary_isbn13` was empty for 100 rows (17 books) between December 2025 and March 2026, and audio lists sometimes use product codes instead of ISBNs.
- **`book_uri` can change during a book's run:** e.g. *26 Beauties* kept counting `weeks_on_list` (1 → 2) while its `book_uri` changed. 95 books had this issue within the same list (as of December 2026).
- **title + author has one known collision:** two different *Dog Man* volumes are both listed as "DOG MAN" by Dav Pilkey on list 719, so that book is excluded from that list.
- the raw folder keeps growing over time: `WEEKS_TO_FETCH` controls how far back each extract run looks, and transform always uses every saved week.
 
## project status
 
- [x] explore the API's data to get a feeling on how it is structured, what data is relevant for me and what some of these actually mean
- [x] formulate some questions I want to answer using the data
- [x] write my first scripts to start having a pipeline that stores the data for later analysis
- [x] backfill a year of history
- [x] choose a reliable book identifier and handle ambiguous titles
- [x] analysis notebook answering the three questions
- [x] load the processed data into Postgres (Docker)
- [x] run the pipeline automatically every week with GitHub Actions
 