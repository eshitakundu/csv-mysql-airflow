FROM apache/airflow:2.9.1
# The 2.9.1 image runs Python 3.12. pymysql is not in the constraints file, so it is pinned here.
RUN pip install --no-cache-dir "apache-airflow==${AIRFLOW_VERSION}" pandas sqlalchemy pymysql==1.2.4 \
    --constraint "https://raw.githubusercontent.com/apache/airflow/constraints-${AIRFLOW_VERSION}/constraints-3.12.txt"
