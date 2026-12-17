#!/usr/bin/env bash
# Start the three httpd containers and apply the lab configuration from the post.
set -euo pipefail

docker run -d --name httpd49 -p 127.0.0.1:8081:80 httpd:2.4.49
docker run -d --name httpd50 -p 127.0.0.1:8082:80 httpd:2.4.50
docker run -d --name httpd51 -p 127.0.0.1:8083:80 httpd:2.4.51

for c in httpd49 httpd50 httpd51; do
  # enable CGI on the /cgi-bin/ ScriptAlias
  docker exec "$c" sed -i 's|#LoadModule cgid_module|LoadModule cgid_module|' \
    /usr/local/apache2/conf/httpd.conf
  # allow access outside DocumentRoot
  docker exec "$c" sed -i '/^<Directory \/>/,/^<\/Directory>/ s/Require all denied/Require all granted/' \
    /usr/local/apache2/conf/httpd.conf
  # an Alias-like mapping to exercise file reads
  docker exec "$c" sh -c 'echo "Alias /files/ \"/usr/local/apache2/htdocs/\"" >> /usr/local/apache2/conf/httpd.conf'
  docker restart "$c"
done
