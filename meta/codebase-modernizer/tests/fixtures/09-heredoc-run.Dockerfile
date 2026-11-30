# syntax=docker/dockerfile:1
FROM node:24
WORKDIR /app
COPY . .
RUN <<EOF
npm ci
npm run build
EOF
