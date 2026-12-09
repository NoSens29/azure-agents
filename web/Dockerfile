FROM node:22-slim

ENV NODE_ENV=production
WORKDIR /app

COPY package.json package-lock.json ./
RUN npm ci --omit=dev && npm cache clean --force

COPY server.js ./
COPY public ./public

# Run as the unprivileged "node" user that ships with the image
USER node

EXPOSE 3000
CMD ["node", "server.js"]
