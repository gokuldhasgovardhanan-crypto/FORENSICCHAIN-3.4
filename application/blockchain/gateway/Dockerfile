FROM node:24-bookworm-slim AS compile
WORKDIR /app
COPY package*.json ./
RUN npm ci --no-audit --no-fund
COPY tsconfig.json server.ts ./
RUN npm run build && npm prune --omit=dev
FROM node:24-bookworm-slim
WORKDIR /app
COPY --from=compile /app/node_modules ./node_modules
COPY --from=compile /app/dist ./dist
COPY package.json .
USER node
CMD ["node","dist/server.js"]
