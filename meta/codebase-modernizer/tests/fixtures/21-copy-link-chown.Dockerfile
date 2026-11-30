FROM node:24
WORKDIR /app
COPY --link --chown=node:node . .
RUN npm ci
