FROM node:24
WORKDIR /app
COPY ./ ./
RUN pnpm install --frozen-lockfile
