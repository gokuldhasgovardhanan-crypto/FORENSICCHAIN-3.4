FROM golang:1.26.7-bookworm AS contract
WORKDIR /cc
COPY chaincode/ ./
RUN go build -buildvcs=false -o /cc/fc24cc .
FROM node:24-bookworm-slim AS nodebuild
WORKDIR /build
COPY gateway/package*.json gateway/tsconfig.json gateway/server.ts ./
RUN npm ci --no-audit --no-fund && npm run build && npm prune --omit=dev
FROM node:24-bookworm-slim
RUN apt-get update && apt-get install -y --no-install-recommends python3 python3-yaml ca-certificates curl && rm -rf /var/lib/apt/lists/*
WORKDIR /srv
COPY native/ blockchain/native/
RUN bash blockchain/native/install.sh /opt/fabric && install -d -o node -g node /state
COPY --from=contract /cc/fc24cc /opt/fabric/bin/fc24cc
COPY --from=nodebuild /build/ blockchain/gateway/
ENV PATH="/opt/fabric/bin:$PATH" FC24_PREBUILT=/opt/fabric/bin/fc24cc FC24_HOME=/state/lab FC2_GATEWAY_BIND=0.0.0.0
USER node
CMD ["python3","-u","blockchain/native/network.py"]
