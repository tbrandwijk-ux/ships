# Build context: repository root.
FROM node:22-slim AS build
RUN corepack enable
WORKDIR /src
COPY package.json pnpm-lock.yaml pnpm-workspace.yaml ./
COPY packages/schema/package.json packages/schema/
COPY apps/web/package.json apps/web/
RUN pnpm install --frozen-lockfile
COPY packages/schema packages/schema
COPY apps/web apps/web
RUN pnpm --filter @keel/web build

FROM nginx:1.27-alpine
COPY apps/web/nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /src/apps/web/dist /usr/share/nginx/html
EXPOSE 80
