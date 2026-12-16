FROM nginx:stable-alpine
RUN apk add --no-cache ca-certificates
COPY index.html /usr/share/nginx/html/index.html
COPY conversation_session.js /usr/share/nginx/html/conversation_session.js
COPY history.js /usr/share/nginx/html/history.js
COPY default.conf.template /etc/nginx/verifive.conf.template
COPY start.sh /usr/local/bin/start-web
RUN chmod +x /usr/local/bin/start-web
ENV PORT=8080
EXPOSE 8080
ENTRYPOINT ["/usr/local/bin/start-web"]
CMD ["nginx", "-g", "daemon off;"]
