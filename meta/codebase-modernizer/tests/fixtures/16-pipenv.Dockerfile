FROM python:3.12-slim
WORKDIR /app
COPY . .
RUN pipenv install --deploy
