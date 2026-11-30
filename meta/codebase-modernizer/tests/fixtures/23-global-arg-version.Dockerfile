ARG NODE_VERSION=24
FROM node:${NODE_VERSION}-slim
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
