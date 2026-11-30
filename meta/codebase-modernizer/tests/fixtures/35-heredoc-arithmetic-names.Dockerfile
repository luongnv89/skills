FROM python:3.13-slim
WORKDIR /app
RUN echo $((x << SHIFT)) > /tmp/n
COPY . .
RUN pip install -r requirements.txt
