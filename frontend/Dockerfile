FROM node:22-alpine AS build
WORKDIR /app
COPY package*.json ./
RUN npm ci
COPY . .
RUN npm run build

FROM nginx:stable-alpine
ENV NGINX_ENVSUBST_FILTER=^GUARD_CONNECT_SRC$
COPY nginx.conf /etc/nginx/templates/default.conf.template
COPY docker-entrypoint.d/15-guard-csp.envsh /docker-entrypoint.d/15-guard-csp.envsh
RUN chmod +x /docker-entrypoint.d/15-guard-csp.envsh
COPY --from=build /app/dist /usr/share/nginx/html
EXPOSE 80
CMD ["nginx", "-g", "daemon off;"]
