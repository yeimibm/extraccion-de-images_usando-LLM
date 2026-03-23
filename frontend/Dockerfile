FROM node:22-alpine

WORKDIR /app

COPY package.json package-lock.json ./
RUN npm ci

COPY . .

RUN npm run build
RUN mkdir -p .next/standalone/.next/static
RUN cp -r .next/static/* .next/standalone/.next/static/
RUN if [ -d public ]; then cp -r public .next/standalone/public; fi

CMD ["node", ".next/standalone/server.js"]
