# syntax=docker/dockerfile:1
# La página como archivos. `page` los entrega sueltos, para AWS; `web` los sirve, para Docker.
FROM node:22-alpine AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY . .
# Dónde está el servidor, visto desde el navegador. Vacía, comparten dirección.
ARG NEXT_PUBLIC_API_URL=http://localhost:8000
ENV NEXT_PUBLIC_API_URL=$NEXT_PUBLIC_API_URL NEXT_TELEMETRY_DISABLED=1
RUN npm run build

FROM scratch AS page
COPY --from=build /app/out /

FROM caddy:2-alpine AS web
COPY --from=build /app/out /srv
COPY Caddyfile /etc/caddy/Caddyfile
EXPOSE 3000
