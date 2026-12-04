ARG NODE_IMAGE=node:24.22.3-alpine
ARG WEB_IMAGE=nginxinc/nginx-unprivileged:1.30-alpine
FROM ${NODE_IMAGE} AS build
WORKDIR /app
RUN npm install --global pnpm@11.25.0
COPY web/package.json web/pnpm-lock.yaml web/pnpm-workspace.yaml ./
RUN pnpm install --frozen-lockfile
COPY web/index.html web/vite.config.js ./
COPY web/src ./src
RUN pnpm build

FROM ${WEB_IMAGE}
COPY docker/nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist /usr/share/nginx/html
EXPOSE 8080
