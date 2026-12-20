FROM node:22-alpine AS build

WORKDIR /app

COPY package*.json ./
RUN npm ci

COPY . .

ARG VITE_CLERK_PUBLISHABLE_KEY
ARG VITE_BASE_URL=/
ARG VITE_CURRENCY=$
ARG VITE_TMDB_IMAGE_BASE_URL=https://image.tmdb.org/t/p/original

ENV VITE_CLERK_PUBLISHABLE_KEY=${VITE_CLERK_PUBLISHABLE_KEY} \
    VITE_BASE_URL=${VITE_BASE_URL} \
    VITE_CURRENCY=${VITE_CURRENCY} \
    VITE_TMDB_IMAGE_BASE_URL=${VITE_TMDB_IMAGE_BASE_URL}

RUN npm run build

# Non-root Nginx image (listens on port 8080 inside container)
FROM nginxinc/nginx-unprivileged:1.27-alpine

COPY --chown=nginx:nginx nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build --chown=nginx:nginx /app/dist /usr/share/nginx/html

EXPOSE 8080
