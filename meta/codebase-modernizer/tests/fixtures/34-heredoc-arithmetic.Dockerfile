FROM python:3.13-slim
WORKDIR /app
RUN echo $((1<<4)) > /tmp/n
COPY . .
RUN pip install -r requirements.txt
