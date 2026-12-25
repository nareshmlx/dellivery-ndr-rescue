# Nothing to install: the app uses only the Python standard library.
FROM python:3.12-slim
WORKDIR /srv
COPY app ./app
COPY config ./config
ENV PYTHONUNBUFFERED=1 DB_PATH=/data/app.db
CMD ["python", "-m", "app.server"]
