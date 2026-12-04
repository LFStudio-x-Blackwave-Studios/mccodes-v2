# Local test image for MCCodes v2: the shipped docker-compose.yml uses php:8.3-apache
# and asks you to add mysqli + gd by hand inside the container. This bakes that in.
# Adapted from the MCCodes v2.5 harness (github.com/LFStudio-x-Blackwave-Studios/mccodes-v2.5, dev/).
FROM php:8.3-apache
RUN apt-get update && apt-get install -y --no-install-recommends libpng-dev libjpeg-dev libfreetype6-dev \
 && docker-php-ext-configure gd --with-freetype --with-jpeg \
 && docker-php-ext-install mysqli gd \
 && rm -rf /var/lib/apt/lists/*
# Show every notice/warning so the verification pass sees them
RUN { echo 'error_reporting=E_ALL'; echo 'display_errors=On'; echo 'log_errors=On'; echo 'error_log=/var/log/apache2/php_errors.log'; } > /usr/local/etc/php/conf.d/zz-mcc-debug.ini
# Honour .htaccess files, as cPanel-style hosting does
RUN printf '<Directory /var/www/html>\n    AllowOverride All\n</Directory>\n' > /etc/apache2/conf-available/zz-mcc-htaccess.conf \
 && a2enconf zz-mcc-htaccess
