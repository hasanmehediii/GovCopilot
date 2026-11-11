# Pin the multi-platform index in both stages; tag movement must not alter builds (#34).
FROM node:22-alpine@sha256:0e1754758c2df4cfa3e68d59e2e1b7374bb7fd9ea6328eaaacf15cc934af8202 AS build
WORKDIR /app
ENV NEXT_TELEMETRY_DISABLED=1
ARG API_URL=http://api:8000
ENV API_URL=$API_URL
COPY package.json package-lock.json ./
COPY apps/web/package.json ./apps/web/package.json
RUN npm ci --no-fund
COPY apps/web ./apps/web
RUN npm run build

FROM node:22-alpine@sha256:0e1754758c2df4cfa3e68d59e2e1b7374bb7fd9ea6328eaaacf15cc934af8202 AS runtime
WORKDIR /app
ENV NODE_ENV=production NEXT_TELEMETRY_DISABLED=1
# Keep application code and dependencies outside the runtime user's write access.
COPY --from=build --chown=root:root /app /app
RUN chmod -R go-w /app
USER node
EXPOSE 3000
CMD ["npm", "run", "start", "--workspace", "@govcopilot/web", "--", "--hostname", "0.0.0.0"]
