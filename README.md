# CSV to MySQL Airflow Pipeline

An end-to-end data pipeline built with Apache Airflow, MySQL, and Docker.

## What it does
Loads a 200-row employee dataset (CSV) into a MySQL database using an Airflow DAG with two tasks:
- `read_csv` — checks that `people.csv` can be read and passes its path on
- `load_to_mysql` — reads the file at that path, creates the table and inserts or updates each record by `id`

## Stack
- Apache Airflow 2.9.1
- MySQL 8.0
- PostgreSQL 17 (Airflow metadata DB)
- Docker Compose
- Python (pandas, pymysql, sqlalchemy)

## Setup
1. Clone the repo
2. Copy `.env.example` to `.env` and fill in values
3. Run `docker compose up airflow-init` to build the Airflow image and initialize
4. Run `docker compose up -d` to start all services
5. Open `http://localhost:8080` and log in with the credentials you set in `.env`
6. Trigger the `csv_to_mysql` DAG

Python packages are installed in the `Dockerfile`. After changing it, run `docker compose up -d --build`.

## Re-running
`id` is unique, so running the DAG again adds no duplicates. If a row in the CSV was corrected, the next run updates it in MySQL.

If your `people` table was created by an older version, the next run adds the unique key. When that table already has repeated ids, `people` keeps one row per id and the full old table is saved as `people_before_dedup`. Drop it once you have checked it.

## Test
Runs the load against a separate, empty MySQL, then removes it:
```
docker compose -p csv-mysql-test run --rm -v ./tests:/opt/airflow/tests airflow-scheduler python /opt/airflow/tests/test_load.py
docker compose -p csv-mysql-test down -v --rmi local
```

## Screenshots
![DAG Success](screenshots/dag_success.png)
![MySQL Data](screenshots/mysql_data.png)

## Limitations & Future Improvements

- **Deleted rows** — a row removed from the CSV stays in MySQL.

- **Local file staging** — only the file path goes through XCom, so every task must 
  see the same `./data` volume. Running workers on several machines would need shared 
  or object storage (S3, GCS).
