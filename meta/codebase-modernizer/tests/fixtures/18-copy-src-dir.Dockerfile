FROM node:24
WORKDIR /app
COPY src ./src
COPY package.json package-lock.json ./
RUN npm ci
