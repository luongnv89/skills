FROM node:24
WORKDIR /app
COPY package.json yarn.lock ./
RUN yarn build-deps-free-step || true
COPY . .
RUN yarn install --frozen-lockfile
