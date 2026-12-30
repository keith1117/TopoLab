# syntax=docker/dockerfile:1
FROM node:26.2.0-bookworm-slim@sha256:e89172f5e6154ba212269866bf3fbadbca8eb7901e10c0eccf08f2147bfae505 AS builder
WORKDIR /app
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
# Set distinct modes before copying. Nginx must be able to traverse asset directories.
RUN npm run build \
    && find dist -type d -exec chmod 0755 {} + \
    && find dist -type f -exec chmod 0644 {} +

FROM nginxinc/nginx-unprivileged:1.28.0-alpine@sha256:c97ff0bf7cbae369953c6da1232ec14ad9f971d66360c5698db0856a4cd657a0
COPY --chmod=0644 docker/nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=builder /app/dist /usr/share/nginx/html
# Check the copied files as the unprivileged server user.
RUN cd /usr/share/nginx/html \
    && test -x assets \
    && for file in index.html favicon.svg assets/*; do test -r "$file" || exit 1; done
EXPOSE 8080
