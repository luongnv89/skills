FROM python:3.12-slim AS tools
RUN pip install pre-commit
FROM python:3.12-slim
WORKDIR /app
COPY . /app
RUN pip install -r requirements.txt
