"""Checks the load against the MySQL in mysql_default. Needs an empty database, see README."""
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).parents[1] / 'dags'))
from csv_to_mysql import MySqlHook, load_to_mysql

HEADER = 'id,first_name,last_name,age,email,department,salary,hire_date,city,employment_status\n'
ROW = '{},Ann,Lee,30,ann@example.com,Data,{},2020-01-01,Austin,Active\n'

conn = MySqlHook(mysql_conn_id='mysql_default').get_conn()
conn.autocommit(True)
cursor = conn.cursor()

def query(sql):
    cursor.execute(sql)
    return cursor.fetchall()

def load(*rows):
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / 'people.csv'
        path.write_text(HEADER + ''.join(ROW.format(*row) for row in rows))
        load_to_mysql(ti=SimpleNamespace(xcom_pull=lambda task_ids: str(path)))
    return query('SELECT id, salary FROM people ORDER BY id')

assert not query("SHOW TABLES LIKE 'people%'"), 'refusing to run: this database already has people tables'

# new table: a rerun adds nothing, a corrected row is updated
assert load((1, 100), (2, 200)) == ((1, 100), (2, 200))
assert load((1, 100), (2, 200)) == ((1, 100), (2, 200))
assert load((1, 150), (2, 200)) == ((1, 150), (2, 200))

# old table without the key and without repeated ids: the key is added in place
cursor.execute('ALTER TABLE people DROP INDEX uq_people_id')
assert load((1, 150), (2, 200)) == ((1, 150), (2, 200))
assert not query("SHOW TABLES LIKE 'people_%'")

# old table with an exact repeat of id 1 and two different rows for id 9, which is not in the CSV
cursor.execute('ALTER TABLE people DROP INDEX uq_people_id')
cursor.execute('INSERT INTO people SELECT * FROM people WHERE id = 1')
cursor.execute('INSERT INTO people (id, salary) VALUES (9, 900), (9, 901)')
rows = load((1, 150), (2, 200))
assert [row[0] for row in rows] == [1, 2, 9], rows
assert query('SELECT id, salary FROM people_before_dedup ORDER BY id, salary') == (
    (1, 150), (1, 150), (2, 200), (9, 900), (9, 901))
assert load((1, 150), (2, 200)) == rows

print('ok')
