FROM node:22-alpine

WORKDIR /app

COPY package*.json ./
RUN npm ci --omit=dev && npm cache clean --force

COPY --chown=node:node . .

ENV NODE_ENV=production \
    PORT=3000 \
    SERVICE_ROLE=api

USER node

EXPOSE 3000

CMD ["node", "server.js"]
