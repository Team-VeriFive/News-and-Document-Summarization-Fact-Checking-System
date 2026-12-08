FROM nginx:stable-alpine
RUN apk add --no-cache ca-certificates
COPY index.html /usr/share/nginx/html/index.html
COPY default.conf.template /etc/nginx/verifive.conf.template
COPY start.sh /usr/local/bin/start-web
RUN chmod +x /usr/local/bin/start-web
ENV PORT=8080
EXPOSE 8080
ENTRYPOINT ["/usr/local/bin/start-web"]
CMD ["nginx", "-g", "daemon off;"]
