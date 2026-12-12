# ignore-missing-imports = ["*"]
from airflow import DAG
from airflow.operators.python import PythonOperator
from datetime import datetime
import pandas as pd
from airflow.providers.mysql.hooks.mysql import MySqlHook

def read_csv():
    path = '/opt/airflow/data/people.csv'
    pd.read_csv(path, nrows=0)  # fail here, not in the load, if the file is missing or empty
    return path

def add_unique_id(cursor):
    """Give a people table created before the unique key that key, without losing rows."""
    cursor.execute("SHOW INDEX FROM people WHERE Key_name = 'uq_people_id'")
    if cursor.fetchone():
        return

    cursor.execute("SELECT id FROM people GROUP BY id HAVING COUNT(*) > 1 LIMIT 1")
    if not cursor.fetchone():
        cursor.execute("ALTER TABLE people ADD UNIQUE KEY uq_people_id (id)")
        return

    # Rows sharing an id may differ, so keep the whole old table instead of deleting any.
    cursor.execute("DROP TABLE IF EXISTS people_dedup_tmp")
    cursor.execute("CREATE TABLE people_dedup_tmp LIKE people")
    cursor.execute("ALTER TABLE people_dedup_tmp ADD UNIQUE KEY uq_people_id (id)")
    cursor.execute("REPLACE INTO people_dedup_tmp SELECT * FROM people")
    cursor.execute("RENAME TABLE people TO people_before_dedup, people_dedup_tmp TO people")
    print("people had repeated ids: kept one row per id, all old rows are in people_before_dedup")

def load_to_mysql(**context):
    hook = MySqlHook(mysql_conn_id='mysql_default')
    df = pd.read_csv(context['ti'].xcom_pull(task_ids='read_csv'))
    
    conn = hook.get_conn()
    cursor = conn.cursor()
    
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS people (
            id INT,
            first_name VARCHAR(50),
            last_name VARCHAR(50),
            age INT,
            email VARCHAR(100),
            department VARCHAR(50),
            salary INT,
            hire_date DATE,
            city VARCHAR(50),
            employment_status VARCHAR(20),
            UNIQUE KEY uq_people_id (id)
        )
    """)
    add_unique_id(cursor)
    
    for _, row in df.iterrows():
        cursor.execute("""
            INSERT INTO people VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) AS new
            ON DUPLICATE KEY UPDATE
                first_name = new.first_name,
                last_name = new.last_name,
                age = new.age,
                email = new.email,
                department = new.department,
                salary = new.salary,
                hire_date = new.hire_date,
                city = new.city,
                employment_status = new.employment_status
        """, tuple(row))
    
    conn.commit()
    cursor.close()
    conn.close()

with DAG(
    dag_id='csv_to_mysql',
    start_date=datetime(2024, 1, 1),
    schedule_interval="@once",
    catchup=False,
    max_active_runs=1,  # two runs must not rebuild the table at the same time
) as dag:

    task_read = PythonOperator(
        task_id = 'read_csv',
        python_callable = read_csv,
    )

    task_load = PythonOperator(
        task_id = 'load_to_mysql',
        python_callable = load_to_mysql,
        provide_context = True,
    )

    task_read >> task_load