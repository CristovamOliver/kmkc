# =============================================================================
# KMKC Notas - Dockerfile Frontend (Dev & Multi-Stage Nginx Unprivileged Prod)
# =============================================================================

# Stage 1: Base dependencies
FROM node:20.18-alpine3.20 AS deps
WORKDIR /app
COPY package.json package-lock.json* ./
RUN npm install

# Stage 2: Development target (Vite hot-reload)
FROM deps AS dev
COPY . .
EXPOSE 5173
CMD ["npm", "run", "dev"]

# Stage 3: Production static build
FROM deps AS builder
ARG VITE_API_BASE_URL=/api/v1
ARG VITE_APP_NAME="KMKC Notas"
ENV VITE_API_BASE_URL=${VITE_API_BASE_URL} \
    VITE_APP_NAME=${VITE_APP_NAME}
COPY . .
RUN npm run build

# Stage 4: Hardened unprivileged Nginx runtime
FROM nginxinc/nginx-unprivileged:1.27.3-alpine AS prod

COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=builder /app/dist /usr/share/nginx/html

EXPOSE 8080

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD wget -q -O /dev/null http://127.0.0.1:8080/nginx-health || exit 1
