FROM alpine:3.21
ADD https://example.com/tool.tar.gz /tmp/
RUN apk add curl
COPY requirements.txt .
RUN pip install -r requirements.txt
COPY . .
