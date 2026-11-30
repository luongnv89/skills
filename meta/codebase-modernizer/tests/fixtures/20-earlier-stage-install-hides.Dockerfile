FROM node:24 AS lint
RUN npm install -g eslint
FROM node:24
WORKDIR /app
COPY . .
RUN npm ci
