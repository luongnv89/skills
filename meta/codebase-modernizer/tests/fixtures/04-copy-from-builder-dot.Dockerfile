FROM golang:1.23 AS builder
WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download
COPY . .
RUN go build -o /out/app
FROM gcr.io/distroless/base
WORKDIR /app
COPY --from=builder /out .
COPY --from=builder . .
RUN pip install supervisor
