# API Gateway Service Dockerfile
FROM node:18-alpine AS builder

WORKDIR /app

# Copy package files
COPY package*.json ./
RUN npm ci --only=production && npm cache clean --force

# Copy source code
COPY . .

# Build the application
RUN npm run build

# Production stage
FROM node:18-alpine AS production

# Create non-root user
RUN addgroup -g 1000 -S anpr && \
    adduser -u 1000 -S anpr -G anpr

WORKDIR /app

# Install security updates
RUN apk update && apk upgrade && \
    apk add --no-cache curl && \
    rm -rf /var/cache/apk/*

# Copy built application
COPY --from=builder --chown=anpr:anpr /app/dist ./dist
COPY --from=builder --chown=anpr:anpr /app/node_modules ./node_modules
COPY --from=builder --chown=anpr:anpr /app/package*.json ./

# Create necessary directories
RUN mkdir -p /app/logs /tmp && \
    chown -R anpr:anpr /app/logs /tmp

# Switch to non-root user
USER anpr

# Expose port
EXPOSE 8080

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
    CMD curl -f http://localhost:8080/health || exit 1

# Start the application
CMD ["node", "dist/server.js"]