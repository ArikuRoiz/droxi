FROM node:20-slim

WORKDIR /app

# Install deps before copying source for layer caching
COPY package.json package-lock.json* ./
RUN npm install

COPY . .

EXPOSE 4200

# Use the docker proxy config so the Angular dev server forwards
# API calls to the backend container (not localhost).
# --poll is required for file-watching inside Docker bind mounts.
CMD ["npx", "ng", "serve", \
     "--host", "0.0.0.0", \
     "--port", "4200", \
     "--proxy-config", "proxy.conf.docker.json", \
     "--poll", "2000"]
