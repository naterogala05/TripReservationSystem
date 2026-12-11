FROM python:3.12-slim
WORKDIR /trip
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app.py schema.sql ./
COPY trip.html ./
CMD ["gunicorn","--bind","0.0.0.0:5050","--threads","4","app:create_app()"]
